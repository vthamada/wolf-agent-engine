"""Prova de reconciliação por escopo, orçamento e evidência da revisão."""

from contextlib import closing
from dataclasses import asdict, replace
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from packages.missions.cenarios import carregar
from packages.missions.fluxo import Missao, Plano, _hash
from packages.missions.revisao import conferir, revisar


class Queda(Exception):
    pass


class TestReconciliacao(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory(prefix="wolf-recibo-")))
        self.job = carregar(falha="nenhuma")
        self.plano = Plano(modo="delegado", omitir="i06", alternativa="direto", falha="timeout")

    def agir(self, m, acao, t=3, corte=None):
        s = m.ver()
        return m.agir(acao, t, s["dono"], s["pedido"], corte=corte)

    def iniciar(self, caso, plano=None):
        m = Missao(self.raiz / caso, self.job, plano or self.plano)
        self.agir(m, "autorizar")
        self.agir(m, "avancar")
        return m

    def interromper(self, caso="alfa", plano=None, fase="apos_revisao"):
        m = self.iniciar(caso, plano)

        def parar(ponto, *_):
            if ponto == fase:
                raise Queda()

        with self.assertRaises(Queda):
            self.agir(m, "avancar", 5, parar)
        return Missao(self.raiz / caso, m.job, m.plano)

    def test_confirma_consumo_e_omissao_uma_vez_sem_redisparar(self):
        with patch("packages.missions.fluxo.revisar", wraps=revisar) as chamada:
            m = self.interromper()
            antes = m.ver()
            self.assertEqual((antes["reconciliacao"], antes["unidades"]), ("pendente", None))
            s = self.agir(m, "reconciliar", 6)
            self.assertEqual((s["reconciliacao"], s["estado"], s["omitidos"]), ("confirmado", "conferida", ["i06"]))
            self.assertEqual((s["provedor"], s["chamadas"], s["unidades"], s["mensagens"]), ("direto", 2, 3, 2))
            self.assertEqual([t["desfecho"] for t in s["tentativas"]], ["timeout", "ok"])
            self.assertEqual(s["resultados"], antes["resultados"])
            self.assertEqual((s["leituras"], s["consolidacoes"]), (10, 0))
            for pedido in (antes["pedido"], s["pedido"]):
                with self.assertRaises(PermissionError):
                    m.agir("reconciliar", 6, "supervisor", pedido)
            self.agir(m, "avancar", 6)
            fim = self.agir(m, "aprovar", 6)
            self.assertEqual((fim["estado"], fim["consolidacoes"], fim["unidades"]), ("concluida", 1, 3))
            self.assertEqual(sum(e.get("acao") == "reconciliar" for e in fim["trilha"]), 1)
            chamada.assert_called_once()

    def test_recibo_de_falha_preserva_consumo_sem_autorizar(self):
        m = self.interromper(plano=replace(self.plano, modo="central", falha="invalida"))
        s = self.agir(m, "reconciliar", 6)
        self.assertEqual((s["estado"], s["chamadas"], s["unidades"], s["acoes"]), ("revisao", 1, 2, ["cancelar"]))
        self.assertEqual(s["reconciliacao"], "confirmado")
        self.assertEqual(s["consolidacoes"], 0)

    def test_recibo_ausente_adulterado_ou_de_outra_organizacao(self):
        externo = self.interromper("externo", replace(self.plano, organizacao="org-b"))
        with closing(sqlite3.connect(externo.recibos.caminho)) as db:
            dados, = db.execute("SELECT dados FROM recibos").fetchone()
        for caso in ("ausente", "adulterado", "cruzado", "evidencia"):
            m = self.interromper(caso, fase="antes_recibo_revisao" if caso == "ausente" else "apos_revisao")
            if caso == "evidencia":
                with closing(sqlite3.connect(m.banco)) as db, db:
                    db.execute("UPDATE result SET value=99 WHERE item='i01'")
            elif caso != "ausente":
                with closing(sqlite3.connect(m.recibos.caminho)) as db, db:
                    db.execute("UPDATE recibos SET dados=?", (dados if caso == "cruzado" else "texto-externo",))
            with patch("packages.missions.fluxo.revisar", side_effect=AssertionError("despacho indevido")):
                for t in (6, 7):
                    s = self.agir(m, "reconciliar", t)
                    self.assertEqual((s["estado"], s["chamadas"], s["unidades"]), ("incerta", None, None))
                    self.assertEqual(s["reconciliacao"], "ausente" if caso == "ausente" else "invalido")
                    self.assertNotIn("texto-externo", json.dumps(s))
                    self.assertEqual((s["consolidacoes"], s["leituras"]), (0, 10))
                    self.assertNotIn("avancar", s["acoes"])

    def test_papel_escopo_e_relogio_antes_da_consulta(self):
        m = self.interromper()
        outro = self.interromper("beta", replace(self.plano, organizacao="org-b"))
        pedido = m.ver()["pedido"]
        with patch.object(m.recibos, "consultar") as consulta:
            with self.assertRaises(PermissionError):
                m.agir("reconciliar", 6, "supervisor", outro.ver()["pedido"])
            with self.assertRaises(PermissionError):
                m.agir("reconciliar", 6, "papel-externo", pedido)
            with self.assertRaises(ValueError):
                m.agir("reconciliar", 4, "supervisor", pedido)
            consulta.assert_not_called()
        self.assertEqual(m.ver()["agora"], 5)
        self.assertEqual(sum(e.get("acao") == "reconciliacao_recusada" for e in m.ver()["trilha"]), 3)
        self.assertNotIn("papel-externo", json.dumps(m.ver()))
        for escopo, papel in ((outro.chave, "supervisor"), (m.chave, "revisor")):
            with self.assertRaises(PermissionError):
                m.recibos.consultar(escopo, None, None, papel)

    def test_cancelar_ou_expirar_invalida_devolucao(self):
        for fim in ("cancelada", "expirada"):
            m = self.interromper(fim)
            pendente = m.ver()
            acao = "cancelar" if fim == "cancelada" else "reconciliar"
            s = self.agir(m, acao, 60)
            self.assertEqual((s["estado"], s["acoes"]), (fim, []))
            for pedido in (pendente["pedido"], s["pedido"]):
                with self.assertRaises(PermissionError):
                    m.agir("reconciliar", 61, "supervisor", pedido)
            self.assertEqual((m.ver()["estado"], m.ver()["consolidacoes"]), (fim, 0))

    def test_provedor_nao_reemite_uma_reserva_entregue(self):
        m = self.interromper()
        with closing(sqlite3.connect(m.banco)) as db:
            reserva = json.loads(db.execute("SELECT dados FROM fluxo").fetchone()[0])["_reserva"]
        with self.assertRaises(PermissionError):
            m.recibos.entregar(reserva, lambda: self.fail("reenvio"), lambda _: self.fail("reescrita"))
        self.assertEqual(self.agir(m, "reconciliar", 6)["estado"], "conferida")

    def test_teto_independente_e_identidade_v1(self):
        for i, (teto, limite, esperado) in enumerate((
            (0, 2, (0, 0)), (1, 2, (0, 0)), (2, 2, (1, 2)), (3, 1, (1, 2)), (3, 2, (2, 3)),
        )):
            plano = replace(self.plano, teto_unidades=teto, limite=limite)
            m = self.iniciar(str(i), plano)
            s = self.agir(m, "avancar")
            self.assertEqual((s["chamadas"], s["unidades"]), esperado)
            self.assertEqual(s["estado"], "conferida" if esperado == (2, 3) else "revisao")
            if teto == 3:
                v1 = asdict(plano)
                del v1["teto_unidades"]
                del v1["validade_aprovacao"]
                self.assertEqual(m.digest, _hash(m.chave, m.job.digest(), v1))
            with self.assertRaises(ValueError):
                Missao(self.raiz / str(i), self.job, replace(plano, teto_unidades=(teto + 1) % 4))
        for invalido in (True, 2.0, -1, 4):
            with self.assertRaises(ValueError):
                replace(self.plano, teto_unidades=invalido).validar(self.job)

    def test_prazo_absoluto_e_validade_limitada_a_missao(self):
        base = 1_800_000_000
        plano = Plano(prazo=base + 500, validade_aprovacao=300)
        m = Missao(self.raiz, self.job, plano)
        for acao in ("autorizar", "avancar", "avancar", "avancar"):
            s = self.agir(m, acao, base)
        self.assertEqual(s["validade"], base + 300)
        with self.assertRaises(PermissionError):
            self.agir(m, "aprovar", base + 300)
        self.assertEqual(self.agir(m, "renovar", base + 301)["validade"], plano.prazo)
        self.assertEqual(self.agir(m, "aprovar", base + 499)["estado"], "concluida")
        for invalido in (True, 0, 3601):
            with self.assertRaises(ValueError):
                replace(plano, validade_aprovacao=invalido).validar(self.job)

    def test_ids_numerados_e_tamanho_maximo(self):
        ids = tuple(f"i{i:02d}" for i in range(1, 5001))
        self.assertEqual(conferir(ids, ids[:-1]), ["i5000"])
        with self.assertRaises(ValueError):
            conferir((*ids, "i5001"), ())
        with self.assertRaises(ValueError):
            conferir(("i100000",), ())
