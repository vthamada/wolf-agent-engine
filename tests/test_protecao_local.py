"""Provas locais com conteúdo fictício e sem clientes de IA."""

import sys
from unittest import TestCase, skipUnless
from unittest.mock import patch

from packages.security import protecao_local as protecao


_CANAL = b"projeto-A/grupo-1/agente-2/etapa-3"
_TEXTO = "Conferência sintética de livros 📚\0Saldo 14".encode()


class ProtecaoLocalTest(TestCase):
    @skipUnless(sys.platform == "win32", "DPAPI do Windows")
    def test_unicode_nulos_e_bytes(self):
        for dados in (_TEXTO, b"", bytes(range(256)) * 64):
            envelope = protecao.selar(dados, _CANAL)
            if dados:
                self.assertNotIn(dados, envelope)
            self.assertEqual(protecao.abrir(envelope, _CANAL), dados)

    @skipUnless(sys.platform == "win32", "DPAPI do Windows")
    def test_troca_de_contexto_e_corrupcao(self):
        envelope = protecao.selar(_TEXTO, _CANAL)
        with self.assertRaises(ValueError):
            protecao.abrir(envelope, _CANAL + b"-outro")
        adulterado = envelope[:-1] + bytes([envelope[-1] ^ 1])
        for dados in (adulterado, envelope[:-1], envelope + b"x", _TEXTO):
            with self.assertRaises(ValueError):
                protecao.abrir(dados, _CANAL)

    def test_contexto_obrigatorio(self):
        for funcao in (protecao.abrir, protecao.selar):
            for contexto in (None, "", "canal", b""):
                with self.assertRaises(ValueError):
                    funcao(_TEXTO, contexto)

    def test_sem_fallback_em_claro(self):
        with patch.object(protecao.sys, "platform", "indisponivel"):
            with self.assertRaises(RuntimeError):
                protecao.selar(_TEXTO, _CANAL)

    def test_recusa_claro_corrompido_apos_abertura(self):
        with patch.object(protecao, "_dpapi", return_value=_TEXTO):
            envelope = protecao.selar(_TEXTO, _CANAL)
            with self.assertRaises(ValueError):
                protecao.abrir(envelope, _CANAL)
