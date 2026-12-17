"""Regressão do leitor sem consultar sites, carregar perfis pessoais ou guardar a página."""
from email.message import Message
from http.client import HTTPException
import os
from pathlib import Path
import socket
from threading import Event
import unittest
from unittest.mock import Mock, patch

from packages.browser import navegador049 as nav


def _resposta(conteudo=b"<p>hello</p>", status=200, tipo="text/html", **extras):
    mensagem = Message()
    mensagem["Content-Type"] = tipo
    for chave, valor in extras.items():
        mensagem[chave] = valor
    obj = Mock(status=status, headers=mensagem, length=None)
    obj.getheader = mensagem.get
    obj.read.return_value = conteudo
    obj.__enter__ = lambda s: s
    obj.__exit__ = lambda *args: False
    return obj


def _ip(ip):
    return socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443)


class Navegador049(unittest.TestCase):
    alvo = "https://example.org/a-b/"

    def test_canonica(self):
        self.assertEqual(nav.validar_url("HTTPS://EXAMPLE.ORG:443/a-b/"), self.alvo)
        self.assertEqual(nav.validar_url("https://example.org"), self.alvo[:-4])
        for url in ("ftp://example.org", "https://x", "http://example.org", "https://a.local",
                    "https://127.0.0.1", "https://[::1]", "https://a.org:8888", "https://u:p@a.org",
                    self.alvo + "?id=1", self.alvo + "#sec", self.alvo + "../outro",
                    self.alvo + "%2e", self.alvo + "/x", self.alvo + "\n", "https://a.org\\b",
                    "https://a.org/" + "x"*1024, 0, None):
            with self.subTest(url=str(url)[:50]), self.assertRaises(ValueError):
                nav.validar_url(url)

    def test_dns_misto_recusa_antes_de_conectar(self):
        for local in ("127.0.0.1", "10.1.2.3", "192.168.1.1", "169.254.169.254", "224.0.0.1",
                      "100.64.0.1", "::1", "fe80::1", "fc00::1", "::ffff:8.8.8.8", "2002:7f00:1::1"):
            with self.subTest(ip=local), patch.object(socket, "getaddrinfo", return_value=[
                _ip("8.8.8.8"), _ip(local)]), patch.object(socket, "socket") as cliente:
                with self.assertRaises(PermissionError):
                    nav._baixar(self.alvo, lambda: None)
                cliente.assert_not_called()

    def test_https_destino_fixo_sem_cookie_ou_proxy(self):
        with patch.object(socket, "getaddrinfo", return_value=[_ip("8.8.8.8")]) as dns, \
                patch.object(socket, "socket") as cliente, patch.object(nav.ssl, "create_default_context") as tls, \
                patch.object(nav._Publica, "request") as req, \
                patch.object(nav._Publica, "getresponse", return_value=_resposta()):
            self.assertEqual(nav._baixar(self.alvo, lambda: None), ("text/html", "<p>hello</p>"))
            dns.assert_called_once_with("example.org.", 443, type=socket.SOCK_STREAM)
            bruto = cliente.return_value.__enter__.return_value
            bruto.connect.assert_called_once_with(("8.8.8.8", 443))
            tls.return_value.wrap_socket.assert_called_once_with(bruto, server_hostname="example.org")
            self.assertEqual(req.call_args.args, ("GET", "/a-b/"))
            self.assertNotIn("Cookie", req.call_args.kwargs["headers"])
            self.assertEqual(req.call_count, 1)

    def test_sem_redirecionamento_e_sem_repeticao(self):
        for resposta in (_resposta(status=302, Location="https://example.org/"), HTTPException()):
            with patch.object(nav._Publica, "conectar"), patch.object(nav._Publica, "request") as req, \
                    patch.object(nav._Publica, "getresponse", side_effect=[resposta]):
                with self.assertRaises(OSError):
                    nav._baixar(self.alvo, lambda: None)
                self.assertEqual(req.call_count, 1)

    def test_resposta_invalida(self):
        for resposta in (_resposta(b""), _resposta(status=429), _resposta(b"a"*(nav._BYTES+1)),
                         _resposta(tipo="application/json"), _resposta(tipo="text/plain;charset=latin-1"),
                         _resposta(Refresh="3"), _resposta(**{"Content-Encoding":"gzip"})):
            with self.assertRaises(OSError):
                nav._corpo(resposta)

    def test_recusa_cabecalhos_ambiguos(self):
        resposta = _resposta()
        resposta.headers["Content-Type"] = "text/plain"
        with self.assertRaises(OSError):
            nav._corpo(resposta)

    def test_parar_durante_preparo(self):
        with self.assertRaises(InterruptedError):
            nav._documento("text/html", "x" * 50000, Mock(side_effect=[None, InterruptedError]))
        with self.assertRaises(OSError):
            nav._documento("text/html", "<!--" + "x" * 70000, lambda: None)

    def test_parar_e_prazo_antes_do_envio(self):
        with patch.object(nav, "_baixar") as baixar:
            with self.assertRaises(InterruptedError):
                nav.observar(self.alvo, lambda: False)
            with patch.object(nav, "_PRAZO", 0), self.assertRaises(TimeoutError):
                nav.observar(self.alvo, lambda: True)
            baixar.assert_not_called()
        pronta = Event()

        def verificar():
            if pronta.is_set():
                raise InterruptedError

        with patch.object(nav._Publica, "conectar", side_effect=lambda _: pronta.set()), \
                patch.object(nav._Publica, "request") as req:
            with self.assertRaises(InterruptedError):
                nav._baixar(self.alvo, verificar)
            req.assert_not_called()

    def test_isolamento_e_cancelamento_do_navegador(self):
        perfis = []
        with patch.object(nav.subprocess, "Popen") as popen:
            proc = popen.return_value.__enter__.return_value
            proc.poll.return_value = None
            for _ in range(2):
                with self.assertRaises(InterruptedError):
                    nav._renderizar("exe", "<body>x", Mock(side_effect=[None, InterruptedError]))
                args = popen.call_args.args[0]
                self.assertIn("--disable-extensions", args)
                self.assertTrue(args[-1].startswith("file:"))
                perfil, = [a.split("=", 1)[1] for a in args if a.startswith("--user-data-dir=")]
                self.assertFalse(Path(perfil).parent.exists())
                perfis.append(perfil)
            self.assertNotEqual(*perfis)
            self.assertEqual(proc.kill.call_count, 2)

    def test_rejeita_saida_truncada(self):
        with patch.object(nav.subprocess, "Popen") as popen:
            proc = popen.return_value.__enter__.return_value
            proc.returncode = 0
            for texto in (b"<body>bloqueio</body>", b"<body>WOLF:" + b"a"*(nav._TEXTO+1) + b"</body>"):
                proc.communicate.return_value = (texto, None)
                with self.assertRaises(OSError):
                    nav._renderizar("exe", "<body>x", lambda: None)

    def test_documento_inerte(self):
        html = ('<head><base href="destino"><meta http-equiv="refresh"></head>'
                '<body onload="destino"><script>destino</script><p style="color:red">A</p>'
                '<img src="destino"><form action="destino"><input></form>'
                '<span hidden>destino</span><iframe src="destino"></iframe>'
                '<a href="destino">B</a>&lt;script&gt;')
        pagina = nav._documento("text/html", html, lambda: None)
        self.assertNotIn("destino", pagina)
        self.assertIn("default-src 'none'", pagina)
        self.assertIn("B&lt;script&gt;", pagina)
        self.assertEqual(pagina.count("<script"), 1)
        self.assertNotIn("<img", nav._documento("text/plain", "<img src=q>", lambda: None))

    @unittest.skipUnless(os.name == "nt", "Navegador de sistema no Windows")
    def test_navegador_real_com_html_local(self):
        try:
            nav._navegador()
        except OSError:
            self.skipTest("É necessário Edge ou Chrome")
        html = ("<main><h1>Olá</h1><script>document.body.textContent='outro'</script>"
                "<p>Marca &amp; 30%</p><div hidden>omitido</div><p>Fim</p></main>")
        with patch.object(nav, "_baixar", return_value=("text/html", html)), \
                patch.object(socket, "getaddrinfo", side_effect=AssertionError):
            self.assertEqual(nav.observar(self.alvo, lambda: True), "Olá Marca & 30% Fim")
