"""Leitor nativo descartável. Os testes não enumeram janelas de outros aplicativos."""
from concurrent.futures import ThreadPoolExecutor
import ctypes as c
from ctypes import wintypes as w
import sys
from threading import Event
from time import monotonic
import unittest
from unittest.mock import patch

from packages.computer import controle052 as mod

A, B = "a" * 32, "b" * 32
ESTADO = {"acao": "estado"}
ABRIR = dict(acao="abrir", confirmar=True, texto="\U0001f4d6" * 900 + "Capítulo\nTeste <texto>")


def pedido(painel, acao):
    return dict(acao=acao, confirmar=True, sessao=painel["sessao"], versao=painel["versao"])


class Contrato(unittest.TestCase):
    def test_apenas_texto_confirmado(self):
        c = mod.Controle()
        with patch.object(mod, "_iniciar") as inicio:
            for d in [None, {}, dict(ABRIR, confirmar=1), dict(ABRIR, alvo=123),
                      dict(ABRIR, comando=""), dict(ABRIR, texto=100), dict(ABRIR, texto=" "),
                      dict(ABRIR, texto="\0"), dict(ABRIR, texto="x" * 12001)]:
                self.assertRaises(ValueError, c.executar, d, A)
            self.assertRaises(ValueError, c.executar, ABRIR, "")
            c.fechar()
            self.assertRaises(ValueError, c.executar, ABRIR, B)
            inicio.assert_not_called()

    def test_preserva_quebras_e_limite(self):
        for texto in ("x" * 12000, "Texto válido\n" * 550, "\n" * 1000 + "Fim"):
            partes = mod._paginar(texto)
            self.assertEqual("".join(partes), texto)
            self.assertLessEqual(max(map(len, partes)), 900)


@unittest.skipUnless(sys.platform == "win32", "Requer controles Win32")
class Leitor(unittest.TestCase):
    def setUp(self):
        self.c = mod.Controle(_oculto=True)
        self.addCleanup(self.c.fechar)
        self.inicio = self.c.executar(ABRIR, A)

    def estado(self):
        return self.c.executar(ESTADO, A)

    def acao(self, nome):
        return self.c.executar(pedido(self.estado(), nome), A)

    def test_janela_e_fonte(self):
        self.assertEqual(self.inicio["paginas"], 2)
        self.assertNotIn("texto", self.inicio)
        self.assertNotIn("\U0001f4d6", str(self.inicio))
        self.assertRaises(ValueError, self.acao, "anterior")
        self.assertRaises(ValueError, self.acao, "reduzir")
        self.assertEqual(self.acao("proxima")["pagina"], 2)
        self.assertRaises(ValueError, self.acao, "proxima")
        self.assertEqual(self.acao("ampliar")["zoom"], 125)
        self.assertEqual(self.acao("ampliar")["zoom"], 150)
        self.assertRaises(ValueError, self.acao, "ampliar")
        ui = c.WinDLL("user32", winmode=0x800)
        self.assertTrue(mod._pertence(ui, self.c._janela, self.c._proc.pid))
        ui.GetWindowTextW.argtypes = (w.HWND, w.LPWSTR, c.c_int)
        titulo = c.create_unicode_buffer(128)
        ui.GetWindowTextW(self.c._janela, titulo, len(titulo))
        self.assertIn("Página 2 de 2", titulo.value)
        self.assertIn("150%", titulo.value)
        self.assertEqual(self.acao("anterior")["pagina"], 1)
        self.assertEqual(self.acao("reduzir")["zoom"], 125)
        self.assertEqual(self.acao("encerrar")["estado"], "encerrado")

    def test_agente_e_versao(self):
        p = pedido(self.inicio, "proxima")
        self.assertEqual(self.c.executar(ESTADO, B), dict(
            estado="ocupado", pagina=0, paginas=0, sessao="", versao=0, zoom=0))
        self.assertRaises(ValueError, self.c.executar, ABRIR, B)
        self.assertRaises(ValueError, self.c.executar, p, B)
        for d in [dict(p, confirmar=1), dict(p, versao=True), dict(p, alvo=1), dict(p, acao="digitar")]:
            self.assertRaises(ValueError, self.c.executar, d, A)
        self.c.parar()
        self.assertEqual(self.estado()["estado"], "manual")
        self.assertRaises(ValueError, self.acao, "ampliar")
        self.acao("retomar")
        self.assertRaises(ValueError, self.c.executar, p, A)
        self.acao("assumir")
        self.acao("encerrar")
        self.assertNotEqual(self.c.executar(ABRIR, B)["sessao"], p["sessao"])
        self.assertRaises(ValueError, self.c.executar, p, B)

    def test_concorrencia(self):
        p = pedido(self.inicio, "ampliar")
        with ThreadPoolExecutor(8) as pool:
            lotes = [pool.submit(self.c.executar, p, A) for _ in range(32)]
        self.assertEqual(sum(t.exception() is None for t in lotes), 1)
        self.assertEqual(self.estado()["zoom"], 125)

    def test_perda_de_identidade_ou_recibo(self):
        proc = self.c._proc
        with patch.object(mod, "_pertence", return_value=False), patch.object(proc.stdin, "write") as enviar:
            self.assertRaises(ValueError, self.acao, "proxima")
            enviar.assert_not_called()
        self.assertIsNotNone(proc.poll())
        with patch.object(mod, "_recibo", return_value=b"incerto"):
            self.assertRaises(ValueError, self.c.executar, ABRIR, A)
        self.assertEqual(self.estado()["estado"], "encerrado")

    def test_pausa_durante_espera(self):
        envio = Event()
        proc = self.c._proc
        with patch.object(proc.stdin, "write", lambda _: envio.set()), ThreadPoolExecutor(2) as pool:
            tarefa = pool.submit(self.acao, "ampliar")
            self.assertTrue(envio.wait(timeout=2))
            pool.submit(self.c.parar).result(timeout=2)
            self.assertIsInstance(tarefa.exception(timeout=1), ValueError)
        self.assertIsNotNone(proc.poll())

    def test_fechamento_nativo_e_prazo(self):
        ui = c.WinDLL("user32", winmode=0x800)
        ui.PostMessageW.argtypes = (w.HWND, w.UINT, w.WPARAM, w.LPARAM)
        self.assertTrue(mod._pertence(ui, self.c._janela, self.c._proc.pid))
        self.assertTrue(ui.PostMessageW(self.c._janela, 0x10, 0, 0))
        self.assertEqual(self.c._proc.wait(timeout=3), 0)
        self.assertEqual(self.estado()["estado"], "encerrado")
        self.c.executar(ABRIR, A)
        with patch.object(mod, "monotonic", return_value=monotonic() + 601):
            self.assertEqual(self.estado()["estado"], "encerrado")


if __name__ == "__main__":
    unittest.main()
