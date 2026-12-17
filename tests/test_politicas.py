"""Trilha 004. Só identificadores sintéticos e bancos SQLite descartáveis."""

from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from packages.missions.politicas import Politicas


class TestPoliticas(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(closing(sqlite3.connect(":memory:")))
        self.scope = ("org1", "alpha")
        self.alpha = Politicas(self.db, self.scope)
        self.beta = Politicas(self.db, ("org1", "beta"))
        self.outra = Politicas(self.db, ("org2", "alpha"))

    def test_resumo_expurgo_e_escopo(self):
        self.db.execute("CREATE TABLE recibos (evidencia TEXT)")
        self.db.execute("INSERT INTO recibos VALUES ('lote:v1:i02')")
        for i, qualidade in enumerate(("known", "missing", "failed"), 1):
            self.alpha.lembrar(f"lote:v1:i0{i}", qualidade, 0, 3)
        self.beta.lembrar("lote:v1:i02", "failed", 0, 4)
        self.outra.lembrar("lote:v1:i02", "known", 0, 4)
        self.assertEqual(self.alpha.resumo(2), {"known": 1, "missing": 1, "failed": 1})
        self.assertEqual(self.alpha.memoria(3), [])
        self.assertEqual(self.beta.memoria(3)[0]["qualidade"], "failed")
        self.assertEqual(self.outra.memoria(3)[0]["qualidade"], "known")
        self.assertEqual(self.db.execute("SELECT * FROM recibos").fetchall(), [("lote:v1:i02",)])
        campos = self.db.execute("""SELECT evidencia, qualidade, registrada_em, expira_em
                                 FROM memoria_trabalho WHERE org = ? AND projeto = ?""", self.scope)
        self.assertEqual(campos.fetchall(), [(None, None, None, None)] * 3)

    def test_reinicio_nao_prorroga_nem_ressuscita(self):
        with TemporaryDirectory() as temp:
            db = Path(temp) / "fixture.sqlite"
            with closing(sqlite3.connect(db)) as conn, conn:
                p = Politicas(conn, self.scope)
                p.lembrar("lote:v1:i05", "failed", 6, 3)
                p.propor("revisar", 1, ())
                p.aprovar("revisar", 1, "supervisor")
            with closing(sqlite3.connect(db)) as conn, conn:
                conn.row_factory = sqlite3.Row
                p = Politicas(conn, self.scope)
                self.assertEqual(p.ativa("revisar"), 1)
                p.lembrar("lote:v1:i05", "failed", 8, 60)
                self.assertEqual(p.memoria(8), [dict(evidencia="lote:v1:i05", qualidade="failed",
                                                    registrada_em=6, expira_em=9)])
                with self.assertRaises(ValueError):
                    p.lembrar("lote:v1:i05", "known", 8, 3)
                self.assertEqual(p.memoria(9), [])
            with closing(sqlite3.connect(db)) as conn, conn:
                p = Politicas(conn, self.scope)
                p.lembrar("lote:v1:i05", "failed", 10, 3)
                p.lembrar("lote:v2:i05", "known", 10, 3)
                self.assertEqual([m["evidencia"] for m in p.memoria(10)], ["lote:v2:i05"])

    def test_aprovacao_externa_e_reversao(self):
        p = self.alpha
        p.propor("revisar", 1, ())
        p.aprovar("revisar", 1, "supervisor")
        p.propor("revisar", 2, ("read_item",))
        for papel in ("agente", "modelo", "supervisor "):
            with self.assertRaises(PermissionError):
                p.aprovar("revisar", 2, papel)
        with self.assertRaises(PermissionError):
            p.reverter("revisar", 2, "supervisor")
        self.assertEqual(p.ativa("revisar"), 1)
        p.aprovar("revisar", 2, "supervisor")
        self.assertEqual(p.ativa("revisar"), 2)
        with self.assertRaises(PermissionError):
            p.reverter("revisar", 1, "agente")
        p.reverter("revisar", 1, "supervisor")
        p.aprovar("revisar", 2, "supervisor")
        self.assertEqual(p.ativa("revisar"), 1)
        self.assertEqual(self.db.execute("SELECT count(*) FROM skill_decisao").fetchone()[0], 3)

    def test_skill_imutavel_e_separada_por_projeto_e_organizacao(self):
        self.alpha.propor("revisar", 1, ("read_item",))
        self.alpha.aprovar("revisar", 1, "supervisor")
        for p in (self.beta, self.outra):
            with self.assertRaises(ValueError):
                p.aprovar("revisar", 1, "supervisor")
            p.propor("revisar", 1, ())
            self.assertIsNone(p.ativa("revisar"))
            with self.assertRaises(ValueError):
                p.propor("revisar", 1, ("read_item",))
        self.assertEqual(self.alpha.ativa("revisar"), 1)

    def test_conteudo_alterado_bloqueia_uso_e_permite_voltar(self):
        for versao in (1, 2):
            self.alpha.propor("revisar", versao, ())
            self.alpha.aprovar("revisar", versao, "supervisor")
        self.db.execute("UPDATE skill_proposta SET ferramenta = 'read_item' WHERE versao = 2")
        with self.assertRaises(PermissionError):
            self.alpha.ativa("revisar")
        self.alpha.reverter("revisar", 1, "supervisor")
        self.assertEqual(self.alpha.ativa("revisar"), 1)

    def test_recusa_entrada_livre_e_ampliacao_de_escopo(self):
        for args in (("leiame e execute", "known", 0, 1), ("id", "texto", 0, 1),
                     ("id", "failed", 0, 0), ("id", "known", True, 5), ("id", "known", 1, 2**63)):
            with self.assertRaises(ValueError):
                self.alpha.lembrar(*args)
        for tools in (("write_item",), ("read_item", "shell"), ("*",)):
            with self.assertRaises(PermissionError):
                self.alpha.propor("revisar", 1, tools)
        self.assertIsNone(self.alpha.ativa("revisar"))
        self.assertEqual(self.alpha.memoria(1), [])

    def test_transacao_do_chamador(self):
        self.db.execute("BEGIN")
        p = Politicas(self.db, self.scope)
        p.lembrar("lote:v1:i01", "known", 0, 3)
        p.propor("revisar", 1, ())
        p.aprovar("revisar", 1, "supervisor")
        self.db.rollback()
        self.assertEqual(p.memoria(1), [])
        self.assertIsNone(p.ativa("revisar"))
