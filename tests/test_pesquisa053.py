"""Provas sintéticas de navegação no host, sem login nem rede externa."""
from email.message import Message
from threading import Event
import unittest
from unittest.mock import Mock, patch

from packages.browser import navegador049 as leitor
from packages.evolution import pesquisa053 as busca

_SITE = "https://portal.example/"


class Pesquisa(unittest.TestCase):
    def setUp(self):
        self.parar = Event()
        self.reservas = []
        self.visitas = []
        self.paginas = {}
        self.enterContext(patch.object(leitor, "_navegador", return_value="teste"))
        self.enterContext(patch.object(leitor, "_baixar", side_effect=self.baixar))
        self.render = self.enterContext(patch.object(leitor, "_renderizar", return_value="sem ocorrência"))

    def baixar(self, alvo, conferir):
        self.assertEqual(self.reservas, self.visitas + [alvo])
        self.visitas.append(alvo)
        conferir()
        fonte = self.paginas[alvo]
        if isinstance(fonte, Exception):
            raise fonte
        return "text/html", fonte

    def pesquisar(self, termo="buscado", site=_SITE, reservar=None):
        return busca.pesquisar(site, termo, self.parar, reservar or self.reservas.append)

    def test_pagina_inicial_e_trecho(self):
        self.paginas[_SITE] = '<a href="/outra">Outra</a>'
        self.render.return_value = "x" * 2100 + "\x1bCafe\u0301 (1).* \u202e" + "y" * 1700
        r = self.pesquisar(" CAFÉ (1).* ", "HTTPS://PORTAL.EXAMPLE:443")
        self.assertEqual(self.visitas, [_SITE])
        self.assertTrue(r["encontrado"])
        self.assertEqual(r["paginas"], 1)
        self.assertEqual(r["titulo"], "portal.example")
        self.assertIn("Café (1).*", r["texto"])
        self.assertTrue(r["texto"].isprintable())
        self.assertLessEqual(len(r["texto"]), 900)
        self.assertEqual(set(r), {"titulo", "texto", "paginas", "encontrado"})

    def test_tres_paginas_sem_repetir(self):
        self.paginas[_SITE] = """
          <a href="/index.html">Início</a><a href="/guia/">Guia</a>
          <a href="/GUIA">Guia</a><a href="https://PORTAL.EXAMPLE:443/guia/">Guia</a>"""
        self.paginas[_SITE + "guia/"] = """
          <a href="/">Início</a><a href="item.html">Item</a><a href="/outra">Inédita</a>"""
        self.paginas[_SITE + "guia/item.html"] = '<a href="/quatro">Mais</a>'
        r = self.pesquisar()
        self.assertEqual(self.visitas, [_SITE, _SITE + "guia/", _SITE + "guia/item.html"])
        self.assertEqual(r["paginas"], 3)
        self.assertFalse(r["encontrado"])
        self.assertNotIn("sem ocorrência", r["texto"])

    def test_recusa_mutacao_dominio_e_formulario(self):
        self.paginas[_SITE] = """
          <a href="https://sub.portal.example/">Mesmo grupo</a>
          <a href="https://127.0.0.1">Local</a>
          <a href="https://portal.example:8443/">Porta</a><a href="/ok?token=teste">Consulta</a>
          <a href="/sair">Sair</a><a href="/remover/1">Remover</a>
          <a href="/login">Login</a><a href="/log-out">Logout</a>
          <a href="/cancelar">Cancelar</a><a href="/ativo/confirmar.html">Confirme</a>
          <a href="/delete-item">Delete</a><a href="/add-to-cart">Incluir</a>
          <a href="/admin/reset">Admin</a><a href="/acao%2Fexcluir">Apagar</a>
          <a href="/.env">Interno</a><a download href="/arquivo">Baixar</a>
          <form action="/conta"><input value="oculto"></form><script>abrir()</script>
          <a href="/publico">Leitura</a>"""
        self.paginas[_SITE + "publico"] = "exemplo"
        self.render.side_effect = ["nada", "buscado aqui"]
        r = self.pesquisar()
        self.assertEqual(self.visitas, [_SITE, _SITE + "publico"])
        self.assertTrue(r["encontrado"])
        html = self.render.call_args_list[0].args[1]
        self.assertFalse(any(x in html for x in ("oculto", "abrir()", "href=", "<form")))

    def test_erro_de_entrada_antes_da_reserva(self):
        for url in ("https://intranet.local/", "http://portal.example/", "https://a@portal.example/",
                    _SITE + "checkout", _SITE + "delete", _SITE + "imagem.png", _SITE + "a?b=1"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                self.pesquisar(site=url)
        for termo in (b"a", "", "   ", "a\nb", "x" * 121):
            with self.assertRaises(ValueError):
                self.pesquisar(termo)
        self.assertEqual(self.reservas, [])

    def test_pausa_antes_da_reserva_e_antes_da_rede(self):
        self.parar.set()
        with self.assertRaises(InterruptedError):
            self.pesquisar()
        self.assertFalse(self.reservas)
        self.parar.clear()
        with self.assertRaises(InterruptedError):
            self.pesquisar(reservar=lambda _: self.parar.set())
        self.assertFalse(self.visitas)

    def test_reserva_recusada_e_timeout(self):
        for reserva in (Mock(return_value=False), Mock(side_effect=PermissionError())):
            with self.assertRaises(PermissionError):
                self.pesquisar(reservar=reserva)
            reserva.assert_called_once_with(_SITE)
        with patch.object(busca, "monotonic", side_effect=[0, 1, 200]), self.assertRaises(TimeoutError):
            self.pesquisar()
        self.assertFalse(self.visitas)

    def test_pausa_descarta_resultado_tardio(self):
        self.paginas[_SITE] = "buscado"
        self.render.side_effect = lambda *_: self.parar.set() or "buscado"
        with self.assertRaises(InterruptedError):
            self.pesquisar()

    def test_rede_nao_repete_erro_ou_429(self):
        self.paginas[_SITE] = '<a href="/a">A</a><a href="/b">B</a>'
        resposta = Mock(status=429, headers=Message())
        with self.assertRaises(OSError) as erro:
            leitor._corpo(resposta)
        self.paginas[_SITE + "a"] = erro.exception
        with self.assertRaises(OSError):
            self.pesquisar()
        self.assertEqual(self.reservas, [_SITE, _SITE + "a"])
        resposta.read.assert_not_called()

    def test_recusa_resolucao_mista_sem_conectar(self):
        enderecos = [(2, 1, 6, "", (ip, 443)) for ip in ("8.8.8.8", "127.0.0.1")]
        with patch.object(leitor.socket, "getaddrinfo", return_value=enderecos), \
                patch.object(leitor.socket, "socket") as socket:
            with self.assertRaises(PermissionError):
                leitor._enderecos("portal.example")
            socket.assert_not_called()
