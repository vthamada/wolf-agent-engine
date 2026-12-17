"""Contratos sintéticos do revisor Antigravity. Sem conta ou processo externo."""

import json
import os
from pathlib import Path
from subprocess import CompletedProcess
from threading import Event
from unittest import TestCase
from unittest.mock import patch

from packages.providers import antigravity as agy


_MODELO = "gemini-4-hydrogen-low"
_COTA = ("Gemini Models\tWeekly Limit Remaining\t60%\t2030-01-01T00:00:00Z\n"
         "Gemini Models\tFive Hour Limit Remaining\t80%\t2030-01-01T00:00:00Z")
def pedido(**mudancas):
    dados = dict(nome="Nina", papel="Conferir e delegar", pedido="Confira sete mais nove.",
                 entrega_anterior={"nome": "Teste", "texto": "16"}, historico_pessoal=[],
                 destinos=[{"numero": 2, "nome": "Outro"}])
    return "Especialista.\n" + json.dumps(dict(dados, **mudancas))


_PEDIDO = pedido()


class AntigravityTest(TestCase):
    def setUp(self):
        self.enterContext(patch.object(agy.assinaturas, "_cliente", return_value="agy"))
        self.enterContext(patch.object(agy.assinaturas, "_ambiente", return_value={
            "HOME": "perfil", "USERPROFILE": "perfil", "HOMEPATH": "perfil", "HOMEDRIVE": "C:"}))
        self.comandos = {("--version",): "1.5.30", ("login", "--status"): "",
                         ("plugin", "list", "--json"): "[]",
                         ("usage", "--json"): json.dumps(dict(status="SUCCESS", response=_COTA)),
                         ("models",): _MODELO + "\tGemini 4 Hydrogen (Low)\ngemini-pro-orchestrator\tOrchestrator\n"
                                        "outro\tOutro\n"}
        self.run = self.enterContext(patch.object(agy.subprocess, "run", side_effect=self.consultar))
        self.escolhas = agy._tarefa(_PEDIDO)[1]
        self.inicio = dict(event="init", init=dict(permission_mode="strict", model=_MODELO, agent="wolf"))
        self.passo = dict(event="step_update", step_update=dict(step_type="agent_response", state="DONE"))
        self.fim = dict(event="result", result=dict(status="SUCCESS", num_turns=1,
                                                     response=json.dumps(dict(texto="Conferido.", proximo=0)),
                                                     usage=dict(input_tokens=123, output_tokens=42)))
        self.executar = self.enterContext(patch.object(agy.assinaturas, "_executar",
                                                      return_value=self.linhas(self.inicio, self.passo, self.fim)))

    @staticmethod
    def linhas(*eventos):
        return "\n".join(json.dumps(d) for d in eventos).encode()

    def consultar(self, cmd, **opcoes):
        self.assertEqual(cmd[0], "agy")
        for variavel in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA"):
            self.assertEqual(opcoes["env"][variavel], opcoes["cwd"])
        self.assertNotIn("perfil", opcoes["env"].values())
        return CompletedProcess(cmd, 0, self.comandos[tuple(cmd[1:])].encode())

    def test_disponibilidade_e_filtro_de_modelos(self):
        self.assertEqual(agy.modelos(), [_MODELO])
        self.executar.assert_not_called()

    def test_credenciais_ou_perfil_inadequados(self):
        for chamada, invalido in [(("--version",), "1.5.21"), (("usage", "--json"), "{}"),
                                  (("login", "--status"), "Google Cloud project"),
                                  (("login", "--status"), "pay-as-you-go"),
                                  (("login", "--status"), "Gemini API Key"),
                                  (("plugin", "list", "--json"), '[{"enabled": true}]')]:
            with patch.dict(self.comandos, {chamada: invalido}), self.assertRaises(ValueError):
                agy.modelos()
        self.run.side_effect = lambda *a, **kw: CompletedProcess([], 1, b"dado-privado")
        with self.assertRaises(ValueError) as erro:
            agy.modelos()
        self.assertNotIn("dado-privado", str(erro.exception))
        self.executar.assert_not_called()

    def test_sem_reserva_de_franquia_ou_cota_ambigua(self):
        for resposta in [_COTA.replace("60%", "0%"), _COTA.replace("80%", "10%"), _COTA.replace("80%", "103%"),
                         _COTA.splitlines()[0], _COTA + "\n" + _COTA, _COTA.replace("Gemini Models", "Outro")]:
            self.comandos[("usage", "--json")] = json.dumps(dict(status="SUCCESS", response=resposta))
            with self.assertRaises(ValueError):
                agy.modelos()

    def test_revisor_final_sem_comandos_ou_creditos(self):
        self.assertEqual(agy.responder(_PEDIDO, _MODELO, Event()), ("Conferido.", 0, 123, 42))
        args, kwargs = self.executar.call_args
        cmd, local, corpo, _ = args
        self.assertFalse(Path(local).exists())
        self.assertEqual(kwargs["ambiente"]["USERPROFILE"], local)
        self.assertNotIn("Confira", str(cmd))
        self.assertEqual(cmd[cmd.index("--agent")+1], "wolf")
        self.assertNotIn("--json-schema", cmd)
        self.assertEqual(json.loads(corpo)["event"], "user")
        self.assertIn("Confira", json.loads(corpo)["message"]["content"])
        self.assertIn("--disable-slash-commands", cmd)
        self.assertEqual(cmd[cmd.index("--log-file")+1], os.devnull)
        config = json.loads(cmd[cmd.index("--settings")+1])
        self.assertFalse(config["useG1Credits"])
        self.assertEqual((config["toolPermission"], config["modelProvider"]), ("strict", ""))
        self.assertCountEqual(config["permissions"]["deny"],
                              [x+"(*)" for x in ("read_file", "write_file", "command", "unsandboxed",
                                               "read_url", "execute_url", "mcp")])

    def test_recusa_entrada_livre_modelo_inesperado_e_cancelamento(self):
        for pergunta, modelo in [("Texto livre", _MODELO), ('{"pedido":"direto"}', _MODELO),
                                 (_PEDIDO, "--outro"), (_PEDIDO, "gemini-5-inventado")]:
            with self.assertRaises(ValueError):
                agy.responder(pergunta, modelo, Event())
        cancelar = Event()
        cancelar.set()
        with self.assertRaises(ValueError):
            agy.responder(_PEDIDO, _MODELO, cancelar)
        self.executar.assert_not_called()

    def test_sem_uso_fica_desconhecido(self):
        self.fim["result"].pop("usage")
        self.assertEqual(agy._resultado(self.linhas(self.inicio, self.passo, self.fim), _MODELO, self.escolhas),
                         ("Conferido.", 0, None, None))

    def test_direto_com_historico_e_sem_destino(self):
        d = pedido(entrega_anterior=None, historico_pessoal=[{"pedido": "Pergunta", "resposta": "ContextoX"}],
                   destinos=[])
        linha, escolhas = agy._tarefa(d)
        self.assertIn("ContextoX", json.loads(linha)["message"]["content"])
        self.assertEqual(escolhas, (0,))
        self.fim["result"]["response"] = '{"texto":"resposta literal","proximo":2}'
        self.executar.return_value = self.linhas(self.inicio, self.passo, self.fim)
        self.assertEqual(agy.responder(d, _MODELO, Event())[1], 0)

    def test_coordenacao_seleciona_destino_autorizado(self):
        def verificar_agente(cmd, local, *args, **kwargs):
            arquivo = Path(local) / ".gemini/config/agents/wolf.md"
            perfil = arquivo.read_text("utf-8")
            self.assertIn("excludeDefaultComponents: true", perfil)
            self.assertIn("tools: []", perfil)
            self.assertNotIn("Confira sete", perfil)
            return self.linhas(self.inicio, self.passo, self.fim)
        self.executar.side_effect = verificar_agente
        self.fim["result"]["response"] = '{"texto":"Proposta","proximo":2}'
        self.assertEqual(agy.responder(pedido(entrega_anterior=None), _MODELO, Event())[1], 2)

    def test_recusa_selecao_e_formato_invalidos(self):
        for invalido in (dict(texto="ok", proximo=True), dict(texto="ok", proximo=1),
                         dict(texto="ok", proximo="2"), dict(texto="ok", proximo=2, acao="comando"),
                         dict(texto="", proximo=0), {}, None):
            self.fim["result"]["response"] = json.dumps(invalido)
            self.executar.return_value = self.linhas(self.inicio, self.passo, self.fim)
            with self.assertRaises(ValueError):
                agy.responder(_PEDIDO, _MODELO, Event())
        for texto in ('Mais: {"texto":"Teste","proximo":2}', '{"texto":"Teste","proximo":0,"proximo":2}'):
            self.fim["result"]["response"] = texto
            self.executar.return_value = self.linhas(self.inicio, self.passo, self.fim)
            with self.assertRaises(ValueError):
                agy.responder(_PEDIDO, _MODELO, Event())
        self.fim["result"]["response"] = '{"texto":"Proposta","proximo":2}'
        for alteracao in (dict(agent="outro"), dict(permission_mode="auto")):
            inicio = dict(event="init", init=dict(self.inicio["init"], **alteracao))
            self.executar.return_value = self.linhas(inicio, self.passo, self.fim)
            with self.assertRaises(ValueError):
                agy.responder(_PEDIDO, _MODELO, Event())

    def test_recusa_sucesso_com_turnos_extras(self):
        self.fim["result"]["num_turns"] = 4
        self.executar.return_value = self.linhas(self.inicio, self.passo, self.fim)
        with self.assertRaises(ValueError):
            agy.responder(_PEDIDO, _MODELO, Event())
        self.executar.assert_called_once()

    def test_rejeita_ferramenta_recusa_troca_e_resposta_incompleta(self):
        for eventos in ((self.inicio, self.passo), (self.inicio, self.fim, self.fim),
                        (self.inicio, dict(event="step_update", step_update=dict(step_type="tool")), self.fim),
                        (dict(event="init", init=dict(permission_mode="always-proceed", model=_MODELO)), self.fim),
                        (dict(event="init", init=dict(permission_mode="strict", model="outro")), self.fim),
                        (self.inicio, dict(event="result", result=dict(status="ERROR", error="privado")))):
            self.executar.return_value = self.linhas(*eventos)
            with self.assertRaises(ValueError) as erro:
                agy.responder(_PEDIDO, _MODELO, Event())
            self.assertNotIn("privado", str(erro.exception))
