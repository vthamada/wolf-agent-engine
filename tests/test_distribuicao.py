"""Fluxos pela distribuição, inclusive em pasta sem o checkout."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from scripts.empacotar import criar


class DistribuicaoTest(unittest.TestCase):
    def test_pacote_reproduzivel_sem_estado_e_copia_da_fila(self):
        tmp = Path(self.enterContext(TemporaryDirectory(prefix="wolf-distribuicao-")))
        zip1 = tmp / "kit.zip"
        zip2 = tmp / "outro.zip"
        criar(zip1)
        criar(zip2)
        self.assertEqual(zip1.read_bytes(), zip2.read_bytes())
        with self.assertRaises(FileExistsError):
            criar(zip1)
        with ZipFile(zip1) as pacote:
            self.assertIsNone(pacote.testzip())
            self.assertEqual(set(pacote.namelist()), {"WOLF.pyzw", "Iniciar WOLF.cmd", "LEIA-ME.txt", "catalogo-base.csv",
                                                      "catalogo-exemplo.csv", "catalogo-revisao.csv", "SHA256SUMS.txt"})
            for linha in pacote.read("SHA256SUMS.txt").decode().splitlines():
                esperado, nome = linha.split("  ")
                self.assertEqual(sha256(pacote.read(nome)).hexdigest(), esperado)
            with ZipFile(BytesIO(pacote.read("WOLF.pyzw"))) as app:
                self.assertTrue(all(nome.endswith(".py") or nome == "fixtures/estudo-001.json"
                                    for nome in app.namelist()))
                self.assertIsNone(app.testzip())
                dados = app.read("fixtures/estudo-001.json")
                self.assertNotIn(b'"expected"', dados)
                self.assertEqual(json.loads(dados)["allowed_tools"], ["read_item"])
            for nome in ("WOLF.pyzw", "catalogo-exemplo.csv", "catalogo-revisao.csv"):
                (tmp / nome).write_bytes(pacote.read(nome))

        def chamar(*args, pasta="fila"):
            p = subprocess.run([sys.executable, "-I", "-B", "-S", "WOLF.pyzw", "--pasta", pasta, *args],
                               cwd=tmp, capture_output=True, timeout=30)
            self.assertEqual(p.returncode, 0, p.stderr)
            return json.loads(p.stdout)

        chamar("nova", "exemplo", "--fonte", "nenhuma")
        for lote in ("exemplo", "revisao"):
            s = chamar("importar", "csv-" + lote, "catalogo-" + lote + ".csv")
            for acao in ("autorizar", "processar", "aprovar"):
                cmd = ("processar", s["codigo"]) if acao == "processar" else ("agir", s["codigo"], acao)
                s = chamar(*cmd, "--pedido", s["pedido"])
            self.assertEqual(s["estado"], "concluida")
        d = chamar("comparar", "csv-exemplo", "csv-revisao")
        self.assertEqual((d["total"], d["iguais"]), (11, 4))
        par = ("analise", "csv-exemplo", "csv-revisao")
        s = chamar(*par, "criar", "--integridade", "processo", "cadastro", "--variacao", "local", "limiar")
        s = chamar(*par, "passo", "--pedido", s["pedido"])
        self.assertEqual(s["pareceres"], 1)
        self.assertEqual(chamar("copiar", "copia")["missoes"], 3)
        self.assertEqual(chamar("restaurar", "copia", pasta="nova")["missoes"], 3)
        self.assertEqual(chamar("comparar", "csv-exemplo", "csv-revisao", pasta="nova"), d)
        self.assertEqual(chamar("ver", "csv-revisao", pasta="nova")["leituras"], 10)
        self.assertEqual(chamar(*par, pasta="nova"), s)
        self.assertEqual(chamar("revisoes", pasta="nova")[0]["pedido"], s["pedido"])
        s = chamar(*par, "processar", "--pedido", s["pedido"], pasta="nova")
        self.assertEqual((s["estado"], s["pareceres"], s["leituras"]), ("revisao", 2, 0))
        s = chamar(*par, "incluir", "--item", "SKU-006", "--pedido", s["pedido"], pasta="nova")
        self.assertEqual(s["inclusoes"], 1)
        s = chamar(*par, "retirar", "--item", "SKU-006", "--pedido", s["pedido"], pasta="nova")
        s = chamar(*par, "aprovar", "--pedido", s["pedido"], pasta="nova")
        recibo = chamar(*par, "exportar", "--pedido", s["pedido"], "--destino", "parecer.csv", pasta="nova")
        self.assertEqual(recibo, dict(exportados=5, rodada=1))
        self.assertEqual(len((tmp / "parecer.csv").read_text(encoding="utf-8-sig").splitlines()), 6)
        self.assertEqual(chamar(*par)["pareceres"], 1)
