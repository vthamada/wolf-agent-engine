"""Perfil ACP interno em stdio, com lotes sintéticos e processos descartáveis."""

from copy import deepcopy
from io import BytesIO
import json
import os
from pathlib import Path
from secrets import token_hex
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from extensions.local.analistas import analisar
from packages.providers import acp
from packages.core.execucao import RespostaOmitida, TurnoCancelado, TurnoInterrompido


INTEGRIDADE = [["r00002", "known", None, "missing", None], ["r00001", "fora", None, "known", None]]
VARIACAO = [[f"r{i:05d}", "known", 10, "known", n] for i, n in enumerate((0, 10, 10, 10, 10, 12), 1)]


def _despachar(**opcoes):
    return acp.despachar("integridade", "cadastro", INTEGRIDADE, **opcoes)


def _canal(mensagens):
    return BytesIO(b"".join(json.dumps(m).encode() + b"\n" for m in mensagens))


class AgenteACPTest(unittest.TestCase):
    def test_quatro_modelos_e_vazio_em_processo_real(self):
        for etapa, modelos, linhas in (
            ("integridade", ("cobertura", "cadastro"), INTEGRIDADE),
            ("variacao", ("limiar", "robusto"), VARIACAO),
        ):
            a, b = (acp.despachar(etapa, modelo, linhas) for modelo in modelos)
            self.assertNotEqual(a, b)
            self.assertEqual(a, analisar(etapa, modelos[0], linhas))
            self.assertEqual(b, analisar(etapa, modelos[1], linhas))
        self.assertEqual(acp.despachar("variacao", "limiar", []), [])

    def test_dez_mil_linhas_e_recusa_antes_de_iniciar(self):
        linhas = [[f"r{i:05d}", "known", None, "failed", None] for i in range(10000, 0, -1)]
        achados = acp.despachar("integridade", "cadastro", linhas)
        self.assertEqual(achados, [dict(ref=f"r{i:05d}", motivo="falhou") for i in range(1, 10001)])
        with patch.object(acp, "_executar") as executar:
            for etapa, modelo, lote in (
                ("integridade", "cadastro", linhas + linhas[:1]),
                ("integridade", "cadastro", VARIACAO),
                ("integridade", "limiar", INTEGRIDADE),
                ("integridade", "externo", INTEGRIDADE),
                ("variacao", "limiar", [["texto-externo", "known", 1, "known", 2]]),
                ("variacao", "robusto", [["r00001", "known", float("inf"), "known", 2]]),
            ):
                with self.assertRaises(ValueError) as erro:
                    acp.despachar(etapa, modelo, lote)
                self.assertNotIn("texto-externo", str(erro.exception))
            for timeout in (True, 0, -1, 301, float("nan"), float("inf")):
                with self.assertRaises(ValueError):
                    _despachar(timeout=timeout)
            executar.assert_not_called()

    def test_troca_real_tem_sessao_pedido_e_ambiente_novos(self):
        checar = """import os, sys
assert sys.flags.isolated and sys.flags.dont_write_bytecode and sys.flags.no_site
assert 'WOLF_TESTE_ACP' not in os.environ
assert os.path.samefile(os.environ['HOME'], os.getcwd())
assert all(os.environ[k] == os.environ['HOME'] for k in ('USERPROFILE','TMP','TEMP','TMPDIR'))
"""
        sessoes, pedidos = set(), set()
        with patch.dict(os.environ, WOLF_TESTE_ACP="sintetico"), patch.object(acp, "_INICIO", checar + acp._INICIO):
            for _ in range(2):
                with patch.object(acp, "_enviar", wraps=acp._enviar) as enviar:
                    _despachar()
                msgs = [chamada.args[1] for chamada in enviar.call_args_list]
                self.assertEqual([m["id"] for m in msgs], [1, 2, 3, 4])
                self.assertEqual([m["method"] for m in msgs], [
                    "initialize", "session/new", "session/set_config_option", "session/prompt"])
                self.assertEqual(msgs[0]["params"]["clientCapabilities"], {})
                self.assertEqual(msgs[1]["params"]["mcpServers"], [])
                pasta = Path(msgs[1]["params"]["cwd"])
                self.assertTrue(pasta.is_absolute() and not pasta.exists())
                self.assertEqual(msgs[2]["params"]["value"], "cadastro")
                self.assertTrue(msgs[2]["params"]["sessionId"] == msgs[3]["params"]["sessionId"])
                sessoes.add(msgs[3]["params"]["sessionId"])
                pedidos.add(json.loads(msgs[3]["params"]["prompt"][0]["text"])["pedido"])
        self.assertEqual((len(sessoes), len(pedidos)), (2, 2))

    def test_tempo_esgotado_encerra_processo_real(self):
        filhos = []
        abrir = subprocess.Popen

        def vigiar(*args, **kwargs):
            filhos.append(abrir(*args, **kwargs))
            return filhos[-1]

        with patch.object(acp, "_INICIO", "import time\ntime.sleep(30)"), patch.object(subprocess, "Popen", vigiar):
            with self.assertRaises(TimeoutError):
                _despachar(timeout=0.2)
        self.assertEqual(len(filhos), 1)
        self.assertIsNotNone(filhos[0].poll())

    def test_filhos_reais_cancelamento_corte_e_omissao(self):
        # Cada filho usa o servidor local com uma única alteração na saída.
        programa = acp._INICIO.replace("sys.exit(_worker())", """from packages.providers import acp
enviar = acp._enviar
def alterar(canal, mensagem):
    if mensagem.get("id") == 4:
        ACAO
    enviar(canal, mensagem)
acp._enviar = alterar
sys.exit(_worker())
""")
        for alteracao, tipo in (
            ('mensagem = acp._resposta(4, dict(stopReason="cancelled"))', TurnoCancelado),
            ("sys.exit(0)", TurnoInterrompido),
            ("sys.exit(2)", TurnoInterrompido),
            ('mensagem = acp._resposta(3, dict(stopReason="cancelled"))', RuntimeError),
        ):
            with self.subTest(tipo=tipo), patch.object(acp, "_INICIO", programa.replace("ACAO", alteracao)):
                with self.assertRaises(RuntimeError) as erro:
                    _despachar()
                self.assertIs(type(erro.exception), tipo)
                self.assertIsNone(erro.exception.__context__)
        omitir = acp._INICIO.replace("sys.exit(_worker())", """from packages.providers import acp
acp.analisar = lambda *args, **kwargs: []
sys.exit(_worker())
""")
        with patch.object(acp, "_INICIO", omitir), self.assertRaises(RespostaOmitida):
            _despachar()

    def test_erro_identificado_antes_da_limpeza_nao_libera_alternativa(self):
        for tipo in (RespostaOmitida, TurnoCancelado, TurnoInterrompido, RuntimeError, ValueError):
            with patch.object(acp, "_executar", side_effect=tipo("texto-externo")), \
                    patch.object(acp, "monotonic", side_effect=[0, 0, 20]), self.assertRaises(RuntimeError) as erro:
                _despachar(timeout=15)
            self.assertIs(type(erro.exception), RuntimeError if tipo is ValueError else tipo)
            self.assertIsNone(erro.exception.__context__)
            self.assertNotIn("texto-externo", str(erro.exception))
        with patch.object(acp, "_executar", side_effect=TimeoutError("texto-externo")), \
                self.assertRaises(RuntimeError) as erro:
            _despachar(timeout=30)
        self.assertIs(type(erro.exception), RuntimeError)
        self.assertNotIn("texto-externo", str(erro.exception))

    def test_erro_excesso_texto_duplicatas_e_saida_adicional_sem_eco(self):
        for codigo in (
            "raise RuntimeError('texto-externo')", "print('texto-externo')",
            "import sys\nsys.stdout.buffer.write(b'a'*3000000)",
            acp._INICIO.replace("sys.exit(_worker())", "_worker()\nprint('texto-externo')"),
            acp._INICIO.replace("sys.exit(_worker())", "_worker()\nsys.exit(2)"),
        ):
            with patch.object(acp, "_INICIO", codigo):
                with self.assertRaises(RuntimeError) as erro:
                    _despachar()
                self.assertNotIn("texto-externo", str(erro.exception))
        for linha in (b'{"id":1,"id":1}\n', b'{"id":1}', b'\xff\n', b'{"a":{"b":1,"b":2}}\n'):
            with self.assertRaises(ValueError):
                acp._ler(BytesIO(linha))

    def test_zipapp_isolado_sem_checkout(self):
        raiz = Path(__file__).resolve().parents[1]
        with TemporaryDirectory(prefix="wolf-zip-acp-") as tmp:
            pacote = Path(tmp) / "WOLF.pyzw"
            with ZipFile(pacote, "w") as z:
                for nome in ("packages", "packages/providers", "extensions", "extensions/local"):
                    z.writestr(nome + "/__init__.py", "")
                for nome in ("packages/core/__init__.py", "packages/core/execucao.py", "packages/providers/acp.py",
                             "packages/providers/processo.py", "extensions/local/analistas.py"):
                    z.write(raiz / nome, nome)
                z.writestr("__main__.py", """from packages.providers.acp import despachar
achados = despachar('variacao', 'limiar', [['r00002','known',12,'known',0]])
if achados != [dict(ref='r00002', motivo='ficou_zero')]:
    raise SystemExit(1)
""")
            ambiente = {k: tmp for k in ("HOME", "USERPROFILE", "TEMP", "TMP", "TMPDIR")}
            executaveis = [Path(sys.executable)]
            if os.name == "nt":
                ambiente["SystemRoot"] = os.environ["SystemRoot"]
                pythonw = Path(sys.executable).with_name("pythonw.exe")
                if pythonw.is_file():
                    executaveis.append(pythonw)
            for python in executaveis:
                r = subprocess.run([str(python), "-I", "-B", "-S", "WOLF.pyzw"], cwd=tmp, env=ambiente,
                                   capture_output=True, timeout=35,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                self.assertEqual(r.returncode, 0)
            self.assertTrue(list(Path(tmp).iterdir()) == [pacote])


class ProtocoloACPTest(unittest.TestCase):
    def setUp(self):
        self.sid = token_hex(16)
        self.chave = token_hex(16)
        self.pedidos = [
            acp._pedido(1, "initialize", acp._CLIENTE),
            acp._pedido(2, "session/new", dict(cwd=os.getcwd(), mcpServers=[])),
            acp._escolha(self.sid, "cadastro"),
            acp._turno(self.sid, self.chave, "integridade", "cadastro", INTEGRIDADE),
        ]
        self.achados = analisar("integridade", "cadastro", INTEGRIDADE)
        self.respostas = [
            acp._resposta(1, acp._AGENTE),
            acp._sessao(self.sid),
            acp._resposta(3, dict(configOptions=acp._opcoes("cadastro"))),
            acp._entrega(self.pedidos[-1], self.achados),
            acp._resposta(4, dict(stopReason="end_turn")),
        ]

    def cliente(self, respostas, codigo=0):
        filho = SimpleNamespace(stdin=BytesIO(), stdout=_canal(respostas), wait=lambda: codigo)
        with patch.object(acp, "token_hex", return_value=self.chave):
            return acp._cliente(filho, os.getcwd(), "integridade", "cadastro", INTEGRIDADE)

    def test_agente_recusa_permissoes_caminho_mcp_sessao_modelo_e_turno_extra(self):
        with patch.object(acp, "token_hex", return_value=self.sid):
            saida = BytesIO()
            acp._atender(_canal(self.pedidos), saida)
            self.assertTrue([json.loads(linha) for linha in saida.getvalue().splitlines()] == self.respostas)
            with patch.object(acp, "analisar", wraps=analisar) as calcular:
                for i, campos in (
                    (0, dict(protocolVersion=2)), (0, dict(clientCapabilities=dict(terminal=True))),
                    (1, dict(cwd="outro")), (1, dict(mcpServers=[{}])),
                    (2, dict(value="outro")), (2, dict(value="cobertura")),
                    (3, dict(sessionId=token_hex(16))), (3, dict(caminho="externo")),
                ):
                    pedidos = deepcopy(self.pedidos)
                    pedidos[i]["params"].update(campos)
                    with self.assertRaises(ValueError):
                        acp._atender(_canal(pedidos), BytesIO())
                calcular.assert_not_called()
                with self.assertRaises(ValueError):
                    acp._atender(_canal(self.pedidos + self.pedidos[-1:]), BytesIO())
                self.assertEqual(calcular.call_count, 1)

    def test_cliente_recusa_versao_ferramenta_sessao_modelo_erro_e_fim_incompleto(self):
        self.assertEqual(self.cliente(self.respostas), self.achados)
        for i, campos in (
            (0, dict(id=True)), (0, dict(result=dict(acp._AGENTE, protocolVersion=2))),
            (0, dict(result=dict(acp._AGENTE, authMethods=[{}]))),
            (1, dict(error={"code": -1})), (2, dict(result=dict(configOptions=acp._opcoes("cobertura")))),
            (3, dict(method="session/request_permission")), (3, dict(method="fs/read_text_file")),
            (3, dict(params=dict(self.respostas[3]["params"], sessionId=token_hex(16)))),
            (4, dict(result=dict(stopReason="cancelled", extra="externo"))), (4, dict(id=3)),
        ):
            respostas = deepcopy(self.respostas)
            respostas[i].update(campos)
            with self.assertRaises(ValueError):
                self.cliente(respostas)
        with self.assertRaises(ValueError):
            self.cliente(self.respostas[:4] + self.respostas[3:])
        for n in range(len(self.respostas)):
            with self.assertRaises(TurnoInterrompido):
                self.cliente(self.respostas[:n])

    def test_cancelamento_exige_turno_atual_e_fechamento_limpo(self):
        cancelar = acp._resposta(4, dict(stopReason="cancelled"))
        for n in (3, 4):
            fluxo = self.respostas[:n] + [cancelar]
            with self.assertRaises(TurnoCancelado):
                self.cliente(fluxo)
            with self.assertRaises(TurnoInterrompido):
                self.cliente(fluxo, codigo=2)
            for invalido in (fluxo + [cancelar], fluxo[:-1] + [dict(cancelar, id=4.0)],
                             fluxo[:-1] + [dict(cancelar, id=3)], fluxo[:-1] + [dict(cancelar, extra=True)]):
                with self.assertRaises(ValueError):
                    self.cliente(invalido)
        with self.assertRaises(ValueError):
            self.cliente(self.respostas[:3] + self.respostas[-1:])
        with self.assertRaises(TurnoInterrompido):
            self.cliente(self.respostas, codigo=2)

    def test_vigia_so_libera_alternativa_antes_da_primeira_resposta_do_turno(self):
        cancelar = acp._resposta(4, dict(stopReason="cancelled"))
        for respostas, tipo in (
            (self.respostas[:3], TimeoutError),
            (self.respostas[:3] + [cancelar], TurnoInterrompido),
            (self.respostas[:4] + [cancelar], TurnoInterrompido),
            (self.respostas[:4], TurnoInterrompido),
            (self.respostas, TurnoInterrompido),
        ):
            with self.subTest(mensagens=len(respostas), tipo=tipo), patch("packages.providers.processo.Timer") as vigia, \
                    patch.object(subprocess, "Popen") as abrir, patch.object(acp, "token_hex", return_value=self.chave):
                filho = abrir.return_value.__enter__.return_value
                filho.poll.return_value = None
                canal = _canal(respostas)

                def expirar():
                    # Dispara o vigia exatamente na leitura ou espera que travaria.
                    vigia.call_args.args[1]()
                    filho.poll.return_value = -9
                    return -9

                def ler(limite):
                    linha = canal.readline(limite)
                    if not linha:
                        expirar()
                    return linha

                filho.stdout.readline.side_effect = ler
                filho.stdout.read.return_value = b""
                filho.wait.side_effect = expirar
                with self.assertRaises(tipo) as erro:
                    _despachar()
                self.assertIs(type(erro.exception), tipo)
                self.assertIsNone(erro.exception.__context__)
                filho.kill.assert_called_once()

    def test_cliente_recusa_replay_omissao_e_motivo_plausivel_mas_falso(self):
        outro = acp._turno(self.sid, token_hex(16), "integridade", "cadastro", INTEGRIDADE)
        a, b = self.achados
        for turno, achados in (
            (outro, self.achados), (self.pedidos[-1], [a]), (self.pedidos[-1], [b, a]),
            (self.pedidos[-1], [a, dict(b, motivo="falhou")]),
            (self.pedidos[-1], [a, dict(b, ref="r00003")]),
            (self.pedidos[-1], [a, dict(b, extra="externo")]),
        ):
            respostas = deepcopy(self.respostas)
            respostas[3] = acp._entrega(turno, achados)
            with self.assertRaises(ValueError):
                self.cliente(respostas)


if __name__ == "__main__":
    unittest.main()
