"""Compatibilidade dos contratos internos compartilhados desde a revisão 055."""
import ast
from contextlib import closing
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from packages.core.caminhos import caminho_local
from packages.core.estado import conectar_estado, trava_rotinas
from packages.core.identidade import chave_registro, validar_identificador
from packages.platforms.windows import isolar_processo


class ContratosCore(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory())).resolve()

    def test_identidade_persistida(self):
        # Vetor da fila 054 com Unicode, zero e ausência.
        esperado = "74c632356937520329877668752dc32ebee56b32a5c4db4eca65f771f607bc86"
        for dados in ({"nome": "ação", "a": [0, None]}, {"a": [0, None], "nome": "ação"}):
            self.assertEqual(chave_registro(dados), esperado)
        self.assertNotEqual(chave_registro([0]), chave_registro([None]))
        for nome in ("a", "projeto-2", "0" * 32):
            self.assertEqual(validar_identificador(nome), nome)
        for nome in ("", "A", "-a", "a/b", "x" * 33, None, 1):
            with self.assertRaises(ValueError):
                validar_identificador(nome)

    def test_caminho_e_arquivos_auxiliares(self):
        banco = self.raiz / "dados.sqlite"
        self.assertEqual(caminho_local(banco), banco)
        for nome in (self.raiz / ".." / "fora", r"\\servidor\pasta\dados"):
            with self.assertRaises(ValueError):
                caminho_local(nome)
        alvo = self.raiz / "alvo"
        alvo.write_bytes(b"original")
        for sufixo in ("-shm", "-wal", "-journal"):
            arquivo = banco.with_name(banco.name + sufixo)
            arquivo.hardlink_to(alvo)
            with self.assertRaises(ValueError):
                conectar_estado(banco)
            self.assertFalse(banco.exists())
            arquivo.unlink()
        self.assertEqual(alvo.read_bytes(), b"original")
        with closing(conectar_estado(banco)) as db:
            self.assertEqual(db.execute("PRAGMA trusted_schema").fetchone(), (0,))

    def test_trava_compartilhada_com_nome_anterior(self):
        with self.assertRaisesRegex(RuntimeError, "corte"):
            with trava_rotinas(self.raiz) as livre:
                self.assertTrue(livre)
                self.assertTrue((self.raiz / "WOLF-rotinas-lock.sqlite").is_file())
                with trava_rotinas(self.raiz) as concorrente:
                    self.assertFalse(concorrente)
                raise RuntimeError("corte")
        with trava_rotinas(self.raiz) as livre:
            self.assertTrue(livre)
        for espera in (-1, True, "1", 2**31):
            with self.assertRaises(ValueError), trava_rotinas(self.raiz, espera=espera):
                self.fail("Espera inválida foi aceita")

    def test_dependencias_dos_contratos(self):
        raiz = Path(__file__).resolve().parents[1]
        for nome in ("core/identidade", "core/caminhos", "core/estado", "platforms/windows"):
            codigo = (raiz / "packages" / (nome + ".py")).read_bytes()
            for no in ast.walk(ast.parse(codigo)):
                if isinstance(no, ast.ImportFrom):
                    self.assertEqual(no.level, 0)
                    modulos = [no.module]
                elif isinstance(no, ast.Import):
                    modulos = [alias.name for alias in no.names]
                else:
                    continue
                for modulo in modulos:
                    self.assertTrue(modulo.split(".")[0] in sys.stdlib_module_names
                                    or modulo == "packages.core.caminhos", (nome, modulo))

    def test_grupo_de_processos(self):
        if sys.platform != "win32":
            with self.assertRaises(ValueError):
                isolar_processo(None)
            return
        with subprocess.Popen([sys.executable, "-IBS", "-c", "import time; time.sleep(30)"]) as filho:
            try:
                fechar = isolar_processo(filho)
                self.assertIsNone(filho.poll())
                fechar()
                filho.wait(timeout=10)
            finally:
                if filho.poll() is None:
                    filho.kill()
