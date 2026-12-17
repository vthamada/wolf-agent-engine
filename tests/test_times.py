"""Prova local do catálogo de equipes em índices sintéticos descartáveis."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from copy import deepcopy
from itertools import product
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from packages.agents import times


def perfis():
    return {
        "integridade": dict(provedor="local", modelo="cobertura", alternativa="acp", timeout=1),
        "variacao": dict(provedor="processo", modelo="robusto", alternativa=None, timeout=60),
    }


def registro():
    return dict(nome="equipe", versao=1, perfis=perfis(), teto=3, instante=10, usuario=None)


def iniciar(db, projeto="alpha"):
    db.execute("CREATE TABLE projeto(versao INTEGER,org TEXT,nome TEXT,instante INTEGER,cotas TEXT)")
    db.execute("INSERT INTO projeto VALUES(1,'org',?,10,NULL)", (projeto,))
    db.commit()


class TestTimes(unittest.TestCase):
    def setUp(self):
        pasta = self.enterContext(TemporaryDirectory())
        self.arquivo = Path(pasta) / "indice.sqlite"
        self.db = self.enterContext(closing(sqlite3.connect(self.arquivo)))
        iniciar(self.db)
        self.db.execute("BEGIN IMMEDIATE")

    def test_catalogo_opcional_e_rollback_da_ativacao(self):
        self.assertEqual(times.TABELAS, frozenset({"perfis_equipe"}))
        self.assertEqual(times.listar(self.db), [])
        times.conferir(self.db)
        with self.assertRaises(ValueError):
            times.obter(self.db, "equipe", 1)
        self.assertEqual(times.salvar(self.db, "equipe", perfis(), 3, 0, 10), registro())
        self.assertTrue(self.db.in_transaction)
        self.db.rollback()
        self.assertEqual(times.listar(self.db), [])
        self.assertIsNone(self.db.execute("SELECT sql FROM sqlite_schema WHERE name='perfis_equipe'").fetchone())

    def test_vigentes_historico_e_copia_sem_alias(self):
        entrada = perfis()
        v1 = times.salvar(self.db, "equipe", entrada, 3, 0, 10)
        entrada["variacao"]["modelo"] = "limiar"
        self.assertEqual(v1, registro())
        v2 = times.salvar(self.db, "equipe", entrada, 2, 1, 11, "gestor")
        self.assertEqual(v2, dict(registro(), versao=2, instante=11, perfis=entrada, teto=2, usuario="gestor"))
        outra = times.salvar(self.db, "apoio", perfis(), 4, 0, 11, "gestor")
        self.assertEqual(times.listar(self.db), [outra, v2])
        v1["perfis"]["integridade"].clear()
        self.assertEqual(times.obter(self.db, "equipe", 1), registro())
        with self.assertRaises(ValueError):
            times.obter(self.db, "apoio", 2)
        self.db.execute("UPDATE projeto SET versao=4, instante=100")
        self.db.commit()
        with closing(sqlite3.connect(self.arquivo.as_uri() + "?mode=ro", uri=True)) as reaberto:
            times.conferir(reaberto)
            self.assertEqual(times.listar(reaberto), [outra, v2])
            self.assertEqual(times.obter(reaberto, "equipe", 1), registro())
            self.assertEqual(reaberto.total_changes, 0)

    def test_reenvio_exato_e_conflito(self):
        v1 = times.salvar(self.db, "equipe", perfis(), 3, 0, 10, "gestor")
        self.assertEqual(times.salvar(self.db, "equipe", perfis(), 3, 0, 20, "gestor"), v1)
        v2 = times.salvar(self.db, "equipe", perfis(), 4, 1, 20, "gestor")
        self.assertEqual(times.salvar(self.db, "equipe", perfis(), 4, 1, 25, "gestor"), v2)
        for base, teto, autor in ((0, 3, "gestor"), (1, 3, "gestor"), (1, 4, "outro"), (3, 3, "gestor")):
            with self.assertRaises(PermissionError):
                times.salvar(self.db, "equipe", perfis(), teto, base, 30, autor)
        with self.assertRaises(ValueError):
            times.salvar(self.db, "equipe", perfis(), 2, 2, 19, "gestor")
        self.assertEqual(self.db.execute("SELECT count(*) FROM perfis_equipe").fetchone(), (2,))
        self.assertEqual(times.listar(self.db), [v2])

    def test_dois_editores_com_a_mesma_versao(self):
        times.salvar(self.db, "equipe", perfis(), 3, 0, 10)
        self.db.commit()
        encontro = Barrier(2, timeout=10)

        def editar(teto):
            with closing(sqlite3.connect(self.arquivo)) as db:
                base = times.listar(db)[0]["versao"]
                encontro.wait()
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    try:
                        return times.salvar(db, "equipe", perfis(), teto, base, 11, "gestor")
                    except PermissionError:
                        return None

        with ThreadPoolExecutor(max_workers=2) as executores:
            respostas = list(executores.map(editar, (2, 4)))
        self.assertEqual(respostas.count(None), 1)
        vigente = next(r for r in respostas if r)
        self.assertEqual(vigente["versao"], 2)
        self.assertEqual(times.listar(self.db), [vigente])
        self.assertEqual(times.obter(self.db, "equipe", 1), registro())

    def test_todas_as_combinacoes_de_provedor_e_modelo(self):
        provedores = ("local", "processo", "acp", "hermes")
        for etapa, modelos in (("integridade", ("cobertura", "cadastro")), ("variacao", ("limiar", "robusto"))):
            for provedor, modelo, alternativa in product(provedores, modelos, (None, *provedores)):
                r = registro()
                r["perfis"][etapa].update(provedor=provedor, modelo=modelo, alternativa=alternativa)
                antes = deepcopy(r)
                if alternativa == provedor:
                    with self.assertRaises(ValueError):
                        times.validar(r)
                else:
                    times.validar(r)
                self.assertEqual(antes, r)

    def test_estruturas_fechadas_sem_dados_externos(self):
        for campo, valor in (("provedor", "https://invalid.invalid"), ("modelo", "robusto"),
                             ("alternativa", "../agente"), ("alternativa", "local"),
                             ("timeout", True), ("timeout", 0), ("timeout", 61),
                             ("timeout", 2.0), ("url", "destino"), ("chave", "marcador-sintetico")):
            p = perfis()
            p["integridade"][campo] = valor
            with self.assertRaises(ValueError) as erro:
                times.salvar(self.db, "equipe", p, 3, 0, 10)
            self.assertNotIn("marcador-sintetico", str(erro.exception))
        incompleto = perfis()
        del incompleto["variacao"]["alternativa"]
        for p in (None, {}, incompleto, dict(perfis(), outra={})):
            with self.assertRaises(ValueError):
                times.salvar(self.db, "equipe", p, 3, 0, 10)
        self.assertEqual(times.listar(self.db), [])
        self.assertIsNone(self.db.execute("SELECT sql FROM sqlite_schema WHERE name='perfis_equipe'").fetchone())

    def test_metadados_e_tipos_estritos(self):
        for campo, valor in (("nome", "-inicio"), ("nome", "A"), ("nome", "x" * 33),
                             ("usuario", "grupo/usuario"), ("versao", False), ("versao", 0),
                             ("teto", 1), ("teto", 5), ("teto", 3.0), ("instante", -1),
                             ("instante", 2**63), ("extra", "fora")):
            with self.assertRaises(ValueError):
                times.validar({**registro(), campo: valor})
        for base in (False, -1, 2**63, 0.0):
            with self.assertRaises(ValueError):
                times.salvar(self.db, "equipe", perfis(), 3, base, 10)
            with self.assertRaises(ValueError):
                times.obter(self.db, "equipe", base)

    def test_linha_de_outro_projeto_recusada(self):
        times.salvar(self.db, "equipe", perfis(), 3, 0, 10)
        outro = self.enterContext(closing(sqlite3.connect(":memory:")))
        iniciar(outro, "beta")
        times.salvar(outro, "equipe", perfis(), 2, 0, 10)
        self.assertEqual(times.obter(outro, "equipe", 1)["teto"], 2)
        linha = self.db.execute("SELECT * FROM perfis_equipe").fetchone()
        outro.execute("REPLACE INTO perfis_equipe VALUES(?,?,?,?)", linha)
        for consultar in (times.conferir, times.listar):
            with self.assertRaises(ValueError):
                consultar(outro)
        with self.assertRaises(ValueError):
            times.obter(outro, "equipe", 1)
        self.assertEqual(times.listar(self.db), [registro()])

    def test_validacao_de_copia_inclui_versoes_antigas(self):
        for base in range(3):
            times.salvar(self.db, "equipe", perfis(), 2 + base, base, 10 + base)
        self.db.commit()
        copia = self.enterContext(closing(sqlite3.connect(":memory:")))
        self.db.backup(copia)
        times.conferir(copia)
        for comando in ("DELETE FROM perfis_equipe WHERE versao=2",
                        "UPDATE perfis_equipe SET dados='{}' WHERE versao=1",
                        "UPDATE perfis_equipe SET resumo=printf('%064d',0) WHERE versao=2",
                        "UPDATE projeto SET org='outra'", "DELETE FROM perfis_equipe",
                        "ALTER TABLE perfis_equipe ADD COLUMN extra TEXT"):
            with self.subTest(comando=comando):
                copia.execute("BEGIN IMMEDIATE")
                copia.execute(comando)
                with self.assertRaises(ValueError):
                    times.conferir(copia)
                with self.assertRaises(ValueError):
                    times.salvar(copia, "equipe", perfis(), 3, 0, 14)
                copia.rollback()
        self.assertEqual(times.listar(copia), times.listar(self.db))


if __name__ == "__main__":
    unittest.main()
