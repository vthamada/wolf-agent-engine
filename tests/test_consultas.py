"""Contrato de pedidos e respostas persistentes entre os dois especialistas."""

from contextlib import closing, redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from apps.cli.cli import main
from packages.memory.copia import restaurar, salvar
from packages.orchestration.fila import Fila
from packages.core.identidade import chave_registro
from packages.providers.processo import despachar


PAR = ("anterior", "atual")
PERFIS = {
    "integridade": dict(provedor="local", modelo="cobertura", alternativa="acp", timeout=15),
    "variacao": dict(provedor="local", modelo="limiar", alternativa="processo", timeout=15),
}


class ConsultasTest(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.f = self.abrir()
        self.lote("base", "Z;0\nD;3\nC;\nA;8\nF;0\n")
        self.lote("anterior", "C;\nB;\nA;\nD;\nE;10\nZ;\n")
        self.lote("atual", "F;5\nE;3\nB;7\nZ;1\nC;0\nA;2\nD;3\n")
        self.f.configurar_time("dupla", PERFIS, 3)

    def abrir(self, projeto="alpha", pasta=None):
        return Fila(pasta or self.pasta, "local", projeto, relogio=lambda: 100)

    def lote(self, nome, linhas):
        caminho = self.pasta / (nome + ".csv")
        caminho.write_text("item;valor\n" + linhas, encoding="utf8")
        s = self.f.nova(nome, arquivo=caminho)
        s = self.f.agir(nome, "autorizar", s["pedido"])
        s = self.f.processar(nome, s["pedido"])
        self.f.agir(nome, "aprovar", s["pedido"])

    def criar(self, base="base", **opcoes):
        return self.f.analise(*PAR, "criar", equipe="dupla", versao=1, base=base, **opcoes)

    def agir(self, s, acao="processar", **opcoes):
        return self.f.analise(*PAR, acao, pedido=s["pedido"], **opcoes)

    def test_somente_pares_solicitados_sem_identificador_ou_dados_do_projeto(self):
        with patch("packages.agents.analise.despachar", wraps=despachar) as enviar:
            s = self.agir(self.criar(), "passo")
            self.assertEqual([p["item"] for p in s["consultas"]], list("ABCDZ"))
            self.assertEqual([p["estado"] for p in s["consultas"]],
                             ["pendente", "sem_base", "sem_base", "pendente", "pendente"])
            self.assertEqual([p["qualidade_base"] for p in s["consultas"]],
                             ["known", "fora", "missing", "known", "known"])
            self.assertEqual(enviar.call_args.kwargs["consulta"], [])
            self.assertTrue(all(a is b is None for _, _, a, _, b in enviar.call_args.args[3]))
            r = self.agir(s)
            self.assertEqual(enviar.call_count, 2)
            self.assertEqual(enviar.call_args.args[3], [["r00005", "known", 10, "known", 3]])
            self.assertEqual(enviar.call_args.kwargs["consulta"], [
                ["r00001", "known", 8, "known", 2], ["r00004", "known", 3, "known", 3],
                ["r00007", "known", 0, "known", 1]])
        self.assertEqual([p["motivo"] for p in r["consultas"]], ["queda", None, None, "sem_alerta", "deixou_zero"])
        self.assertEqual([p["item"] for p in r["achados"]], ["E", "A", "Z"])
        self.assertEqual([p["item"] for p in r["outras_mudancas"]], ["B", "C", "D", "F"])
        self.assertIsNone(r["achados"][1]["antes"])
        self.assertEqual(r["achados"][1]["valor_base"], 8)
        self.assertEqual((r["saldo"], r["leituras"], r["chamadas_externas"]), (1, 0, 0))
        with closing(sqlite3.connect(self.f.indice)) as db:
            dados = db.execute("SELECT dados FROM analises").fetchone()[0]
        self.assertNotIn("valor_base", dados)
        self.assertNotIn('"A"', dados)

    def test_recuperacao_apos_pedido_e_resposta_sem_reexecutar_confirmados(self):
        with patch("wolf_engine.LocalConnector.call", side_effect=AssertionError("fonte")), \
                patch("packages.orchestration.fila.importar", side_effect=AssertionError("CSV")):
            parcial = self.agir(self.criar(), "passo")
            self.f.configurar_time("dupla", PERFIS, 4, versao=1)
            salvar(self.f, self.pasta / "copia")
            restaurar(self.pasta / "copia", self.pasta / "nova", *self.f.escopo)
            self.f = self.abrir(pasta=self.pasta / "nova")
            self.assertEqual(self.f.analise(*PAR), parcial)
            with patch("packages.agents.analise.despachar", wraps=despachar) as enviar:
                resposta = self.agir(parcial, "passo")
                self.assertEqual([c.args[1] for c in enviar.call_args_list], ["variacao"])
            self.f = self.abrir(pasta=self.pasta / "nova")
            with patch("extensions.local.analistas._variacao", side_effect=AssertionError("recálculo")), \
                    patch("packages.agents.analise.despachar", side_effect=AssertionError("reenvio")):
                self.assertEqual(self.f.analise(*PAR), resposta)
                final = self.agir(self.agir(resposta), "aprovar")
                self.assertEqual((final["versao"], final["saldo"]), (1, 1))
                lista, = self.f.revisoes()
                self.assertEqual((lista["base"], lista["consultas"], lista["respondidas"]), ("base", 5, 3))

    def test_recusa_de_base_nao_aprovada_mista_de_outro_projeto_ou_mutavel(self):
        self.abrir("beta").nova("externa", fonte="nenhuma")
        self.f.nova("pendente", arquivo=self.pasta / "base.csv")
        s = self.f.nova("fonte", fonte="nenhuma")
        s = self.f.agir("fonte", "autorizar", s["pedido"])
        s = self.f.processar("fonte", s["pedido"])
        self.f.agir("fonte", "aprovar", s["pedido"])
        self.assertEqual(self.f.bases(*PAR), ["base"])
        with self.assertRaises(ValueError):
            self.f.analise(*PAR, "criar", base="base")
        for codigo in (*PAR, "pendente", "externa", "fonte", "", True):
            with self.subTest(codigo=codigo), self.assertRaises((PermissionError, ValueError)):
                self.criar(codigo)
        self.assertIsNone(self.f.analise(*PAR))
        s = self.criar()
        self.assertEqual(self.criar(), s)
        with self.assertRaises(PermissionError):
            self.criar(None)
        with self.assertRaises(ValueError):
            self.agir(s, base="base")
        self.assertEqual(self.f.analise(*PAR), s)

    def test_cancelar_encerra_pedidos_sem_afetar_proxima_rodada(self):
        s = self.agir(self.criar(), "passo")
        cancelada = self.agir(s, "cancelar")
        self.assertEqual([p["estado"] for p in cancelada["consultas"]].count("cancelada"), 3)
        proxima = self.agir(cancelada, "reiniciar", equipe="dupla", versao=1)
        r = self.agir(proxima)
        self.assertNotIn("consultas", r)
        self.assertEqual([a["item"] for a in r["achados"]], ["E"])
        self.assertEqual(self.f.analise(*PAR, rodada=1), cancelada)

    def test_erro_de_resposta_nao_dispara_alternativa_ou_aceita_outros_pedidos(self):
        s = self.agir(self.criar(), "passo")
        invalida = dict(achados=[dict(ref="r00005", motivo="queda")], respostas=[])
        with patch("packages.agents.analise.despachar", return_value=invalida) as enviar:
            s = self.agir(s)
        self.assertEqual((s["estado"], s["impedimento"], enviar.call_count), ("bloqueada", "rejeitada", 1))
        self.assertEqual(s["consultas"][0]["estado"], "pendente")
        self.assertEqual(self.agir(s, "cancelar")["consultas"][0]["estado"], "cancelada")

    def test_retomada_na_alternativa_mesmos_pedidos_sem_segunda_resposta(self):
        s = self.agir(self.criar(), "passo")
        with patch("packages.agents.analise.despachar", side_effect=TimeoutError()) as primeira:
            s = self.agir(s, "passo")
        self.assertEqual(s["proximo_provedor"], "processo")
        self.f = self.abrir()
        with patch("packages.agents.analise.despachar", wraps=despachar) as segunda:
            s = self.agir(s)
        self.assertEqual(primeira.call_args.kwargs, segunda.call_args.kwargs)
        self.assertEqual((s["saldo"], len(s["achados"]), s["pareceres"]), (0, 3, 2))

    def test_csv_mantem_ausencia_e_valor_historico_e_nao_repete_achado(self):
        s = self.agir(self.criar())
        with self.assertRaises(ValueError):
            self.agir(s, "incluir", item="Z")
        s = self.agir(s, "incluir", item="B")
        arquivo = self.pasta / "saida.csv"
        with self.assertRaises(PermissionError):
            self.f.exportar_analise(*PAR, arquivo)
        s = self.agir(s, "aprovar")
        self.f.exportar_analise(*PAR, arquivo, rodada=1, pedido=s["pedido"])
        linhas = arquivo.read_text(encoding="utf-8-sig").splitlines()
        self.assertEqual(len(linhas), 5)
        self.assertIn("A;variacao;queda;missing;;known;2;base;8", linhas)
        self.assertIn("Z;variacao;deixou_zero;missing;;known;1;base;0", linhas)
        self.assertIn("B;supervisor;recuperado;missing;;known;7;;", linhas)

    def test_formato_e_rodada_confirmam_juntos(self):
        def interromper(fase, etapa):
            if fase == "antes_commit":
                raise InterruptedError()

        with self.assertRaises(InterruptedError):
            self.criar(corte=interromper)
        self.assertIsNone(self.abrir().analise(*PAR))
        with closing(sqlite3.connect(self.f.indice)) as db:
            self.assertEqual(db.execute("SELECT versao FROM projeto").fetchone(), (3,))
            self.criar()
            self.assertEqual(db.execute("SELECT versao FROM projeto").fetchone(), (5,))

    def test_recibo_de_outra_rodada_recusado_inclusive_na_copia(self):
        s = self.agir(self.agir(self.criar()), "aprovar")
        self.agir(self.agir(s, "reiniciar", equipe="dupla", versao=1, base="base"))
        with closing(sqlite3.connect(self.f.indice)) as db, db:
            a, b = [json.loads(r[0]) for r in db.execute("SELECT dados FROM analises ORDER BY rodada")]
            b["eventos"][4] = a["eventos"][4]
            db.execute("UPDATE analises SET dados=?,resumo=? WHERE rodada=2", (json.dumps(b), chave_registro(b)))
        for operacao in (self.f.revisoes, lambda: self.f.analise(*PAR), lambda: salvar(self.f, self.pasta / "copia")):
            with self.assertRaises(ValueError):
                operacao()

    def test_terminal_rejeita_base_fora_da_criacao(self):
        def chamar(args, esperado=0):
            saida = StringIO()
            with redirect_stdout(saida), redirect_stderr(StringIO()):
                codigo = main(["--pasta", str(self.pasta), *args.split()])
            self.assertEqual(codigo, esperado)
            if not esperado:
                return json.loads(saida.getvalue())
        self.assertEqual(chamar("bases anterior atual"), ["base"])
        cmd = "analise anterior atual "
        chamar(cmd + "criar --base base", 2)
        s = chamar(cmd + "criar --equipe dupla --versao 1 --base base")
        chamar(cmd + "processar --base base --pedido " + s["pedido"], 2)
        r = chamar(cmd + "passo --pedido " + s["pedido"])
        self.assertEqual(len(r["consultas"]), 5)
