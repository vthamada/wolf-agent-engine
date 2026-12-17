"""Provas sem discos físicos. O teste gráfico usa uma janela Tk oculta quando solicitada."""
from io import BytesIO
import json
import os
import struct
from tempfile import TemporaryFile
import unittest
from unittest.mock import patch, Mock
import zlib

from packages.computer import convidado053 as g


def estado(**extras):
    return dict(dict(app="inicio", nota="Texto apenas em RAM", conta="1+1", resultado="2",
                     titulo="Página", texto="Leitura", agente="a"*32, versao=1), **extras)


def xwd(**alterados):
    campos = [120, 7, 2, 24, 800, 480, 0, 0, 32, 0, 32, 32, 3200, 4,
              0xff0000, 0xff00, 0xff, 8, 256, 256, 800, 480, 0, 0, 0]
    for i, campo in alterados.items():
        campos[int(i)] = campo
    return struct.pack(">25I", *campos) + bytes(20 + 12 * 256) + b"\x12\x34\x56\xff" * (800 * 480)


class Exibicao(unittest.TestCase):
    def test_cores_e_cabecalho(self):
        png = g._png(BytesIO(xwd()))
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack_from(">IIBBBBB", png, 16), (800, 480, 8, 2, 0, 0, 0))
        bloco = png[41:41+struct.unpack_from(">I", png, 33)[0]]
        self.assertEqual(zlib.decompress(bloco), (b"\0" + b"\x56\x34\x12"*800)*480)
        for i in [0, 1, 3, 4, 5, 7, 11, 12, 13, 15, 19]:
            with self.assertRaises(ValueError):
                g._png(BytesIO(xwd(**{str(i): 1024})))
        self.assertRaises(ValueError, g._png, BytesIO(xwd()[:-1]))

    def test_validacao_e_limites(self):
        for app in g.APPS:
            g._validar(estado(app=app))
        for d in [estado(versao=True), estado(versao=-1), estado(agente="b"), estado(agente="x"*32),
                  estado(app="executar"), estado(alvo="disco"), estado(texto="\0"), estado(nota="a"*501)]:
            self.assertRaises(ValueError, g._validar, d)
        self.assertRaises(ValueError, g.Canal(Mock()).processar, b'{"app":"notas","app":"inicio"}')
        self.assertEqual(g._linhas("a\nb\nc", 10, 2), "a\nb…")

    def test_agente_vinculado(self):
        tela = Mock()
        canal = g.Canal(tela)
        with patch("builtins.open", return_value=BytesIO(xwd())):
            resp = canal.processar(json.dumps(estado()).encode())
        self.assertTrue(resp["ok"])
        self.assertIsNone(resp["anterior"])
        self.assertFalse(resp["disco"])
        self.assertRaises(ValueError, canal.processar, json.dumps(estado(agente="b"*32)).encode())
        tela.exibir.assert_called_once_with(estado())

    @unittest.skipUnless(os.environ.get("WOLF_TESTAR_TK") == "1", "Requer servidor gráfico Tk")
    def test_tk(self):
        import tkinter as tk
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        tela = g.Tela(root)
        for app in g.APPS:
            d = estado(app=app, nota="A"*500, conta="1"*40, resultado="2"*50, texto="z"*900)
            tela.exibir(d)
            self.assertTrue(tela.c.find_withtag("app"))


class Disco(unittest.TestCase):
    def setUp(self):
        self.arq = self.enterContext(TemporaryFile())
        self.arq.truncate(8388608)

    def test_retomada_e_isolamento(self):
        self.assertIsNone(g._registrar(self.arq, estado()))
        self.assertEqual(g._registrar(self.arq, estado()), 1)
        self.assertRaises(ValueError, g._registrar, self.arq, estado(nota="mudou"))
        self.assertEqual(g._registrar(self.arq, estado(versao=2)), 1)
        self.assertRaises(ValueError, g._registrar, self.arq, estado())
        self.assertRaises(ValueError, g._registrar, self.arq, estado(versao=3, agente="b"*32))
        self.arq.seek(0)
        registro = self.arq.read(8192)
        self.assertNotIn(estado()["nota"].encode(), registro)
        self.assertNotIn(estado()["agente"].encode(), registro)

    def test_escrita_interrompida(self):
        g._registrar(self.arq, estado())
        g._registrar(self.arq, estado(versao=2))
        self.arq.seek(4096)
        self.arq.write(b"!")
        self.assertEqual(g._registrar(self.arq, estado(versao=2)), 1)
        self.assertEqual(g._registrar(self.arq, estado(versao=3)), 2)
        for pos in [0, 4096]:
            self.arq.seek(pos)
            self.arq.write(b"!")
        self.assertRaises(ValueError, g._registrar, self.arq, estado(versao=4))

    def test_sem_opt_in_nao_abre_dispositivo(self):
        with patch.dict(os.environ, {"WOLF_DISCO_053": ""}), patch.object(os, "open") as abrir:
            self.assertIsNone(g._disco())
            abrir.assert_not_called()


if __name__ == "__main__":
    unittest.main()
