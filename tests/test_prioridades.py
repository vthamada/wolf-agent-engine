"""Integração da triagem com publicação, evidências e recuperação no mesmo projeto."""

from contextlib import closing, redirect_stderr, redirect_stdout
from copy import deepcopy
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
from packages.orchestration import prioridades
from apps.cli.cli import main
from packages.memory.copia import restaurar, salvar
from packages.orchestration.fila import Fila
from packages.core.identidade import chave_registro
from packages.agents.roteamento import consumo


PAR = ("exemplo", "revisao")
PERFIS = {
    "integridade": dict(provedor="local", modelo="cobertura", alternativa="acp", timeout=15, triagem="bayes:padrao"),
    "variacao": dict(provedor="local", modelo="robusto", alternativa="processo", timeout=15, triagem="vizinhos:k3"),
}


class PrioridadesTest(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.fila = self.abrir()

    def abrir(self, pasta=None, projeto="alpha"):
        return Fila(pasta or self.pasta, "local", projeto, relogio=lambda: 100)

    def preparar(self, perfis=PERFIS, base="base"):
        for nome in ("base", *PAR):
            arquivo = Path(__file__).parents[1] / "fixtures" / f"catalogo-{nome}.csv"
            s = self.fila.nova(nome, arquivo=arquivo)
            s = self.fila.agir(nome, "autorizar", s["pedido"])
            s = self.fila.processar(nome, s["pedido"])
            self.fila.agir(nome, "aprovar", s["pedido"])
        self.fila.configurar_time("dupla", perfis, 3)
        return self.fila.analise(*PAR, "criar", equipe="dupla", versao=1, base=base)

    def agir(self, s, acao="processar", **extras):
        return self.fila.analise(*PAR, acao, pedido=s["pedido"], **extras)

    def test_versao_ativa_publicacao_atomica_e_copia_antes_do_primeiro_parecer(self):
        for escolha in (None, "", "https://invalid.invalid", "bayes:k3", "vizinhos:k2", [], True):
            perfis = deepcopy(PERFIS)
            perfis["integridade"]["triagem"] = escolha
            with self.assertRaises(ValueError):
                self.fila.configurar_time("dupla", perfis, 3)
        self.assertEqual(self.fila.times(), [])
        with closing(sqlite3.connect(self.fila.indice)) as db:
            self.assertEqual(db.execute("SELECT versao FROM projeto").fetchone(), (1,))
        self.fila.configurar_time("dupla", PERFIS, 3)
        destino = self.pasta / "original"
        salvar(self.fila, destino)
        restaurar(destino, self.pasta / "nova", *self.fila.escopo)
        f = self.abrir(self.pasta / "nova")
        self.assertEqual(f.times()[0]["perfis"], PERFIS)
        self.assertEqual(f.revisoes(), [])
        self.assertEqual(self.abrir(projeto="beta").times(), [])
        with closing(sqlite3.connect(f.indice)) as db, db:
            self.assertEqual(db.execute("SELECT versao FROM projeto").fetchone(), (9,))
            db.execute("UPDATE projeto SET versao=3")
        with self.assertRaises(ValueError):
            f.times()

    def test_classificadores_recebem_apenas_linhas_autorizadas_e_nao_repetem_ao_restaurar(self):
        s = self.preparar()
        with patch.object(triagem, "classificar", wraps=triagem.classificar) as modelo:
            parcial = self.agir(s, "passo")
            self.assertEqual(modelo.call_count, 1)
            integridade = modelo.call_args
            self.assertEqual(integridade.args[:2], ("bayes:padrao", "integridade"))
            self.assertTrue(all(r[2] is r[4] is None for r in integridade.args[2]))
            self.assertNotIn("SKU", repr(integridade))
            alterados = deepcopy(PERFIS)
            alterados["variacao"]["triagem"] = "bayes:cauteloso"
            self.fila.configurar_time("dupla", alterados, 3, versao=1)
            salvar(self.fila, self.pasta / "salva")
            restaurar(self.pasta / "salva", self.pasta / "nova", *self.fila.escopo)
            self.fila = self.abrir(self.pasta / "nova")
            self.assertEqual(self.fila.analise(*PAR), parcial)
            final = self.agir(parcial)
            self.assertEqual(modelo.call_count, 2)
            self.assertEqual(modelo.call_args.args[:2], ("vizinhos:k3", "variacao"))
            self.assertEqual(modelo.call_args.kwargs["consulta"], [["r00006", "known", 8, "known", 2]])
            self.assertNotIn("SKU", repr(modelo.call_args))
            final = self.agir(final, "aprovar")
            self.assertEqual(modelo.call_count, 2)
        self.assertEqual((final["saldo"], final["versao"], final["leituras"]), (1, 1, 0))
        self.assertEqual(len(final["achados"]), 5)
        self.assertEqual([a["prioridade"] for a in final["achados"] if a["item"] == "SKU-006"], ["alta"])
        with patch.object(triagem, "classificar", side_effect=AssertionError("inferência repetida")) as bloqueado:
            self.assertEqual(self.fila.analise(*PAR), final)
            resumo = prioridades.resumir(final)
            grupos = consumo(self.fila.revisoes())
            for t in final["tentativas"]:
                evidencia = self.fila.conferir_tentativa(*PAR, 1, t["recibo"])
                self.assertEqual(evidencia["modelo_ia"], PERFIS[t["etapa"]]["triagem"])
                self.assertEqual(evidencia["estado_triagem"], "confirmada")
            self.assertEqual(sum(g["classificados"] for g in grupos), 5)
            self.assertEqual(sum(g["altas"] for g in grupos), resumo["altas"])
            self.assertTrue(all(g["triagens"] == {"confirmada": 1} for g in grupos))
            self.assertEqual(resumo["classificados"], 5)
            self.fila.exportar_analise(*PAR, self.pasta / "saida.csv", pedido=final["pedido"])
            bloqueado.assert_not_called()
        with (self.pasta / "saida.csv").open(encoding="utf-8-sig") as arq:
            linhas = list(csv.DictReader(arq, delimiter=";"))
        self.assertEqual([r["item"] for r in linhas], [a["item"] for a in final["achados"]])
        self.assertEqual([r["prioridade_triagem"] for r in linhas], [a["prioridade"] for a in final["achados"]])

    def test_publicacao_posterior_corrompida_impede_reserva_na_versao_anterior(self):
        s = self.preparar()
        self.fila.configurar_time("dupla", PERFIS, 4, versao=1)
        with closing(sqlite3.connect(self.fila.indice)) as db, db:
            db.execute("UPDATE perfis_equipe SET resumo=? WHERE versao=2", ("0" * 64,))
        with patch("packages.agents.analise.despachar", side_effect=AssertionError("envio")), self.assertRaises(ValueError):
            self.agir(s)
        with closing(sqlite3.connect(self.fila.indice)) as db:
            self.assertEqual(db.execute("SELECT resumo FROM analises").fetchone(), (s["pedido"],))

    def test_omissao_sem_base_impede_triagem_e_troca_automatica(self):
        s = self.preparar(base=None)
        with patch("packages.providers.processo.analisar", return_value=[]), patch.object(triagem, "classificar") as m:
            s = self.agir(s)
            m.assert_not_called()
        self.assertEqual((s["estado"], s["impedimento"], s["saldo"]), ("bloqueada", "omitida", 2))
        self.assertEqual(self.abrir().analise(*PAR), s)
        self.assertIsNone(s["tentativas"][0]["estado_triagem"])

    def test_recusa_e_prazo_da_triagem_nao_apagam_achados_nem_acionam_alternativa(self):
        s = self.preparar()
        with patch.object(triagem, "classificar", side_effect=[RuntimeError("marcador-privado"), TimeoutError()]) as m:
            s = self.agir(s)
            self.assertEqual(m.call_count, 2)
        self.assertEqual((s["estado"], s["saldo"], len(s["achados"])), ("revisao", 1, 5))
        self.assertTrue(all("prioridade" not in a for a in s["achados"]))
        self.assertEqual([r["estado_triagem"] for r in s["tentativas"]], ["falha", "tempo"])
        self.assertTrue(all(r["classificados"] is None and r["estado"] == "confirmada" for r in s["tentativas"]))
        with closing(sqlite3.connect(self.fila.indice)) as db:
            self.assertNotIn("marcador-privado", db.execute("SELECT dados FROM analises").fetchone()[0])
        grupos = consumo(self.abrir().revisoes())
        self.assertTrue(all(g["altas"] is None and g["classificados"] is None for g in grupos))
        self.assertEqual([g["triagens"] for g in grupos], [{"falha": 1}, {"tempo": 1}])
        self.assertEqual(self.abrir().analise(*PAR), s)

    def test_incerteza_nao_credita_modelo_antes_do_recibo(self):
        def cortar(fase, etapa):
            if fase == "apos_retorno":
                raise InterruptedError()

        s = self.preparar()
        with self.assertRaises(InterruptedError):
            self.agir(s, corte=cortar)
        self.fila = self.abrir()
        s = self.fila.analise(*PAR)
        t, = s["tentativas"]
        self.assertEqual((s["estado"], t["modelo_ia"], t["estado_triagem"], t["recibo"]),
                         ("incerta", "bayes:padrao", None, None))
        self.assertEqual(prioridades.resumir(s)["achados"], [])
        self.assertEqual(consumo(self.fila.revisoes())[0]["triagens"], {})
        with self.assertRaises(PermissionError):
            self.agir(s)
        final = self.agir(self.agir(s, "resolver"))
        self.assertEqual([r["modelo_ia"] for r in final["tentativas"]], ["bayes:padrao", "bayes:padrao", "vizinhos:k3"])
        self.assertEqual([r["executor"] for r in final["tentativas"]], ["wolf-local", "wolf-acp", "wolf-local"])
        self.assertEqual((final["saldo"], sum(r["classificados"] or 0 for r in final["tentativas"])), (0, 5))

    def test_regra_explicita_e_inclusao_manual_nao_inventam_ia(self):
        perfis = deepcopy(PERFIS)
        del perfis["integridade"]["triagem"]
        perfis["variacao"]["triagem"] = "regra:impacto"
        s = self.agir(self.preparar(perfis))
        self.assertNotIn("triagem", s["tentativas"][0])
        self.assertIsNone(s["tentativas"][1]["modelo_ia"])
        s = self.agir(s, "incluir", item=s["outras_mudancas"][0]["item"])
        resumo = prioridades.resumir(s)
        self.assertEqual(len(resumo["achados"]), 6)
        self.assertTrue(all("prioridade" not in a for a in resumo["achados"] if a["etapa"] != "variacao"))
        self.assertEqual(resumo["achados"], [a for a in s["achados"] if a.get("prioridade") == "alta"]
                         + [a for a in s["achados"] if a.get("prioridade") != "alta"])
        self.assertEqual(self.abrir().analise(*PAR), s)

    def test_recibo_adulterado_recusado_mesmo_com_resumo_externo_atualizado(self):
        s = self.agir(self.preparar())
        with closing(sqlite3.connect(self.fila.indice)) as db, db:
            dados = json.loads(db.execute("SELECT dados FROM analises").fetchone()[0])
            dados["eventos"][2]["triagem"]["total"] += 1
            db.execute("UPDATE analises SET dados=?,resumo=?", (json.dumps(dados), chave_registro(dados)))
        with self.assertRaises(ValueError):
            self.fila.conferir_tentativa(*PAR, 1, s["tentativas"][0]["recibo"])
        with self.assertRaises(ValueError):
            salvar(self.fila, self.pasta / "invalida")

    def test_terminal_identidade_e_acesso_obrigatorio(self):
        # A CLI grava o horário real. As chamadas diretas devem usar o mesmo relógio.
        self.fila = Fila(self.pasta, "local", "alpha")

        def chamar(cmd, codigo):
            saida = StringIO()
            with redirect_stdout(saida), redirect_stderr(StringIO()):
                self.assertEqual(main(["--pasta", str(self.pasta), *cmd.split()]), codigo)
            if not codigo:
                return json.loads(saida.getvalue())

        publicar = ("publicar-equipe outra --integridade local cadastro nenhuma 5 "
                    "--variacao processo robusto local 10 --versao 0 --teto 2 --triagem-integridade vizinhos:k5")
        chamar(publicar + " --triagem-integridade bayes:padrao", 2)
        chamar(publicar + " --triagem-variacao invalida", 2)
        self.assertEqual(chamar(publicar, 0)["perfis"]["integridade"]["triagem"], "vizinhos:k5")
        s = self.agir(self.preparar())
        self.assertEqual(chamar("triagem exemplo revisao --rodada 1", 0), prioridades.resumir(s))
        self.fila.proteger("admin", token_urlsafe(24))
        chamar("triagem exemplo revisao", 3)
        with closing(sqlite3.connect(self.fila.indice)) as db:
            self.assertEqual(db.execute("SELECT versao FROM projeto").fetchone(), (26,))


class ContratoTest(unittest.TestCase):
    def test_respostas_descartadas_integralmente(self):
        entrada = [dict(ref="r00001", motivo="ausente")]
        entrega = dict(achados=entrada)
        correta = dict(ref="r00001", prioridade="alta")

        def calcular():
            return prioridades.executar("bayes:padrao", "integridade", [], None, entrega, 10**30)

        for r in ([], None, [correta, correta], [dict(correta, ref="r00002")], [dict(correta, texto="privado")],
                  [dict(correta, prioridade=True)], [dict(correta, prioridade="urgente")]):
            with patch.object(triagem, "classificar", return_value=r):
                self.assertEqual(calcular(), {"estado": "falha"})

        def alterar(*args, **kwargs):
            args[3][0].clear()
            return [correta]

        with patch.object(triagem, "classificar", side_effect=alterar):
            self.assertEqual(calcular(), dict(estado="confirmada", total=1, altas=["r00001"]))
        self.assertEqual(entrada, [dict(ref="r00001", motivo="ausente")])

    def test_prazo_compartilhado_antes_e_depois(self):
        for instantes, chamadas in (([20], 0), ([1, 20], 1)):
            with patch("packages.orchestration.prioridades.monotonic_ns", side_effect=instantes), \
                    patch.object(triagem, "classificar", return_value=[]) as m:
                self.assertEqual(prioridades.executar("vizinhos:k5", "variacao", [], None, {"achados": []}, 20),
                                 {"estado": "tempo"})
                self.assertEqual(m.call_count, chamadas)

    def test_codigo_compacto_confere_referencias_e_tipo_das_contagens(self):
        evento = dict(achados=[dict(ref="r00001", motivo="queda")],
                      respostas=[dict(ref="r00002", motivo="sem_alerta")])
        for total, altas in ((True, []), (0, []), (1, ["r00002"]), (1, ["r00001", "r00001"]), (1, [1])):
            with self.assertRaises(ValueError):
                prioridades.conferir(dict(evento, triagem=dict(estado="confirmada", total=total, altas=altas)),
                                     dict(estado_triagem=None))
