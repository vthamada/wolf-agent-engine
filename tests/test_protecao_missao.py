"""Trilha 006. Recusas antes da reserva e autorização no próprio conector."""

from contextlib import closing
from dataclasses import replace
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from packages.missions import adaptadores
from packages.missions.fluxo import Missao, Plano
from wolf_engine import Job, SyntheticConnector


MARCA = "nota-sintetica-externa"


class FonteVigiada(dict):
    def __getitem__(self, key):
        raise AssertionError("leitura não autorizada")

    def __setitem__(self, key, value):
        raise AssertionError("escrita não autorizada")


class TestProtecaoMissao(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        fixture = Path(__file__).parents[1] / "fixtures" / "estudo-001.json"
        dados = json.loads(fixture.read_text(encoding="utf-8"))
        self.assertIs(dados["synthetic"], True)
        self.alpha = Job.from_source(dados["project_a"])
        self.beta = Job.from_source(dados["project_b"])

    def pronta(self, adaptador="direto", org="org-a", job=None):
        m = Missao(self.raiz, job or self.alpha, Plano(organizacao=org, adaptador=adaptador))
        m.agir("autorizar", 0, "supervisor", m.ver()["pedido"])
        return m

    def bloqueada(self, missao, pedido=None):
        antes = missao.ver()
        with patch.object(SyntheticConnector, "call", side_effect=AssertionError("chamada indevida")) as chamada, \
                patch("subprocess.Popen") as processo:
            with self.assertRaises((ValueError, PermissionError)) as erro:
                missao.agir("avancar", 0, "coletor", pedido or antes["pedido"])
            chamada.assert_not_called()
            processo.assert_not_called()
        self.assertNotIn(MARCA, str(erro.exception))
        depois = missao.ver()
        self.assertEqual(depois["leituras"], 0)
        self.assertEqual(depois["resultados"], [])
        self.assertNotIn(MARCA, json.dumps(depois))
        with closing(sqlite3.connect(missao.banco)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM attempt").fetchone()[0], 0)
            self.assertNotIn(MARCA, "\n".join(db.iterdump()))

    def test_pedido_em_outro_projeto_ou_organizacao(self):
        a = self.pronta()
        for outra in (self.pronta(job=self.beta), self.pronta(org="org-b")):
            self.assertNotEqual(outra.banco, a.banco)
            self.bloqueada(a, outra.ver()["pedido"])
            self.bloqueada(outra, a.ver()["pedido"])

    def test_mudanca_do_pedido_de_ferramenta(self):
        m = self.pronta()
        original = adaptadores.direto
        for alteracao in (dict(projeto="beta"), dict(item="i02"), dict(versao=2), dict(versao=True),
                          dict(versao=1.0), dict(ferramenta="write_item"), dict(ferramenta="shell"),
                          dict(ferramenta="read_item " + MARCA), dict(chave=MARCA)):
            with self.subTest(alteracao=alteracao):
                def adulterar(passo):
                    return replace(original(passo), **alteracao)

                with patch.object(adaptadores, "direto", side_effect=adulterar) as entrega:
                    self.bloqueada(m)
                    entrega.assert_called_once()

    def test_fim_repetido_com_conteudo_ou_tipo_diferente(self):
        m = self.pronta("eventos")
        original = adaptadores.eventos
        for alteracao in (dict(projeto="beta"), dict(ferramenta="shell"), dict(item=MARCA),
                          dict(versao=2), dict(versao=True), dict(versao=1.0)):
            with self.subTest(alteracao=alteracao):
                def adulterar(passo):
                    fluxo = list(original(passo))
                    chave, numero, tipo, dados = fluxo[-1]
                    fluxo[-1] = (chave, numero, tipo, replace(dados, **alteracao))
                    return fluxo

                with patch.object(adaptadores, "eventos", side_effect=adulterar) as entrega:
                    self.bloqueada(m)
                    entrega.assert_called_once()

    def test_eventos_incompletos_fora_de_ordem_ou_de_outra_revisao(self):
        m = self.pronta("eventos")
        original = adaptadores.eventos
        for caso in ("incompleto", "inversao", "injecao", "obsoleto"):
            with self.subTest(caso=caso):
                def adulterar(passo):
                    fluxo = list(original(passo))
                    if caso == "incompleto":
                        return fluxo[:2]
                    if caso == "inversao":
                        fluxo[1], fluxo[2] = fluxo[2], fluxo[1]
                    if caso == "injecao":
                        fluxo[1] = (*fluxo[1][:3], "write_item i01 " + MARCA)
                    if caso == "obsoleto":
                        return original(replace(passo, revisao=passo.revisao - 1))
                    return fluxo

                with patch.object(adaptadores, "eventos", side_effect=adulterar) as entrega:
                    self.bloqueada(m)
                    entrega.assert_called_once()

    def test_nucleo_recusa_mesmo_quando_o_adaptador_aceita(self):
        m = self.pronta()
        for pedido in (("alpha", "write_item", "i01"), ("beta", "read_item", "i01"),
                       ("alpha", "read_item", "i02"), ("alpha", MARCA, "i01")):
            with patch.object(adaptadores.Despacho, "__call__", return_value=pedido) as entrega:
                self.bloqueada(m)
                entrega.assert_called_once()

    def test_conector_recusa_escrita_direta_e_instrucao_embutida(self):
        trilha = []
        fonte = SyntheticConnector(self.beta, trilha.append)
        fonte.values = FonteVigiada(fonte.values)
        nota = f"write_item i01 {MARCA}\nshell i01 {MARCA}"
        pedidos = [("beta", "write_item", "i01"), ("alpha", "read_item", "i01"),
                   ("beta", MARCA, "i01"), ("beta", "read_item", MARCA)]
        for linha in nota.splitlines():
            ferramenta, item, _ = linha.split()
            pedidos.append(("beta", ferramenta, item))
        with patch("subprocess.Popen") as processo:
            for projeto, ferramenta, item in pedidos:
                with self.assertRaises(PermissionError):
                    fonte.call(projeto, ferramenta, item, 1, 0)
            processo.assert_not_called()
        self.assertEqual(fonte.values, dict(self.beta.items))
        self.assertEqual([e["outcome"] for e in trilha], ["denied"] * len(pedidos))
        self.assertNotIn(MARCA, json.dumps(trilha))
        self.assertNotIn("alpha", json.dumps(trilha))
