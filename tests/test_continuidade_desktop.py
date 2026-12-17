"""Exercita continuidade sem abrir uma conta ou um catálogo de uso pessoal."""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from estudio import preparar
from packages.memory import continuidade_desktop as c
from packages.orchestration import turno


class Inicializacao(TestCase):
    def test_mudanca_de_relogio_nao_comprova_reinicio(self):
        antes = dict(numero=14, inicio=10, agora=300, ligado=290)
        self.assertEqual(c._comparar(antes, dict(antes, agora=500)), "mesma_inicializacao")
        evento = dict(numero=24, inicio=400, agora=500, ligado=100)
        self.assertEqual(c._comparar(antes, evento), "reinicio_compativel")
        for mudanca in (dict(numero=12), dict(inicio=100), dict(ligado=199), dict(agora=290)):
            self.assertEqual(c._comparar(antes, dict(evento, **mudanca)), "inconclusivo")
        self.assertEqual(c._comparar(antes, dict(evento, agora=300 + c._PRAZO)), "expirado")
        with patch.object(c, "_evento", return_value=(14, 10)), patch.object(c.time, "time", return_value=500), \
                patch.object(c.recuperacao, "_uptime", return_value=290), self.assertRaises(ValueError):
            c._inicializacao()


@skipUnless(os.name == "nt", "DPAPI")
class Continuidade(TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory())) / "dados-estudio-18"
        self.mesa = preparar(self.raiz, desktop=True)
        self.arquivo = self.mesa.livre.catalogo.arquivo
        self.boot = self.enterContext(patch.object(c, "_inicializacao", return_value=dict(
            numero=42, inicio=100, agora=900, ligado=800)))
        self.maquina = self.enterContext(patch.object(c.recuperacao, "_maquina", return_value="a"))
        self.enterContext(patch.object(turno, "_enviar", turno.processar))
        self.conta = "a" * 32
        self.catalogo = self.enterContext(patch("packages.agents.livre.catalogo_assinatura",
                                               return_value=(["modelo"], self.conta)))
        self.enterContext(patch("packages.providers.assinaturas._cliente", side_effect=AssertionError))
        self.enterContext(patch("packages.providers.assinaturas.modelos_chatgpt", return_value=["modelo"]))
        self.cliente = self.enterContext(patch("packages.providers.assinaturas.responder_chatgpt",
                                              return_value=("Resposta privada", 0, 8, 1)))
        perfil = dict(id="", nome="Assistente", provedor="codex", modelo="cobertura", icone="star",
                      cor="teal", conta=self.conta, ferramentas=[], permissoes=[], teto=3, instrucoes="Revise o texto.")
        self.agente = self.mesa.executar(dict(acao="agente", versao=0, dados=perfil))["agentes"][0]["id"]

    def enviar(self):
        versao = self.mesa.executar(dict(acao="catalogo"))["versao"]
        self.mesa.livre.executar(dict(acao="livre", canal="direto", id=self.agente, destino=self.agente,
                                     versao=versao, texto="Pedido privado", maximo=1, teto=3, autorizo=True,
                                     perfis={self.agente: dict(modelo="modelo", teto=3, provedor="codex",
                                                               confirmado=True, conta=self.conta)}))

    def test_troca_de_conta_recusada_antes_do_envio(self):
        self.catalogo.return_value = (["modelo"], "b" * 32)
        with self.assertRaises(ValueError):
            self.enviar()
        self.catalogo.assert_called_once_with("codex")
        self.cliente.assert_not_called()

    def test_recibos_preservados_sem_reenvio(self):
        with self.assertRaises(ValueError):
            c.diagnosticar(self.raiz)
        self.enviar()
        soma = sha256(self.arquivo.read_bytes()).digest()
        marco = c.diagnosticar(self.raiz)["marco"]
        relatorio = c.diagnosticar(self.raiz, marco)
        self.assertEqual(relatorio["estado"], "mesma_inicializacao")
        self.assertTrue(relatorio["preservados"])
        self.assertEqual(relatorio["novas_tentativas"], 0)
        self.assertEqual(sha256(self.arquivo.read_bytes()).digest(), soma)
        self.assertEqual(self.cliente.call_count, 1)
        for segredo in [self.agente, "Pedido privado", "Resposta privada", str(self.raiz)]:
            self.assertNotIn(segredo, json.dumps(relatorio))
        self.enviar()
        self.boot.return_value = dict(numero=95, inicio=950, agora=990, ligado=40)
        relatorio = c.diagnosticar(self.raiz, marco)
        self.assertEqual(relatorio["estado"], "reinicio_compativel")
        self.assertEqual(relatorio["novas_tentativas"], 1)
        self.assertTrue(relatorio["preservados"])
        with closing(sqlite3.connect(self.arquivo)) as db, db:
            db.execute("UPDATE turnos_livres SET entrada=entrada+1 WHERE seq=1")
        self.assertFalse(c.diagnosticar(self.raiz, marco)["preservados"])
        self.assertEqual(self.cliente.call_count, 2)

    def test_marco_vinculado(self):
        self.enviar()
        marco = c.diagnosticar(self.raiz)["marco"]
        self.maquina.return_value = "b"
        with self.assertRaises(ValueError):
            c.diagnosticar(self.raiz, marco)
        self.maquina.return_value = "a"
        caminho = self.raiz / ("continuidade-" + marco + ".bin")
        dados = caminho.read_bytes()
        caminho.write_bytes(dados[:-1] + bytes([dados[-1] ^ 1]))
        for chave in (marco, "../arquivo"):
            with self.assertRaises(ValueError):
                c.diagnosticar(self.raiz, chave)

    def test_chamada_sem_confirmacao(self):
        self.enviar()
        marco = c.diagnosticar(self.raiz)["marco"]
        self.cliente.side_effect = OSError()
        with self.assertRaises(ValueError):
            self.enviar()
        r = c.diagnosticar(self.raiz, marco)
        self.assertTrue(r["preservados"])
        self.assertEqual((r["reservados"], r["sem_confirmacao"]), (0, 1))
        self.assertEqual(self.cliente.call_count, 2)
