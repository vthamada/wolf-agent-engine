"""Transcrições ACP sintéticas em memória, sem carregar o Hermes."""

from hashlib import sha256
from io import BytesIO
import json
import unittest
from unittest.mock import patch

from ensaios.hermes_acp import cliente
from packages.core import VERSAO


SESSAO = "b7548005-f0f0-4811-8d6a-ff374f4a2072"
MENSAGEM = "fa34110f-9885-4c66-a48f-1efa50d86e48"
LINHAS = [["r00001", "known", None, "missing", None], ["r00002", "failed", None, "known", None]]
ACHADOS = [{"ref": "r00001", "motivo": "ausente"}]


def _resposta(numero, **resultado):
    return dict(jsonrpc="2.0", id=numero, result=resultado)


def _evento(tipo, **dados):
    evento = dict(sessionUpdate=tipo, **dados)
    return dict(jsonrpc="2.0", method="session/update", params=dict(sessionId=SESSAO, update=evento))


def _parte(texto, **campos):
    return _evento("agent_message_chunk", content=dict(type="text", text=texto), **campos)


def _pedido(nonce="a" * 32, consulta=None):
    dados = dict(versao=2, pedido=nonce, etapa="integridade", modelo="cobertura", linhas=LINHAS, consulta=consulta)
    return json.dumps(dados, sort_keys=True, separators=(",", ":"))


def _entrega(resultado=ACHADOS, **opcoes):
    resumo = sha256(_pedido(**opcoes).encode("utf-8")).hexdigest()
    return json.dumps(dict(resumo=resumo, resultado=resultado))


INICIO = _resposta(1, protocolVersion=1, agentInfo=dict(name="hermes-agent", version="1.0.2"),
                   agentCapabilities=dict(loadSession=True), authMethods=[dict(type="terminal", id="hermes-setup")])
MODELOS = dict(currentModelId="custom:synthetic", availableModels=[dict(modelId="custom:synthetic", name="synthetic")])
NOVA = _resposta(2, sessionId=SESSAO, models=MODELOS, modes={}, _meta={})
FIM = _resposta(3, stopReason="end_turn", usage=dict(inputTokens=8, outputTokens=5, totalTokens=13))
CANCELADO = _resposta(3, stopReason="cancelled")
PARTE = _parte(_entrega())


def _fluxo(*dados):
    return BytesIO(b"".join(item if type(item) is bytes else json.dumps(item).encode() + b"\n" for item in dados))


