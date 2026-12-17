"""Testes de contrato sem ler a conta do dispositivo nem executar cliente externo."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from packages.providers import assinaturas
from packages.orchestration.fila import Fila
from packages.providers.ia import ErroIA, Homologacao
from tests.test_ia import LOCAL, perfis


class AssinaturasTest(unittest.TestCase):
    def setUp(self):
        self.conta = dict(type="chatgpt", planType="plus")
        self.cota = dict(limitId="codex", credits=dict(hasCredits=False, unlimited=False),
                         primary=dict(usedPercent=20), secondary=None)
        self.inicio = dict(type="thread.started")
        self.turno = dict(type="turn.started")
        self.aviso = dict(type="item.completed", item=dict(type="error", severity="warning"))
        self.mensagem = dict(type="item.completed", item=dict(type="agent_message", text="1"))
        self.fim = dict(type="turn.completed", usage=dict(input_tokens=42, output_tokens=5))

    def interpretar(self, *eventos):
        linhas = "\n".join(json.dumps(e) for e in eventos).encode()
        return assinaturas._interpretar(linhas, "1")

    def test_eventos_antes_do_turno_e_uso(self):
        self.assertEqual(self.interpretar(self.inicio, self.aviso, self.turno, self.mensagem, self.fim),
                         (42, 5, True))
        self.mensagem["item"]["text"] = "outra"
        self.assertEqual(self.interpretar(self.inicio, self.turno, self.mensagem, self.fim), (42, 5, False))

    def test_sem_fim_valido_ou_com_ferramenta_nao_aceita(self):
        for e in [dict(type="turn.failed"), dict(type="error"), dict(type="item.completed",
                  item=dict(type="command_execution")), self.aviso, self.mensagem, self.turno]:
            with self.assertRaises(ValueError):
                self.interpretar(self.inicio, self.turno, e, self.mensagem, self.fim)
        with self.assertRaises(ValueError):
            self.interpretar(self.inicio, self.turno, self.mensagem)

    def test_cota_incompleta_ou_excedente_bloqueia(self):
        def validar(**kw):
            return assinaturas._validar(self.conta, {"rateLimits": dict(self.cota, **kw)})

        self.assertIs(validar()["api"], False)
        for dados in (dict(credits={}), dict(credits=dict(hasCredits=True, unlimited=False)),
                      dict(credits=dict(unlimited=True, hasCredits=False)), dict(primary=dict(usedPercent=90)),
                      dict(secondary=dict(usedPercent=100)), dict(spendControlReached=True),
                      dict(limitId="outro"), dict(rateLimitReachedType="limite")):
            with self.assertRaises(ValueError):
                validar(**dados)
        self.conta["type"] = "apikey"
        with self.assertRaises(ValueError):
            validar()

    def test_percentuais_por_janela_do_titular(self):
        with patch.object(assinaturas, "_canal") as canal:
            enviar = canal.return_value.__enter__.return_value
            for atual, saldos in [(None, [85]), (dict(usedPercent=35), [85,65])]:
                enviar.side_effect = [
                    {"account": dict(self.conta, email="teste@example.invalid")},
                    {"rateLimits": dict(self.cota, primary=dict(usedPercent=15), secondary=atual)},
                    dict(data=[dict(model="teste")])]
                self.assertEqual(assinaturas.modelos_chatgpt(medir=True), ("teste@example.invalid", ["teste"], saldos))

    def test_controle_de_ambiente(self):
        with patch.dict("os.environ", {"OPENAI_API_KEY": "isca", "CODEX_HOME": "isca", "HTTP_PROXY": "isca"}):
            self.assertNotIn("isca", assinaturas._ambiente().values())

    def test_catalogo_confere_franquia_filtra_pagina_e_prioriza_padrao(self):
        pagina = dict(data=[dict(model="teste.1", hidden=False), dict(model="invisivel", hidden=True),
                            dict(model="voz", inputModalities=["audio"]), dict(model="--argumento"),
                            dict(model="../pasta"), dict(model="teste.1")], nextCursor="pagina2")
        fim = dict(data=[dict(model="teste-2", isDefault=True)], nextCursor=None)
        with patch.object(assinaturas, "_canal") as canal:
            enviar = canal.return_value.__enter__.return_value
            enviar.side_effect = [{"account": self.conta}, {"rateLimits": self.cota}, pagina, fim]
            self.assertEqual(assinaturas.modelos_chatgpt(), ["teste-2", "teste.1"])
            self.assertEqual([c.args[1] for c in enviar.call_args_list],
                             ["account/read", "account/rateLimits/read", "model/list", "model/list"])
            self.assertEqual(enviar.call_args.args[2], dict(cursor="pagina2", modelProvider="openai",
                                                             includeHidden=False, limit=100))
            for paginas in ([pagina, pagina], [dict(data=[])], [dict(data=None)]):
                enviar.side_effect = [{"account": self.conta}, {"rateLimits": self.cota}, *paginas]
                with self.assertRaises(ValueError):
                    assinaturas.modelos_chatgpt()
            enviar.reset_mock()
            enviar.side_effect = [{"account": dict(type="apikey")}, {"rateLimits": self.cota}]
            with self.assertRaises(ValueError):
                assinaturas.modelos_chatgpt()
            self.assertEqual(enviar.call_count, 2)

    def saida_codex(self, resposta):
        mensagem = dict(type="item.completed", item=dict(type="agent_message", text=resposta))
        return b"\n".join(json.dumps(e).encode() for e in [self.inicio, self.turno, mensagem, self.fim])

    @patch.object(assinaturas, "_codex", return_value="cliente-ficticio")
    @patch("subprocess.Popen")
    def test_turno_efemero_sem_api_e_somente_entrada_padrao(self, popen, cliente):
        def iniciar(cmd, **kwargs):
            self.assertNotIn("pergunta-ficticia", str(cmd))
            self.assertEqual(cmd[-1], "-")
            for opcao in ("--ignore-user-config", "--ephemeral", "--json", 'forced_login_method="chatgpt"',
                          'model_provider="openai"', 'web_search="disabled"', 'approval_policy="never"',
                          'history.persistence="none"', "features.view_image=false"):
                self.assertIn(opcao, cmd)
            self.assertEqual(cmd[cmd.index("--sandbox")+1], "read-only")
            self.assertEqual(cmd[cmd.index("--model")+1], "teste-2")
            for recurso in ("shell_tool", "apps", "hooks", "memories", "plugins", "multi_agent", "multi_agent_v2"):
                self.assertEqual(cmd[cmd.index(recurso)-1], "--disable")
            esquema = Path(cmd[cmd.index("--output-schema")+1])
            self.assertEqual(esquema.parent, Path(kwargs["cwd"]))
            self.assertNotEqual(esquema.parent, Path.cwd())
            self.assertEqual(json.loads(esquema.read_bytes()), assinaturas._ESQUEMA)
            self.assertNotIn("OPENAI_API_KEY", kwargs["env"])
            return popen.return_value

        popen.side_effect = iniciar
        cli = popen.return_value.__enter__.return_value
        cli.returncode = 0
        cli.communicate.return_value = self.saida_codex(json.dumps(dict(texto="Revisão", proximo=8))), None
        self.assertEqual(assinaturas.responder_chatgpt("pergunta-ficticia", "teste-2", Event()),
                         ("Revisão", 8, 42, 5))
        cli.communicate.assert_called_once_with(input=b"pergunta-ficticia")
        self.assertFalse(Path(popen.call_args.kwargs["cwd"]).exists())

    def test_turno_recusa_modelo_arbitrario_e_cancelamento_previo(self):
        cancelar = Event()
        with patch.object(assinaturas, "_codex") as cliente:
            for nome in ("--help", "/tmp", "modelo\n", "modelo nome", "", "a"*97, 1):
                with self.assertRaises(ValueError):
                    assinaturas.responder_chatgpt("isca", nome, cancelar)
            cancelar.set()
            with self.assertRaises(ValueError):
                assinaturas.responder_chatgpt("isca", "modelo", cancelar)
            cliente.assert_not_called()

    @patch.object(assinaturas, "_codex", return_value="cliente-ficticio")
    @patch.object(assinaturas, "_executar")
    def test_turno_confere_esquema_e_nao_expoe_resposta(self, executar, cliente):
        invalidos = [dict(texto="isca", proximo=v) for v in (-1, 9, True, 2.0, "1")]
        invalidos.extend([dict(texto=v, proximo=0) for v in ("", " ", "x"*12001, None, ["isca"])])
        invalidos.extend([dict(texto="isca"), dict(texto="isca", proximo=1, comando="isca")])
        for resposta in ["isca", '{"texto":"isca","proximo":1,"proximo":2}', *map(json.dumps, invalidos)]:
            executar.return_value = self.saida_codex(resposta)
            with self.assertRaisesRegex(ValueError, "^Sem confirmação do turno[.]$"):
                assinaturas.responder_chatgpt("isca", "modelo", Event())
        executar.side_effect = OSError("isca")
        with self.assertRaisesRegex(ValueError, "^Sem confirmação do turno[.]$"):
            assinaturas.responder_chatgpt("isca", "modelo", Event())

    @patch.object(assinaturas, "_codex", return_value="cliente-ficticio")
    @patch("subprocess.Popen")
    def test_cancelamento_e_prazo_encerram_processo(self, popen, cliente):
        for prazo in (0, 120):
            cancelar, morto = Event(), Event()
            cli = Mock(returncode=0)
            popen.return_value.__enter__.return_value = cli
            cli.kill.side_effect = morto.set

            def bloquear(input):
                if prazo:
                    cancelar.set()
                self.assertTrue(morto.wait(5))
                return self.saida_codex(json.dumps(dict(texto="isca", proximo=0))), None

            cli.communicate.side_effect = bloquear
            with patch.object(assinaturas, "_PRAZO", prazo), self.assertRaises(ValueError):
                assinaturas.responder_chatgpt("isca", "modelo", cancelar)
            cli.kill.assert_called_once()
            cli.communicate.assert_called_once()

    def test_diagnostico_descarta_identidade_e_recusa_falha(self):
        from subprocess import CompletedProcess
        info = dict(loggedIn=True, authMethod="claude.ai", subscriptionType="pro", email="isca")
        with (patch.object(assinaturas, "exigir_franquia", side_effect=ValueError()),
              patch.object(assinaturas, "_cliente", side_effect=lambda nome: nome),
              patch("subprocess.run", side_effect=[CompletedProcess([], 0, json.dumps(info)), OSError()])):
            d = assinaturas.diagnosticar()
        self.assertNotIn("isca", str(d))
        self.assertEqual(d["codex"]["franquia"], "nao_confirmada")
        self.assertEqual(d["claude-code"]["acesso"], "assinatura_identificada")
        self.assertEqual(d["antigravity"]["acesso"], "nao_confirmado")
        self.assertTrue(all(x["api"] is False for x in d.values()))

    def test_antigravity_exige_sucesso_documentado_sem_expor_resposta(self):
        from subprocess import CompletedProcess
        for dados, ok in [(dict(status="SUCCESS", response="isca"), True),
                          (dict(status="FAILED", response="isca"), False),
                          (dict(status="SUCCESS", response="isca", error="isca"), False),
                          (dict(status="SUCCESS", response=" "), False),
                          (dict(status="SUCCESS", response={"id": "isca"}), False)]:
            with (patch.object(assinaturas, "exigir_franquia", side_effect=ValueError()),
                  patch.object(assinaturas, "_cliente", side_effect=lambda nome: nome),
                  patch("subprocess.run", side_effect=[OSError(), CompletedProcess([], 0, json.dumps(dados))])):
                d = assinaturas.diagnosticar()["antigravity"]
            self.assertEqual(d["acesso"] == "consulta_de_uso_disponivel", ok)
            self.assertEqual(d["sonda"], "bloqueada")
            self.assertNotIn("isca", str(d))

    def test_sonda_nao_repete_e_nao_usa_api(self):
        with TemporaryDirectory() as pasta:
            fila = Fila(Path(pasta), "org", "teste")
            fila.configurar_time("teste", LOCAL, 2)
            h = Homologacao(fila)
            h.salvar("teste", 1, 0, 10000, perfis(("codex", 1), ("openai", 9000)))
            h.limitar("teste", 1, 1, 0, 1, 1, 0)
            with (patch.object(assinaturas, "exigir_franquia") as quota,
                  patch.object(assinaturas, "_provar", return_value=(100, 8, True)) as provar):
                with self.assertRaises(ErroIA):
                    h.provar_codex("teste", 1, 1, "variacao", uuid4().hex)
                pedido = uuid4().hex
                quota.side_effect = ValueError()
                with self.assertRaises(ValueError):
                    h.provar_codex("teste", 1, 1, "integridade", pedido, politica=1)
                self.assertFalse(h.historico("teste"))
                quota.side_effect = None
                r = h.provar_codex("teste", 1, 1, "integridade", pedido, politica=1)
                self.assertEqual(r, h.provar_codex("teste", 1, 1, "integridade", pedido))
                self.assertEqual((r["consumo"], r["entrada"], r["custo"]), (1, 100, None))
                with self.assertRaises(ErroIA):
                    h.provar_codex("teste", 1, 1, "integridade", uuid4().hex, politica=1)
                provar.assert_called_once_with("integridade")
                saldo = h.painel("teste")
                self.assertEqual((saldo["gasto"], saldo["perfis"]["integridade"]["saldo"]), (0, 1))
