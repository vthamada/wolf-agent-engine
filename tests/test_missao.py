"""Ensaios integrados do contrato v1 com o gabarito original, fora dos adaptadores."""

from contextlib import closing
from dataclasses import replace
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from extensions.local.catalogo import propostas
from packages.missions.adaptadores import ADAPTADORES
from packages.missions.cenarios import FIXTURE, carregar, simular
from packages.missions.fluxo import Missao, MODOS, Plano
from wolf_engine import WorkerBusy, exclusive_worker

ROOT = Path(__file__).resolve().parents[1]


def interromper(pasta, fase):
    # O processo morre sem executar finally. O controlador só recebe o código de saída.
    job = carregar(falha="nenhuma" if fase != "after_call" else "permanente")
    m = Missao(pasta, job, Plano(adaptador="eventos", modo="delegado"))
    s = m.ver()

    def cortar(ponto, item, *_):
        if ponto == fase and item in (None, "i05"):
            os._exit(73)

    m.agir("avancar", 10, s["dono"], s["pedido"], corte=cortar)
    raise RuntimeError("ponto de interrupção não atingido")


class FluxoTest(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory(prefix="wolf-v1-")))
        self.fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))

    @staticmethod
    def agir(m, acao="avancar", t=None):
        s = m.ver()
        return m.agir(acao, s["agora"] if t is None else t,
                      s["dono"] if acao == "avancar" else "supervisor", s["pedido"])

    def conferir_lote(self, s, permanente):
        esperado = (self.fixture["permanent_fault_case"] if permanente else self.fixture)["expected"]["project_a"]
        self.assertEqual(s["leituras"], esperado["read_calls"])
        self.assertEqual(s["coleta"], "partial" if permanente else "complete")
        self.assertEqual(len(s["resultados"]), esperado["unique_results"])
        self.assertEqual(len({r["item"] for r in s["resultados"]}), esperado["unique_results"])
        referencia = []
        for item in self.fixture["project_a"]["items"]:
            falha = item["id"] in esperado["failed"]
            qualidade = "failed" if falha else "missing" if item["id"] in esperado["missing"] else "known"
            referencia.append(dict(item=item["id"], quality=qualidade, value=None if falha else item["value"]))
        self.assertEqual(s["resultados"], referencia)
        leituras = [e for e in s["trilha"] if e.get("tool") == "read_item"]
        self.assertEqual([(e["attempt"], e["time"]) for e in leituras if e["item"] == "i05"],
                         [(1, 0), (2, 3), (3, 6)] if permanente else [(1, 0), (2, 3)])
        self.assertTrue(all(e["project"] == "alpha" and e["version"] == 1 for e in leituras))
        self.assertEqual(s["consolidacoes"], 1)
        self.assertEqual(s["estado"], "concluida")

    def test_matriz_e_reenvio(self):
        for adapter in ADAPTADORES:
            for falha in ("transitoria", "permanente"):
                for modo in MODOS:
                    with self.subTest(adapter=adapter, falha=falha, modo=modo):
                        job = carregar(falha=falha)
                        plano = Plano(adaptador=adapter, modo=modo, omitir="i06")
                        pasta = self.raiz / adapter / falha / modo
                        s = simular(pasta, job, plano)
                        self.conferir_lote(s, falha == "permanente")
                        self.assertEqual(s["omitidos"], ["i06"])
                        self.assertEqual(s["chamadas"], int(modo != "deterministico"))
                        self.assertEqual(s["mensagens"], 2 if modo == "delegado" else 0)
                        self.assertEqual(s["repetidos"], s["leituras"] if adapter == "eventos" else 0)
                        self.assertEqual([(p["agora"], p["leituras"]) for p in s["passos"][:3]],
                                         [(0, 0), (0, 5), (2, 5)])
                        replay = simular(pasta, job, plano)
                        self.assertEqual(replay["passos"], [])
                        self.assertEqual(replay["trilha"], s["trilha"])
                        self.assertEqual(replay["resultados"], s["resultados"])

    def test_escopos_politicas_e_conteudo(self):
        for nome in ADAPTADORES:
            pasta = self.raiz / nome
            a = Plano(adaptador=nome)
            b = replace(a, organizacao="org-b")
            job = carregar()
            alpha = simular(pasta, job, a)
            beta = simular(pasta, carregar("beta"), a)
            nova = simular(pasta, replace(job, items=(("i01", 9),)), b)
            self.assertEqual([s["resultados"][0]["value"] for s in (alpha, beta, nova)], [4, 81, 9])
            self.assertEqual(len(list(pasta.glob("*/missao.sqlite"))), 3)
            for s in (alpha, beta, nova):
                self.assertTrue(all(e["project"] == s["escopo"][1] for e in s["trilha"] if "tool" in e))
            with self.assertRaises(ValueError):
                Missao(pasta, replace(job, items=(("i01", 9),)), a)
            with self.assertRaises(ValueError):
                Missao(pasta, job, replace(a, modo="central"))
            self.assertEqual(propostas(alpha["resultados"], "qualidade")[0]["item"], "i06")
            self.assertEqual(propostas(alpha["resultados"], "disponibilidade")[0]["item"], "i02")

    def test_troca_durante_espera_delegacao_e_resposta_atrasada(self):
        m = Missao(self.raiz, carregar(), Plano(modo="delegado", alternativa="direto", falha="tardia"))
        self.agir(m, "autorizar")
        antigo = self.agir(m)
        novo = self.agir(m, "transferir", 1)
        self.assertEqual((novo["dono"], novo["proximo"], novo["leituras"]), ("substituto", 3, 5))
        with self.assertRaises(PermissionError):
            m.agir("avancar", 2, antigo["dono"], antigo["pedido"])
        self.assertEqual(self.agir(m, t=2)["leituras"], 5)
        filho = self.agir(m, t=3)
        self.assertEqual((filho["estado"], filho["dono"], filho["leituras"]), ("delegada", "revisor", 11))
        self.assertEqual(self.agir(m, "transferir")["provedor"], "direto")
        with self.assertRaises(PermissionError):
            m.agir("avancar", 3, filho["dono"], filho["pedido"])
        resposta = self.agir(m)
        self.assertEqual(resposta["tentativas"][0]["desfecho"], "tardia_descartada")
        self.assertEqual(resposta["chamadas"], 2)
        self.assertEqual(self.agir(m)["consolidacoes"], 1)
        with self.assertRaises(PermissionError):
            m.agir("avancar", 3, resposta["dono"], resposta["pedido"])
        self.conferir_lote(self.agir(m, "aprovar"), False)

    def test_pausa_cancelamento_e_prazo(self):
        for estado in ("espera", "delegada"):
            m = Missao(self.raiz / estado, carregar(), Plano(modo="delegado"))
            self.agir(m, "autorizar")
            s = self.agir(m)
            if estado == "delegada":
                s = self.agir(m, t=3)
            self.assertEqual(s["estado"], estado)
            self.agir(m, "pausar")
            with self.assertRaises(PermissionError):
                self.agir(m)
            self.assertEqual(self.agir(m, "retomar")["estado"], estado)
            fim = self.agir(m, "cancelar")
            with self.assertRaises(PermissionError):
                m.agir("avancar", 5, s["dono"], s["pedido"])
            self.assertEqual(fim["resultados"], s["resultados"])
            self.assertEqual((fim["chamadas"], fim["acoes"], fim["consolidacoes"]), (0, [], 0))
        s = simular(self.raiz, carregar(), Plano(prazo=3))
        self.assertEqual((s["estado"], s["leituras"]), ("expirada", 5))

    def test_aprovacao_escopo_papel_relogio_e_validade(self):
        m = Missao(self.raiz, carregar(falha="nenhuma"), Plano())
        outra = Missao(self.raiz, carregar("beta"), Plano())
        with self.assertRaises(PermissionError):
            m.agir("autorizar", 0, "supervisor", outra.ver()["pedido"])
        with self.assertRaises(PermissionError):
            m.agir("autorizar", 0, "coletor", m.ver()["pedido"])
        self.agir(m, "autorizar")
        for _ in range(3):
            s = self.agir(m)
        self.assertEqual(s["estado"], "aprovacao")
        with self.assertRaises(PermissionError):
            m.agir("aprovar", 0, "coordenador", s["pedido"])
        with self.assertRaises(PermissionError):
            self.agir(m, "aprovar", 5)
        with self.assertRaises(ValueError):
            self.agir(m, "aprovar", 4)
        self.agir(m, "renovar", 6)
        with self.assertRaises(PermissionError):
            m.agir("aprovar", 6, "supervisor", s["pedido"])
        self.assertEqual(self.agir(m, "aprovar", 7)["estado"], "concluida")

    def test_falha_sem_autorizacao_nao_consolida(self):
        for i, (falha, limite, alternativa) in enumerate([
            ("quota", 2, None), ("timeout", 1, "direto"), ("invalida", 2, "direto")
        ]):
            s = simular(self.raiz / str(i), carregar(), Plano(
                modo="delegado", alternativa=alternativa, falha=falha, limite=limite))
            self.assertEqual((s["estado"], s["chamadas"], s["consolidacoes"]), ("revisao", 1, 0))
            self.assertNotIn("aprovar", s["acoes"])

    def test_exclusao_de_escritor(self):
        m = Missao(self.raiz, carregar(), Plano())
        with exclusive_worker(m.banco.with_name("fila")), self.assertRaises(WorkerBusy):
            self.agir(m, "autorizar")
        self.assertEqual(m.ver()["leituras"], 0)

    def test_queda_real_antes_depois_commit_e_entre_etapas(self):
        cortes_revisao = ("antes_recibo_revisao", "apos_revisao")
        for fase in ("before_commit", "after_commit", "apos_coleta", "after_call", *cortes_revisao):
            with self.subTest(fase=fase):
                pasta = self.raiz / fase
                job = carregar(falha="permanente" if fase == "after_call" else "nenhuma")
                plano = Plano(adaptador="eventos", modo="delegado")
                m = Missao(pasta, job, plano)
                self.agir(m, "autorizar")
                if fase in cortes_revisao:
                    self.agir(m)
                env = {chave: str(pasta) for chave in ("TEMP", "TMP", "TMPDIR", "HOME", "USERPROFILE")}
                if "SystemRoot" in os.environ:
                    env["SystemRoot"] = os.environ["SystemRoot"]
                proc = subprocess.run([sys.executable, "-E", "-s", "-S", "-B", str(Path(__file__).resolve()),
                                       "--corte", str(pasta), fase], env=env, cwd=pasta,
                                      capture_output=True, timeout=25)
                self.assertEqual(proc.returncode, 73, proc.stderr)
                m = Missao(pasta, job, plano)
                if fase in cortes_revisao:
                    s = m.ver()
                    self.assertEqual((s["estado"], s["chamadas"], s["unidades"], s["acoes"]),
                                     ("incerta", None, None, ["reconciliar", "cancelar"]))
                    with self.assertRaises(PermissionError):
                        self.agir(m)
                    with self.assertRaises(ValueError):
                        self.agir(m, "reconciliar", 9)
                    s = self.agir(m, "reconciliar", 11)
                    self.assertEqual(s["leituras"], 10)
                    if fase == "apos_revisao":
                        self.assertEqual((s["estado"], s["chamadas"], s["unidades"]), ("conferida", 1, 2))
                        fim = simular(pasta, job, plano)
                        self.assertEqual((fim["estado"], fim["consolidacoes"]), ("concluida", 1))
                    else:
                        self.assertEqual((s["estado"], s["chamadas"], s["reconciliacao"]),
                                         ("incerta", None, "ausente"))
                    continue
                with self.assertRaises(ValueError):
                    self.agir(m, t=1)
                antes = m.ver()
                if fase == "after_call":
                    self.assertEqual(self.agir(m, t=11)["proximo"], 14)
                    self.assertEqual(self.agir(m, t=13)["leituras"], 5)
                    self.assertEqual(self.agir(m, t=14)["proximo"], 17)
                    self.agir(m, t=17)
                final = simular(pasta, job, plano)
                self.assertEqual(final["estado"], "concluida")
                self.assertEqual(final["consolidacoes"], 1)
                self.assertEqual(final["repetidos"], final["leituras"])
                chamadas = [e for e in final["trilha"] if "tool" in e]
                lidos = [e["item"] for e in chamadas[antes["leituras"]:]]
                self.assertFalse({r["item"] for r in antes["resultados"]}.intersection(lidos))
                if fase == "after_call":
                    self.assertEqual([e["time"] for e in chamadas if e["item"] == "i05"], [10, 14, 17])
                    self.assertEqual((final["coleta"], final["leituras"]), ("partial", 12))
                else:
                    inicio = {"before_commit": 5, "after_commit": 6, "apos_coleta": 11}[fase]
                    self.assertEqual(lidos, [f"i{i:02d}" for i in range(inicio, 11)])
                    self.assertEqual(final["leituras"], 11 if fase == "before_commit" else 10)
                with closing(sqlite3.connect(m.banco)) as conn:
                    self.assertEqual(conn.execute("PRAGMA quick_check").fetchone(), ("ok",))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--corte"]:
        interromper(Path(sys.argv[2]), sys.argv[3])
    else:
        unittest.main()
