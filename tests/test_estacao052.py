"""A prova Docker é optativa, usa dois volumes novos e os remove ao final."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import subprocess
import sys
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic
import unittest
from unittest.mock import patch
from uuid import uuid4

from packages.computer import estacao052 as e


ABRIR = dict(acao="abrir", confirmar=True)
ESTADO = dict(acao="estado")
A, B = "a" * 32, "b" * 32


def salvar(texto, versao=0):
    return dict(acao="salvar", confirmar=True, id=str(uuid4()), versao=versao, texto=texto)


@contextmanager
def perfil():
    with TemporaryDirectory() as pasta, patch.dict(os.environ, LOCALAPPDATA=pasta):
        yield pasta


@unittest.skipUnless(os.getenv("WOLF_TESTE_DOCKER_LOCAL") == "1", "Requer Docker local")
class Real(unittest.TestCase):
    def test_retomada_dois_agentes_e_perda_da_resposta(self):
        with perfil() as pasta:
            cli, opcoes = e._cliente(pasta)

            def chamar(*args):
                return e._chamar(cli, opcoes, list(args), monotonic() + 15)

            marcas = [e._perfil(a)[0] for a in (A, B)]
            nomes = ["wolf-estacao-" + m for m in marcas]
            for nome in nomes:
                self.assertFalse(chamar("volume", "ls", "-q", "--filter", "name=^" + nome + "$"))
            try:
                self.provar(chamar, nomes)
            finally:
                for nome, marca in zip(nomes, marcas):
                    lista = chamar("volume", "ls", "-q", "--filter", "label=" + e._ROTULO + "=" + marca)
                    if lista == nome.encode():
                        self.assertEqual(chamar("volume", "rm", nome), lista)

    def provar(self, chamar, nomes):
        a = e.Estacoes()
        with ThreadPoolExecutor(2) as pool:
            estados = list(pool.map(lambda agente: a.executar(ABRIR, agente), (A, B)))
        self.assertEqual(estados, [e._painel("aberta")] * 2)
        pedido = salvar("revisão A " + "a" * 989)
        original = e._chamar

        def perder_retorno(cli, opcoes, args, fim, **kw):
            if args[0] == "start":
                conf = chamar("inspect", "--format",
                              "{{.HostConfig.NetworkMode}} {{.Config.User}} {{.HostConfig.ReadonlyRootfs}} "
                              "{{.HostConfig.Memory}} {{.HostConfig.PidsLimit}} {{.HostConfig.NanoCpus}} "
                              "{{len .Mounts}} {{(index .Mounts 0).Type}} {{(index .Mounts 0).Name}}",
                              args[-1])
                self.assertEqual(conf, b"none 65534:65534 true 134217728 16 500000000 1 volume " + nomes[0].encode())
                self.assertNotIn(b"aaaaa", kw["codigo"])
                original(cli, opcoes, args, fim, **kw)
                raise TimeoutError
            return original(cli, opcoes, args, fim, **kw)

        with patch.object(e, "_chamar", side_effect=perder_retorno):
            self.assertEqual(a.executar(pedido, A)["estado"], "incerto")
        a.fechar()
        b = e.Estacoes()
        self.addCleanup(b.fechar)
        esperado = dict(estado="aberta", versao=1, texto=pedido["texto"])
        self.assertEqual(b.executar(ABRIR, A), esperado)
        self.assertEqual(b.executar(pedido, A), esperado)
        self.assertEqual(b.executar(ABRIR, B), e._painel("aberta"))
        self.assertEqual(b.executar(salvar("B"), B)["texto"], "B")
        self.assertEqual(b.executar(salvar("não deve gravar"), A), e._painel("incerto"))
        b.parar()
        self.assertEqual(b.executar(ABRIR, A), esperado)
        self.assertEqual(b.executar(ABRIR, B)["texto"], "B")

        # Interrompe o processo Linux dentro da transação. A versão antiga deve sobreviver.
        parcial = e._PROGRAMA.replace("db.commit()", "os._exit(73)")
        with patch.object(e, "_PROGRAMA", parcial):
            self.assertEqual(b.executar(salvar("interrompida", 1), B)["estado"], "incerto")
        self.assertEqual(b.executar(ABRIR, B), dict(estado="aberta", versao=1, texto="B"))
        b.fechar()

        # Derruba o cliente WOLF após o commit e antes de interpretar o retorno.
        script = """
import os, sys
sys.path.insert(0,'.')
from packages.computer import estacao052 as e
a=e.Estacoes()
agente='b'*32
if a.executar(dict(acao='abrir',confirmar=True),agente)['versao']!=1:
    sys.exit(1)
