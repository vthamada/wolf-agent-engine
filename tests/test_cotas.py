"""Disputa de cotas por processos locais sem acesso a serviços."""

from contextlib import closing
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.missions.cotas import Cotas


ESCOPO = ("org-a", "alpha")


def _compartilhada(pasta):
    return Cotas(pasta, ESCOPO, "fonte", limite=2, janela=10, concorrencia=4)


def _filho(pasta, chave):
    cota = _compartilhada(pasta)
    if chave == "corte":
        permitida = cota.reservar(chave, 1, 2)["permitida"]
        os._exit(73 if permitida else 74)
    (pasta / chave).touch()
    if sys.stdin.readline() != "iniciar\n":
        raise RuntimeError("partida cancelada")
    print(cota.reservar(chave, 1)["motivo"])


class TestCotas(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory(prefix="wolf-cotas-")))

    def processo(self, chave):
        env = {k: str(self.pasta) for k in ("HOME", "USERPROFILE", "TMP", "TEMP", "TMPDIR")}
        if "SystemRoot" in os.environ:
            env["SystemRoot"] = os.environ["SystemRoot"]
        return subprocess.Popen([sys.executable, "-E", "-s", "-B", "-S", str(Path(__file__).resolve()),
                                 "--worker", chave], env=env, cwd=self.pasta,
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def conferir_banco(self, cota, registros):
        with closing(sqlite3.connect(cota.banco)) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
            self.assertEqual(db.execute("SELECT count(*) FROM reserva").fetchone()[0], registros)

    def test_disputa_de_saldo_em_quatro_processos(self):
        # Os quatro processos precisam estar prontos antes da primeira reserva.
        nomes = [f"missao-{i}" for i in range(4)]
        filhos = []
        try:
            for nome in nomes:
                filhos.append(self.processo(nome))
            prazo = time.monotonic() + 30
            while not all((self.pasta / nome).exists() for nome in nomes):
                if time.monotonic() >= prazo or any(p.poll() is not None for p in filhos):
                    self.fail("os quatro processos não chegaram à barreira")
                time.sleep(0.01)
            for p in filhos:
                p.stdin.write("iniciar\n")
                p.stdin.flush()
            respostas = [p.communicate(timeout=20)[0].strip() for p in filhos]
            self.assertEqual([p.returncode for p in filhos], [0] * 4)
            self.assertCountEqual(respostas, ["reservada", "reservada", "saldo", "saldo"])
        finally:
            for p in filhos:
                if p.poll() is None:
                    p.kill()
                p.wait(timeout=10)
                p.stdin.close()
                p.stdout.close()
        cota = _compartilhada(self.pasta)
        self.assertEqual(cota.resumo(1)["saldo"], 0)
        self.assertEqual(cota.resumo(1)["pendentes"], 2)
        self.conferir_banco(cota, 2)

    def test_queda_apos_reserva_nao_devolve_saldo(self):
        with self.processo("corte") as p:
            self.assertEqual(p.wait(timeout=20), 73)
        c = _compartilhada(self.pasta)
        self.assertIsNone(c.consultar("corte")["desfecho"])
        self.assertEqual(c.reservar("corte", 11)["motivo"], "repetida")
        self.assertEqual(c.reservar("outra", 11), dict(permitida=False, motivo="saldo", proximo=None))
        self.assertEqual(c.resumo(11)["gasto"], 2)
        c.confirmar("corte", 11, "ok")
        self.assertTrue(c.reservar("outra", 11)["permitida"])
        self.assertEqual(c.reservar("corte", 11)["motivo"], "repetida")
        self.conferir_banco(c, 2)

    def test_janela_movel_com_pesos_e_limite_de_concorrencia(self):
        c = Cotas(self.pasta, ESCOPO, "fonte", limite=4, janela=10)
        self.assertTrue(c.reservar("a", 0, 2)["permitida"])
        self.assertEqual(c.reservar("b", 1)["motivo"], "concorrencia")
        c.confirmar("a", 1, "ok")
        c.reservar("b", 3, 2)
        c.confirmar("b", 3, "ok")
        self.assertEqual(c.reservar("c", 5, 3)["proximo"], 13)
        self.assertEqual(c.resumo(10)["saldo"], 2)
        self.assertFalse(c.reservar("c", 12, 3)["permitida"])
        self.assertTrue(c.reservar("c", 13, 3)["permitida"])
        self.assertEqual(c.resumo(13)["saldo"], 1)
        c.confirmar("c", 13, "ok")
        self.assertIsNone(c.reservar("d", 13, 5)["proximo"])

    def test_429_tardio_nao_encurta_prazo_e_sonda_e_unica(self):
        args = dict(limite=10, janela=3, concorrencia=3)
        c = Cotas(self.pasta, ESCOPO, "fonte", **args)
        for chave in ("a", "b", "c"):
            c.reservar(chave, 1)
        c.confirmar("a", 2, "429", 9)
        c.confirmar("b", 3, "429", 6)
        c.confirmar("c", 4, "ok")
        outro = Cotas(self.pasta, ESCOPO, "fonte", **args)
        self.assertEqual(outro.reservar("d", 8), dict(permitida=False, motivo="429", proximo=9))
        self.assertEqual(outro.resumo(9)["circuito"], "meio_aberto")
        self.assertTrue(outro.reservar("d", 9)["permitida"])
        self.assertEqual(c.reservar("e", 9)["motivo"], "concorrencia")
        outro.confirmar("d", 9, "ok")
        self.assertEqual(c.resumo(9)["circuito"], "fechado")
        self.assertTrue(c.reservar("e", 9)["permitida"])

    def test_erros_consecutivos_e_sonda_falha(self):
        c = Cotas(self.pasta, ESCOPO, "fonte", limite=10, janela=5)
        for t, saida in enumerate(("erro", "ok", "erro", "erro")):
            chave = f"lote-{t}"
            self.assertTrue(c.reservar(chave, t)["permitida"])
            c.confirmar(chave, t, saida)
            c.confirmar(chave, t, saida)
        self.assertEqual(c.resumo(3)["falhas"], 2)
        self.assertEqual(c.reservar("sonda", 7), dict(permitida=False, motivo="circuito", proximo=8))
        self.assertTrue(c.reservar("sonda", 8)["permitida"])
        c.confirmar("sonda", 8, "erro")
        self.assertEqual(c.resumo(9)["bloqueio"], 13)
        self.assertTrue(c.reservar("recuperacao", 13)["permitida"])
        c.confirmar("recuperacao", 13, "ok")
        self.assertEqual(c.resumo(13)["falhas"], 0)
        self.assertEqual(c.resumo(13)["circuito"], "fechado")

    def test_429_sem_prazo_exige_reconciliacao(self):
        c = _compartilhada(self.pasta)
        c.reservar("a", 0)
        c.confirmar("a", 1, "429")
        self.assertEqual(c.reservar("b", 20)["motivo"], "revisao")
        with self.assertRaises(ValueError):
            c.confirmar("a", 20, "ok")
        c.confirmar("a", 20, "429", 24)
        self.assertEqual(c.reservar("b", 23)["proximo"], 24)
        self.assertTrue(c.reservar("b", 24)["permitida"])
        self.assertEqual(c.consultar("a")["retry_at"], 24)
        self.assertEqual(c.consultar("a")["fim"], 1)

    def test_particoes_e_politica_imutavel(self):
        c = _compartilhada(self.pasta)
        c.reservar("igual", 0, 2)
        c.confirmar("igual", 0, "429", 12)
        self.assertEqual(c.reservar("segunda", 1)["proximo"], 12)
        for escopo, recurso in ((ESCOPO, "outro"), (("org-b", "alpha"), "fonte"), (("org-a", "beta"), "fonte")):
            outra = Cotas(self.pasta, escopo, recurso, limite=2, janela=10)
            self.assertNotEqual(c.banco, outra.banco)
            self.assertIsNone(outra.consultar("igual"))
            with self.assertRaises(ValueError):
                outra.confirmar("igual", 0, "ok")
            self.assertTrue(outra.reservar("igual", 0)["permitida"])
        with self.assertRaises(ValueError):
            Cotas(self.pasta, ESCOPO, "fonte", limite=3, janela=10, concorrencia=4)
        self.conferir_banco(c, 1)

    def test_entrada_invalida_relogio_e_confirmacao_conflitante(self):
        c = _compartilhada(self.pasta)
        for args in (("../outro", 1), ("id", -1), ("id", None), ("id", True), ("id", 1, 0), ("id", 1, 1.0)):
            with self.assertRaises(ValueError):
                c.reservar(*args)
        c.reservar("id", 2)
        for args in ((1, "ok"), (2, "outro"), (2, "429", 1), (2, "ok", 3)):
            with self.assertRaises(ValueError):
                c.confirmar("id", *args)
        self.assertIsNone(c.consultar("id")["desfecho"])
        c.confirmar("id", 2, "ok")
        with self.assertRaises(ValueError):
            c.confirmar("id", 2, "erro")
        self.assertEqual(c.consultar("id")["desfecho"], "ok")
        self.assertEqual(c.resumo(2)["gasto"], 1)


if __name__ == "__main__" and sys.argv[1:2] == ["--worker"]:
    _filho(Path.cwd(), sys.argv[2])
