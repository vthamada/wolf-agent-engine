"""Recibo emitido só depois da validação da resposta do conector."""

from contextlib import closing
import json
from pathlib import Path
from secrets import token_urlsafe
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tests.test_coleta import Corte, interromper
from wolf_engine import LocalConnector
from packages.memory.copia import restaurar, salvar
from packages.orchestration.fila import Fila
from apps.desktop.painel_lote import _pedidos


class ReciboLeitura(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.agora = 100
        self.f = self.abrir()

    def abrir(self, raiz=None, projeto="alpha"):
        return Fila(raiz or self.raiz, "local", projeto, relogio=lambda: self.agora)

    def cortar(self, item="i05", ponto="after_receipt", codigo="a", fila=None, **opcoes):
        fila = fila or self.f
        s = fila.nova(codigo, **opcoes)
        self.pedido = fila.agir(codigo, "autorizar", s["pedido"])["pedido"]
        with self.assertRaises(Corte):
            fila.agir(codigo, "avancar", self.pedido, corte=interromper(ponto, item))
        return fila.coleta(codigo)

    def arquivo(self):
        arquivo = self.raiz / "reservado.csv"
        arquivo.write_text("item;valor\nsku-teste;12,25\nzero;0\nausente;\n", encoding="utf8")
        return arquivo

    def recuperar(self, c, fila=None, **kwargs):
        return (fila or self.f).recuperar_leitura(c["codigo"], c["pedido"], c["recuperavel"]["comprovante"],
                                                  **kwargs)

    def test_csv_importado_sem_arquivo_original_e_sem_exposicao(self):
        for n, esperado in enumerate((12.25, 0, None), 1):
            nome = f"caso{n}"
            arq = self.arquivo()
            c = self.cortar(f"i{n:05}", codigo=nome, arquivo=arq)
            arq.unlink()
            self.assertEqual(c["recuperavel"]["origem"], "arquivo")
            self.assertNotEqual(c["pedido"], self.pedido)
            with patch.object(LocalConnector, "call", side_effect=AssertionError):
                s = self.recuperar(c, self.abrir())
                self.assertEqual(s["leituras"], n)
                self.assertEqual(s["resultados"][-1]["value"], esperado)
                self.assertEqual(s["resultados"][-1]["quality"], "known" if n < 3 else "missing")
                with self.assertRaises(PermissionError):
                    self.recuperar(c)
            for segredo in ("sku-teste", "zero", "ausente", "reservado.csv", "12.25", "_recibo_leitura",
                            c["recuperavel"]["comprovante"]):
                self.assertNotIn(segredo, json.dumps(s["trilha"]))
            fim = self.f.processar(nome, s["pedido"])
            self.assertEqual((fim["leituras"], fim["estado"]), (3, "aprovacao"))
            self.assertEqual([r["value"] for r in fim["resultados"]], [12.25, 0, None])

    def test_apenas_observacao_sem_recibo_nao_reaproveita_anterior(self):
        c = self.cortar("i00002", "before_receipt", arquivo=self.arquivo())
        self.assertNotIn("recuperavel", c)
        self.assertEqual(c["leituras"], 2)
        self.assertEqual(self.f.processar("a", c["pedido"])["leituras"], 4)
        c = self.cortar(ponto="before_receipt", codigo="b")
        self.assertNotIn("recuperavel", c)
        self.assertEqual(self.f.ver("b")["acoes"], ["reconciliar_cota"])
        self.f.agir("b", "reconciliar_cota", c["pedido"])
        self.assertNotIn("recuperavel", self.f.coleta("b"))

    def test_resposta_divergente_do_valor_observado(self):
        original = LocalConnector.call

        def divergente(*args):
            original(*args)
            return "known", 8080, None

        with patch.object(LocalConnector, "call", divergente):
            s = self.f.nova("a", arquivo=self.arquivo())
            s = self.f.agir("a", "autorizar", s["pedido"])
            with self.assertRaises(ValueError):
                self.f.processar("a", s["pedido"])
        c = self.f.coleta("a")
        self.assertEqual((c["leituras"], c["confirmados"]), (1, 0))
        self.assertNotIn("recuperavel", c)

    def test_pedido_anterior_a_primeira_leitura_fica_obsoleto(self):
        c = self.cortar("i00001", arquivo=self.arquivo())
        self.assertNotEqual(c["pedido"], self.pedido)
        with self.assertRaises(PermissionError):
            self.f.processar("a", self.pedido)
        self.assertEqual(c, self.f.coleta("a"))

    def test_troca_entre_projetos_e_adulteracao_do_recibo(self):
        c = self.cortar("i00002", arquivo=self.arquivo())
        outra = self.abrir(projeto="outro")
        d = self.cortar("i00002", arquivo=self.arquivo(), fila=outra)
        with self.assertRaises(PermissionError):
            outra.recuperar_leitura("a", d["pedido"], c["recuperavel"]["comprovante"])
        self.assertEqual(outra.coleta("a"), d)
        banco, = self.f.pasta.rglob("missao.sqlite")
        with closing(sqlite3.connect(banco)) as db, db:
            db.execute("UPDATE fluxo SET dados=json_set(dados,'$._recibo_leitura',?)", ("f"*64,))
        with self.assertRaises(ValueError):
            self.recuperar(c)
        with self.assertRaises(ValueError):
            salvar(self.f, self.raiz / "copia")

    def test_cota_ainda_pendente_sem_reconciliacao_generica(self):
        with patch("packages.missions.cotas.Cotas.confirmar", side_effect=Corte):
            c = self.cortar()
        self.assertEqual(c["recuperavel"]["origem"], "antes_cota")
        self.assertEqual(self.f.ver("a")["acoes"], [])
        for acao in ("reconciliar_cota", "pausar", "avancar", "cancelar"):
            with self.assertRaises(PermissionError):
                self.f.agir("a", acao, c["pedido"])
        self.assertEqual(self.f.cota()["pendentes"], 1)
        s = self.recuperar(c)
        self.assertEqual(self.f.cota()["pendentes"], 0)
        self.assertEqual(s["resultados"][0]["value"], 4)

    def test_expiracao_libera_reconciliacao_sem_recuperar(self):
        c = self.cortar(duracao=2)
        self.agora = 102
        with self.assertRaises(PermissionError):
            self.recuperar(c)
        self.assertNotIn("recuperavel", self.f.coleta("a"))
        self.f.agir("a", "reconciliar_cota", c["pedido"])
        self.assertEqual(self.f.cota()["pendentes"], 0)
        self.assertEqual(self.f.coleta("a")["confirmados"], 4)

    def test_espera_mantida_apos_restauracao_e_decisao_tardia(self):
        c = self.cortar()
        salvar(self.f, self.raiz / "copia")
        restaurar(self.raiz / "copia", self.raiz / "restaurada", *self.f.escopo)
        f = self.abrir(self.raiz / "restaurada")
        self.assertEqual(c, f.coleta("a"))
        self.agora = 114
        s = self.recuperar(c, f)
        self.assertEqual(s["proximo"], 103)
        self.assertEqual(f.coleta("a")["tentativas"][-1]["inicio"], 100)
        self.assertEqual(f.cota()["gasto"], 0)
        self.assertEqual(f.processar("a", s["pedido"])["leituras"], 11)
        self.assertEqual(self.f.cota()["pendentes"], 1)

    def test_atomica_entre_cota_indice_e_missao(self):
        c = self.cortar()
        self.f.proteger("gestor", token_urlsafe(24))
        senha = token_urlsafe(24)
        self.f.operador("criar", "decisor", "supervisor", senha)
        supervisor = self.abrir()
        supervisor.entrar("decisor", senha)
        self.agora = 101
        with self.assertRaises(PermissionError):
            self.recuperar(c, self.f)
        for ponto, n in (("antes_commit", 0), ("apos_commit", 1)):
            with self.assertRaises(Corte):
                self.recuperar(c, supervisor, corte=interromper(ponto))
            self.assertEqual(self.f.cota()["pendentes"], 1 - n)
            self.assertEqual(self.f.cota()["gasto"], 5)
            self.assertEqual(self.f.coleta("a")["tentativas"][-1]["cota"], ("pendente", "429")[n])
            self.assertEqual(sum(e.get("acao") == "recuperar_leitura" for e in self.f.ver("a")["trilha"]), n)
            self.assertEqual(sum(e["acao"] == "recuperar_leitura" and e["resultado"] == "concluida"
                                 for e in self.f.auditoria()), n)
        self.assertEqual(self.f.cota()["bloqueio"], 103)

    def test_lote_e_rodada_nao_releem_comprovantes(self):
        a = self.cortar("i00002", arquivo=self.arquivo())
        b = self.cortar("i02", "before_commit", "b")
        pedidos = {"a": a["pedido"], "b": b["pedido"]}
        plano = {m["codigo"]: m for m in self.f.planejar_lote()}
        self.assertTrue(all(not m["elegivel"] and m["leitura_recuperavel"] for m in plano.values()))
        with self.assertRaisesRegex(ValueError, "Coleta"):
            _pedidos(plano, list(pedidos))
        with self.assertRaises(PermissionError):
            self.f.executar_lote(pedidos, espera=1)
        self.assertEqual(self.f.rodada(), [])
        self.assertEqual(self.f.coleta("a"), a)
        self.assertEqual(self.f.coleta("b"), b)
        for c in (a, b):
            pedidos[c["codigo"]] = self.recuperar(c)["pedido"]
        r = self.f.executar_lote(pedidos)
        # A fonte de b é transitória. A retomada do zero não isenta i05 do 429.
        self.assertEqual(r["motivo"], "limite")
        a, b = r["missoes"]
        self.assertEqual((a["estado"], a["leituras"]), ("aprovacao", 3))
        self.assertEqual((b["estado"], b["leituras"], b["proximo"]), ("espera", 5, 103))
        self.agora = 103
        fim = self.f.executar_lote({"b": b["pedido"]})
        self.assertEqual((fim["motivo"], fim["missoes"][0]["leituras"]), ("concluida", 11))
        self.assertEqual(self.f.ver("a")["leituras"], 3)