e._saida=lambda *args: os._exit(74)
a.executar(dict(acao='salvar', confirmar=True, id=sys.argv[1], versao=1, texto='novo'), agente)
"""
        atualizado = salvar("novo", 1)
        p = subprocess.run([sys.executable, "-I", "-B", "-c", script, atualizado["id"]],
                            timeout=110, cwd=Path(__file__).resolve().parents[1])
        self.assertEqual(p.returncode, 74)
        c = e.Estacoes()
        self.addCleanup(c.fechar)
        confirmada = dict(estado="aberta", versao=2, texto="novo")
        self.assertEqual(c.executar(ABRIR, B), confirmada)
        self.assertEqual(c.executar(atualizado, B), confirmada)


class Testes(unittest.TestCase):
    def setUp(self):
        self.e = e.Estacoes()
        self.addCleanup(self.e.fechar)

    def test_nao_inicia_sem_pedido_explicito(self):
        with patch.object(e, "_operar") as op:
            self.assertEqual(self.e.executar(ESTADO, A), e._painel("fechada"))
            for d in (salvar("nao aberta"), dict(ABRIR, confirmar=1), dict(ABRIR, agente=B),
                      dict(acao="parar", confirmar=True), dict(acao="exec"), dict(ABRIR, imagem="outra")):
                with self.assertRaises(ValueError):
                    self.e.executar(d, A)
            for chave in ("", "x"*32, A + "/", None, 0):
                with self.assertRaises(PermissionError):
                    self.e.executar(ABRIR, chave)
            op.assert_not_called()
            op.return_value = e._painel("aberta")
            self.e.executar(ABRIR, A)
            for d in (salvar("é"*501), salvar("a", -1), salvar("b", True),
                      dict(salvar("a"), id="x"), dict(salvar("b"), agente=B), salvar("x\x00y")):
                with self.assertRaises(ValueError):
                    self.e.executar(d, A)
            self.assertEqual(op.call_count, 1)
            self.e.fechar()
            with self.assertRaises(ValueError):
                self.e.executar(ABRIR, A)

    def test_interrompe_sem_exibir_retorno_atrasado(self):
        chegou = Event()

        def aguardar(d, agente, evento):
            chegou.set()
            self.assertTrue(evento.wait(4))
            return dict(estado="aberta", texto="privado", versao=1)

        with patch.object(e, "_operar", return_value=e._painel("aberta")):
            self.e.executar(ABRIR, A)
        with patch.object(e, "_operar", side_effect=aguardar), ThreadPoolExecutor(1) as pool:
            f = pool.submit(self.e.executar, salvar("privado"), A)
            self.assertTrue(chegou.wait(2))
            self.assertEqual(self.e.executar(ABRIR, A), e._painel("ocupada"))
            self.assertEqual(self.e.executar(ESTADO, B), e._painel("fechada"))
            self.e.parar()
            self.assertEqual(f.result(3), e._painel("incerto"))
            self.assertEqual(self.e.executar(ESTADO, A), e._painel("incerto"))
            with self.assertRaises(ValueError):
                self.e.executar(salvar("novo"), A)

    def test_rejeita_volume_alheio_e_nao_recria_perdido(self):
        with perfil():
            marca, registro = e._perfil(A)
            self.assertEqual(marca, e._perfil(A)[0])
            self.assertNotEqual(marca, e._perfil(B)[0])
            with perfil():
                self.assertNotEqual(marca, e._perfil(A)[0])
            nome = ("wolf-estacao-" + marca).encode()
            for alvo in [nome + b" local local null {}", nome + b' local local {"device":"x"} {}',
                         nome + b" outro local null {}", b"outro"]:
                def chamar(args):
                    self.assertIn(args[1], ("ls", "inspect"))
                    return nome if args[1] == "ls" else alvo
                with self.assertRaises(ValueError):
                    e._volume(chamar, marca, registro, True)
            registro.touch()

            def sumiu(args):
                self.assertEqual(args[1], "ls")
                return b""

            with self.assertRaises(ValueError):
                e._volume(sumiu, marca, registro, True)

    def test_falha_de_limpeza_invalida_confirmacao(self):
        def chamar(cli, opcoes, args, *rest, **kw):
            return {"image": b"linux amd64 null", "create": b"a" * 64, "start": b"0  ."}[args[0]]

        with perfil(), patch.object(e, "_cliente", return_value=([], {})), \
                patch.object(e, "_volume", return_value="exemplo"), patch.object(e, "_chamar", side_effect=chamar), \
                patch.object(e, "_descartar", return_value=False):
            self.assertEqual(self.e.executar(ABRIR, A), e._painel("incerto"))
