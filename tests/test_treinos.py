"""Treino a partir de conferências aprovadas e utilização local por especialista."""

from contextlib import closing, redirect_stderr, redirect_stdout
import csv
from io import StringIO
import json
from pathlib import Path
from secrets import token_urlsafe
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from extensions.local import triagem
from packages.orchestration import prioridades, treinos
from apps.cli.cli import main
from packages.memory.copia import restaurar, salvar
from packages.orchestration.fila import Fila
from packages.agents.roteamento import consumo


PAR = ("origem", "fim")
TESTE = ("dois", "tres")
PERFIS = dict(integridade=dict(provedor="local", modelo="cobertura", alternativa=None, timeout=15),
              variacao=dict(provedor="local", modelo="limiar", alternativa=None, timeout=15))


def modelos(n):
    return dict(integridade=dict(PERFIS["integridade"], triagem="bayes:padrao", treino=n),
                variacao=dict(PERFIS["variacao"], triagem="vizinhos:k3", treino=n))


class TreinosTest(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.f = self.abrir()
        self.lote("origem", "A", "8;8;10;20;10;50;7")
        self.lote("fim", "A", ";8;1;80;0;51")

    def abrir(self, projeto="alpha", raiz=None):
        return Fila(raiz or self.pasta, "local", projeto, relogio=lambda: 100)

    def lote(self, nome, prefixo, dados, *, inverso=False):
        linhas = [f"{prefixo}{n};{v}\n" for n, v in enumerate(dados.split(";"), 1)]
        if inverso:
            linhas.reverse()
        caminho = self.pasta / (nome + ".csv")
        caminho.write_text("item;valor\n" + "".join(linhas), encoding="utf8")
        s = self.f.nova(nome, arquivo=caminho)
        s = self.f.agir(nome, "autorizar", s["pedido"])
        s = self.f.processar(nome, s["pedido"])
        self.f.agir(nome, "aprovar", s["pedido"])

    def validar(self, par=PAR, opcoes=None, *, manual=False, todas=False):
        s = self.f.analise(*par, "criar", **(opcoes or {}))
        s = self.f.analise(*par, "processar", pedido=s["pedido"])
        if manual:
            s = self.f.analise(*par, "incluir", pedido=s["pedido"], item="A6")
        for acao, finais in (("marcar-alta", "1234567" if todas else "146"), ("marcar-normal", "357")):
            itens = [a["item"] for a in s["achados"] if a["item"][-1] in finais]
            if itens:
                s = self.f.analise(*par, acao, pedido=s["pedido"], itens=itens)
            if todas:
                break
        return self.f.analise(*par, "aprovar", pedido=s["pedido"])

    def treinar(self, s, **opcoes):
        return self.f.treinar(*PAR, 1, pedido=s["pedido"], **opcoes)

    def preparar(self):
        info = self.treinar(self.validar(manual=True))
        self.lote("dois", "B", "10;1;12;0;11;2;5")
        self.lote("tres", "B", ";1;1;12;0;2")
        self.f.configurar_time("minha", modelos(info["treino"]), 3)
        return info

    def formato(self):
        with closing(sqlite3.connect(self.f.indice)) as db:
            return db.execute("SELECT versao FROM projeto").fetchone()[0]

    def test_sem_equipe_deduplica_e_exclui_manuais(self):
        s = self.validar(manual=True)
        self.assertEqual(self.formato(), 13)
        treino = self.treinar(s)
        self.assertEqual(self.formato(), 23)
        self.assertEqual(self.treinar(s), treino)
        self.assertEqual(self.abrir().treinos(), [treino])
        self.assertEqual(self.f.analise(*PAR), s)
        self.assertEqual(treino["etapas"], dict(integridade=dict(altas=1, normais=1),
                                                variacao=dict(altas=1, normais=2)))
        with closing(sqlite3.connect(self.f.indice)) as db:
            dados, = db.execute("SELECT dados FROM treinos").fetchone()
            self.assertNotIn("A6", dados)
            self.assertNotIn("r000", dados)
        salvar(self.f, self.pasta / "antes")
        restaurar(self.pasta / "antes", self.pasta / "volta", *self.f.escopo)
        self.assertEqual(self.abrir(raiz=self.pasta / "volta").treinos(), [treino])
        self.f.configurar_time("dupla", modelos(1), 2)
        self.assertEqual(self.formato(), 21)

    def test_aprovacao_conferencia_e_pedido_sao_obrigatorios(self):
        s = self.f.analise(*PAR, "criar")
        s = self.f.analise(*PAR, "processar", pedido=s["pedido"])
        with self.assertRaises(PermissionError):
            self.treinar(s)
        s = self.f.analise(*PAR, "aprovar", pedido=s["pedido"])
        for dado in (s, dict(pedido="0" * 64)):
            with self.assertRaises(PermissionError):
                self.treinar(dado)
        for pedido in (False, None, "1", []):
            with self.assertRaises(ValueError):
                self.f.treinar(*PAR, 1, pedido=pedido)
        self.assertEqual(self.f.treinos(), [])

    def test_uma_classe_nao_ativa_treino(self):
        with self.assertRaises(ValueError):
            self.treinar(self.validar(todas=True))
        self.assertFalse(self.f.treinos())
        self.assertEqual(self.formato(), 13)

    def test_repeticao_apos_cortes_sem_treino_parcial(self):
        def parar(alvo):
            def corte(ponto):
                if alvo == ponto:
                    raise InterruptedError
            return corte
        self.f.configurar_time("dupla", PERFIS, 3)
        s = self.validar(opcoes=dict(equipe="dupla", versao=1))
        for ponto, formato in (("antes_commit", 25), ("apos_commit", 27)):
            with self.assertRaises(InterruptedError):
                self.treinar(s, corte=parar(ponto))
            self.f = self.abrir()
            self.assertEqual(self.formato(), formato)
            self.assertEqual(len(self.f.treinos()), int(formato == 27))
        with patch.object(triagem, "exemplos", side_effect=AssertionError):
            self.assertEqual(self.f.treinos(), [self.treinar(s)])

    def test_recusa_origens_iguais_inclusive_base_reordenada(self):
        self.preparar()
        self.lote("clone", "A", "8,00;8;10;20;10;50;7", inverso=True)
        for a, b, base in (("fim", "dois", None), ("tres", "clone", None), (*TESTE, "origem"), (*TESTE, "clone")):
            with self.assertRaises(PermissionError):
                self.f.analise(a, b, "criar", equipe="minha", versao=1, base=base)
            self.assertIsNone(self.f.analise(a, b))
        self.assertEqual(len(self.f.revisoes()), 1)

    def test_treino_derivado_recusa_antecessor_e_base_renomeada(self):
        self.preparar()
        s = self.validar(TESTE, dict(equipe="minha", versao=1))
        self.f.treinar(*TESTE, 1, pedido=s["pedido"])
        self.f.configurar_time("minha", modelos(2), 3, versao=1)
        origem = self.f.analise(*PAR)
        with self.assertRaises(PermissionError):
            self.f.analise(*PAR, "reiniciar", pedido=origem["pedido"], equipe="minha", versao=2)
        self.assertEqual(self.f.analise(*PAR), origem)
        self.lote("clone", "A", "8,00;8;10;20;10;50;7", inverso=True)
        novo = ("quatro", "cinco")
        self.lote(novo[0], "C", "10;1;12;0;11;2;5")
        self.lote(novo[1], "C", ";1;1;12;0;2")
        with self.assertRaises(PermissionError):
            self.f.analise(*novo, "criar", equipe="minha", versao=2, base="clone")
        misto = modelos(2)
        misto["integridade"]["treino"] = 1
        self.f.configurar_time("minha", misto, 3, versao=2)
        s = self.validar(novo, dict(equipe="minha", versao=3))
        self.assertEqual([t["treino"] for t in s["tentativas"]], [1, 2])
        self.f.treinar(*novo, 1, pedido=s["pedido"])
        salvar(self.f, self.pasta / "copia")
        restaurar(self.pasta / "copia", self.pasta / "volta", *self.f.escopo)
        f = self.abrir(raiz=self.pasta / "volta")
        self.assertEqual(f.analise(*novo), s)
        f.configurar_time("minha", modelos(3), 3, versao=3)
        with self.assertRaises(PermissionError):
            f.analise(*PAR, "reiniciar", pedido=origem["pedido"], equipe="minha", versao=4)

    def test_recusa_historico_danificado_antes_da_reserva(self):
        self.preparar()
        s = self.f.analise(*TESTE, "criar", equipe="minha", versao=1)
        with closing(sqlite3.connect(self.f.indice)) as db, db:
            db.execute("UPDATE analises SET dados='{}' WHERE anterior=?", (PAR[0],))
        with patch.object(triagem, "classificar", side_effect=AssertionError):
            for acao in (self.f.times, self.f.treinos,
                         lambda: self.f.analise(*TESTE, "processar", pedido=s["pedido"])):
                with self.assertRaises(ValueError):
                    acao()
        with closing(sqlite3.connect(self.f.indice)) as db:
            self.assertEqual(db.execute("SELECT resumo FROM analises WHERE anterior=?",
                                        (TESTE[0],)).fetchone(), (s["pedido"],))

    def test_somente_atributos_da_etapa_e_recibo_persistente(self):
        treino = self.preparar()
        with patch.object(triagem, "classificar", wraps=triagem.classificar) as modelo:
            s = self.validar(TESTE, dict(equipe="minha", versao=1))
            self.assertEqual(modelo.call_count, 2)
            for chamada in modelo.call_args_list:
                filas = chamada.kwargs["treino"]
                self.assertEqual(set(r[0] for r in filas), {"saiu", "ausente"} if chamada.args[1] == "integridade"
                                 else {"queda", "alta", "ficou_zero"})
        with patch.object(triagem, "classificar", side_effect=AssertionError), patch.object(
                triagem, "exemplos", side_effect=AssertionError):
            self.assertEqual(s, self.abrir().analise(*TESTE))
            self.assertEqual(len(prioridades.resumir(s)["tentativas"]), 2)
            for t in s["tentativas"]:
                self.assertEqual((t["treino"], t["resumo_treino"], t["estado_triagem"]),
                                 (1, treino["resumo"], "confirmada"))
                self.assertEqual(self.f.conferir_tentativa(*TESTE, 1, t["recibo"])["treino"], 1)
            self.assertEqual([g["treino"] for g in consumo(self.f.revisoes())], [1, 1])
        medicao = self.f.avaliar_triagem(*TESTE, 1)
        self.assertEqual(medicao["registrada"]["treinos"], dict(integridade=1, variacao=1))
        self.assertEqual(len(medicao["combinacoes"]), 36)
        self.f.exportar_analise(*TESTE, self.pasta / "exportado.csv")
        with (self.pasta / "exportado.csv").open(encoding="utf-8-sig") as arquivo:
            linhas = list(csv.DictReader(arquivo, delimiter=";"))
            self.assertEqual(len(linhas), 5)
            self.assertEqual({(r["treino"], r["resumo_treino"]) for r in linhas}, {("1", treino["resumo"])})

    def test_perfil_invalido_ou_de_outro_projeto_e_negado(self):
        self.preparar()
        beta = self.abrir("beta")
        with self.assertRaises(ValueError):
            beta.configurar_time("minha", modelos(1), 2)
        self.assertFalse(beta.treinos())
        for ajuste in (dict(treino=2), dict(treino=True), dict(treino="1"),
                       dict(triagem="regra:impacto"), dict(triagem="vizinhos:k5")):
            invalido = modelos(1)
            invalido["integridade"].update(ajuste)
            with self.assertRaises(ValueError):
                self.f.configurar_time("outra", invalido, 2)
        self.assertEqual(len(self.f.times()), 1)

    def test_canal_hermes_recebe_mesmas_linhas_com_e_sem_treino(self):
        from extensions.local.analistas import analisar

        chamadas = []

        def canal(etapa, modelo, linhas, fim, *, consulta):
            chamadas.append((etapa, modelo, linhas, consulta))
            return analisar(etapa, modelo, linhas, consulta=consulta)

        treino = self.preparar()
        self.lote("base", "B", "4;5;3;0;1;2;3")
        self.f = Fila(self.pasta, "local", "alpha", relogio=lambda: 100, hermes=canal)
        perfis = modelos(1)
        for p in perfis.values():
            p["provedor"] = "hermes"
        self.f.configurar_time("laboratorio", perfis, 2)
        s = self.validar(TESTE, dict(equipe="laboratorio", versao=1, base="base"))
        for t in s["tentativas"]:
            self.assertEqual((t["executor"], t["modelo_ia"], t["estado_triagem"]),
                             ("hermes-acp", "custom:synthetic", "confirmada"))
            self.assertEqual(t["resumo_treino"], treino["resumo"])
        for p in perfis.values():
            del p["treino"]
        self.f.configurar_time("laboratorio", perfis, 2, versao=1)
        proxima = self.f.analise(*TESTE, "reiniciar", pedido=s["pedido"],
                                 equipe="laboratorio", versao=2, base="base")
        fim = self.f.analise(*TESTE, "processar", pedido=proxima["pedido"])
        self.assertTrue(all("treino" not in t for t in fim["tentativas"]))
        self.assertEqual(len(chamadas), 4)
        self.assertEqual(chamadas[:2], chamadas[2:])
        self.assertEqual(self.abrir().analise(*TESTE, rodada=1), s)

    def test_gestor_explicito_e_sessao_invalida(self):
        s = self.validar()
        self.f.proteger("gestor", token_urlsafe(24))
        senha = token_urlsafe(20)
        for papel in ("operador", "supervisor", "auditor"):
            self.f.operador("criar", papel, papel, senha)
            outro = self.abrir()
            outro.entrar(papel, senha)
            with self.assertRaises(PermissionError):
                outro.treinar(*PAR, 1, pedido=s["pedido"])
        self.assertFalse(self.f.treinos())
        treino = self.treinar(s)
        self.assertEqual(self.formato(), 24)
        self.assertEqual(outro.treinos(), [treino])
        self.assertEqual(self.f.auditoria()[0]["acao"], "treinar")
        self.f.configurar_time("minha", modelos(1), 3)
        self.assertEqual(self.formato(), 22)
        self.f.sair()
        with self.assertRaises(PermissionError):
            self.f.treinos()

    def test_conferencia_da_origem_apos_reescrita_da_copia(self):
        s = self.validar()
        self.treinar(s)
        with closing(sqlite3.connect(self.f.indice)) as db, db:
            linha = db.execute("SELECT numero,anterior,atual,rodada,pedido,dados FROM treinos").fetchone()
            d = json.loads(linha[-1])
            d["exemplos"]["integridade"][0][2] += 1
            dados = treinos._json(d)
            falso = treinos._selo(db, (*linha[:-1], dados))
            db.execute("UPDATE treinos SET dados=?,resumo=?", (dados, falso))
        with self.assertRaises(ValueError):
            salvar(self.f, self.pasta / "copia")
        self.assertFalse((self.pasta / "copia").exists())

    def test_versao_publicada_fixa_resumo_no_historico(self):
        self.preparar()
        s = self.f.analise(*TESTE, "criar", equipe="minha", versao=1)
        self.f.configurar_time("minha", PERFIS, 2, versao=1)
        s = self.f.analise(*TESTE, "passo", pedido=s["pedido"])
        self.assertEqual(s["tentativas"][0]["treino"], 1)
        salvar(self.f, self.pasta / "copia")
        restaurar(self.pasta / "copia", self.pasta / "volta", *self.f.escopo)
        recuperada = self.abrir(raiz=self.pasta / "volta")
        nova = recuperada.analise(*TESTE, "processar", pedido=s["pedido"])
        self.assertEqual(nova["tentativas"][0], s["tentativas"][0])
        self.assertEqual(nova["tentativas"][1]["treino"], 1)
        with closing(sqlite3.connect(self.f.indice)) as db, db:
            db.execute("UPDATE treinos SET resumo=?", ("0" * 64,))
        with self.assertRaises(ValueError):
            self.f.analise(*TESTE)
        with self.assertRaises(ValueError):
            self.f.times()

    def test_comandos_de_treino_e_publicacao(self):
        def cli(*args, codigo=0):
            with redirect_stdout(StringIO()) as saida, redirect_stderr(StringIO()):
                self.assertEqual(main(["--pasta", str(self.pasta), *args]), codigo)
                if codigo == 0:
                    return json.loads(saida.getvalue())

        s = self.validar()
        entrada = ["treinar", *PAR, "--rodada", "1", "--pedido", s["pedido"]]
        cli(*entrada, "--rodada", "1", codigo=2)
        treino = cli(*entrada)
        self.assertEqual(cli("treinos"), [treino])
        publicar = "publicar-equipe nova --integridade local cobertura nenhuma 5 --variacao local limiar nenhuma 10"
        args = publicar.split() + "--versao 0 --teto 2 --triagem-integridade bayes:padrao --treino-integridade 1".split()
        cli(*args, "--treino-integridade", "1", codigo=2)
        cli(*args, "--treino-variacao", "1", codigo=2)
        self.assertEqual(cli(*args)["perfis"]["integridade"]["treino"], 1)
