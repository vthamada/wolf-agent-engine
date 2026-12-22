"""Contratos de transferência, despacho e integridade dos pacotes."""
import ast
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from packages.core.estado import exigir_copia_em_memoria
from packages.memory import inventario
from packages.providers import transporte
from scripts.desktop import preparar_distribuicao as dist
from scripts.desktop.comum import APLICATIVO, manifesto

ROOT = Path(__file__).resolve().parents[1]


class Contratos(TestCase):
    def test_limites(self):
        for caminho in ("security/cofre", "security/custodia", "orchestration/despacho"):
            codigo = (ROOT / "packages" / (caminho + ".py")).read_text("utf8")
            for no in ast.walk(ast.parse(codigo)):
                if isinstance(no, ast.ImportFrom):
                    self.assertFalse(any(n.name.startswith("_") for n in no.names), caminho)
                if isinstance(no, ast.Attribute) and no.attr.startswith("_"):
                    self.assertEqual(ast.unparse(no.value), "self", caminho)
            if caminho.endswith("despacho"):
                for detalhe in ("SELECT ", "UPDATE ", "responder_chatgpt", "claude.", "protecao_local"):
                    self.assertNotIn(detalhe, codigo)

    def test_isolamento(self):
        with TemporaryDirectory() as tmp, closing(sqlite3.connect(":memory:")) as db:
            db.execute("PRAGMA temp_store=MEMORY")
            db.execute("PRAGMA quick_check").fetchall()
            exigir_copia_em_memoria(db)
            db.execute("ATTACH ':memory:' AS outro")
            with self.assertRaises(ValueError):
                exigir_copia_em_memoria(db)
            with closing(sqlite3.connect(Path(tmp) / "ativo.sqlite")) as ativo:
                ativo.execute("PRAGMA temp_store=MEMORY")
                with self.assertRaises(ValueError):
                    exigir_copia_em_memoria(ativo)

    def test_rejeita_caminhos_antes_de_abrir_bancos(self):
        with patch("sqlite3.connect", side_effect=AssertionError):
            for nomes in (set(), {"indice.sqlite", "../indice.sqlite"}, {"indice.sqlite", "segredos.sqlite"}):
                with self.assertRaises(ValueError):
                    inventario.validar_projeto(ROOT, ("org", "p"), nomes)

    def test_transporte_nao_troca_de_cliente(self):
        recibo = dict(estado="enviada", modalidade="assinatura", provedor="codex", modelo="modelo")
        with patch.object(transporte.assinaturas, "responder_chatgpt", side_effect=TimeoutError) as codex, \
             patch.object(transporte.claude, "responder", side_effect=AssertionError):
            for campo in (dict(estado="reservada"), dict(provedor="outro"), dict(modalidade="api")):
                with self.assertRaises(ValueError):
                    transporte.enviar_assinatura(recibo | campo, "teste", conferir=lambda _: None)
            codex.assert_not_called()
            with self.assertRaises(TimeoutError):
                transporte.enviar_assinatura(recibo, "teste", conferir=lambda _: None)
            codex.assert_called_once()


class Distribuicao(TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.win, self.linux, self.fontes = dist.nomes("056")
        self.zip(self.win, {"programa/" + APLICATIVO: b"app", "Instalar.cmd": b"original"})
        self.zip(self.linux, {APLICATIVO: b"app"})
        self.zip(self.fontes, {"app.py": b"codigo"}, "SHA256SUMS")
        self.recalcular()

    def zip(self, nome, dados, lista="SHA256SUMS.txt"):
        with ZipFile(self.pasta / nome, "w") as z:
            for n, b in dados.items():
                z.writestr(n, b)
            z.writestr(lista, manifesto(dados))

    def recalcular(self):
        (self.pasta / dist.META).write_bytes(dist.manifesto(self.pasta, "056", "1"*40))
        dados = dist.somas(self.pasta, "056")
        (self.pasta / dist.SUMS).write_bytes(dados)
        self.soma = sha256(dados).hexdigest()

    def test_alteracao_do_iniciador_e_da_lista(self):
        dist.verificar(self.pasta, "056", self.soma)
        confiavel = self.soma
        self.zip(self.win, {"programa/" + APLICATIVO: b"app", "Instalar.cmd": b"mudou"})
        self.recalcular()
        with self.assertRaises(ValueError):
            dist.verificar(self.pasta, "056", confiavel)

    def test_aplicacao_diferente_e_extra(self):
        (self.pasta / "perfil.sqlite").touch()
        with self.assertRaises(ValueError):
            dist.verificar(self.pasta, "056", self.soma)
        (self.pasta / "perfil.sqlite").unlink()
        self.zip(self.linux, {APLICATIVO: b"outra"})
        self.recalcular()
        with self.assertRaises(ValueError):
            dist.verificar(self.pasta, "056", self.soma)

    def test_versao_nao_escolhe_caminho(self):
        for valor in ("../056", "056/arquivo", "056.0.1", "056\n"):
            with self.assertRaises(ValueError):
                dist.nomes(valor)
