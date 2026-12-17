"""Contratos de API com dados locais. Nenhuma dependência de rede."""

import json
import unittest

from packages.providers.contratos_ia import MODELOS, interpretar, requisicao, simulada


class ContratosIATest(unittest.TestCase):
    def recusar(self, funcao, *args):
        with self.assertRaises(ValueError) as captura:
            funcao(*args)
        self.assertEqual(str(captura.exception), "Contrato de homologação inválido.")

    def test_sondas_fixas_sem_credenciais_ou_ferramentas(self):
        alvos = {
            "openai": ("api.openai.com", "/v1/responses"),
            "anthropic": ("api.anthropic.com", "/v1/messages"),
            "gemini": ("generativelanguage.googleapis.com", "/v1beta/models/gemini-3.5-flash-lite:generateContent"),
        }
        self.assertEqual(MODELOS.keys(), alvos.keys())
        for p, (m,) in MODELOS.items():
            for agente in ("integridade", "variacao"):
                with self.subTest(p=p, agente=agente):
                    r = requisicao(p, m, agente)
                    self.assertEqual((r["host"], r["caminho"]), alvos[p])
                    self.assertEqual(set(r["cabecalhos"]) - {"Content-Type"},
                                     {"anthropic-version"} if p == "anthropic" else set())
                    self.assertIn(agente, json.dumps(r))
                    self.assertIn(m, json.dumps(r))
                    self.assertNotIn("tools", json.dumps(r))
                    corpo = r["corpo"]
                    if p == "openai":
                        self.assertIs(corpo["store"], False)
                        self.assertEqual(corpo["max_output_tokens"], 128)
                    elif p == "anthropic":
                        self.assertEqual(corpo["max_tokens"], 128)
                    else:
                        self.assertEqual(corpo["generationConfig"]["maxOutputTokens"], 128)
                    corpo.clear()
                    self.assertTrue(requisicao(p, m, agente)["corpo"])

    def test_entrada_fechada_e_erro_fixo(self):
        for p, (m,) in MODELOS.items():
            for invalido in (None, [], {}, "dado-externo", m + "/extra"):
                self.recusar(requisicao, p, m, invalido)
                self.recusar(requisicao, p, invalido, "integridade")
                self.recusar(simulada, invalido, m)
                self.recusar(interpretar, p, m, invalido)
            for outro, (modelo,) in MODELOS.items():
                if outro != p:
                    self.recusar(interpretar, p, m, simulada(outro, modelo))
                    self.recusar(simulada, p, modelo)

    def test_resposta_de_outro_modelo_ou_sem_uso(self):
        for p, (m,) in MODELOS.items():
            r = simulada(p, m)
            self.assertEqual(interpretar(p, m, r), (24, 4, True))
            self.recusar(interpretar, p, m, dict(r, error="dado-externo"))
            campo = "usageMetadata" if p == "gemini" else "usage"
            for uso in (None, "dado-externo", {}, []):
                self.recusar(interpretar, p, m, {**r, campo: uso})
            r["modelVersion" if p == "gemini" else "model"] = m + "-outro"
            self.recusar(interpretar, p, m, r)

    def test_resposta_incorreta_preserva_uso_valido(self):
        for p, (m,) in MODELOS.items():
            r = simulada(p, m)
            if p == "openai":
                parte = r["output"][0]["content"][0]
            elif p == "anthropic":
                parte = r["content"][0]
            else:
                parte = r["candidates"][0]["content"]["parts"][0]
            parte["text"] = "WOLF_OK dado-externo"
            self.assertEqual(interpretar(p, m, r), (24, 4, False))
            parte.clear()
            self.recusar(interpretar, p, m, r)

    def test_contagens_invalidas_ou_acima_do_teto(self):
        for p, (m,) in MODELOS.items():
            for n in (None, "1", True, False, 1.5, -1, 0, 129, 2**64):
                r = simulada(p, m)
                if p == "gemini":
                    r["usageMetadata"].update(candidatesTokenCount=n, thoughtsTokenCount=0)
                    if type(n) is int:
                        r["usageMetadata"]["totalTokenCount"] = 24 + n
                else:
                    r["usage"]["output_tokens"] = n
                    if p == "openai" and type(n) is int:
                        r["usage"]["total_tokens"] = 24 + n
                self.recusar(interpretar, p, m, r)

    def test_raciocinio_sem_cobranca_dupla(self):
        for p, chave in (("openai", "reasoning_tokens"), ("anthropic", "thinking_tokens")):
            m, = MODELOS[p]
            r = simulada(p, m)
            r["usage"]["output_tokens_details"] = {chave: 2}
            self.assertEqual(interpretar(p, m, r), (24, 4, True))
            r["usage"]["output_tokens_details"] = {chave: 5}
            self.recusar(interpretar, p, m, r)
        m, = MODELOS["gemini"]
        r = simulada("gemini", m)
        r["usageMetadata"].update(thoughtsTokenCount=8, totalTokenCount=35)
        self.assertEqual(interpretar("gemini", m, r), (24, 11, True))
        del r["usageMetadata"]["thoughtsTokenCount"]
        self.recusar(interpretar, "gemini", m, r)

    def test_ferramentas_cache_e_incompletudes(self):
        for p, (m,) in MODELOS.items():
            r = simulada(p, m)
            if p == "openai":
                self.recusar(interpretar, p, m, dict(r, status="incomplete"))
                self.recusar(interpretar, p, m, dict(r, service_tier="priority"))
                self.recusar(interpretar, p, m, dict(r, output=[*r["output"], dict(type="function_call")]))
                r["usage"]["input_tokens_details"]["cache_write_tokens"] = 4
            elif p == "anthropic":
                self.recusar(interpretar, p, m, dict(r, stop_reason="max_tokens"))
                self.recusar(interpretar, p, m, dict(r, content=[dict(type="tool_use")]))
                r["usage"]["server_tool_use"] = dict(web_fetch_requests=1)
                self.recusar(interpretar, p, m, r)
                r["usage"].update(server_tool_use=None, cache_creation_input_tokens=10)
            else:
                r["candidates"][0]["finishReason"] = "SAFETY"
                self.recusar(interpretar, p, m, r)
                r["candidates"][0]["finishReason"] = "STOP"
                r["usageMetadata"]["toolUsePromptTokenCount"] = 1
            self.recusar(interpretar, p, m, r)
