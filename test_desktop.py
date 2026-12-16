"""Regressões de autorização sem chamar provedores ou abrir um piloto."""
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from threading import Thread
import json
import os
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from estudio import preparar, Estudio
from wolf_local import config_modelos as config, modelos_http, livre
from wolf_local.mesa_ui import ErroMesa


class Desktop(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.raiz = Path(pasta.name)
        env = patch.dict(os.environ, LOCALAPPDATA=pasta.name)
        env.start()
        self.addCleanup(env.stop)
        self.mesa = preparar(self.raiz / "desktop", desktop=True)

    def test_sem_demonstracao(self):
        c = self.mesa.executar({"acao": "catalogo"})
        self.assertEqual((c["agentes"], c["grupos"], c["uso"]["tentativas"]), ([], [], 0))
        with self.mesa._fila._conexao("ler") as db:
            self.assertEqual(db.execute("SELECT count(*) FROM fila").fetchone()[0], 0)

    def test_rotas_do_desktop(self):
        with Estudio(self.mesa, desktop=True) as servidor:
            thread = Thread(target=servidor.atender)
            thread.start()
            try:
                for rota, acao, esperado in (("/", None, 200), ("/mesa", "exemplo", 403),
                                             ("/mesa", "estado", 403), ("/laboratorio", "estado", 403),
                                             ("/empresa/acesso", "estado", 403), ("/mesa", "catalogo", 200),
                                             ("/assinatura", "conexoes", 200)):
                    cliente = HTTPConnection(servidor.host, timeout=15)
                    try:
                        cabecalhos = {"Origin": servidor.origem, "X-Wolf": servidor.chave,
                                      "Content-Type": "application/json"}
                        cliente.request("POST" if acao else "GET", rota, json.dumps(dict(acao=acao))
                                        if acao else None, cabecalhos)
                        resposta = cliente.getresponse()
                        corpo = resposta.read()
                        self.assertEqual(resposta.status, esperado)
                        if not acao:
                            self.assertIn(b'<html lang="pt-BR" data-desktop>', corpo)
                        if acao == "conexoes":
                            self.assertNotIn(b'"chave"', corpo)
                    finally:
                        cliente.close()
            finally:
                servidor.fim = True
                thread.join(10)

    def test_configuracao_e_destino(self):
        dados = self.mesa.livre.executar({"acao": "conexoes"})["conexoes"]
        self.assertEqual(set(dados), set(config.HTTP))
        for p, c in dados.items():
            self.assertNotIn("chave", c)
            self.assertEqual(c["configurado"], p in config.LOCAIS)
            if p != "compatible-api":
                modelos_http.validar_url(p, c["url"])
            with self.assertRaises(ValueError):
                modelos_http.validar_url(p, "http://localhost")
        with self.assertRaises(ValueError):
            modelos_http.validar_url("compatible-api", "https://127.0.0.1/v1")
        with self.assertRaises(ErroMesa):
            self.mesa.livre.executar(dict(acao="configurar_conexao", provedor="openai-api",
                url=config.URLS["openai-api"], chave="", modelos=[], limite=1, max_saida=128))

    @unittest.skipUnless(os.name == "nt", "DPAPI")
    def test_segredo_efemero_cota_atomica_revogacao(self):
        # Segredo criptográfico descartável. Nenhum cliente é criado e nada é transmitido.
        p = "openai-api"
        segredo = secrets.token_urlsafe(48)
        pedido = dict(acao="configurar_conexao", provedor=p, url=config.URLS[p],
                      chave=segredo, modelos=[], limite=1, max_saida=128)
        dados = config.administrar(pedido)
        self.assertNotIn(segredo, json.dumps(dados))
        self.assertNotIn(segredo.encode(), (self.raiz / "WOLF/Conexoes/modelos.sqlite").read_bytes())
        revisao = dados[p]["revisao"]

        recibos = [secrets.token_hex(32) for _ in range(4)]

        def reservar(i):
            try:
                return config.configuracao(p, revisao=revisao, reservar=True, recibo=recibos[i])["reservado"]
            except ValueError:
                return False

        with ThreadPoolExecutor(4) as pool:
            resultados = list(pool.map(reservar, range(4)))
            self.assertEqual(sum(resultados), 1)
            self.assertTrue(reservar(resultados.index(True)))
            self.assertEqual(config.configuracao(p)["usados"], 1)
        atual = config.administrar(dict(pedido, chave="", limite=2))[p]
        self.assertNotEqual(atual["revisao"], revisao)
        self.assertFalse(reservar(0))
        removido = config.administrar(dict(acao="remover_conexao", provedor=p))[p]
        self.assertFalse(removido["configurado"])
        self.assertEqual(removido["usados"], 1)
        with self.assertRaises(ValueError):
            config.configuracao(p)

    def test_sem_consentimento_de_cobranca(self):
        agente = secrets.token_hex(16)
        perfil = dict(provedor="openai-api", modelo="gpt-4.1", teto=1, confirmado=True,
                      revisao=secrets.token_hex(16))
        pedido = dict(acao="livre", canal="direto", id=agente, destino=agente, texto="Como usar o WOLF?",
                      perfis={agente: perfil}, autorizo=True, teto=1, maximo=1, versao=1)
        with self.assertRaisesRegex(ErroMesa, "cobrança"):
            livre._validar(pedido)
        perfil.update(pago=True)
        livre._validar(pedido)
        perfil.update(provedor="codex")
        with self.assertRaises(ErroMesa):
            livre._validar(pedido)
