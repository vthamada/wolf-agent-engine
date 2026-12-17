"""Recibos independentes, queda do processo e avisos locais, sem contas ou rede."""
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import time
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.enterprise.operacao import Operacao, _simular
from packages.orchestration.servico import Servico


class Fonte:
    """A transação da fonte sintética é independente da transação da fila."""
    def __init__(self, pasta):
        self.arquivo = pasta / "origem.sqlite"
        with closing(sqlite3.connect(self.arquivo)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS respostas(chave TEXT PRIMARY KEY, valor INTEGER)")

    def executar(self, referencia, etapa, agente, dados):
        valor = _simular(etapa, agente, dados)
        with closing(sqlite3.connect(self.arquivo)) as db, db:
            db.execute("INSERT INTO respostas VALUES(?,?)", (referencia, valor))
        return valor

    def consultar(self, referencia):
        with closing(sqlite3.connect(self.arquivo)) as db:
            r = db.execute("SELECT chave,valor FROM respostas WHERE chave=?", (referencia,)).fetchone()
            return dict(referencia=r[0], valor=r[1]) if r else None

    def chamadas(self):
        with closing(sqlite3.connect(self.arquivo)) as db:
            return db.execute("SELECT count(*) FROM respostas").fetchone()[0]


def _preparar(pasta, agora):
    servico = Servico(pasta, relogio=lambda: agora)
    servico.autorizar("teste", "operador", "alpha", "evento",
                      datetime.fromtimestamp(agora, timezone.utc),
                      datetime.fromtimestamp(agora + 86400, timezone.utc), 60, 1, confirmar=True)
    for nome in ("Nina", "Atlas"):
        servico._fila().perfil(nome, "local")
    servico.evento("teste", "pedido")


def _cortar(pasta, agora):
    class Corte(Fonte):
        def executar(self, *args):
            super().executar(*args)
            os._exit(74)
    Servico(pasta, relogio=lambda: agora, fonte_local=Corte(pasta)).executar(ciclos=1)


def _prova(pasta, fase, agora, segundos_ligada):
    """Somente uma pasta de ensaio nova. Não reinicia nem altera a inicialização da estação."""
    if not pasta.is_absolute() or ".." in pasta.parts or any(
            p.is_symlink() or p.is_junction() for p in (pasta, *pasta.parents)):
        raise ValueError("Use uma pasta local independente.")
    marca = pasta / "corte.txt"
    if fase == "preparar":
        pasta.mkdir()
        _preparar(pasta, agora)
        filho = """import sys
sys.path.insert(0,sys.argv[1])
from tests.test_continuidade import _cortar, Path
_cortar(Path(sys.argv[2]),int(sys.argv[3]))"""
        r = subprocess.run([sys.executable,"-I","-B","-S","-c",filho,
                            str(Path(__file__).resolve().parents[1]),pasta,str(agora)], timeout=30)
        if r.returncode != 74 or Fonte(pasta).chamadas() != 1:
            raise RuntimeError("Corte incompleto.")
        with marca.open("x",encoding="ascii") as f:
            f.write(str(agora))
        return "Corte confirmado. Preserve a pasta e confira o reinício da estação de teste."

    if fase != "verificar" or not marca.is_file() or marca.is_symlink() or marca.stat().st_size > 20:
        raise ValueError("Falta a evidência da primeira etapa.")
    inicio = int(marca.read_text("ascii"))
    if not 61 <= agora-inicio < 86400 or segundos_ligada >= agora-inicio:
        raise ValueError("Aguarde o prazo e confirme o reinício do Windows em até 24 horas.")
    arquivo = pasta / "origem.sqlite"
    if not arquivo.is_file() or arquivo.is_symlink() or arquivo.stat().st_nlink != 1:
        raise ValueError("A fonte do ensaio está indisponível.")
    fonte = Fonte(pasta)
    s = Servico(pasta, relogio=lambda:agora, fonte_local=fonte)
    if s.evento("teste","pedido"):
        raise RuntimeError("Evento duplicado.")
    op = s._fila()
    m, = op.executar({"acao":"estado"})["missoes"]
    if m["estado"] == "incerta" and fonte.chamadas() == 1:
        if not s.recuperar(m["id"],m["versao"]):
            raise RuntimeError("Recibo indisponível.")
    m, = op.executar({"acao":"estado"})["missoes"]
    if m["estado"] == "pronta" and 1 <= m["tentativas"] < 9:
        s.executar(ciclos=9-m["tentativas"])
    m, = op.executar({"acao":"estado"})["missoes"]
    if (m["estado"],m["tentativas"],m["entregas"],m["resultado"],fonte.chamadas()) != ("aprovacao",9,8,14,9):
        raise RuntimeError("Resultado inesperado. Preserve os recibos.")
    return "Uma ocorrência, nove chamadas, oito entregas, saldo 14. Aguardando aprovação."


class TestContinuidade(TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.t = 100
        _preparar(self.raiz, self.t)
        self.f = Fonte(self.raiz)
        self.s = Servico(self.raiz, relogio=lambda: self.t, fonte_local=self.f)
        self.op = Operacao(self.raiz, relogio=lambda: self.t)

    def missao(self):
        m, = self.op.executar({"acao":"estado"})["missoes"]
        return m

    def interromper(self):
        def interrompida(*args):
            Fonte.executar(self.f, *args)
            raise ConnectionResetError
        with patch.object(self.f, "executar", interrompida):
            self.s.executar(ciclos=1)
        m = self.missao()
        self.assertEqual(m["estado"], "incerta")
        return m["id"], m["versao"]

    def test_morte_depois_do_commit_independente(self):
        filho = """import sys
sys.path.insert(0,sys.argv[1])
from tests.test_continuidade import _cortar, Path
_cortar(Path(sys.argv[2]),100)"""
        r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", filho,
                            str(Path(__file__).resolve().parents[1]), self.raiz], timeout=25)
        self.assertEqual(r.returncode, 74)
        self.assertEqual(self.f.chamadas(), 1)
        self.assertFalse(self.s.evento("teste", "pedido"))
        self.assertEqual(self.s.executar(ciclos=1), 0)
        self.t = 121
        self.assertEqual(next(self.s.avisos())["estado"], "sem_sinal")
        self.t = 161
        m = self.missao()
        self.assertEqual(m["estado"], "incerta")
        self.s.executar(ciclos=1)
        self.assertTrue(self.s.recuperar(m["id"], m["versao"]))
        self.assertEqual(self.f.chamadas(), 1)
        self.assertEqual(self.op.executar({"acao":"estado"})["uso"]["sem_medicao"], 1)
        with self.assertRaises(ValueError):
            self.s.recuperar(m["id"], m["versao"])
        self.s.executar(ciclos=8)
        m = self.missao()
        self.assertEqual((m["estado"], m["resultado"], m["tentativas"]), ("aprovacao",14,9))
        self.assertEqual(self.f.chamadas(), 9)
        self.op.executar(dict(acao="aprovar", id=m["id"], versao=m["versao"]))
        avisos = list(self.s.avisos())
        self.assertEqual([a["tipo"] for a in avisos],
                         ["saude","conciliar","recuperacao","falha","aprovar","conclusao"])
        for a in avisos[1:]:
            self.assertEqual(set(a), {"tipo","seq","instante","missao"})
        self.assertEqual(list(self.s.avisos(depois=avisos[-2]["seq"]))[1:], avisos[-1:])
        self.assertFalse(self.s.evento("teste","pedido"))

    def test_ausencia_resposta_invalida_e_revogacao_durante_consulta(self):
        args = self.interromper()
        with patch.object(self.f,"consultar",return_value=None):
            self.assertFalse(self.s.recuperar(*args))
        for resposta in (dict(referencia="outra", valor=12), {"valor":True}):
            with patch.object(self.f,"consultar",return_value=resposta), self.assertRaises(ValueError):
                self.s.recuperar(*args)
        def revogar(chave):
            self.s.revogar("teste")
            return Fonte.consultar(self.f, chave)
        with patch.object(self.f,"consultar",side_effect=revogar), self.assertRaises(ValueError):
            self.s.recuperar(*args)
        self.assertEqual((self.missao()["estado"],self.f.chamadas()), ("incerta",1))
        with patch.object(self.f,"consultar",side_effect=AssertionError), self.assertRaises(ValueError):
            self.s.recuperar(*args)

    def test_cancelamento_e_perda_de_retorno(self):
        def cancelar(*args):
            Fonte.executar(self.f, *args)
            m = self.missao()
            self.op.executar(dict(acao="cancelar",id=m["id"],versao=m["versao"]))
            raise TimeoutError
        with patch.object(self.f, "executar", cancelar):
            self.s.executar(ciclos=1)
        m = self.missao()
        self.assertEqual(m["estado"], "incerta")
        with self.assertRaises(ValueError):
            self.s.recuperar(m["id"],m["versao"])
        self.assertEqual(self.f.chamadas(), 1)

    def test_perda_do_socket_depois_do_envio(self):
        def desconectar(ref, *args):
            cliente, servidor = socket.socketpair()
            with cliente, servidor:
                cliente.sendall(ref.encode())
                with servidor.makefile("rb") as f:
                    Fonte.executar(self.f, f.read(64).decode(), *args)
                servidor.shutdown(socket.SHUT_WR)
                if not cliente.recv(1):
                    raise ConnectionAbortedError
                self.fail("A resposta deveria ter se perdido.")
        with patch.object(self.f, "executar", desconectar):
            self.s.executar(ciclos=1)
        m = self.missao()
        self.assertEqual(m["estado"], "incerta")
        self.assertTrue(self.s.recuperar(m["id"], m["versao"]))
        self.assertEqual((self.f.chamadas(),self.missao()["entregas"]), (1,1))

    def test_roteiro_de_reinicio_com_relogio_simulado(self):
        pasta = self.raiz / "maquina"
        _prova(pasta, "preparar", 100, 10)
        for agora, uptime in ((110, 1),(180, 100),(90000, 10)):
            with self.assertRaises(ValueError):
                _prova(pasta, "verificar", agora, uptime)
        a = _prova(pasta,"verificar",180,10)
        self.assertEqual(_prova(pasta,"verificar",181,11),a)
        self.assertEqual(Fonte(pasta).chamadas(),9)

    def test_espera_suspensao_e_limite(self):
        with patch.object(self.f, "executar", return_value=None) as falha:
            for instante, esperado in [(100,1),(101,1),(102,2),(105,2),(106,2),(131,2),(132,3),(165,3)]:
                self.t = instante
                self.s.executar(ciclos=1)
                self.assertEqual(falha.call_count, esperado)
            self.assertEqual(self.missao()["estado"],"bloqueada")
        self.assertEqual(self.missao()["tentativas"], 3)

    def test_disputa_entre_processos_e_cli(self):
        def disputar(*args):
            r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", """import sys
