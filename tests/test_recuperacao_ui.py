"""A interface usa dados de treino e estações temporárias sob controle do teste."""
from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch
import sys

from packages.orchestration.fila import Fila
from packages.memory import recuperacao as rec
from apps.studio.recuperacao_ui import executar


@skipUnless(sys.platform == "win32", "Requer Windows com DPAPI e CNG.")
class ProvasUI(TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.chave = token_urlsafe(24)
        self.gestor = self.projeto("origem")

    def projeto(self, local, empresa="empresa"):
        f = Fila(self.pasta / local, empresa, "alpha")
        f.proteger("gestor", self.chave)
        return f

    def test_permissoes_escopo_pedido(self):
        aberta = Fila(self.pasta / "publica", "empresa", "alpha")
        with self.assertRaises(PermissionError):
            executar(aberta, dict(acao="estado"))
        self.gestor.operador("criar", "ana", "operador", self.chave)
        f = Fila(self.pasta / "origem", "empresa", "alpha", existente=True)
        f.entrar("ana", self.chave)
        self.assertEqual(executar(f, dict(acao="estado"))["versao"], 0)
        for pedido in [dict(acao="preparar", versao=0), dict(acao="baixar", versao=0)]:
            with self.assertRaises(PermissionError):
                executar(f, pedido)
        for pedido in [dict(acao="preparar", versao=True), dict(acao="preparar", versao=0, pasta="../"),
                       dict(acao="preparar", versao=0, dias=9), dict(acao="retomar", versao=0, dias=7),
                       dict(acao="exportar", versao=0, senha=self.chave, confirmacao=self.chave, dias=2),
                       dict(acao="estado", usuario="ana"), dict(acao="ignorar"),
                       dict(acao="exportar", versao=0, senha=self.chave, confirmacao="outra"),
                       dict(acao="exportar", versao=0, senha="ç"*130, confirmacao="ç"*130)]:
            with self.assertRaises(ValueError):
                executar(self.gestor, pedido)
        self.gestor.operador("suspender", "ana")
        with self.assertRaises(PermissionError):
            executar(f, dict(acao="estado"))
        self.assertTrue(any(e["acao"] == "recuperacao_preparar" and e["resultado"] == "negada"
                            for e in self.gestor.auditoria()))

    def test_corte_reabertura_e_versao(self):
        d = executar(self.gestor, dict(acao="preparar", versao=0, dias=3))
        self.assertEqual(d["reinicio"]["chamadas"], 1)
        self.assertGreater(d["reinicio"]["validade"]-d["reinicio"]["verificar_apos"], 2*86400)
        self.assertEqual(d["reinicio"]["janela"], "aguarda_prazo")
        self.assertNotIn("pasta", d)
        f = Fila(self.pasta / "origem", "empresa", "alpha", existente=True)
        f.entrar("gestor", self.chave)
        self.assertEqual(executar(f, dict(acao="estado")), d)
        for acao, versao in [("preparar", 0), ("preparar", 1), ("retomar", 1)]:
            with self.assertRaises(ValueError):
                executar(f, dict(acao=acao, versao=versao))
        with patch.object(rec.time, "time", return_value=d["reinicio"]["verificar_apos"]+20), \
             patch.object(rec, "_uptime", return_value=10):
            self.assertEqual(executar(f, dict(acao="estado"))["reinicio"]["janela"], "pode_verificar")
            fim = executar(f, dict(acao="retomar", versao=1))
            self.assertEqual(fim["reinicio"]["chamadas"], 9)
            self.assertEqual(fim["reinicio"]["resultado"], 14)
            self.assertEqual(executar(f, dict(acao="estado")), fim)
            with self.assertRaises(ValueError):
                executar(f, dict(acao="retomar", versao=2))

    def test_transferencia_protegida(self):
        senha = token_urlsafe(22)
        d = executar(self.gestor, dict(acao="exportar", versao=0, senha=senha, confirmacao=senha))
        self.assertNotIn("pacote", d)
        self.assertNotIn(senha, json.dumps(d))
        pacote = executar(self.gestor, dict(acao="baixar", versao=1))["pacote"]
        self.assertEqual(sha256(b64decode(pacote)).hexdigest(), d["exportacao"]["sha256"])
        with self.assertRaises(ValueError):
            executar(self.gestor, dict(acao="exportar", versao=1, senha=senha, confirmacao=senha))
        pedido = dict(acao="restaurar", versao=0, senha=senha, pacote=pacote, sha256=d["exportacao"]["sha256"])
        destino = self.projeto("destino")
        for alt in [dict(sha256="0"*64), dict(pacote=""), dict(senha=token_urlsafe(22)), {}]:
            with self.assertRaises(ValueError):
                executar(destino, pedido | alt)
        outra = self.projeto("destino", "outra")
        with patch.object(rec, "restaurar", side_effect=AssertionError), self.assertRaises(ValueError):
            executar(outra, pedido)
        abrir = rec.protecao_local.abrir
        def simular(blob, contexto):
            if contexto == rec.estacao.CONTEXTO and abrir(blob, contexto) != b"destino":
                raise ValueError()
            return abrir(blob, contexto)
        with patch.object(rec.estacao, "identidade", return_value="a"*64), patch.object(rec.protecao_local, "abrir", simular):
            r = executar(destino, pedido)
            self.assertTrue(r["restauracao"]["nova_chamada_negada"])
            self.assertTrue(r["restauracao"]["credencial_antiga_recusada"])
            self.assertEqual(r["restauracao"]["confirmacoes_perdidas"], 0)
            with self.assertRaises(ValueError):
                executar(destino, dict(pedido, versao=1))
        self.assertEqual(executar(destino, dict(acao="estado")), r)
        self.assertFalse(executar(outra, dict(acao="estado"))["restauracao"])
        with patch.object(rec.time, "time", return_value=d["exportacao"]["validade"]):
            self.assertEqual(executar(self.gestor, dict(acao="estado"))["exportacao"]["estado"], "expirada")
            with self.assertRaises(ValueError):
                executar(self.gestor, dict(acao="baixar", versao=1))
        for arq in self.pasta.rglob("*.sqlite"):
            self.assertNotIn(senha.encode(), arq.read_bytes())
