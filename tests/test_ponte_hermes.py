"""Ponte do Hermes sem Docker. O cliente ACP real recebe transcrições sintéticas."""

from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic
import unittest
from unittest.mock import patch

from ensaios.hermes_acp import ponte
from tests.test_cliente_hermes import INICIO, NOVA, FIM, CANCELADO, LINHAS, ACHADOS, _entrega, _parte, _fluxo
from packages.core.execucao import RespostaOmitida, TurnoInterrompido


_VOLUME = "wolf-estudo-001-" + "a" * 32
_CID = "c" * 64
_RESULTADO = dict(achados=ACHADOS, pedidos=["r00002"])
_PARTE = _parte(_entrega(_RESULTADO, consulta=[]))
_AUDITORIA = dict(agentes=1, turnos=1, modelos=1, ferramentas=0, cancelamentos=0,
                  rede=0, processos=0, bancos=0, vinculos=1, kib=182000)


class _Vigia:
    def __init__(self, segundos, interromper):
        self.interromper = interromper
        self.ativa = False

    def start(self):
        self.ativa = True

    def cancel(self):
        self.ativa = False

    def join(self):
        if self.ativa:
            raise AssertionError("Temporizador pendente.")


class _Saida(BytesIO):
    def __init__(self, fluxo, caso):
        super().__init__(fluxo.getvalue())
        self.caso = caso

    def readline(self, tamanho):
        self.caso.lidas += 1
        if self.caso.expirar == self.caso.lidas:
            self.caso.vigia.interromper()
            return b""
        return super().readline(tamanho)


class _Processo:
    def __init__(self, teste):
        self.stdin = BytesIO()
        self.stdout = _Saida(teste.fluxo, teste)
        self.stderr = BytesIO(teste.diagnostico)
        self.codigo = None
        self.final = teste.final

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.stdin.close()
        self.stdout.close()
        self.stderr.close()

    def wait(self):
        if self.codigo is None:
            self.codigo = self.final
        return self.codigo

    def poll(self):
        return self.codigo

    def kill(self):
        self.codigo = -9


