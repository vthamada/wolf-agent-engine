"""Contrato HTTP do painel Computador, sem contas, janelas nem Docker."""
from contextlib import closing
from http.client import HTTPConnection
import json
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import Mock, patch

from estudio import Estudio
from wolf_engine import WorkerBusy

A, B = "a" * 32, "b" * 32
ESTADO = dict(ferramenta="computador", agente=A, pedido=dict(acao="estado"))


class Painel(unittest.TestCase):
    def servidor(self, desktop=True):
        mesa = Mock()
        mesa.livre.catalogo.executar.return_value = {"agentes": [{"id": A}, {"id": B}]}
        pasta = self.enterContext(TemporaryDirectory())
        srv = self.enterContext(Estudio(mesa, projetos=pasta, desktop=desktop))
        t = Thread(target=srv.serve_forever, args=(0.05,))
        t.start()
        self.addCleanup(t.join, 3)
        self.addCleanup(srv.shutdown)
        return srv

    def postar(self, srv, pedido=ESTADO, **extras):
        headers = {"X-Wolf": srv.chave, "Origin": srv.origem, "Content-Type": "application/json"}
        headers.update(extras)
        corpo = pedido if isinstance(pedido, bytes) else json.dumps(pedido).encode()
        with closing(HTTPConnection(srv.host, timeout=5)) as req:
            req.request("POST", "/computador", corpo, headers)
            resposta = req.getresponse()
            return resposta.status, resposta.read()

    def test_concorrencia_repete_somente_catalogo(self):
        srv = self.servidor()
        c = srv.computador
        c.catalogo.executar.side_effect = [WorkerBusy(), {"agentes": [{"id": A}]}]
        with patch.object(c.estacoes, "executar", return_value={}) as acao:
            self.assertEqual(self.postar(srv, dict(ESTADO, ferramenta="estacao"))[0], 200)
            acao.assert_called_once_with({"acao": "estado"}, A)
        c.catalogo.executar.side_effect = WorkerBusy()
        with patch("packages.computer.computador051.monotonic", side_effect=[1, 5]), \
                patch.object(c.estacoes, "executar") as acao:
            self.assertEqual(self.postar(srv, dict(ESTADO, ferramenta="estacao"))[0], 409)
            acao.assert_not_called()

    def test_restrito_ao_desktop(self):
        self.assertEqual(self.postar(self.servidor(False))[0], 403)

    def test_origem_chave_e_contrato(self):
        srv = self.servidor()
        with patch.object(srv.computador, "executar") as chamada:
            for dados in [{"Origin": "null"}, {"X-Wolf": ""}, {"Origin": "https://example.org"}]:
                self.assertEqual(self.postar(srv, **dados)[0], 403)
            for raw in [b'{"agente":1,"agente":2}', b" " * 200001]:
                self.assertEqual(self.postar(srv, raw)[0], 400)
            chamada.assert_not_called()

    def test_sem_perfil_ou_com_pedido_adulterado(self):
        srv = self.servidor()
        with patch.object(srv.computador.ambientes, "executar") as chamada:
            for pedido in [dict(ESTADO, agente="c" * 32), dict(ESTADO, ferramenta="desconhecida"),
                           dict(ESTADO, ferramenta="ambiente", pedido=dict(acao="estado", agente=B))]:
                status, corpo = self.postar(srv, pedido)
                self.assertEqual(status, 409)
                self.assertNotIn(pedido["agente"].encode(), corpo)
            chamada.assert_not_called()

    def test_isola_sessao_e_rascunho(self):
        srv = self.servidor()
        c = srv.computador
        with patch.object(c, "web") as web, patch.object(c, "app") as editor, patch.object(c, "ambientes") as caixas:
            web.executar.return_value = {"sessoes": [{"agente": A}, {"agente": B, "url": "privada"}]}
            editor.executar.return_value = {"estado": "aberto", "texto": "privado"}
            caixas.executar.return_value = {}
            c.dono = B
            status, corpo = self.postar(srv)
            self.assertEqual(status, 200)
            self.assertNotIn(b"privad", corpo)
            self.assertEqual(json.loads(corpo)["janela"], {"agente": A})
            self.assertEqual(json.loads(corpo)["editor"], {"estado": "ocupado"})
            caixas.executar.assert_called_once_with(dict(acao="estado", agente=A), A)
            pedido = dict(ESTADO, ferramenta="rascunho", pedido=dict(acao="fechar"))
            self.assertEqual(self.postar(srv, pedido)[0], 409)
            self.assertTrue(all(args[0][0] == {"acao": "estado"} for args in editor.executar.call_args_list))
