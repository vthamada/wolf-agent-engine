"""Integração de escopo, recibos e decisão humana sobre dois relatórios sintéticos."""

from contextlib import closing
import csv
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from packages.memory.copia import restaurar, salvar
from packages.orchestration.fila import Fila
from packages.providers.processo import despachar

ROOT = Path(__file__).resolve().parents[1]
PAR = ("exemplo", "revisao")
PERFIS = {"integridade": dict(provedor="processo", modelo="cadastro"),
          "variacao": dict(provedor="local", modelo="limiar")}


class AnaliseTest(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.t = 100
        self.f = self.abrir()
        self.destino = self.pasta / "parecer.csv"

    def abrir(self, projeto="alpha", origem=None):
        return Fila(origem or self.pasta, "teste", projeto, relogio=lambda: self.t)

    def preparar(self, fila=None, *, perfis=None):
        fila = fila or self.f
        for nome in PAR:
            s = fila.nova(nome, arquivo=ROOT / "fixtures" / f"catalogo-{nome}.csv")
            s = fila.agir(nome, "autorizar", s["pedido"])
            s = fila.processar(nome, s["pedido"])
            fila.agir(nome, "aprovar", s["pedido"])
        self.assertIsNone(fila.analise(*PAR))
        return fila.analise(*PAR, "criar", perfis=perfis)

    def agir(self, acao, s, **opcoes):
        return self.f.analise(*PAR, acao, pedido=s["pedido"], **opcoes)

    def test_mascaras_sem_reconsulta_e_sem_id_na_trilha(self):
        s = self.preparar()
        with patch("wolf_engine.LocalConnector.call", side_effect=AssertionError("releitura")), \
                patch("packages.agents.analise.despachar", wraps=despachar) as enviar:
            s = self.agir("processar", s)
            self.assertEqual(s["estado"], "revisao")
            self.assertEqual((s["pareceres"], s["leituras"], s["chamadas_externas"]), (2, 0, 0))
            self.assertEqual({r["item"]: r["motivo"] for r in s["achados"]},
                             {"SKU-005": "ausente", "SKU-009": "saiu", "SKU-003": "ficou_zero", "SKU-007": "queda"})
            self.assertEqual([c.args[:3] for c in enviar.call_args_list],
                             [("local", "integridade", "cobertura"), ("processo", "variacao", "robusto")])
            cobertura, pares = [c.args[3] for c in enviar.call_args_list]
            self.assertEqual((len(cobertura), len(pares)), (11, 7))
            self.assertTrue(all(a is None and b is None for _, _, a, _, b in cobertura))
            self.assertTrue(all(q1 == q2 == "known" for _, q1, _, q2, _ in pares))
            self.assertNotIn("SKU-", repr(enviar.call_args_list))
            self.assertNotIn("SKU-", json.dumps(s["historico"]))
            self.assertEqual(self.abrir().analise(*PAR), s)
            with self.assertRaises(PermissionError):
                self.f.exportar_analise(*PAR, self.destino)
            s = self.agir("aprovar", s)
            self.f.exportar_analise(*PAR, self.destino, pedido=s["pedido"])
            self.assertEqual(enviar.call_count, 2)
        with self.destino.open(encoding="utf-8-sig") as arquivo:
            dados = {r["item"]: r for r in csv.DictReader(arquivo, delimiter=";")}
        self.assertEqual(dados["SKU-003"]["valor_atual"], "0")
        self.assertEqual(dados["SKU-005"]["qualidade_atual"], "missing")
        self.assertEqual(dados["SKU-009"]["qualidade_atual"], "fora")
        self.assertEqual(dados["SKU-009"]["valor_atual"], "")
        self.assertEqual([x["leituras"] for x in self.f.listar()], [10, 10])

    def test_rodadas_independentes_reenvio_e_cancelamento(self):
        s = self.preparar(perfis=PERFIS)
        self.assertEqual(s, self.f.analise(*PAR, "criar", perfis=PERFIS))
        with self.assertRaises(PermissionError):
            self.f.analise(*PAR, "criar")
        with self.assertRaises(PermissionError):
            self.agir("reiniciar", s)
        primeira = self.agir("aprovar", self.agir("processar", s))
        self.assertEqual(len(primeira["achados"]), 5)
        nova = self.agir("reiniciar", primeira)
        self.assertEqual((nova["rodada"], nova["pareceres"]), (2, 0))
        linhas = self.abrir().revisoes()
        self.assertEqual([(r["rodada"], r["vigente"], r["estado"]) for r in linhas],
                         [(2, True, "pronta"), (1, False, "concluida")])
        self.assertEqual(self.abrir("beta").revisoes(), [])
        self.assertNotIn("SKU-", json.dumps(linhas))
        self.assertNotEqual(nova["pedido"], primeira["pedido"])
        with self.assertRaises(PermissionError):
            self.agir("processar", primeira)
        s = self.agir("cancelar", self.agir("passo", nova))
        self.assertEqual(s["pareceres"], 1)
        with self.assertRaises(PermissionError):
            self.agir("processar", s)
        with self.assertRaises(PermissionError):
            self.f.exportar_analise(*PAR, self.destino)
        self.assertEqual(self.abrir().analise(*PAR, rodada=1), primeira)
        self.assertEqual(self.f.exportar_analise(*PAR, self.destino, rodada=1,
                                                pedido=primeira["pedido"])["exportados"], 5)
        with self.assertRaises(FileExistsError):
            self.f.exportar_analise(*PAR, self.destino, rodada=1)

    def test_expiracao_renovacao_e_pedido_antigo(self):
        s = self.agir("processar", self.preparar())
        self.t += 300
        self.assertTrue(self.abrir().analise(*PAR)["expirou"])
        with self.assertRaises(PermissionError):
            self.agir("aprovar", s)
        atual = self.agir("renovar", s)
        with self.assertRaises(PermissionError):
            self.agir("aprovar", s)
        self.assertEqual(self.agir("aprovar", atual)["estado"], "concluida")

    def test_mudancas_nao_sinalizadas_e_selecao_do_supervisor(self):
        s = self.agir("processar", self.preparar())
        self.assertEqual([r["item"] for r in s["outras_mudancas"]], ["SKU-001", "SKU-006", "SKU-011"])
        with patch("packages.agents.analise.despachar", side_effect=AssertionError("recalculo")):
            for item in ("SKU-002", "SKU-003", "outro"):
                with self.assertRaises(ValueError):
                    self.agir("incluir", s, item=item)
            novo = self.agir("incluir", s, item="SKU-006")
            self.assertEqual(novo["achados"][-1]["motivo"], "recuperado")
            self.assertEqual((len(novo["outras_mudancas"]), novo["inclusoes"]), (2, 1))
            with self.assertRaises(PermissionError):
                self.agir("aprovar", s)
            with self.assertRaises(ValueError):
                self.agir("retirar", novo, item="SKU-003")
            volta = self.agir("retirar", novo, item="SKU-006")
            self.assertEqual(volta["achados"], s["achados"])
            self.assertNotEqual(volta["pedido"], s["pedido"])
            atual = self.agir("incluir", volta, item="SKU-011")
            self.assertNotIn("SKU-", json.dumps(atual["historico"]))
            aprovado = self.agir("aprovar", atual)
            self.assertEqual(self.abrir().analise(*PAR), aprovado)
            with self.assertRaises(PermissionError):
                self.agir("retirar", aprovado, item="SKU-011")
            self.f.exportar_analise(*PAR, self.destino)
        self.assertIn("SKU-011;supervisor;entrou;fora;;known;4", self.destino.read_text(encoding="utf-8-sig"))

    def test_interrupcao_na_inclusao_e_validade_da_revisao(self):
        s = self.agir("processar", self.preparar())
        for ponto in ("antes_commit", "apos_commit"):
            def corte(fase, etapa):
                if fase == ponto and etapa == "supervisor":
                    raise InterruptedError()
            with self.assertRaises(InterruptedError):
                self.agir("incluir", s, item="SKU-001", corte=corte)
            r = self.abrir().analise(*PAR)
            self.assertEqual(r["inclusoes"], int(ponto == "apos_commit"))
        self.t = r["validade"]
        with self.assertRaises(PermissionError):
            self.agir("retirar", r, item="SKU-001")
        renovada = self.agir("renovar", r)
        self.assertEqual(renovada["inclusoes"], 1)

    def test_sem_acesso_cruzado_sem_mistura_de_fontes_e_sem_aprovacao(self):
        a = self.preparar()
        b = self.abrir("beta")
        self.preparar(b)
        with self.assertRaises(PermissionError):
            b.analise(*PAR, "processar", pedido=a["pedido"])
        self.f.analise(*reversed(PAR), "criar")
        with self.assertRaises(PermissionError):
            self.f.analise(*reversed(PAR), "processar", pedido=a["pedido"])
        s = self.f.nova("outro", fonte="nenhuma")
        with self.assertRaises(PermissionError):
            self.f.analise("exemplo", "outro", "criar")
        s = self.f.agir("outro", "autorizar", s["pedido"])
        s = self.f.processar("outro", s["pedido"])
        self.f.agir("outro", "aprovar", s["pedido"])
        with self.assertRaises(ValueError):
            self.f.analise("exemplo", "outro", "criar")
        with self.assertRaises(ValueError):
            self.f.analise("exemplo", "exemplo", "criar")

    def test_parecer_invalido_ou_timeout_preserva_etapa_confirmada(self):
        s = self.agir("passo", self.preparar())
        self.assertEqual(s["pareceres"], 1)
        with patch("packages.agents.analise.despachar", side_effect=TimeoutError()), self.assertRaises(TimeoutError):
            self.agir("processar", s)
        for ref in ("r00006", "r09999", "SKU-001"):
            with patch("packages.agents.analise.despachar", return_value=[dict(ref=ref, motivo="alta")]):
                with self.assertRaises(ValueError):
                    self.agir("processar", s)
        self.assertEqual(self.abrir().analise(*PAR), s)
        with patch("packages.agents.analise.despachar", wraps=despachar) as enviar:
            self.assertEqual(self.agir("processar", s)["estado"], "revisao")
            self.assertEqual(enviar.call_count, 1)
            self.assertEqual(enviar.call_args.args[1], "variacao")

    def test_versoes_recuperadas_sem_execucao_de_calculos(self):
        s = self.agir("aprovar", self.agir("processar", self.preparar()))
        outra = self.agir("passo", self.agir("reiniciar", s))
        copia, nova = self.pasta / "copia", self.pasta / "nova"
        with patch("packages.agents.analise.despachar", side_effect=AssertionError("repetiu parecer")):
            salvar(self.f, copia)
            restaurar(copia, nova, *self.f.escopo)
            f = self.abrir(origem=nova)
            self.assertEqual(f.analise(*PAR, rodada=1), s)
            self.assertEqual(f.analise(*PAR), outra)
        final = f.analise(*PAR, "processar", pedido=outra["pedido"])
        self.assertEqual(len(final["achados"]), 4)
        self.assertEqual(self.f.analise(*PAR), outra)

    def test_divergencia_de_recibo_impede_consulta_e_copia(self):
        self.agir("passo", self.preparar())
        with closing(sqlite3.connect(self.f.indice)) as db, db:
            db.execute("UPDATE analises SET dados=replace(dados, 'r00005', 'r00001')")
        with self.assertRaises(ValueError):
            self.f.analise(*PAR)
        with self.assertRaises(ValueError):
            salvar(self.f, self.pasta / "invalida")
        self.assertFalse((self.pasta / "invalida").exists())

    def test_resultado_modificado_depois_da_aprovacao_nao_herda_decisao(self):
        self.preparar()
        for banco in self.f.pasta.rglob("missao.sqlite"):
            with closing(sqlite3.connect(banco)) as db, db:
                if db.execute("UPDATE result SET value=90 WHERE task='exemplo' AND item='i00001'").rowcount:
                    break
        for acao in (lambda: self.f.ver("exemplo"), self.f.revisoes,
                     lambda: self.f.analise(*PAR), lambda: salvar(self.f, self.pasta / "divergente")):
            with self.assertRaises(ValueError):
                acao()
