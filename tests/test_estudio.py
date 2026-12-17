"""Verificações locais do Estúdio com estado e sessão transitórios."""

from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import json
import unittest
from unittest.mock import patch

from estudio import Estudio, preparar


class TestEstudio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pasta = Path(cls.enterClassContext(TemporaryDirectory())) / "projeto"
        cls.enterClassContext(patch("packages.providers.assinaturas._cliente", side_effect=AssertionError))
        cls.srv = cls.enterClassContext(Estudio(preparar(cls.pasta)))
        cls.thread = Thread(target=cls.srv.atender)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.fim = True
        cls.thread.join(5)

    def requisicao(self, metodo="POST", caminho="/mesa", corpo=b'{"acao":"estado"}', **opcoes):
        headers = {"X-Wolf": self.srv.chave, "Origin": self.srv.origem, "Content-Type": "application/json"}
        headers.update(opcoes)
        with closing(HTTPConnection(self.srv.host, timeout=30)) as cliente:
            cliente.request(metodo, caminho, body=corpo, headers=headers)
            r = cliente.getresponse()
            return r.status, r.headers, r.read()

    def test_arquivos_publicos_e_escopo(self):
        for caminho in ("/", "/estilo.css", "/app.js", "/grupos.js", "/grupos.css", "/serra.svg",
                        "/conversas.js", "/conversas.css", "/livre.js", "/livre.css",
                        "/wolf-minimalista-horizontal.png", "/wolf.png"):
            status, headers, raw = self.requisicao("GET", caminho, b"")
            self.assertEqual(status, 200)
            if caminho.endswith(".png"):
                self.assertEqual(headers["Content-Type"], "image/png")
                self.assertTrue(raw.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertNotIn(self.srv.chave.encode(), raw)
            self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
            self.assertEqual(headers["Cache-Control"], "no-store")
        for caminho in ("/mesa", "/index.html", "/dados", "/../estudio.py"):
            self.assertEqual(self.requisicao("GET", caminho, b"")[0], 404)

    def test_host_origem_e_sessao(self):
        for cabecalho in ({"Host": "outro"}, {"Origin": "null"}, {"Origin": "https://example.org"},
                          {"X-Wolf": ""}, {"X-Wolf": "invalida"}, {"Content-Type": "text/plain"}):
            self.assertEqual(self.requisicao(**cabecalho)[0], 403)

    def test_corpos_e_rotas_nao_autorizadas(self):
        for corpo in (b"", b"[", b"x" * 4097):
            self.assertEqual(self.requisicao(corpo=corpo)[0], 400)
        for acao in ("provar-codex", "clientes", "limitar", "conciliar", "arquivo", "comando"):
            codigo, _, raw = self.requisicao(corpo=json.dumps(dict(acao=acao, segredo="isca")).encode())
            self.assertEqual(codigo, 409)
            self.assertNotIn(b"isca", raw)

    def test_assinatura_isolada_com_origem_e_contrato_proprios(self):
        corpo = b'{"acao":"modelos_livres"}'
        with patch("packages.providers.assinaturas.modelos_chatgpt", return_value=["modelo-x"]) as consultar:
            self.assertEqual(self.requisicao(corpo=corpo)[0], 409)
            for cabe in ({"Origin": "null"}, {"X-Wolf": "x"}, {"Content-Type": "text/plain"}):
                self.assertEqual(self.requisicao("POST", "/assinatura", corpo, **cabe)[0], 403)
            for invalido in [b'{"acao":"estado"}', b'{"acao":"modelos_livres","texto":"isca"}', b'[]']:
                status, _, payload = self.requisicao("POST", "/assinatura", invalido)
                self.assertEqual(status, 409)
                self.assertNotIn(b"isca", payload)
            consultar.assert_not_called()
            status, headers, payload = self.requisicao("POST", "/assinatura", corpo)
            self.assertEqual(status, 200)
            self.assertEqual(headers["Cache-Control"], "no-store")
            self.assertEqual(json.loads(payload), {"modelos": ["modelo-x"]})
            consultar.assert_called_once()

    def test_reabrir_preserva_o_parecer_sem_repetir(self):
        status, _, raw = self.requisicao()
        self.assertEqual(status, 200)
        inicial = json.loads(raw)
        self.assertEqual(inicial["dialogo"]["proximo"], "variacao")
        self.assertEqual(len(inicial["missoes"]), 2)
        with patch("packages.providers.dupla_ia.integridade", side_effect=AssertionError):
            outra = preparar(self.pasta).executar({"acao": "estado"})
        self.assertEqual(outra["historico"], inicial["historico"])
        self.assertEqual(outra["consumo"]["projeto"]["teto"], 0)
