"""Índices descartáveis e senhas aleatórias. Nenhuma conta do ambiente é usada."""

from contextlib import closing
from dataclasses import replace
from hashlib import pbkdf2_hmac
import os
from pathlib import Path
from secrets import compare_digest, token_urlsafe
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from packages.security import acesso


class TestAcesso(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.arquivo = Path(pasta.name) / "indice.sqlite"
        self.db = sqlite3.connect(self.arquivo)
        self.addCleanup(self.db.close)
        self.db.execute("CREATE TABLE projeto(versao INTEGER, org TEXT, nome TEXT, instante INTEGER, cotas TEXT)")
        self.db.execute("INSERT INTO projeto VALUES(1,'org','alpha',10,NULL)")
        self.db.commit()
        self.db.execute("BEGIN IMMEDIATE")
        self.senha = token_urlsafe(20)

    def ativar(self):
        return acesso.ativar(self.db, "admin", self.senha, 10)

    def test_ativacao_atomica_e_modo_aberto(self):
        self.assertEqual(acesso.conferir(self.db), 1)
        acesso.exigir(self.db, None, 10, "operar")
        for permissao in ("administrar", "auditar", "inexistente"):
            with self.assertRaises(PermissionError):
                acesso.exigir(self.db, None, 10, permissao)
        for nome in ("", "regra_", "-erro", "ABC", "x" * 33):
            with self.assertRaises(ValueError):
                acesso.ativar(self.db, nome, self.senha, 10)
        for senha in (None, self.senha[:14], "á" * 129, "\ud800" * 16):
            with self.assertRaises(ValueError):
                acesso.ativar(self.db, "admin", senha, 10)
        primeira = self.ativar()
        self.assertEqual(acesso.conferir(self.db), 2)
        with self.assertRaises(PermissionError):
            self.ativar()
        self.db.rollback()
        self.assertEqual(acesso.conferir(self.db), 1)
        self.db.execute("BEGIN IMMEDIATE")
        self.ativar()
        with self.assertRaises(PermissionError):
            acesso.exigir(self.db, primeira, 10, "ler")

    def test_derivacao_sal_individual_e_minimizacao(self):
        self.senha = token_urlsafe(12) + "á" * 120  # 256 bytes em UTF-8
        gestor = self.ativar()
        acesso.manter(self.db, gestor, 10, "criar", "teste", "auditor", self.senha)
        dados = self.db.execute("SELECT sal,derivada FROM operadores").fetchall()
        self.assertEqual(len({sal for sal, _ in dados}), 2)
        self.assertEqual(len({chave for _, chave in dados}), 2)
        for sal, chave in dados:
            esperado = pbkdf2_hmac("sha256", self.senha.encode(), sal, 600_000)
            self.assertTrue(compare_digest(chave, esperado))
        self.assertEqual(acesso.listar(self.db, gestor, 10), [
            dict(nome="admin", papel="gestor", ativo=True),
            dict(nome="teste", papel="auditor", ativo=True),
        ])
        self.assertFalse(self.senha in repr(gestor))
        self.db.commit()
        self.assertFalse(self.senha.encode() in self.arquivo.read_bytes())

    def test_papeis_e_acoes_exatas(self):
        gestor = self.ativar()
        matriz = {
            "gestor": {"ler", "administrar", "copiar", "auditar"},
            "operador": {"ler", "operar", "exportar"},
            "supervisor": {"ler", "decidir", "exportar"},
            "auditor": {"ler", "auditar"},
        }
        for papel, permitidas in matriz.items():
            sessao = gestor
            if papel != "gestor":
                acesso.manter(self.db, gestor, 10, "criar", papel, papel, self.senha)
                sessao = acesso.autenticar(self.db, papel, self.senha, 11)
                with self.assertRaises(PermissionError):
                    acesso.listar(self.db, sessao, 11)
                with self.assertRaises(PermissionError):
                    acesso.manter(self.db, sessao, 11, "senha", "admin", senha=self.senha)
            for permissao in set().union(*matriz.values(), {"invalida"}):
                with self.subTest(papel=papel, permissao=permissao):
                    if permissao in permitidas:
                        acesso.exigir(self.db, sessao, 11, permissao)
                    else:
                        with self.assertRaises(PermissionError):
                            acesso.exigir(self.db, sessao, 11, permissao)
        self.db.rollback()
        self.assertEqual(acesso.conferir(self.db), 1)

    def test_falhas_persistem_por_conta_sem_prolongar_bloqueio(self):
        gestor = self.ativar()
        acesso.manter(self.db, gestor, 10, "criar", "outro", "supervisor", self.senha)
        acesso.manter(self.db, gestor, 10, "criar", "inativo", "auditor", self.senha)
        acesso.manter(self.db, gestor, 10, "suspender", "inativo")
        self.db.commit()
        mensagens = set()

        def falha(nome, senha, agora):
            with closing(sqlite3.connect(self.arquivo)) as db:
                db.execute("BEGIN IMMEDIATE")
                with self.assertRaises(PermissionError) as erro:
                    acesso.autenticar(db, nome, senha, agora)
                self.assertTrue(db.in_transaction)
                mensagens.add(str(erro.exception))
                db.commit()

        for nome in ("ausente", "inativo", "?", None):
            falha(nome, self.senha, 10)
        for agora in range(10, 15):
            falha("admin", token_urlsafe(18), agora)
        falha("admin", self.senha, 73)
        self.assertEqual(len(mensagens), 1)
        self.assertFalse(self.senha in str(mensagens))
        self.db.execute("BEGIN IMMEDIATE")
        acesso.autenticar(self.db, "outro", self.senha, 73)
        acesso.autenticar(self.db, "admin", self.senha, 74)
        self.assertEqual(self.db.execute("SELECT falhas,bloqueio FROM operadores").fetchall(), [(0, 0)] * 3)

    def test_sessao_identidade_prazo_absoluto_logout(self):
        self.ativar()
        sessao = acesso.autenticar(self.db, "admin", self.senha, 100)
        self.assertEqual(sessao.validade, 1000)
        for falsa in (None, replace(sessao), acesso.Sessao("admin", "gestor", 1000)):
            with self.assertRaises(PermissionError):
                acesso.exigir(self.db, falsa, 100, "ler")
        with self.assertRaises(PermissionError):
            acesso.exigir(self.db, sessao, 99, "ler")
        acesso.exigir(self.db, sessao, 999, "ler")
        with self.assertRaises(PermissionError):
            acesso.exigir(self.db, sessao, 1000, "ler")
        object.__setattr__(sessao, "validade", 1001)
        with self.assertRaises(PermissionError):
            acesso.exigir(self.db, sessao, 1000, "ler")
        outra = acesso.autenticar(self.db, "admin", self.senha, 1000)
        acesso.encerrar(outra)
        with self.assertRaises(PermissionError):
            acesso.exigir(self.db, outra, 1000, "ler")

    def test_copia_e_troca_de_escopo(self):
        gestor = self.ativar()
        self.db.commit()
        with closing(sqlite3.connect(self.arquivo.with_name("copia.sqlite"))) as copia:
            self.db.backup(copia)
            copia.execute("PRAGMA query_only=ON")
            self.assertEqual(acesso.conferir(copia), 2)
            with self.assertRaises(PermissionError):
                acesso.exigir(copia, gestor, 11, "ler")
        with closing(sqlite3.connect(self.arquivo)) as reaberto:
            acesso.exigir(reaberto, gestor, 11, "ler")
            for comando in ("UPDATE projeto SET org='outra'", "UPDATE projeto SET nome='beta'"):
                reaberto.execute(comando)
                with self.assertRaises(PermissionError):
                    acesso.exigir(reaberto, gestor, 11, "ler")
                reaberto.rollback()

    def test_preservacao_de_gestor_e_revogacao_apos_reativar(self):
        gestor = self.ativar()
        with self.assertRaises(PermissionError):
            acesso.manter(self.db, gestor, 11, "suspender", "admin")
        with self.assertRaises(ValueError):
            acesso.manter(self.db, gestor, 11, "remover", "admin")
        with self.assertRaises(ValueError):
            acesso.manter(self.db, gestor, 11, "senha", "admin", "operador", self.senha)
        acesso.manter(self.db, gestor, 11, "criar", "apoio", "gestor", self.senha)
        apoio = acesso.autenticar(self.db, "apoio", self.senha, 11)
        acesso.manter(self.db, gestor, 11, "suspender", "apoio")
        with self.assertRaises(PermissionError):
            acesso.manter(self.db, gestor, 11, "suspender", "admin")
        acesso.manter(self.db, gestor, 12, "reativar", "apoio")
        with self.assertRaises(PermissionError):
            acesso.exigir(self.db, apoio, 12, "ler")
        acesso.autenticar(self.db, "apoio", self.senha, 12)

    def test_troca_propria_em_outro_processo(self):
        gestor = self.ativar()
        acesso.manter(self.db, gestor, 10, "criar", "teste", "operador", self.senha)
        oper = acesso.autenticar(self.db, "teste", self.senha, 10)
        self.db.commit()
        pasta = str(self.arquivo.parent)
        ambiente = {k: pasta for k in ("TMP", "TEMP", "TMPDIR", "HOME", "USERPROFILE")}
        if "SystemRoot" in os.environ:
            ambiente["SystemRoot"] = os.environ["SystemRoot"]
        codigo = """
import sqlite3, sys
from secrets import token_urlsafe
sys.path.insert(0, sys.argv[1])
from packages.security import acesso
with sqlite3.connect('indice.sqlite') as db:
    db.execute('BEGIN IMMEDIATE')
    operador = acesso.autenticar(db, 'teste', sys.stdin.buffer.read().decode(), 11)
    acesso.manter(db, operador, 11, 'senha', 'teste', senha=token_urlsafe(24))
"""
        subprocess.run([sys.executable, "-I", "-B", "-S", "-c", codigo, str(Path(__file__).resolve().parents[1])],
                       env=ambiente, cwd=pasta, input=self.senha.encode(), check=True, timeout=30, capture_output=True)
        with self.assertRaises(PermissionError):
            acesso.exigir(self.db, oper, 12, "operar")
        with self.assertRaises(PermissionError):
            acesso.autenticar(self.db, "teste", self.senha, 12)
        acesso.exigir(self.db, gestor, 12, "administrar")

    def test_rejeita_estrutura_ou_estado_incoerente(self):
        self.ativar()
        self.db.commit()
        for sql in ("UPDATE projeto SET versao=1", "UPDATE projeto SET versao=3", "DROP TABLE operadores",
                    "UPDATE operadores SET nome='?'", "UPDATE operadores SET ativo=0",
                    "UPDATE operadores SET falhas=1,bloqueio=10", "INSERT INTO projeto SELECT * FROM projeto"):
            with self.subTest(sql=sql):
                self.db.execute("BEGIN IMMEDIATE")
                self.db.execute(sql)
                with self.assertRaises(ValueError):
                    acesso.conferir(self.db)
                self.db.rollback()
        self.assertEqual(acesso.conferir(self.db), 2)


class TestSessaoConcorrente(unittest.TestCase):
    def test_entrada_e_saida_recusadas_sem_perder_sessao_durante_coleta(self):
        from wolf_engine import WorkerBusy
        from packages.orchestration.fila import Fila

        pasta = self.enterContext(TemporaryDirectory())
        fila = Fila(pasta, "org", "alpha", relogio=lambda: 1000)
        s = fila.nova("m", fonte="nenhuma")
        s = fila.agir("m", "autorizar", s["pedido"])
        senha = token_urlsafe(20)
        fila.proteger("admin", token_urlsafe(20))
        fila.operador("criar", "op", papel="operador", senha=senha)
        fila.entrar("op", senha)
        identidade = fila.identidade()
        ocupadas = []

        def disputar():
            for nome, acao in (("entrar", lambda: fila.entrar("op", senha)), ("sair", fila.sair)):
                try:
                    acao()
                except WorkerBusy:
                    ocupadas.append(nome)

        def corte(fase, *_):
            if fase == "after_commit" and not ocupadas:
                concorrente = Thread(target=disputar)
                concorrente.start()
                concorrente.join(timeout=5)
                self.assertFalse(concorrente.is_alive())

        s = fila.agir("m", "avancar", s["pedido"], corte=corte)
        self.assertEqual(ocupadas, ["entrar", "sair"])
        self.assertEqual(fila.identidade(), identidade)
        self.assertEqual(s["acoes"], ["avancar", "pausar"])
        self.assertEqual(s["trilha"][-1]["usuario"], "op")


if __name__ == "__main__":
    unittest.main()
