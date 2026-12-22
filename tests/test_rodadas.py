"""Comparação de pareceres fechados, sem inferência ou nova leitura de fonte."""

from contextlib import closing, redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from secrets import token_urlsafe
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from packages.orchestration import rodadas
from apps.cli.cli import main
from packages.memory.copia import restaurar, salvar
from packages.orchestration.fila import Fila
from packages.core.identidade import chave_registro
from packages.agents.roteamento import consumo


PAR = ("antes", "depois")


def perfis(regra, **opcoes):
    return {"integridade": dict(provedor="local", modelo=regra, **opcoes),
            "variacao": dict(provedor="local", modelo="limiar", **opcoes)}


class RodadasTest(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.agora = 100
        self.f = self.abrir()

    def abrir(self, raiz=None, projeto="alpha"):
        return Fila(raiz or self.raiz, "local", projeto, relogio=lambda: self.agora)

    def lote(self, codigo, dados):
        caminho = self.raiz / (codigo + ".csv")
        caminho.write_text("item;valor\n" + dados, encoding="utf8")
        s = self.f.nova(codigo, arquivo=caminho)
        s = self.f.agir(codigo, "autorizar", s["pedido"])
        s = self.f.processar(codigo, s["pedido"])
        self.f.agir(codigo, "aprovar", s["pedido"])

    def agir(self, s, acao, **kw):
        return self.f.analise(*PAR, acao, pedido=s["pedido"], **kw)

    def iniciar(self, *, publicada=False, historico=False):
        self.lote("antes", "M;10\nZ;2\nA;\nE;5\n")
        self.lote("depois", "N;1\nZ;0\nM;11\nA;2\nE;5\n")
        if historico:
            self.lote("base", "A;0\n")
        if publicada:
            self.f.configurar_time("antiga", perfis("cadastro", alternativa=None, timeout=10), 2)
            novos = perfis("cobertura", alternativa=None, timeout=10)
            novos["integridade"].update(provedor="processo", alternativa="local")
            self.f.configurar_time("atual", novos, 3)
            s = self.f.analise(*PAR, "criar", equipe="antiga", versao=1)
        else:
            s = self.f.analise(*PAR, "criar", perfis=perfis("cadastro"))
        s = self.agir(s, "processar")
        s = self.agir(s, "marcar-alta", item="N")
        s = self.agir(s, "marcar-normal", item="Z")
        a = self.agir(s, "aprovar")
        if publicada:
            b = self.agir(a, "reiniciar", equipe="atual", versao=1, base="base" if historico else None)
        else:
            b = self.agir(a, "reiniciar", perfis=perfis("cobertura"))
        return a, b

    def comparar(self, **kw):
        return self.f.comparar_rodadas(*PAR, 1, 2, **kw)

    def test_comparacao_e_inclusao_sem_copiar_motivo_ou_marca(self):
        a, b = self.iniciar()
        b = self.agir(b, "processar")
        r = self.comparar(pedido_referencia=a["pedido"], pedido_candidata=b["pedido"])
        self.assertEqual(r["resumo"], dict(itens=5, uniao=2, comuns=1, so_referencia=1, so_candidata=0,
                                          divergentes=1, altas_referencia=1, altas_ausentes=1,
                                          recuperaveis=1, sem_achado=3))
        self.assertTrue(r["mesma_base"])
        for campo in ("tentativas", "sem_tempo", "duracao_ms", "saldo", "teto", "equipe"):
            self.assertIsNone(r["referencia"][campo])
        n, z = r["linhas"]
        self.assertEqual((n["item"], n["qualidade_antes"], n["antes"]), ("N", "fora", None))
        self.assertTrue(n["incluivel"] and n["alta_ausente"])
        self.assertIsNone(n["candidata"])
        self.assertEqual((z["situacao"], z["depois"], z["qualidade_depois"]), ("igual", 0, "known"))
        s = self.agir(b, "incluir", item=n["item"])
        with self.assertRaises(PermissionError):
            self.comparar(pedido_candidata=b["pedido"])
        r = self.comparar()
        self.assertEqual((r["resumo"]["altas_ausentes"], r["candidata"]["manuais"]), (0, 1))
        n, z = r["linhas"]
        self.assertEqual((n["situacao"], n["candidata"]["etapa"]), ("diferente", "supervisor"))
        self.assertIsNone(n["candidata"]["prioridade_humana"])
        self.assertEqual(s["estado"], "revisao")
        self.agir(s, "marcar-alta", item="Z")
        self.assertEqual(self.comparar()["resumo"]["divergentes"], 2)
        self.assertEqual(self.f.analise(*PAR, rodada=1), a)

    def test_mesmo_par_base_diferente_e_provedor_efetivo_sem_redespacho(self):
        a, b = self.iniciar(publicada=True, historico=True)
        with patch("packages.agents.analise.despachar", side_effect=TimeoutError()):
            b = self.agir(b, "passo")
        b = self.agir(b, "processar")
        saldo = consumo(self.f.revisoes())
        with patch("packages.agents.analise.despachar", side_effect=AssertionError), \
                patch("wolf_engine.LocalConnector.call", side_effect=AssertionError):
            r = self.comparar()
            self.assertEqual(r, self.abrir().comparar_rodadas(*PAR, 1, 2))
            self.assertEqual(saldo, consumo(self.f.revisoes()))
            self.assertEqual(b, self.f.analise(*PAR))
        self.assertFalse(r["mesma_base"])
        self.assertEqual([l["item"] for l in r["linhas"]], ["N", "A", "Z"])
        l = r["linhas"][1]
        self.assertEqual((l["situacao"], l["qualidade_antes"], l["antes"]), ("so_candidata", "missing", None))
        self.assertEqual((l["candidata"]["base"], l["candidata"]["valor_base"]), ("base", 0))
        c = r["candidata"]
        self.assertEqual((c["tentativas"], c["saldo"], c["sem_tempo"]), (3, 0, 0))
        self.assertEqual(c["duracao_ms"], sum(t["duracao_ms"] for t in b["tentativas"]))
        self.assertEqual(c["perfis"]["integridade"]["provedor"], "processo")
        self.assertEqual(c["provedores"]["integridade"], "local")
        self.assertNotIn("recibo", json.dumps(r))
        self.assertNotIn("historico", json.dumps(r))

    def test_espera_por_consolidacao_recusa_cancelamento_e_referencia_invalida(self):
        a, b = self.iniciar()
        for x, y in ((0, 2), (2, 2), (2, 1), (True, 2), (1, 2.0), (1, 2**63), (1, 3)):
            with self.assertRaises(ValueError):
                self.f.comparar_rodadas(*PAR, x, y)
        with self.assertRaises(ValueError):
            self.comparar(pedido_referencia=a["pedido"][:8])
        for acao in ("passo", "passo", "cancelar"):
            b = self.agir(b, acao)
            with self.assertRaises(PermissionError):
                self.comparar()
        s = self.agir(b, "reiniciar", perfis=perfis("cadastro"))
        s = self.agir(s, "processar")
        with self.assertRaises(PermissionError):
            self.f.comparar_rodadas(*PAR, 2, 3)
        self.assertEqual(self.f.comparar_rodadas(*PAR, 1, 3)["resumo"]["divergentes"], 0)

    def test_isolamento_copia_e_historico_apos_outra_rodada(self):
        a, b = self.iniciar()
        s = self.agir(self.agir(b, "processar"), "aprovar")
        r = self.comparar()
        self.assertFalse(r["linhas"][0]["incluivel"])
        self.agir(s, "reiniciar", perfis=perfis("cadastro"))
        with self.assertRaises((PermissionError, ValueError)):
            self.abrir(projeto="beta").comparar_rodadas(*PAR, 1, 2)
        with self.assertRaises(ValueError):
            self.f.comparar_rodadas("depois", "antes", 1, 2)
        salvar(self.f, self.raiz / "copia")
        restaurar(self.raiz / "copia", self.raiz / "restaurada", *self.f.escopo)
        self.f = self.abrir(self.raiz / "restaurada")
        self.assertEqual(r, self.comparar())
        with self.assertRaises(PermissionError):
            self.comparar(pedido_referencia=s["pedido"])

    def test_recusa_corrupcao_mesmo_depois_das_duas_rodadas_escolhidas(self):
        a, b = self.iniciar()
        s = self.agir(self.agir(b, "processar"), "aprovar")
        self.agir(s, "reiniciar", perfis=perfis("cadastro"))
        with closing(sqlite3.connect(self.f.indice)) as db, db:
            registro = json.loads(db.execute("SELECT dados FROM analises WHERE rodada=3").fetchone()[0])
            registro["contexto"] = "0" * 64
            db.execute("UPDATE analises SET dados=?,resumo=? WHERE rodada=3", (json.dumps(registro), chave_registro(registro)))
        with self.assertRaises(ValueError):
            self.comparar()

    def test_sessao_e_prazo_durante_projecao(self):
        a, b = self.iniciar()
        s = self.agir(b, "processar")
        self.f.proteger("gestor", token_urlsafe(24))
        sem_acesso = self.abrir()
        with self.assertRaises(PermissionError):
            sem_acesso.comparar_rodadas(*PAR, 1, 2)
        self.assertNotIn("N;", str(self.f.auditoria()))
        calcular = rodadas.comparar
        def lento(*args):
            self.agora += 300
            return calcular(*args)
        with patch.object(rodadas, "comparar", side_effect=lento):
            r = self.comparar()
            self.assertTrue(r["candidata"]["expirou"])
            self.assertFalse(r["linhas"][0]["incluivel"])
            self.assertEqual(r["resumo"]["recuperaveis"], 0)
            self.agora += 350
            with self.assertRaises(PermissionError):
                self.comparar()
        self.assertEqual(s["estado"], "revisao")

    def test_auditoria_de_decisao_no_mesmo_commit(self):
        a, b = self.iniciar()
        s = self.agir(b, "processar")
        gestor = self.f
        gestor.proteger("gestor", token_urlsafe(24))
        senha = token_urlsafe(24)
        gestor.operador("criar", "supervisor", "supervisor", senha)
        self.f = self.abrir()
        self.f.entrar("supervisor", senha)
        def parar(ponto):
            def corte(fase, etapa):
                if fase == ponto:
                    raise RuntimeError("Interrupção controlada")
            return corte
        for ponto in ("antes_commit", "apos_commit"):
            with self.assertRaises(RuntimeError):
                self.agir(s, "incluir", item="N", corte=parar(ponto))
            lida = self.f.analise(*PAR)
            self.assertEqual(lida["inclusoes"], int(ponto == "apos_commit"))
        eventos = [e for e in reversed(gestor.auditoria()) if e["acao"] == "analise_incluir"]
        self.assertEqual([e["resultado"] for e in eventos], ["iniciada", "erro", "iniciada", "concluida"])
        self.assertTrue(all(e["usuario"] == "supervisor" and e["alvo"] == "antes/depois" for e in eventos))
        s = self.agir(lida, "marcar-normal", item="N")
        self.agir(s, "marcar-alta", item="Z")
        with self.assertRaises(PermissionError):
            self.agir(s, "aprovar")
        self.assertEqual(gestor.auditoria()[0]["resultado"], "negada")
        self.assertEqual(self.f.analise(*PAR)["estado"], "revisao")

    def test_terminal_sem_expor_pedido_invalido(self):
        a, b = self.iniciar()
        b = self.agir(b, "processar")
        def executar(*argumentos, esperado=0):
            saida, erros = StringIO(), StringIO()
            with patch.object(Fila, "atualizar_instante", return_value=100), redirect_stdout(saida), redirect_stderr(erros):
                rc = main(["--pasta", str(self.raiz), "comparar-rodadas", *PAR, *argumentos])
            self.assertEqual(rc, esperado, erros.getvalue())
            if not esperado:
                return json.loads(saida.getvalue())
            self.assertFalse(saida.getvalue())
            self.assertNotIn(a["pedido"], erros.getvalue())
        r = executar("1", "2", "--pedido-referencia", a["pedido"], "--pedido-candidata", b["pedido"])
        self.assertEqual(r, self.comparar())
        executar("2", "1", esperado=2)
        executar("1", "2", "--pedido-candidata", a["pedido"], esperado=3)
