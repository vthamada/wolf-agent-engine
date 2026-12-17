"""Confere a distribuição do laboratório sem abrir a janela, executar o Docker ou baixar pacotes."""

from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from ensaios import empacotar_laboratorio as kit
from scripts.empacotar import MODULOS


class KitLaboratorioTest(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory(prefix="wolf-kit-"))).resolve()
        self.alvo = self.pasta / "laboratorio.zip"

    def test_arquivos_e_resumos_reproduziveis_sem_download(self):
        outro = self.pasta / "segunda copia.zip"
        with (patch("subprocess.Popen", side_effect=AssertionError),
              patch("socket.socket.connect", side_effect=AssertionError)):
            kit.criar(self.alvo)
            kit.criar(outro)
        self.assertEqual(self.alvo.read_bytes(), outro.read_bytes())
        arquivos = {
            *MODULOS, "scripts/empacotar.py", "LICENSE", "NOTICE", "MARCA.md", "TERCEIROS.md",
            "ensaios/hermes_001/ambiente.py", "ensaios/hermes_001/preparar.py",
            "ensaios/hermes_acp/cliente.py", "ensaios/hermes_acp/servidor.py", "ensaios/hermes_acp/central.py",
            "ensaios/hermes_acp/prova.py", "ensaios/hermes_acp/ponte.py",
            "fixtures/catalogo-exemplo.csv", "fixtures/catalogo-revisao.csv", "fixtures/catalogo-base.csv",
        }
        with ZipFile(self.alvo) as pacote:
            self.assertIsNone(pacote.testzip())
            itens = arquivos | {"Abrir laboratorio.cmd", "LEIA-ME.txt"}
            self.assertCountEqual(pacote.namelist(), itens | {"SHA256SUMS.txt"})
            entrada = "fixtures/estudo-001.json"
            original = json.loads((kit.ROOT / entrada).read_bytes())
            del original["expected"], original["permanent_fault_case"]["expected"]
            self.assertEqual(json.loads(pacote.read(entrada)), original)
            self.assertNotIn("ensaios/hermes_001/comparar.py", pacote.namelist())
            for nome in arquivos - {entrada}:
                self.assertEqual(pacote.read(nome), (kit.ROOT / nome).read_bytes())
            self.assertEqual(pacote.read("LEIA-ME.txt"), (kit.ROOT / "docs/guia-laboratorio.md").read_bytes())
            resumos = pacote.read("SHA256SUMS.txt").decode("ascii").splitlines()
            self.assertCountEqual(resumos, [f"{sha256(pacote.read(n)).hexdigest()}  {n}" for n in itens])

    def test_download_so_com_confirmacao_explicita(self):
        kit.criar(self.alvo)
        with ZipFile(self.alvo) as pacote:
            linhas = pacote.read("Abrir laboratorio.cmd").decode("ascii").split("\r\n")
        pergunta = next(i for i, s in enumerate(linhas) if "choice.exe" in s)
        self.assertIn("/C SN", linhas[pergunta])
        self.assertNotIn("/T", linhas[pergunta])
        for palavra in ("Hermes", "publico", "wheels", "imagem oficial do Python", "fixada", "descartados ao fechar"):
            self.assertIn(palavra, " ".join(linhas[:pergunta]))
        self.assertFalse(any("python " in s or "--obter" in s for s in linhas[:pergunta]))
        self.assertEqual(linhas[pergunta + 1:], [
            "if errorlevel 3 exit /b 1", "if errorlevel 2 exit /b 0", "if not errorlevel 1 exit /b 1",
            r'python -I -B -S "%~dp0ensaios\hermes_acp\central.py" --obter --janela', "if errorlevel 1 pause", "",
        ])

    def test_recusa_sobrescrita_extensao_invalida_e_origem_incompleta(self):
        self.alvo.write_bytes(b"preservar")
        with self.assertRaises(FileExistsError):
            kit.criar(self.alvo)
        self.assertEqual(self.alvo.read_bytes(), b"preservar")
        with self.assertRaises(ValueError):
            kit.criar(self.alvo.with_suffix(".cmd"))
        outro = self.pasta / "incompleto.zip"
        with patch.object(kit, "ROOT", self.pasta), self.assertRaises(FileNotFoundError):
            kit.criar(outro)
        self.assertFalse(outro.exists())

    def test_comando_e_ajuda_fora_do_checkout(self):
        env = {"HOME": str(self.pasta), "USERPROFILE": str(self.pasta), "PATH": ""}
        if os.name == "nt":
            env["SystemRoot"] = os.environ["SystemRoot"]

        def executar(*args):
            p = subprocess.run([sys.executable, "-I", "-B", "-S", *args], cwd=self.pasta, env=env,
                               capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
            self.assertEqual(p.returncode, 0, p.stderr)
            return p.stdout

        resumo = executar(kit.ROOT / "ensaios/empacotar_laboratorio.py", self.alvo)
        self.assertEqual(resumo.strip().decode("ascii"), sha256(self.alvo.read_bytes()).hexdigest())
        destino = self.pasta / "kit extraido"
        with ZipFile(self.alvo) as pacote:
            pacote.extractall(destino)
        ajuda = executar(destino / "ensaios/hermes_acp/central.py", "--help")
        self.assertIn(b"--obter", ajuda)
        self.assertIn(b"--janela", ajuda)
        executar("-c", "import sys\nsys.path.insert(0, sys.argv[1])\n"
                 "from ensaios.hermes_acp import ponte\nfrom packages.orchestration.fila import Fila", destino)