class ClienteHermes(unittest.TestCase):
    def setUp(self):
        self.saida = BytesIO()
        nonce = patch.object(cliente, "token_hex", return_value="a" * 32)
        self.chave = nonce.start()
        self.addCleanup(nonce.stop)

    def executar(self, *dados, **opcoes):
        self.entrada = _fluxo(*dados)
        return cliente.executar(self.entrada, self.saida, "/isolado", "integridade", "cobertura", LINHAS, **opcoes)

    def test_turno_fragmentado_sem_ordens_ou_dados_nas_metricas(self):
        texto = _entrega(dict(achados=ACHADOS, pedidos=["r00002"]), consulta=[])
        uso = _evento("usage_update", size=256, used=12)
        titulo = _evento("session_info_update", title="sintético", updatedAt="2026-01-01T12:00:00Z")
        resultado, metricas = self.executar(
            INICIO, NOVA, uso, _parte(texto[:15], messageId=MENSAGEM), uso,
            _parte(texto[15:], messageId=MENSAGEM), titulo, FIM, b"restante", consulta=[])
        self.assertEqual(resultado, dict(achados=ACHADOS, pedidos=["r00002"]))
        self.assertEqual(metricas, dict(enviadas=3, recebidas=8, fragmentos=2, metadados=3,
                                        bytes_enviados=self.saida.tell(), bytes_recebidos=self.entrada.tell()))
        self.assertEqual(self.entrada.read(), b"restante")
        self.chave.assert_called_once_with(16)
        enviados = [json.loads(linha) for linha in self.saida.getvalue().splitlines()]
        self.assertEqual([m["id"] for m in enviados], [1, 2, 3])
        self.assertEqual([m["method"] for m in enviados], ["initialize", "session/new", "session/prompt"])
        self.assertEqual(enviados[0]["params"], dict(protocolVersion=1, clientCapabilities={},
                                                     clientInfo=dict(name="wolf-local", version=VERSAO)))
        self.assertEqual(enviados[1]["params"], dict(cwd="/isolado", mcpServers=[]))
        bloco = dict(type="text", text=_pedido(consulta=[]))
        self.assertEqual(enviados[2]["params"], dict(sessionId=SESSAO, prompt=[bloco]))

    def test_sem_consulta_envia_null_e_confere_lista(self):
        nova = _resposta(2, sessionId=SESSAO, models=dict(currentModelId="synthetic"))
        resultado, _ = self.executar(INICIO, nova, PARTE, FIM)
        self.assertEqual(resultado, ACHADOS)
        pedido = json.loads(self.saida.getvalue().splitlines()[-1])
        self.assertEqual(pedido["params"]["prompt"][0]["text"], _pedido())

    def test_consulta_entre_agentes_exige_resposta_para_cada_pedido(self):
        consulta = [["r00002", "known", 2, "known", 2]]
        dados = dict(versao=2, pedido="a" * 32, etapa="variacao", modelo="limiar", linhas=[], consulta=consulta)
        resumo = sha256(json.dumps(dados, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        completo = dict(achados=[], respostas=[dict(ref="r00002", motivo="sem_alerta")])

        def simular(resultado):
            texto = json.dumps(dict(resultado=resultado, resumo=resumo))
            entrada = _fluxo(INICIO, NOVA, _parte(texto), FIM)
            return cliente.executar(entrada, BytesIO(), "/isolado", "variacao", "limiar", [], consulta=consulta)

        self.assertEqual(simular(completo)[0], completo)
        with self.assertRaises(cliente.RespostasOmitidas):
            simular(dict(achados=[], respostas=[]))
        with self.assertRaises(ValueError) as erro:
            simular(dict(achados=[dict(ref="r00002", motivo="queda")], respostas=[]))
        self.assertNotIsInstance(erro.exception, cliente.RespostasOmitidas)

    def test_cancelamento_nunca_confirma_mesmo_que_chegue_resposta(self):
        resultado, metricas = self.executar(INICIO, NOVA, PARTE, CANCELADO, cancelar=True)
        self.assertIsNone(resultado)
        self.assertEqual(metricas["enviadas"], 4)
        aviso = json.loads(self.saida.getvalue().splitlines()[-1])
        self.assertEqual(aviso, dict(jsonrpc="2.0", method="session/cancel", params=dict(sessionId=SESSAO)))
        with self.assertRaises(ValueError):
            self.executar(INICIO, NOVA, PARTE, FIM, cancelar=True)
        with self.assertRaises(ValueError):
            self.executar(INICIO, NOVA, PARTE, CANCELADO)

    def test_rejeita_replay_omissao_duplicacao_e_turno_incompleto(self):
        for partes in (
            (PARTE,), (FIM,), (PARTE, PARTE, FIM), (_parte(_entrega(nonce="b" * 32)), FIM),
            (_parte(_entrega([])), FIM), (_parte(_entrega(ACHADOS * 2)), FIM),
            (_parte('{"resultado":[],' + _entrega()[1:]), FIM),
            (_parte(_entrega()[:10], messageId=MENSAGEM), _parte(_entrega()[10:], messageId=SESSAO), FIM),
            (PARTE, _resposta(3, stopReason="refusal")), (PARTE, _resposta(2, stopReason="end_turn")),
        ):
            with self.subTest(partes=len(partes)), self.assertRaises(ValueError):
                self.executar(INICIO, NOVA, *partes)

    def test_perda_do_fim_do_turno_depois_do_texto(self):
        with self.assertRaises(cliente.TurnoIncompleto):
            self.executar(INICIO, NOVA, PARTE)
        for fluxo in ((INICIO, NOVA), (INICIO, NOVA, PARTE, b"{}\n")):
            with self.assertRaises(ValueError) as erro:
                self.executar(*fluxo)
            self.assertNotIsInstance(erro.exception, cliente.TurnoIncompleto)

    def test_rejeita_pedidos_permissoes_comandos_ferramentas_e_outro_contexto(self):
        for evento in (
            dict(jsonrpc="2.0", id=8, method="session/request_permission", params={}),
            dict(jsonrpc="2.0", method="terminal/create", params={}),
            dict(jsonrpc="2.0", method="fs/read_text_file", params={}),
            dict(PARTE, id=1), dict(PARTE, params=dict(PARTE["params"], sessionId=MENSAGEM)),
            _evento("tool_call"), _evento("tool_call_update"), _evento("user_message_chunk"),
            _evento("available_commands_update", availableCommands=[dict(name="help", description="Ajuda")]),
            _evento("agent_message_chunk", content=dict(type="resource", text=_entrega())),
            _evento("usage_update", size=2, used=1, command="/setup"),
        ):
            with self.subTest(metodo=evento["method"]), self.assertRaises(ValueError):
                self.executar(INICIO, NOVA, evento, PARTE, FIM)

    def test_rejeita_outro_agente_modelo_e_identificador(self):
        for inicio, nova in (
            (dict(INICIO, id=True), NOVA), (dict(INICIO, id=1.0), NOVA),
            (dict(INICIO, result=dict(INICIO["result"], protocolVersion=True)), NOVA),
            (dict(INICIO, result=dict(INICIO["result"], agentInfo=dict(name="outro"))), NOVA),
            (dict(INICIO, result=dict(INICIO["result"], authMethods=[dict(id="externo")])), NOVA),
            (INICIO, dict(NOVA, result=dict(NOVA["result"], sessionId="/help"))),
            (INICIO, _resposta(2, sessionId=SESSAO, models=dict(currentModelId="real"))),
            (INICIO, _resposta(2, sessionId=SESSAO, models=dict(currentModelId="synthetic",
                                                               availableModels=[dict(modelId="real")]))),
        ):
            with self.subTest(), self.assertRaises(ValueError):
                self.executar(inicio, nova, PARTE, FIM)

    def test_recusa_mensagens_invalidas_sem_expor_erro_remoto(self):
        for invalida in (b"\xff\n", b"{}\r\n", b"{" * 2000 + b"\n", b'{"x":NaN}\n', b"[]\n",
                         b'{"id":1,"id":1}\n', b'{"error":"NAO-REGISTRAR"}\n', b'{"x":1e999}\n',
                         b'{"jsonrpc":"2.0","id":3,"result":{"stopReason":"end_turn","usage":{}}}\n',
                         b"x" * cliente._LINHA + b"\n", json.dumps(FIM).encode()):
            with self.subTest(tamanho=len(invalida)), self.assertRaises(ValueError) as erro:
                self.executar(INICIO, NOVA, PARTE, invalida)
            self.assertNotIn("NAO-REGISTRAR", str(erro.exception))

    def test_limita_quantidade_e_total_inclusive_metadados(self):
        uso = _evento("usage_update", used=0, size=5)
        with self.assertRaises(ValueError):
            self.executar(INICIO, NOVA, *([uso] * cliente._MENSAGENS), PARTE, FIM)
        with patch.object(cliente, "_TOTAL", 500), self.assertRaises(ValueError):
            self.executar(INICIO, NOVA, PARTE, FIM)

    def test_recusa_comando_e_linha_nao_opaca_antes_da_inicializacao(self):
        excedente = [[f"r{i:05d}", "known", None, "known", None] for i in range(1, 2001)]
        for modelo, linhas in (("/setup", LINHAS), ("cobertura", [["nome", "known", None, "known", None]]),
                               ("cobertura", excedente)):
            with self.assertRaises(ValueError):
                cliente.executar(BytesIO(), self.saida, "/isolado", "integridade", modelo, linhas)
        self.assertEqual(self.saida.getvalue(), b"")
