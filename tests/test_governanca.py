"""Autorização pelas interfaces da central, com contas e dados descartáveis."""
from contextlib import closing, redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from secrets import token_urlsafe
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from apps.cli.cli import main
from packages.orchestration.fila import Fila

PAR = ("exemplo", "revisao")


class TestGovernanca(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.t = 200
        self.chave = token_urlsafe(24)
        self.gestor = self.abrir()
        self.destino = self.raiz / "saida.csv"

    def abrir(self):
        return Fila(self.raiz, "local", "alpha", relogio=lambda: self.t)

    def criar(self, papel):
        chave = token_urlsafe(24)
        self.gestor.operador("criar", papel, papel, chave)
        conta = self.abrir()
        conta.entrar(papel, chave)
        return conta

    def test_dois_papeis_ate_a_entrega_e_decisao_da_equipe(self):
        self.gestor.proteger("admin", self.chave)
        op = self.criar("operador")
        sup = self.criar("supervisor")
        auditor = self.criar("auditor")
        for codigo in PAR:
            s = op.nova(codigo, arquivo=Path(__file__).parents[1] / "fixtures" / f"catalogo-{codigo}.csv")
            self.assertEqual(s["acoes"], [])
            for f in (op, auditor, self.gestor):
                with self.assertRaises(PermissionError):
                    f.agir(codigo, "autorizar", s["pedido"])
            s = sup.agir(codigo, "autorizar", s["pedido"])
            self.assertEqual(s["acoes"], ["cancelar"])
            with self.assertRaises(PermissionError):
                sup.processar(codigo, s["pedido"])
            s = op.processar(codigo, s["pedido"])
            with self.assertRaises(PermissionError):
                op.agir(codigo, "aprovar", s["pedido"])
            s = sup.agir(codigo, "aprovar", s["pedido"])
            self.assertEqual(s["trilha"][-1]["usuario"], "supervisor")
            self.assertEqual(auditor.ver(codigo)["pedido"], s["pedido"])
            with self.assertRaises(PermissionError):
                auditor.exportar(codigo, self.destino)
        s = op.analise(*PAR, "criar")
        with self.assertRaises(PermissionError):
            sup.analise(*PAR, "processar", pedido=s["pedido"])
        s = op.analise(*PAR, "processar", pedido=s["pedido"])
        for acao in ("aprovar", "renovar", "incluir", "cancelar"):
            with self.assertRaises(PermissionError):
                op.analise(*PAR, acao, pedido=s["pedido"])
        s = sup.analise(*PAR, "aprovar", pedido=s["pedido"])
        self.assertEqual([e["usuario"] for e in s["historico"]], ["operador"] * 4 + ["supervisor"])
        with self.assertRaises(PermissionError):
            auditor.exportar_analise(*PAR, self.destino)
        self.assertFalse(self.destino.exists())
        self.assertEqual(op.exportar_analise(*PAR, self.destino, pedido=s["pedido"])["exportados"], 4)
        self.assertEqual(auditor.analise(*PAR)["pedido"], s["pedido"])
        trilha = auditor.auditoria()
        self.assertTrue(any(e["acao"] == "aprovar" and e["resultado"] == "negada" for e in trilha))
        self.assertFalse(any("SKU-" in str(e) or self.chave in str(e) for e in trilha))

    def test_ativacao_revoga_janela_antiga_e_recusa_chamadas_diretas(self):
        antiga = self.abrir()
        s = antiga.nova("a")
        self.gestor.proteger("admin", self.chave)
        with self.assertRaises(PermissionError):
            antiga.proteger("outro", token_urlsafe(24))
        for f in (antiga, self.abrir()):
            self.assertTrue(f.identidade()["protegido"])
            self.assertIsNone(f.identidade()["nome"])
            for metodo, args in ((f.listar, ()), (f.ver, ("a",)), (f.rodada, ()), (f.revisoes, ()),
                                 (f.operadores, ()), (f.auditoria, ()), (f.cota, ()), (f.equipe, ("a",)),
                                 (f.comparar, PAR), (f.analise, PAR), (f.processar, ("a", s["pedido"])),
                                 (f.agir, ("a", "autorizar", s["pedido"])), (f.exportar, ("a", self.destino))):
                with self.subTest(nome=metodo.__name__), self.assertRaises(PermissionError):
                    metodo(*args)
            with patch("packages.orchestration.fila.importar", side_effect=AssertionError("leitura sem acesso")):
                with self.assertRaises(PermissionError):
                    f.nova("b", arquivo=self.destino)
        self.assertEqual(self.gestor.ver("a")["pedido"], s["pedido"])
        self.assertFalse(self.destino.exists())
        with closing(sqlite3.connect(self.gestor.indice)) as db, db:
            db.execute("UPDATE projeto SET versao=1")
        with self.assertRaises(ValueError):
            antiga.listar()

    def test_persistencia_de_bloqueio_revogacao_e_vencimento(self):
        self.gestor.proteger("admin", self.chave)
        senha = token_urlsafe(24)
        self.gestor.operador("criar", "op", "operador", senha)
        for _ in range(5):
            with self.assertRaises(PermissionError):
                self.abrir().entrar("op", token_urlsafe(24))
        op = self.abrir()
        self.t += 59
        with self.assertRaises(PermissionError):
            op.entrar("op", senha)
        self.t += 1
        op.entrar("op", senha)
        self.gestor.operador("suspender", "op")
        self.gestor.operador("reativar", "op")
        with self.assertRaises(PermissionError):
            op.nova("a")
        op.entrar("op", senha)
        op.operador("senha", "op", senha=token_urlsafe(24))
        self.assertIsNone(op.identidade()["nome"])
        self.t = self.gestor.identidade()["validade"]
        with self.assertRaises(PermissionError):
            self.gestor.operadores()
        self.assertIsNone(self.gestor.identidade()["papel"])

    def test_terminal_confirma_senha_sem_eco_e_recusa_argumento_de_senha(self):
        def executar(codigo, *args, respostas=()):
            out, erro = StringIO(), StringIO()
            with redirect_stdout(out), redirect_stderr(erro), patch("getpass.getpass", side_effect=respostas):
                ret = main(["--pasta", str(self.raiz), *args])
            self.assertEqual(ret, codigo)
            self.assertNotIn(self.chave, out.getvalue() + erro.getvalue())
            if ret == 0:
                return json.loads(out.getvalue())

        executar(2, "proteger", "admin", respostas=[self.chave, token_urlsafe(24)])
        self.assertEqual(executar(0, "proteger", "admin", respostas=[self.chave] * 2), {"protegido": True})
        executar(3, "listar")
        executar(2, "--senha", "argumento-nao-aceito", "listar")
        executar(3, "--usuario", "admin", "listar", respostas=[EOFError()])
        outra = token_urlsafe(24)
        executar(0, "--usuario", "admin", "operador", "criar", "op", "--papel", "operador",
                 respostas=[self.chave, outra, outra])
        self.assertEqual(executar(0, "--usuario", "op", "listar", respostas=[outra]), [])
        executar(3, "--usuario", "op", "operadores", respostas=[outra])
        log = executar(0, "--usuario", "admin", "auditoria", respostas=[self.chave])
        self.assertNotIn(outra, str(log))
