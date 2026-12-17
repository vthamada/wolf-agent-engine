"""Contrato do Claude Code em pasta descartável. Cliente e conta substituídos."""

import json
import os
from pathlib import Path
import subprocess
from threading import Event
from unittest import TestCase
from unittest.mock import patch

from packages.providers import assinaturas, claude


class ClaudeTest(TestCase):
    def setUp(self):
        self.enterContext(patch.object(assinaturas, "_cliente", return_value="claude-teste"))
        self.conta = dict(loggedIn=True, authMethod="claude.ai", apiProvider="firstParty", subscriptionType="pro")
        self.login = self.enterContext(patch.object(subprocess, "run"))
        self.login.return_value = subprocess.CompletedProcess([], 0, json.dumps(self.conta).encode())
        self.r = dict(type="result", subtype="success", is_error=False, num_turns=2,
                      usage=dict(input_tokens=8, cache_creation_input_tokens=7, cache_read_input_tokens=11,
                                 output_tokens=5, server_tool_use=dict(web_search_requests=0)),
                      modelUsage={"claude-sonnet-5": {}}, structured_output=dict(texto="Resposta", proximo=2))
        self.evento = Event()
        self.exec = self.enterContext(patch.object(assinaturas, "_executar",
                                                   return_value=json.dumps(self.r).encode()))

    def responder(self, modelo="sonnet"):
        return claude.responder("EntradaSinteticaX", modelo, self.evento)

    def test_aliases_locais_apos_autenticacao(self):
        self.assertEqual(claude.modelos(), ["sonnet", "haiku", "opus"])
        cmd = self.login.call_args.args[0]
        self.assertEqual(cmd[-3:], ["auth", "status", "--json"])
        self.assertIn("--safe-mode", cmd)
        self.assertIn("--restricted", cmd)
        self.exec.assert_not_called()

    def test_recusa_outras_modalidades_antes_da_inferencia(self):
        for campos in (dict(loggedIn=False), dict(apiKeySource="apiKeyHelper"), dict(authMethod="oauth_token"),
                       dict(authMethod="api_key"), dict(apiProvider="vertex"), dict(subscriptionType="team"),
                       dict(subscriptionType="enterprise"), dict(error="ErroConfidencialX")):
            self.login.return_value.stdout = json.dumps({**self.conta, **campos}).encode()
            for func in (claude.modelos, self.responder):
                with self.assertRaises(ValueError) as erro:
                    func()
                self.assertNotIn("ErroConfidencialX", str(erro.exception))
        self.exec.assert_not_called()

    def test_comando_efemero_sem_herdar_chaves_e_sem_ferramentas(self):
        env = dict(ANTHROPIC_API_KEY="chave", ANTHROPIC_AUTH_TOKEN="token", ANTHROPIC_BASE_URL="outro",
                   CLAUDE_CODE_USE_BEDROCK="1", CLAUDE_CODE_OAUTH_TOKEN="token", CLAUDE_CONFIG_DIR="externa")
        with patch.dict(os.environ, env):
            self.assertEqual(self.responder(), ("Resposta", 2, 26, 5))
        self.exec.assert_called_once()
        cmd, local, texto, evento = self.exec.call_args.args
        self.assertIs(evento, self.evento)
        self.assertFalse(Path(local).exists())
        self.assertEqual(texto, b"EntradaSinteticaX")
        self.assertNotIn("EntradaSinteticaX", " ".join(cmd))
        self.assertNotIn("--bare", cmd)
        for flag in ("--safe-mode", "--restricted", "--strict-mcp-config", "--disable-slash-commands",
                     "--no-session-persistence", "--no-chrome", "-p"):
            self.assertIn(flag, cmd)
        self.assertEqual(cmd[cmd.index("--tools") + 1], "")
        self.assertEqual(cmd[cmd.index("--permission-mode") + 1], "dontAsk")
        self.assertEqual(cmd[cmd.index("--permission-prompts") + 1], "none")
        self.assertEqual(json.loads(cmd[cmd.index("--json-schema") + 1]), assinaturas._ESQUEMA)
        self.assertIs(json.loads(cmd[cmd.index("--settings") + 1])["disableAllHooks"], True)
        ambiente = self.exec.call_args.kwargs["ambiente"]
        self.assertEqual(ambiente, self.login.call_args.kwargs["env"])
        self.assertFalse(set(ambiente).intersection(env))
        self.assertEqual(ambiente["CLAUDE_CODE_SKIP_PROMPT_HISTORY"], "1")

    def test_resposta_fora_de_contrato(self):
        for campos in (dict(subtype="error"), dict(is_error=True), dict(num_turns=3),
                       dict(permission_denials=[{}]), dict(modelUsage={"claude-haiku-4": {}}),
                       dict(usage={**self.r["usage"], "input_tokens": True}),
                       dict(usage={**self.r["usage"], "server_tool_use": dict(web_fetch_requests=1)}),
                       dict(structured_output=None), dict(structured_output=dict(texto="R", proximo=True)),
                       dict(structured_output=dict(texto="R", proximo=9)),
                       dict(structured_output=dict(texto="R", proximo=1, comando="x")),
                       dict(structured_output=dict(texto="", proximo=0))):
            self.exec.return_value = json.dumps({**self.r, **campos}).encode()
            with self.assertRaises(ValueError):
                self.responder()
        self.exec.return_value = b'{"type":"result","type":"result"}'
        with self.assertRaises(ValueError):
            self.responder()

    def test_modelo_invalido_e_cancelamento_nao_despacham(self):
        for modelo in ("--outro", "codex", "sonnet --tools"):
            with self.assertRaises(ValueError):
                self.responder(modelo)
        self.evento.set()
        with self.assertRaises(ValueError):
            self.responder()
        self.login.assert_not_called()
        self.exec.assert_not_called()

    def test_tempo_esgotado_sem_reenvio_e_sem_eco(self):
        self.exec.side_effect = subprocess.TimeoutExpired("DadoPrivadoX", 120)
        with self.assertRaises(ValueError) as erro:
            self.responder()
        self.assertNotIn("DadoPrivadoX", str(erro.exception))
        self.exec.assert_called_once()
