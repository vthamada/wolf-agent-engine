"""Verifica a interface de supervisão e a entrega sem serviços de rede."""

from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

CLI = Path(__file__).resolve().parents[1] / "ensaios" / "sistema.py"


class Estrutura(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.ids = []
        self.destinos = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        for k, v in attrs:
            if k == "id":
                self.ids.append(v)
            if k == "for":
                self.destinos.append(v)
            if k in ("src", "href", "action"):
                raise AssertionError("recurso externo no relatório")


class SistemaTest(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory(prefix="wolf-interface-")))

    def rodar(self, *args, codigo=0, entrada=""):
        p = subprocess.run([sys.executable, "-I", "-B", "-S", str(CLI), *args],
                           cwd=self.raiz, input=entrada.encode(), capture_output=True, timeout=40)
        self.assertEqual(p.returncode, codigo, p.stderr)
        return p.stdout

    def test_supervisao_e_resultado(self):
        s = json.loads(self.rodar("--adaptador", "eventos", "--fonte", "permanente", "--modo", "delegado",
                                  "--alternativa", "direto", "--falha", "timeout", "--omitir", "i05"))
        self.assertEqual((s["estado"], s["coleta"], s["chamadas"]), ("concluida", "partial", 2))
        self.assertEqual((len(s["propostas"]), s["repetidos"], s["omitidos"]), (4, 12, ["i05"]))
        pendente = json.loads(self.rodar("--modo", "central", "--falha", "quota", codigo=3))
        self.assertEqual((pendente["estado"], pendente["propostas"]), ("revisao", []))
        saida = self.rodar("--interativo", entrada="autorizar\navancar\npausar\nretomar\ncancelar\n", codigo=3)
        self.assertIn(b'"estado": "cancelada"', saida)
        self.assertIn(b'"leituras": 5', saida)
        self.assertFalse(list(self.raiz.iterdir()))

    def test_relatorio_sem_recursos_remotos_ou_sobrescrita(self):
        arquivo = self.raiz / "painel.html"
        self.rodar("--painel", str(arquivo))
        html = arquivo.read_text(encoding="utf-8")
        parser = Estrutura()
        parser.feed(html)
        self.assertEqual(parser.tags.count("article"), 4)
        self.assertEqual(parser.tags.count("details"), 4)
        self.assertNotIn("script", parser.tags)
        self.assertEqual(len(parser.ids), len(set(parser.ids)))
        self.assertEqual(len(parser.destinos), 4)
        self.assertTrue(set(parser.destinos) <= set(parser.ids))
        for termo in ("Concluída", "Resposta tardia descartada", "Coleta parcial", "Cota esgotada", "Projeto beta"):
            self.assertIn(termo, html)
        self.rodar("--painel", str(arquivo), codigo=1)
        self.assertEqual(arquivo.read_text(encoding="utf-8"), html)
