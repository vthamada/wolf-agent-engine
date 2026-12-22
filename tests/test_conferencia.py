"""Testes de ponta a ponta das escolhas humanas, autorização, concorrência e migração."""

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

from apps.cli.cli import main
from packages.memory.copia import salvar, restaurar
from packages.orchestration.fila import Fila
from packages.core.identidade import chave_registro
from apps.desktop.painel_avaliacao import _linha, _detalhe


PAR = ("exemplo", "revisao")
PERFIS = {
    "integridade": dict(provedor="local", modelo="cobertura", alternativa=None, timeout=5, triagem="regra:impacto"),
    "variacao": dict(provedor="local", modelo="limiar", alternativa=None, timeout=5, triagem="regra:impacto"),
}
SIMPLES = {k: dict(provedor=v["provedor"], modelo=v["modelo"]) for k, v in PERFIS.items()}


class TestConferencia(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.agora = 100
        self.fila = self.abrir()

    def abrir(self, raiz=None, projeto="alpha"):
        return Fila(raiz or self.raiz, "local", projeto, relogio=lambda: self.agora)

    def preparar(self, equipe=False):
        for nome in PAR:
            s = self.fila.nova(nome, arquivo=Path(__file__).parents[1] / "fixtures" / f"catalogo-{nome}.csv")
            s = self.fila.agir(nome, "autorizar", s["pedido"])
            s = self.fila.processar(nome, s["pedido"])
            self.fila.agir(nome, "aprovar", s["pedido"])
        if equipe:
            self.fila.configurar_time("dupla", PERFIS, 2)
            s = self.fila.analise(*PAR, "criar", equipe="dupla", versao=1)
        else:
            s = self.fila.analise(*PAR, "criar", perfis=SIMPLES)
        s = self.acao(s, "processar")
        self.ids = [r["item"] for r in s["achados"]]
        self.assertEqual(len(self.ids), 4)
        return s

    def acao(self, s, nome, **kw):
        return self.fila.analise(*PAR, nome, pedido=s["pedido"], **kw)

    def indice(self, versao):
        with closing(sqlite3.connect(self.fila.indice)) as db:
            self.assertEqual(db.execute("SELECT versao FROM projeto").fetchall(), [(versao,)])
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])

    def test_primeira_marca_exige_cobertura_inclusive_apos_desmarcar(self):
        s = self.preparar()
        marca = self.acao(s, "marcar-alta", item=self.ids[0])
        self.indice(13)
        self.assertEqual(marca, self.abrir().analise(*PAR))
        self.assertEqual(marca["achados"][0]["prioridade_humana"], "alta")
        with self.assertRaises(PermissionError):
            self.acao(s, "aprovar")
        limpa = self.acao(marca, "desmarcar", item=self.ids[0])
        self.assertEqual(limpa["achados"], s["achados"])
        self.assertEqual(limpa["conferencia"]["pendentes"], 4)
        with self.assertRaises(PermissionError):
            self.acao(limpa, "aprovar")
        with self.assertRaises(PermissionError):
            self.fila.avaliar_triagem(*PAR, 1)
        with self.assertRaises(ValueError):
            self.acao(limpa, "desmarcar", item=self.ids[0])
        cancelada = self.acao(limpa, "cancelar")
        nova = self.acao(cancelada, "reiniciar", perfis=SIMPLES)
        self.assertNotIn("conferencia", nova)
        self.assertEqual(self.fila.analise(*PAR, rodada=1), cancelada)

    def test_lote_invalido_atomico_nao_promove_nem_altera_pedido(self):
        s = self.preparar()
        a, b = self.ids[:2]
        for kw in ({}, {"itens": None}, {"itens": [a, a]}, {"itens": []}, {"itens": [a, "SKU-002"]},
                   {"itens": [b, "SKU-001"]}, {"itens": [a, True]}, {"itens": [a, []]}, {"itens": [a, "alheio"]},
                   {"itens": [a], "item": a}, {"itens": a}, {"item": 5}):
            with self.assertRaises(ValueError):
                self.acao(s, "marcar-normal", **kw)
        self.indice(1)
        self.assertEqual(self.abrir().analise(*PAR), s)
        novo = self.acao(s, "marcar-normal", item=b)
        with self.assertRaises(ValueError):
            self.acao(novo, "marcar-normal", itens=[a, b])
        self.assertEqual(self.abrir().analise(*PAR), novo)
        with self.assertRaises(ValueError):
            self.acao(novo, "aprovar", itens=[a])

    def test_limite_de_commit_e_recuperacao_sem_catalogo(self):
        s = self.preparar()
        def parar(alvo):
            def teste(ponto, etapa):
                if ponto == alvo:
                    self.assertEqual(etapa, "supervisor")
                    raise InterruptedError()
            return teste

        for ponto, versao in (("antes_commit", 1), ("apos_commit", 13)):
            with self.assertRaises(InterruptedError):
                self.acao(s, "marcar-normal", itens=self.ids, corte=parar(ponto))
            self.indice(versao)
            lida = self.abrir().analise(*PAR)
            if versao == 1:
                self.assertEqual(lida, s)
        self.assertEqual(lida["conferencia"]["conferidos"], 4)
        self.assertEqual(len(lida["historico"]), len(s["historico"]) + 1)
        salvar(self.fila, self.raiz / "copia")
        restaurar(self.raiz / "copia", self.raiz / "outra", *self.fila.escopo)
        self.assertEqual(self.abrir(self.raiz / "outra").analise(*PAR), lida)
        self.assertEqual(self.abrir(projeto="beta").revisoes(), [])
        self.fila.configurar_time("dupla", PERFIS, 2)
        self.indice(11)
        self.assertEqual(lida, self.fila.analise(*PAR))
        final = self.acao(lida, "aprovar")
        self.assertEqual(self.fila.avaliar_triagem(*PAR, 1)["altas_humanas"], 0)
        with self.assertRaises(PermissionError):
            self.acao(final, "reiniciar", perfis=SIMPLES)
        self.acao(final, "reiniciar", equipe="dupla", versao=1)

    def test_validade_manual_correcao_e_estabilidade(self):
        s = self.preparar(True)
        s = self.acao(s, "marcar-alta", itens=self.ids)
        manual = s["outras_mudancas"][0]["item"]
        s = self.acao(s, "incluir", item=manual)
        self.assertEqual(s["conferencia"]["pendentes"], 1)
        s = self.acao(s, "marcar-normal", item=manual)
        with self.assertRaises(PermissionError):
            self.acao(s, "retirar", item=manual)
        s = self.acao(s, "desmarcar", item=manual)
        s = self.acao(s, "retirar", item=manual)
        self.assertEqual(s["conferencia"], dict(total=4, conferidos=4, pendentes=0, altas=4,
                                               normais=0, divergencias=1))
        self.agora = s["validade"]
        with self.assertRaises(PermissionError):
            self.acao(s, "marcar-normal", item="SKU-007")
        s = self.acao(s, "renovar")
        self.assertEqual(s["conferencia"]["altas"], 4)
        s = self.acao(s, "marcar-normal", item="SKU-007")
        self.assertEqual(s["conferencia"]["divergencias"], 0)
        with self.assertRaises(PermissionError):
            self.fila.avaliar_triagem(*PAR, 1)
        final = self.acao(s, "aprovar")
        with self.assertRaises(PermissionError):
            self.acao(final, "desmarcar", item="SKU-007")
        with self.assertRaises(PermissionError):
            self.fila.avaliar_triagem(*PAR, 1, pedido=s["pedido"])
        self.assertEqual(self.fila.revisoes()[0]["conferencia"], final["conferencia"])
        self.assertEqual(self.fila.avaliar_triagem(*PAR, 1, limite=2)["registrada"]["acertos_altas"], 3)

    def test_autoria_supervisao_e_sessao_expirada_durante_avaliacao(self):
        s = self.preparar()
        self.fila.proteger("gestor", token_urlsafe(24))
        for papel in ("operador", "supervisor", "auditor"):
            senha = token_urlsafe(24)
            self.fila.operador("criar", papel, papel=papel, senha=senha)
            outra = self.abrir()
            outra.entrar(papel, senha)
            if papel == "supervisor":
                sup = outra
            else:
                with self.assertRaises(PermissionError):
                    outra.analise(*PAR, "marcar-alta", pedido=s["pedido"], itens=self.ids)
        with self.assertRaises(PermissionError):
            self.acao(s, "marcar-alta", itens=self.ids)
        s = sup.analise(*PAR, "marcar-alta", pedido=s["pedido"], itens=self.ids)
        self.indice(14)
        self.assertTrue(all(r["conferido_por"] == "supervisor" for r in s["achados"]))
        s = sup.analise(*PAR, "aprovar", pedido=s["pedido"])
        self.assertNotIn("SKU", str(self.fila.auditoria()))
        self.assertEqual(outra.analise(*PAR), s)
        def expirar(*args, **kw):
            self.agora += 900
            return {}
        with patch("packages.orchestration.avaliacao.avaliar", side_effect=expirar), self.assertRaises(PermissionError):
            outra.avaliar_triagem(*PAR, 1)

    def test_recusar_marca_adulterada_apos_recalcular_resumo_externo(self):
        for equipe in (False, True):
            self.raiz = self.raiz / "nova"
            self.fila = self.abrir()
            self.acao(self.preparar(equipe), "marcar-normal", itens=self.ids)
            with closing(sqlite3.connect(self.fila.indice)) as db, db:
                registro = json.loads(db.execute("SELECT dados FROM analises").fetchone()[0])
                registro["eventos"][-1]["acao"] = "marcar-alta"
                db.execute("UPDATE analises SET dados=?,resumo=?", (json.dumps(registro), chave_registro(registro)))
            with self.assertRaises(ValueError):
                self.abrir().analise(*PAR)
            with self.assertRaises(ValueError):
                salvar(self.fila, self.raiz / "invalida")

    def test_terminal_lote_e_exportacao_sem_dados_de_usuario(self):
        self.fila = Fila(self.raiz, "local", "alpha")
        s = self.preparar(True)
        def chamar(cmd, esperado=0):
            saida = StringIO()
            with redirect_stdout(saida), redirect_stderr(StringIO()):
                self.assertEqual(main(["--pasta", str(self.raiz), *cmd.split()]), esperado)
            if esperado == 0:
                return json.loads(saida.getvalue())

        self.assertEqual(chamar("analise exemplo revisao"), s)
        chamar("analise exemplo revisao incluir --item SKU-001 --item SKU-011 --pedido " + s["pedido"], 2)
        marcar = "analise exemplo revisao marcar-normal " + " ".join("--item " + i for i in self.ids)
        s = chamar(marcar + " --pedido " + s["pedido"])
        s = chamar("analise exemplo revisao aprovar --pedido " + s["pedido"])
        chamar("avaliar-triagem exemplo revisao --rodada 1 --limite 0", 2)
        dados = chamar("avaliar-triagem exemplo revisao --rodada 1 --limite 1")
        self.assertEqual((len(dados["combinacoes"]), dados["topo"], dados["altas_humanas"]), (36, 1, 0))
        self.assertNotIn("SKU", str(dados))
        self.assertEqual(_linha("Gravada", dados["registrada"])[5], 3)
        self.assertIn("3 normais", _detalhe(dados["registrada"]))
        self.assertIn("falha", _detalhe(dict(dados["registrada"], falhas=["variacao"])))
        csv_final = self.raiz / "final.csv"
        self.fila.exportar_analise(*PAR, csv_final, pedido=s["pedido"])
        with csv_final.open(encoding="utf-8-sig") as f:
            registros = list(csv.DictReader(f, delimiter=";"))
        self.assertEqual(len(registros), 4)
        self.assertEqual({r["prioridade_humana"] for r in registros}, {"normal"})
        self.assertNotIn("conferido_por", registros[0])
        self.assertEqual(self.fila.analise(*PAR), s)
