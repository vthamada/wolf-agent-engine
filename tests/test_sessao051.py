"""Contrato de janelas descartáveis. Sem acesso à rede externa nem a perfis de usuário."""
from pathlib import Path
import socket
from threading import Thread
from time import monotonic, sleep
from unittest import TestCase
from unittest.mock import Mock, patch
from uuid import uuid4

from packages.browser import sessao051 as nav


class Sessoes(TestCase):
    def setUp(self):
        self.enterContext(patch.object(nav.sys, "platform", "win32"))
        self.proxy = self.enterContext(patch.object(nav, "_Proxy"))
        self.ampliar = self.enterContext(patch.object(nav, "_ampliar"))
        self.finalizar = self.enterContext(patch.object(nav._Janela, "terminar"))

        def iniciar(j, *_):
            j.proc = Mock()
            j.proc.poll.return_value = None

        self.inicio = self.enterContext(patch.object(nav._Janela, "iniciar", iniciar))
        self.s = nav.Sessoes("edge")
        self.addCleanup(self.s.fechar)
        self.id = uuid4().hex
        self.d = dict(acao="abrir", agente=self.id, url="https://portal.example/entrada", confirmar=True)

    def abrir(self):
        janela, = self.s.executar(self.d)["sessoes"]
        self.base = dict(agente=self.id, sessao=janela["sessao"])
        return janela

    def test_aprovacao_acao_e_versao(self):
        self.assertEqual(self.abrir()["estado"], "manual")
        self.assertEqual(self.s.executar(dict(acao="estado"))["sessoes"][0]["origem"],
                         "https://portal.example")
        p = dict(self.base, confirmar=True, versao=1)
        for acao in ("ampliar", "senha", "login", "ler", "clicar", "rolar", "submeter"):
            with self.assertRaises(ValueError):
                self.s.executar(dict(p, acao=acao))
        self.ampliar.assert_not_called()
        self.s.executar(dict(p, acao="assistir"))
        self.s.executar(dict(p, acao="ampliar", versao=2))
        with self.assertRaises(ValueError):
            self.s.executar(dict(p, acao="ampliar", versao=2))
        self.ampliar.assert_called_once()
        self.s.parar()
        with self.assertRaises(ValueError):
            self.s.executar(dict(p, acao="ampliar", versao=3))
        self.assertEqual(self.s.executar(dict(acao="estado"))["sessoes"][0]["estado"], "manual")

    def test_isolamento_entre_agentes(self):
        self.abrir()
        segunda = str(uuid4())
        self.s.executar(dict(self.d, agente=segunda))
        with self.assertRaises(ValueError):
            self.s.executar(dict(self.d, agente=segunda.replace("-", "")))
        for acao in ("fechar", "assumir"):
            with self.assertRaises(ValueError):
                self.s.executar(dict(self.base, agente=segunda, acao=acao))
        self.assertEqual(len(self.s.executar(dict(acao="estado"))["sessoes"]), 2)
        self.s.executar(dict(self.base, acao="fechar"))
        with self.assertRaises(ValueError):
            self.s.executar(dict(self.base, acao="assumir"))
        self.s.fechar()
        self.assertEqual(self.finalizar.call_count, 2)
        with self.assertRaises(ValueError):
            self.s.executar(self.d)

    def test_sem_acesso_indevido(self):
        for mudanca in (dict(agente="invalido"), dict(confirmar=1), dict(confirmar=False),
                        dict(url="http://localhost"), dict(url="https://127.0.0.1/"),
                        dict(url="https://portal.example/?x=1"), dict(url="file:///arquivo"),
                        dict(acao="cookies"), dict(perfil="outro")):
            with self.assertRaises(ValueError):
                self.s.executar(dict(self.d, **mudanca))
        self.proxy.assert_not_called()

    def test_limite_de_janelas(self):
        for _ in range(4):
            self.s.executar(dict(self.d, agente=uuid4().hex))
        with self.assertRaises(ValueError):
            self.s.executar(self.d)
        self.assertEqual(self.proxy.call_count, 4)

    def test_expiracao(self):
        self.abrir()
        with patch.object(nav, "monotonic", return_value=monotonic()+650):
            with self.assertRaises(ValueError):
                self.s.executar(dict(self.base, acao="assistir", confirmar=True, versao=1))
            for _ in range(25):
                if self.finalizar.call_count:
                    break
                sleep(.02)
        self.finalizar.assert_called_once()
        self.assertEqual(self.s.executar(dict(acao="estado"))["sessoes"], [])

    def test_pausa_antes_da_abertura(self):
        self.proxy.side_effect = lambda *args: (self.s.parar(), Mock())[-1]
        with self.assertRaises(ValueError):
            self.abrir()
        self.assertFalse(self.s.abertas)

    def test_sem_depuracao_e_sem_perfil_pessoal(self):
        cmd = nav._comando("edge", Path("descartavel"), 9000, self.d["url"])
        self.assertIn("--user-data-dir=descartavel", cmd)
        self.assertIn("--proxy-server=http://127.0.0.1:9000", cmd)
        self.assertIn("--disable-sync", cmd)
        self.assertIn("--disable-extensions", cmd)
        self.assertNotIn("debugging", str(cmd))
        self.assertNotIn("ignore-certificate", str(cmd))


class Tunel(TestCase):
    def test_tunel_bloqueia_outros_destinos_e_fecha(self):
        with socket.socket() as destino:
            destino.bind(("127.0.0.1", 0))
            destino.listen()
            destino.settimeout(4)
            enderecos = socket.getaddrinfo(*destino.getsockname(), type=socket.SOCK_STREAM)
            with patch.object(nav, "_enderecos", return_value=enderecos):
                proxy = nav._Proxy("portal.example", monotonic()+30)
            Thread(target=proxy.serve_forever, args=(.05,), daemon=True).start()
            try:
                for pedido in (b"CONNECT outra.example:443", b"CONNECT portal.example:80",
                               b"GET /", b"CONNECT 127.0.0.1:443"):
                    with socket.create_connection(proxy.server_address, timeout=4) as cliente:
                        cliente.sendall(pedido+b" HTTP/1.1\r\n\r\n")
                        self.assertIn(b" 403 ", cliente.recv(128))
                with socket.create_connection(proxy.server_address, timeout=4) as cliente:
                    cliente.sendall(b"CONNECT portal.example:443 HTTP/1.1\r\n\r\n")
                    self.assertIn(b" 200 ", cliente.recv(128))
                    par, _ = destino.accept()
                    with par:
                        par.settimeout(4)
                        cliente.sendall(b"ensaio")
                        self.assertEqual(par.recv(32), b"ensaio")
                        proxy.parada.set()
                        self.assertEqual(par.recv(32), b"")
            finally:
                proxy.shutdown()
                proxy.server_close()
