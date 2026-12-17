"""Exercita a fronteira do ambiente Linux. O ensaio real é optativo e não baixa imagens."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import PurePosixPath
import stat
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic, sleep
import unittest
from unittest.mock import patch
from uuid import uuid4

from packages.computer import ambientes051 as ambientes


_A, _B = "a" * 32, "b" * 32


def pedido(agente=_A, codigo="print(1)"):
    return dict(acao="analisar", confirmar=True, agente=agente, codigo=codigo, id=str(uuid4()))


class AmbientesTest(unittest.TestCase):
    def setUp(self):
        self.a = ambientes.Ambientes()
        self.addCleanup(self.a.fechar)

    def test_linux_somente_cli_e_socket_nativos(self):
        def arquivos(pasta):
            modo = stat.S_IFDIR | 0o755
            if pasta.name == "docker":
                modo = stat.S_IFREG | 0o755
            elif pasta.name == "docker.sock":
                modo = stat.S_IFSOCK | 0o660
            return SimpleNamespace(st_mode=modo, st_uid=0)

        with (patch.object(ambientes.sys, "platform", "linux"),
              patch.object(ambientes, "Path", PurePosixPath),
              patch.object(PurePosixPath, "exists", return_value=False, create=True) as existe,
              patch.object(PurePosixPath, "resolve", lambda p, strict: p, create=True),
              patch.object(PurePosixPath, "lstat", arquivos, create=True),
              patch.object(os, "getuid", return_value=1000, create=True) as uid,
              patch.object(os, "geteuid", return_value=1000, create=True),
              patch.object(os, "access", return_value=True),
              patch.dict(os.environ, DOCKER_HOST="tcp://example.invalid", DOCKER_CONTEXT="outro")):
            cli, opcoes = ambientes._cliente("/temporario")
            self.assertEqual(cli, ["/usr/bin/docker", "--host", "unix:///var/run/docker.sock"])
            self.assertEqual(set(opcoes["env"]), {"HOME", "TMPDIR", "DOCKER_CONFIG"})
            self.assertFalse(any("docker.sock" in x for x in ambientes._LIMITES))
            for nome, mudanca in (("docker", {"st_uid": 1000}), ("docker", {"st_mode": stat.S_IFREG | 0o777}),
                                  ("docker.sock", {"st_mode": stat.S_IFSOCK | 0o666}),
                                  ("docker.sock", {"st_mode": stat.S_IFREG | 0o660})):
                def simular(pasta):
                    info = arquivos(pasta)
                    if pasta.name == nome:
                        vars(info).update(mudanca)
                    return info
                with patch.object(PurePosixPath, "lstat", simular), self.assertRaises(ValueError):
                    ambientes._linux()
            existe.return_value = True
            with self.assertRaises(ValueError):
                ambientes._linux()
            existe.return_value, uid.return_value = False, 0
            with self.assertRaises(ValueError):
                ambientes._linux()

    def test_validacao_antes_de_criar(self):
        with patch.object(ambientes, "_analisar") as analisar:
            for opcoes in (dict(confirmar=1), dict(confirmar=False), dict(id="antigo"),
                           dict(codigo=" "), dict(codigo="á" * 16385), dict(codigo="a\n" * 4097),
                           dict(codigo="a\0b"), dict(acao="executar"), dict(imagem="outra"),
                           dict(comando="python"), dict(mount="pasta"), dict(rede=True)):
                with self.assertRaises(ValueError):
                    self.a.executar(dict(pedido(), **opcoes), _A)
            with self.assertRaises(PermissionError):
                self.a.executar(pedido(), _B)
            with self.assertRaises(PermissionError):
                self.a.executar(pedido(agente=""), "")
            analisar.assert_not_called()

    def test_idempotencia_e_separacao(self):
        d = pedido(codigo="texto_privado=123")
        with patch.object(ambientes, "_analisar", return_value=("concluido", {"valido": True})) as analisar:
            p = self.a.executar(d, _A)
            p["resultado"]["valido"] = False
            self.assertTrue(self.a.executar(d, _A)["resultado"]["valido"])
            with self.assertRaises(ValueError):
                self.a.executar(dict(d, codigo="codigo alterado"), _A)
            with self.assertRaises(PermissionError):
                self.a.executar(dict(d, agente=_B), _B)
            self.assertIsNone(self.a.executar(dict(acao="estado", agente=_B), _B)["resultado"])
            self.assertNotIn("texto_privado", str(self.a._pedidos))
            analisar.assert_called_once()

    def test_cancelamento_e_resultado_atrasado(self):
        def aguardar(codigo, parar):
            iniciou.set()
            self.assertTrue(parar.wait(5))
            return "concluido", {"valido": True}
        iniciou = Event()
        d = pedido()
        with patch.object(ambientes, "_analisar", side_effect=aguardar) as analisar, ThreadPoolExecutor(1) as pool:
            f = pool.submit(self.a.executar, d, _A)
            self.assertTrue(iniciou.wait(5))
            self.assertTrue(self.a.executar(d, _A)["ativo"])
            with self.assertRaises(ValueError):
                self.a.executar(pedido(), _A)
            with self.assertRaises(PermissionError):
                self.a.executar(dict(acao="cancelar", agente=_B, id=d["id"]), _B)
            self.a.executar(dict(acao="cancelar", agente=_A, id=d["id"]), _A)
            r = f.result(timeout=5)
            self.assertEqual((r["estado"], r["resultado"]), ("cancelado", None))
            self.assertEqual(self.a.executar(d, _A), r)
            analisar.assert_called_once()

    def test_limite_e_parada_geral(self):
        sinais = {b"1": Event(), b"2": Event()}
        def aguardar(codigo, parar):
            sinais[codigo].set()
            self.assertTrue(parar.wait(5))
            raise InterruptedError
        with patch.object(ambientes, "_analisar", side_effect=aguardar), ThreadPoolExecutor(2) as pool:
            tarefas = [pool.submit(self.a.executar, pedido(agente, str(i)), agente)
                       for i, agente in enumerate((_A, _B), 1)]
            self.assertTrue(all(e.wait(5) for e in sinais.values()))
            with self.assertRaises(ValueError):
                self.a.executar(pedido("c"*32), "c"*32)
            self.a.parar()
            for tarefa in tarefas:
                self.assertEqual(tarefa.result(5)["estado"], "cancelado")
        self.a.fechar()
        with self.assertRaises(ValueError):
            self.a.executar(pedido(), _A)

    def test_nao_envia_codigo_na_linha_de_comando(self):
        d = pedido(codigo="variavel_privada=12")
        chamadas = []
        def chamar(cli, opcoes, args, fim, **kw):
            chamadas.append(args)
            self.assertNotIn(d["codigo"], " ".join(args))
            if args[0] == "image":
                return b"linux amd64 null"
            if args[0] == "create":
                for proibido in ("--volume", "--mount", "--privileged", "--env"):
                    self.assertNotIn(proibido, args)
                for obrigatorio in ("--pull=never", "--rm", "--network=none", "--read-only",
                                    "--user=65534:65534", "--log-driver=none", "--cap-drop=ALL",
                                    "--security-opt=no-new-privileges=true", ambientes._IMAGEM):
                    self.assertIn(obrigatorio, args)
                return b"1" * 64
            if args[0] == "start":
                self.assertEqual(kw["codigo"], d["codigo"].encode())
                return b'{"texto":"resposta privada"}'
            self.assertEqual(args[0], "ps")
            return b""
        with patch.object(ambientes, "_cliente", return_value=([], {})), \
                patch.object(ambientes, "_chamar", side_effect=chamar):
            r = self.a.executar(d, _A)
        self.assertEqual([a[0] for a in chamadas], ["image", "create", "start", "ps"])
        self.assertEqual(r["estado"], "indisponivel")
        self.assertNotIn("privada", str(r))

    def test_recusa_imagem_ou_cli_diferente(self):
        with patch.object(ambientes, "_cliente", side_effect=ValueError("CLI")):
            self.assertEqual(self.a.executar(pedido(), _A)["estado"], "indisponivel")
        with patch.object(ambientes, "_cliente", return_value=([], {})), \
                patch.object(ambientes, "_chamar", return_value=b"linux amd64 {}") as chamar:
            self.assertEqual(self.a.executar(pedido(), _A)["estado"], "indisponivel")
            chamar.assert_called_once()

    def test_nao_remove_outro_nem_repete_incerteza(self):
        with patch.object(ambientes, "_chamar", return_value=b"f" * 64) as chamar:
            self.assertFalse(ambientes._descartar([], {}, "marca", b"3"*64))
            chamar.assert_called_once()
        with patch.object(ambientes, "_analisar", return_value=("incerto", None)) as analisar:
            d = pedido()
            p = self.a.executar(d, _A)
            self.assertEqual(p, self.a.executar(d, _A))
            with self.assertRaises(ValueError):
                self.a.executar(pedido(), _A)
            analisar.assert_called_once()


@unittest.skipUnless(os.environ.get("WOLF_TESTE_DOCKER_LOCAL") == "1", "requer Docker local conferido")
class DockerLocalTest(unittest.TestCase):
    def test_dois_agentes_sintaxe_sem_execucao(self):
        a = ambientes.Ambientes()
        self.addCleanup(a.fechar)
        d = pedido(codigo="import sys\nraise SystemExit(5)\nclass C:\n    async def f(self): pass")
        with ThreadPoolExecutor(2) as pool:
            um = pool.submit(a.executar, d, _A)
            dois = pool.submit(a.executar, pedido(_B, "x=1\ndef :"), _B)
            r1, r2 = um.result(40), dois.result(40)
        self.assertEqual(r1["resultado"], dict(valido=True, linha=0, coluna=0, linhas=4,
                                               funcoes=1, classes=1, imports=1))
        self.assertFalse(r2["resultado"]["valido"])
        self.assertEqual(r2["resultado"]["linha"], 2)
        self.assertEqual(a.executar(d, _A), r1)
        self.assertEqual(a.executar(dict(acao="estado", agente=_B), _B), r2)

    def test_cancelar_conteiner_real(self):
        a, d, ids = ambientes.Ambientes(), pedido(), []
        self.addCleanup(a.fechar)
        criado = Event()
        original = ambientes._chamar
        def observar(cli, opcoes, args, fim, **kw):
            if args[0] == "start":
                ids.append(args[-1])
                criado.set()
            return original(cli, opcoes, args, fim, **kw)
        # Só nesta prova, o programa fixo aguarda para que o teste cancele um contêiner ativo.
        fixo = ambientes._ANALISE.replace("signal.alarm(8)", "signal.alarm(12)\nimport time\ntime.sleep(10)")
        with TemporaryDirectory() as pasta, patch.object(ambientes, "_ANALISE", fixo), \
                patch.object(ambientes, "_chamar", side_effect=observar), ThreadPoolExecutor(1) as pool:
            cli, opcoes = ambientes._cliente(pasta)
            tarefa = pool.submit(a.executar, d, _A)
            self.assertTrue(criado.wait(20))
            fim = monotonic() + 8
            for _ in range(20):
                estado = original(cli, opcoes, ["inspect", "--format",
                    "{{.State.Running}} {{.HostConfig.NetworkMode}} {{json .Mounts}} {{.Config.User}} "
                    "{{.HostConfig.ReadonlyRootfs}} {{.HostConfig.Memory}} {{.HostConfig.PidsLimit}} "
                    "{{.HostConfig.NanoCpus}}", ids[0]], fim)
                if estado.startswith(b"true"):
                    break
                sleep(.1)
            self.assertEqual(estado, b"true none [] 65534:65534 true 134217728 16 500000000")
            inicio = monotonic()
            a.executar(dict(acao="cancelar", agente=_A, id=d["id"]), _A)
            resultado = tarefa.result(12)
            self.assertEqual(resultado["estado"], "cancelado")
            self.assertFalse(original(cli, opcoes, ["ps", "-aq", "--filter", "id=" + ids[0]], monotonic()+5))
            print("Cancelamento confirmado em ms", round(1000 * (monotonic()-inicio)))