sys.path.insert(0,sys.argv[1])
from packages.orchestration.servico import Servico
s=Servico(sys.argv[2],relogio=lambda:100)
assert not s.evento("teste","pedido")
print(s.executar(ciclos=1))
""", str(Path(__file__).resolve().parents[1]), self.raiz], capture_output=True, check=True, timeout=25)
            self.assertEqual(int(r.stdout),0)
            return Fonte.executar(self.f,*args)
        with patch.object(self.f,"executar",disputar):
            self.s.executar(ciclos=1)
        self.assertEqual((self.missao()["tentativas"],self.f.chamadas()),(1,1))
        self.s.executar(ciclos=8)
        r = subprocess.run([sys.executable,"-I","-B","-S",str(Path(__file__).resolve().parents[1] / "wolf_servico.py"),
                            "--pasta",self.raiz,"avisos"],capture_output=True,check=True,timeout=25)
        self.assertIn("aprovar", [json.loads(l)["tipo"] for l in r.stdout.splitlines()])


if __name__ == "__main__":
    import argparse
    import ctypes

    p = argparse.ArgumentParser(description="Ensaio de continuidade em Windows descartável")
    p.add_argument("fase", choices=["preparar","verificar"])
    p.add_argument("pasta", type=Path)
    args = p.parse_args()
    uptime = ctypes.WinDLL("kernel32").GetTickCount64
    uptime.restype = ctypes.c_ulonglong
    try:
        print(_prova(args.pasta, args.fase, int(time.time()), uptime() // 1000))
    except (OSError, RuntimeError, ValueError, sqlite3.Error, subprocess.TimeoutExpired):
        p.exit(1, "Prova incompleta. Confira pasta, reinício, prazo de 61 segundos e validade de 24 horas.\n")