class PonteTest(unittest.TestCase):
    def setUp(self):
        self.expirar = None
        self.final = 0
        self.cid = _CID
        self.lidas = 0
        self.fluxo = _fluxo(INICIO, NOVA, _PARTE, FIM)
        self.diagnostico = _fluxo(_AUDITORIA).getvalue()
        self.enterContext(patch.object(ponte.cliente, "token_hex", return_value="a" * 32))
        self.enterContext(patch.object(ponte.shutil, "which", return_value=sys.executable))
        self.enterContext(patch.object(ponte, "Timer", side_effect=self._vigia))
        self.popen = self.enterContext(patch.object(subprocess, "Popen", side_effect=self._iniciar))
        self.run = self.enterContext(patch.object(subprocess, "run", return_value=subprocess.CompletedProcess(
            [], 0, stdout=b"001\n")))

    def _vigia(self, *args):
        self.vigia = _Vigia(*args)
        return self.vigia

    def _iniciar(self, args, **opcoes):
        self.lidas = 0
        self.identificador = Path(args[args.index("--cidfile") + 1])
        if self.cid is not None:
            self.identificador.write_text(self.cid, encoding="ascii")
        self.arquivos = sorted(p.name for p in self.identificador.parent.glob("*.py"))
        self.filho = _Processo(self)
        return self.filho

    def _executar(self):
        return ponte.criar(_VOLUME)("integridade", "cobertura", LINHAS, monotonic() + 15, consulta=[])

    def test_autoriza_depois_da_sessao_e_antes_do_primeiro_byte_do_pedido(self):
        barreiras = []

        def autorizar():
            metodos = [json.loads(b)["method"] for b in self.filho.stdin.getvalue().splitlines()]
            barreiras.append((self.lidas, metodos, autorizar.fase))

        canal = ponte.criar(_VOLUME)
        for i in (1, 2):
            self.expirar = i
            with self.assertRaises(TimeoutError):
                canal("integridade", "cobertura", LINHAS, monotonic() + 15, consulta=[], antes_de_enviar=autorizar)
        self.assertEqual(barreiras, [])
        self.expirar = None
        self.assertEqual(canal("integridade", "cobertura", LINHAS, monotonic() + 15,
                               consulta=[], antes_de_enviar=autorizar), _RESULTADO)
        self.assertEqual(barreiras, [(2, ["initialize", "session/new"], "sessao")])

    def test_sessao_com_modelo_incorreto_nao_chega_a_reserva(self):
        def proibido():
            self.fail("Reserva antes de validar o modelo.")

        self.fluxo = _fluxo(INICIO, dict(NOVA, result=dict(NOVA["result"], models={"currentModelId": "outro"})))
        with self.assertRaises(RuntimeError):
            ponte.criar(_VOLUME)("integridade", "cobertura", LINHAS, monotonic() + 15, consulta=[],
                                 antes_de_enviar=proibido)

    def test_turno_real_do_cliente_sem_montar_o_projeto_ou_ambiente(self):
        with patch.dict(os.environ, DOCKER_HOST="tcp://invalid.invalid:99", DOCKER_CONTEXT="ignorar",
                        MARCADOR_PRIVADO="nao-copiar"):
            self.assertEqual(self._executar(), _RESULTADO)
        self.assertEqual(self.run.call_count, 2)
        self.assertEqual(self.popen.call_count, 1)
        args, = self.popen.call_args.args
        self.assertEqual(args[:2], [sys.executable, "--host"])
        self.assertIn(args[2], ("npipe:////./pipe/dockerDesktopLinuxEngine", "unix:///var/run/docker.sock"))
        for chamada in self.run.call_args_list:
            self.assertEqual(chamada.args[0], [*args[:3], "volume", "inspect", "--format",
                                               '{{index .Labels "wolf.study"}}', _VOLUME])
            self.assertEqual(chamada.kwargs["stderr"], subprocess.DEVNULL)
        env = self.popen.call_args.kwargs["env"]
        self.assertFalse({"DOCKER_CONTEXT", "DOCKER_HOST", "MARCADOR_PRIVADO", "PATH"} & env.keys())
        self.assertEqual(Path(env["HOME"]), self.identificador.parent)
        self.assertFalse(self.identificador.parent.exists())
        self.assertEqual(self.arquivos, ["analistas.py", "servidor.py"])
        self.assertEqual(args[-2:], ["/prova/servidor.py", "valido"])
        self.assertIn(ponte.prova.IMAGE, args)
        for valor in ("--network=none", "--read-only", "--pull=never", "--rm", "--log-driver=none",
                      "--cap-drop=ALL", "--security-opt=no-new-privileges", "--user=65534:65534",
                      "--memory=768m", "--pids-limit=64", "--cpus=1", "--init"):
            self.assertIn(valor, args)
        montagens = [args[i+1] for i, valor in enumerate(args) if valor == "--mount"]
        self.assertEqual(len(montagens), 3)
        self.assertIn(f"type=volume,source={_VOLUME},target=/runtime,readonly", montagens)
        for nome in self.arquivos:
            self.assertIn(f"type=bind,source={self.identificador.parent / nome},target=/prova/{nome},readonly",
                          montagens)
        self.assertFalse(self.vigia.ativa)
        self.assertEqual(self.filho.codigo, 0)

    def test_nome_rotulo_e_volume_substituido(self):
        for nome in (None, True, _VOLUME + ",rw", "outro", "a" * 32, _VOLUME + "\n"):
            with self.assertRaises(ValueError):
                ponte.criar(nome)
        self.run.assert_not_called()
        transporte = ponte.criar(_VOLUME)
        for resultado in (subprocess.CompletedProcess([], 0, b"002\n"), subprocess.CompletedProcess([], 1, b"001\n")):
            self.run.return_value = resultado
            with self.assertRaises(ValueError):
                ponte.criar(_VOLUME)
            with self.assertRaises(RuntimeError):
                transporte("integridade", "cobertura", LINHAS, monotonic() + 30, consulta=[])
        self.popen.assert_not_called()

    def test_rejeita_entrada_fora_do_contrato_antes_de_iniciar(self):
        transporte = ponte.criar(_VOLUME)
        fim = monotonic() + 60
        extensas = [[f"r{i:05}", "known", None, "missing", None] for i in range(1, 3000)]
        for linhas, consulta, limite in ((LINHAS, None, fim), (LINHAS, LINHAS, fim), (extensas, [], fim),
                                        (LINHAS, [], float("nan")), (LINHAS, [], True), (LINHAS, [], fim + 300),
                                        ([["r00001", "known", 1, "missing", None]], [], fim)):
            with self.assertRaises(ValueError):
                transporte("integridade", "cobertura", linhas, limite, consulta=consulta)
        with self.assertRaises(TimeoutError):
            transporte("integridade", "cobertura", LINHAS, 0, consulta=[])
        self.assertEqual(self.run.call_count, 1)
        self.popen.assert_not_called()

    def test_codigo_local_incompativel_e_cliente_ausente(self):
        with patch.object(ponte, "_SERVIDOR", "0" * 64):
            with self.assertRaises(RuntimeError):
                self._executar()
        with patch.object(ponte.shutil, "which", return_value=None), self.assertRaises(RuntimeError):
            ponte.criar(_VOLUME)
        self.popen.assert_not_called()

    def test_contagens_e_formato_do_relatorio(self):
        ponte._auditoria(BytesIO(self.diagnostico))
        for campo, n in _AUDITORIA.items():
            for errado in (not n, -1, None, str(n)):
                with self.assertRaises(ValueError):
                    ponte._auditoria(_fluxo(dict(_AUDITORIA, **{campo: errado})))
        for bruto in (b"", b"x" * 1024 + b"\n", self.diagnostico + b"\n", self.diagnostico.strip(),
                      b'{"rede":0,' + self.diagnostico[1:], _fluxo(dict(_AUDITORIA, extra=0)).getvalue()):
            with self.assertRaises(ValueError):
                ponte._auditoria(BytesIO(bruto))

    def test_saida_excedente_encerramento_invalido_e_perda_antes_do_fim(self):
        for fluxo, final in ((_fluxo(INICIO, NOVA, _PARTE, FIM, b"resto"), 0),
                              (_fluxo(INICIO, NOVA, _PARTE), 0), (_fluxo(INICIO, NOVA, _PARTE, FIM), 137)):
            self.fluxo = fluxo
            self.final = final
            with self.assertRaises(TurnoInterrompido):
                self._executar()

    def test_perda_de_prazo_so_libera_nova_tentativa_antes_do_envio(self):
        for i, erro in ((1, TimeoutError), (2, TimeoutError), (3, TurnoInterrompido), (4, TurnoInterrompido)):
            self.expirar = i
            with self.assertRaises(erro):
                self._executar()
            self.assertEqual(self.filho.codigo, -9)
            self.assertFalse(self.vigia.ativa)
            self.assertEqual(self.run.call_args.args[0][-2:], ["kill", _CID])

    def test_interrupcao_sem_identificador_confiavel_nao_mata_outro_conteiner(self):
        self.expirar = 3
        for self.cid in (None, _CID[:12], "--all", "abc", _CID + " " + _CID):
            self.run.reset_mock()
            with self.assertRaises(TurnoInterrompido):
                self._executar()
            self.assertEqual(self.run.call_count, 2)
            self.assertEqual(self.filho.codigo, -9)

    def test_contagem_divergente_e_cancelamento_nao_solicitado_recusados(self):
        self.diagnostico = _fluxo(dict(_AUDITORIA, ferramentas=1, detalhe="texto-privado")).getvalue()
        with self.assertRaises(RuntimeError) as erro:
            self._executar()
        self.assertNotIn("texto-privado", str(erro.exception))
        self.fluxo = _fluxo(INICIO, NOVA, CANCELADO)
        with self.assertRaises(RuntimeError):
            self._executar()

    def test_omissao_correlacionada(self):
        consulta = [["r00001", "known", 8, "known", 2]]
        d = dict(versao=2, pedido="a" * 32, etapa="variacao", modelo="limiar", linhas=[], consulta=consulta)
        resumo = sha256(ponte.cliente._json(d).encode()).hexdigest()
        parcial = json.dumps(dict(resumo=resumo, resultado=dict(achados=[], respostas=[])))
        self.fluxo = _fluxo(INICIO, NOVA, _parte(parcial), FIM)
        with self.assertRaises(RespostaOmitida):
            ponte.criar(_VOLUME)("variacao", "limiar", [], monotonic() + 20, consulta=consulta)

    def test_interrupcao_do_cliente_docker_sem_expor_saida(self):
        self.run.side_effect = subprocess.TimeoutExpired("nao-mostrar", 2, stderr=b"privado")
        with self.assertRaises(RuntimeError) as erro:
            ponte.criar(_VOLUME)
        self.assertNotIn("privado", str(erro.exception))
        self.assertNotIn("nao-mostrar", str(erro.exception))
