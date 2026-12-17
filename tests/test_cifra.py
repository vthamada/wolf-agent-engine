"""Vetores públicos NIST e dados efêmeros. O teste não abre arquivos de usuário."""

import ctypes as c
from hashlib import pbkdf2_hmac, sha256
from secrets import token_bytes, token_hex, token_urlsafe
import sys
import unittest
from unittest.mock import patch

from packages.security import cifra


class FalhaFechadaTest(unittest.TestCase):
    def test_plataforma_sem_cng(self):
        senha = token_urlsafe(24)
        with patch.object(cifra.sys, "platform", "sem-cng"):
            self.assertFalse(cifra.disponivel())
            with self.assertRaises(RuntimeError):
                cifra.cifrar(token_bytes(23), senha)
            formato = cifra._CABECALHO.pack(cifra._VERSAO, 600_000, token_bytes(16), token_bytes(12), 0)
            with self.assertRaises(RuntimeError):
                cifra.decifrar(formato + token_bytes(16), senha)

    def test_recusa_formato_antes_de_derivar(self):
        senha = token_urlsafe(24)
        with patch.object(cifra, "_derivar") as derivar:
            for dados in (None, "", bytearray(64), b"", token_bytes(59), token_bytes(60)):
                with self.assertRaises(ValueError):
                    cifra.decifrar(dados, senha)
            derivar.assert_not_called()


@unittest.skipUnless(sys.platform == "win32", "requer Windows CNG")
class CifraWindowsTest(unittest.TestCase):
    def test_nist_gcm_aes256_exemplos_1_e_5(self):
        # Entradas públicas de teste do NIST, AES_GCM.pdf, páginas 21–22 e 27–28.
        # Somente a primitiva recebe o vetor. A API pública gera sal e nonce novos.
        dll = cifra._biblioteca()
        h = bytes.fromhex
        chave = c.create_string_buffer(h("feffe9928665731c6d6a8f9467308308") * 2, 32)
        nonce = h("cafebabefacedbaddecaf888")
        vetores = [
            (b"", b"", b"", h("fd2caa16a5832e76aa132c1453eeda7e")),
            (h("3ad77bb40d7a3660a89ecaf32466ef97f5d3d585"),
             h("d9313225f88406e5a55909c5aff5269a86a7a9531534f7da2e4c303d8a318a72"
               "1c3c0c95956809532fcf0e2449a6b525b16aedf5aa0de657ba637b39"),
             h("522dc1f099567d07f47f37a32a84427d643a8cdcbfe5c0c97598a2bd2555d1aa"
               "8cb08e48590dbb3da7b08b1056828838c5f61e6393ba7a0abcc9f662"),
             h("e097195f4532da895fb917a5a55c6aa0")),
        ]
        for aad, claro, conteudo, tag in vetores:
            self.assertTrue(cifra._gcm(dll, chave, nonce, aad, claro) == (conteudo, tag))
            self.assertTrue(cifra._gcm(dll, chave, nonce, aad, conteudo, tag)[0] == claro)
            with self.assertRaises(ValueError):
                cifra._gcm(dll, chave, nonce, aad + bytes(1), conteudo, tag)

    def test_derivacao_independente_e_limpeza_da_chave(self):
        senha = token_urlsafe(20) + "ç\0漢"
        sal = token_bytes(16)
        with cifra._derivar(cifra._biblioteca(), senha, sal) as chave:
            self.assertTrue(chave.raw == pbkdf2_hmac("sha256", senha.encode("utf-8"), sal, 600_000, 32))
        self.assertTrue(chave.raw == bytes(32))

    def test_sorteio_por_copia_e_reabertura(self):
        self.assertTrue(cifra.disponivel())
        senha = token_urlsafe(24)
        for claro in (b"", token_bytes(31), token_bytes(4096)):
            a, b = cifra.cifrar(claro, senha), cifra.cifrar(claro, senha)
            self.assertEqual(len(a), len(claro) + 60)
            self.assertTrue(a[12:28] != b[12:28] and a[28:40] != b[28:40])
            self.assertTrue(cifra.decifrar(a, senha) == claro == cifra.decifrar(b, senha))

    def test_senha_incorreta_e_adulteracao(self):
        senha = token_urlsafe(24)
        pacote = cifra.cifrar(token_bytes(31), senha)
        with self.assertRaises(ValueError) as erro:
            cifra.decifrar(pacote, token_urlsafe(24))
        # Assinatura de formato, versão, iterações, sal, nonce, tamanho, corpo e tag.
        for indice in (0, 7, 8, 12, 28, 40, 44, len(pacote) - 1):
            alterado = bytearray(pacote)
            alterado[indice] ^= 1
            with self.assertRaises(ValueError) as outro:
                cifra.decifrar(bytes(alterado), senha)
            self.assertEqual(str(outro.exception), str(erro.exception))
        for dados in (pacote[:-1], pacote + b"."):
            with self.assertRaises(ValueError):
                cifra.decifrar(dados, senha)

    def test_senha_em_caracteres_e_bytes(self):
        for senha in (None, token_bytes(20), token_hex(7), token_hex(128) + "a",
                      token_hex(127) + "漢", token_hex(8) + "\ud800"):
            with self.assertRaises(ValueError):
                cifra.cifrar(b"", senha)
        for senha in (token_hex(8)[:15], token_hex(127) + "á"):
            self.assertTrue(cifra.decifrar(cifra.cifrar(b"", senha), senha) == b"")

    def test_limite_real_da_copia(self):
        senha = token_urlsafe(24)
        claro = token_bytes(64 * 1024 * 1024)
        with self.assertRaises(ValueError):
            cifra.cifrar(claro + b".", senha)
        resumo = sha256(claro).digest()
        pacote = cifra.cifrar(claro, senha)
        del claro
        self.assertEqual(len(pacote), cifra.MAX_CIFRADO)
        with self.assertRaises(ValueError):
            cifra.decifrar(pacote + b".", senha)
        self.assertTrue(sha256(cifra.decifrar(pacote, senha)).digest() == resumo)

    def test_falha_da_fonte_aleatoria_ou_da_biblioteca(self):
        senha = token_urlsafe(24)
        for modulo, nome in ((cifra.os, "urandom"), (cifra.c, "WinDLL")):
            with patch.object(modulo, nome, side_effect=OSError("falha-sintetica")):
                self.assertFalse(cifra.disponivel())
                with self.assertRaises(RuntimeError) as erro:
                    cifra.cifrar(b"", senha)
                self.assertNotIn("falha-sintetica", str(erro.exception))
        with patch.object(cifra.os, "urandom", return_value=b""):
            self.assertFalse(cifra.disponivel())
            with self.assertRaises(RuntimeError):
                cifra.cifrar(b"", senha)
