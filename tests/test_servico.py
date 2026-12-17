"""Provas descartáveis do trabalhador sem interface, conta ou fonte externa."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from unittest import TestCase
from unittest.mock import patch

from packages.evolution import evolution
from packages.orchestration import servico
from packages.enterprise.operacao import Operacao
from packages.orchestration.servico import Servico, iniciar_automatico


class TestServico(TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.t = 100
        self.op = Operacao(self.pasta, relogio=lambda:self.t)
        self.s = Servico(self.pasta, relogio=lambda:self.t)

    def locais(self):
        for nome in ("Nina", "Atlas"):
            self.op.perfil(nome, "local")

    def agendar(self, nome="roda", tipo="horario", **extra):
        base = dict(nome=nome, responsavel="operador-a", grupo="alpha", tipo=tipo,
                    inicio=datetime.fromtimestamp(100, timezone(-timedelta(hours=3))),
                    fim=datetime.fromtimestamp(600, timezone.utc), intervalo=60, limite=2, confirmar=True)
        self.s.autorizar(**(base | extra))

    def missoes(self):
        return self.op.executar(dict(acao="estado"))["missoes"]

    def test_desativado(self):
        p = self.pasta / "ausente"
        self.assertIsNone(iniciar_automatico(p))
        self.assertEqual(Servico(p).painel()["saude"], "desativado")
        self.assertFalse(p.exists())
        for dados in (dict(confirmar=False), dict(inicio=datetime(2026,1,1)), dict(intervalo=1), dict(limite=0)):
            with self.assertRaises(ValueError):
                self.agendar(**dados)
        self.agendar()
        self.assertIsNone(iniciar_automatico(self.pasta))
        with self.assertRaises(ValueError):
            self.op.disparar("roda")

    def test_ocorrencias_perdidas_fuso_e_limites(self):
        self.agendar()
        self.t = 282
        self.s.executar(ciclos=1)
        self.assertEqual(len(self.missoes()), 1)
        self.assertEqual(self.missoes()[0]["tentativas"], 0)
        self.assertTrue(self.s.painel()["alertas"])
        self.locais()
        self.s.executar(ciclos=9)
        m, = self.missoes()
        self.assertEqual((m["resultado"],m["estado"]), (14,"aprovacao"))
        self.assertEqual({r["modalidade"] for r in m["historico"]}, {"local"})
        self.op.executar(dict(acao="aprovar", id=m["id"], versao=m["versao"]))
        alertas = self.s.painel()["alertas"]
        self.assertTrue({"concluida","aprovacao"} <= {a["estado"] for a in alertas})
        self.assertFalse(self.s.painel(depois=alertas[-1]["seq"])["alertas"])
        for self.t in [341, 420, 580, 610]:
            self.s.executar(ciclos=1)
        self.assertEqual(len(self.missoes()), 2)
        self.assertEqual(self.s.painel()["agendas"],0)

    def test_evento_concorrente_prioridade_e_revogacao(self):
        self.locais()
        self.agendar("primeira", "evento", prioridade=1)
        self.agendar("segunda", "evento", prioridade=9)
        with ThreadPoolExecutor(4) as grupo:
            self.assertEqual(sum(grupo.map(lambda n:self.s.evento("primeira","mesmo"),range(4))),1)
        self.s.evento("segunda", "mesmo")
        self.s.executar(ciclos=1)
        self.assertEqual([m["tentativas"] for m in self.missoes()],[1,0])
        self.s.revogar("segunda")
        self.assertEqual(self.missoes()[0]["estado"],"cancelada")
        with self.assertRaises(ValueError):
            self.s.evento("segunda","novo")
        self.assertFalse(self.s.evento("primeira","mesmo"))
        self.s.evento("primeira","novo")
        with self.assertRaises(ValueError):
            self.s.evento("primeira","terceiro")

    def test_reserva_interrompida(self):
        self.agendar()
        self.locais()
        iniciar = Operacao._iniciar
        def parar(op, seq, **args):
            self.s.parar()
            return iniciar(op, seq, **args)
        with patch.object(Operacao, "_iniciar", parar):
            self.s.executar(ciclos=1)
        self.assertEqual(self.missoes()[0]["tentativas"],0)
        self.s.executar(ciclos=1)
        self.assertEqual(self.missoes()[0]["tentativas"],1)

    def test_queda_incerta_sem_reenvio(self):
        self.agendar(limite=1)
        self.locais()
        with patch("packages.enterprise.operacao._simular",side_effect=RuntimeError), self.assertRaises(RuntimeError):
            self.s.executar(ciclos=1)
        self.t += 65
        self.s.executar(ciclos=1)
        m, = self.missoes()
        self.assertEqual((m["estado"],m["tentativas"]),("incerta",1))
        self.assertEqual(self.s.painel()["alertas"][-1]["estado"],"incerta")
        self.op.executar(dict(acao="conciliar",id=m["id"],versao=m["versao"]))
        self.assertEqual(self.missoes()[0]["estado"],"bloqueada")

    def test_morte_do_trabalhador_e_reinicio(self):
        self.agendar(limite=1)
        self.locais()
        programa = """import sys, os
sys.path.insert(0, sys.argv[1])
from packages.orchestration.servico import Servico
from packages.enterprise.operacao import Operacao
Operacao._iniciar = lambda *a, **kw: os._exit(77)
Servico(sys.argv[2], relogio=lambda:100).executar(ciclos=1)"""
        r = subprocess.run([sys.executable,"-I","-B","-S","-c", programa,
                            str(Path(__file__).resolve().parents[1]), self.pasta], timeout=15)
        self.assertEqual(r.returncode,77)
        self.assertEqual(self.s.executar(ciclos=1),0)
        self.t = 121
        self.assertEqual(self.s.painel()["saude"],"sem_sinal")
        self.t = 161
        self.s.executar(ciclos=1)
        m, = self.missoes()
        self.assertEqual((m["tentativas"],m["entregas"]),(1,1))
        self.assertEqual([r["estado"] for r in m["historico"]], ["liberada","confirmada"])

    def test_monitoramento_recupera_sem_duplicar(self):
        def estado():
            return evolution.executar(self.pasta, dict(acao="estado"), supervisor=True)
        def agir(acao, **kw):
            evolution.executar(self.pasta, dict(acao=acao, versao=estado()["versao"], **kw), supervisor=True)
        agir("configurar", niveis=dict.fromkeys(evolution.NIVEIS, 3), automatico=False)
        for acao in ("aprender","avaliar","aprovar"):
            agir(acao)
        self.agendar(tipo="avaliacao")
        monitorar = servico._monitorar
        def corte(*args):
            monitorar(*args)
            raise RuntimeError
        with patch.object(servico,"_monitorar",side_effect=corte), self.assertRaises(RuntimeError):
            self.s.executar(ciclos=1)
        self.assertEqual(self.s.painel()["avaliacoes"],0)
        self.s.executar(ciclos=1)
        self.assertEqual(self.s.painel()["avaliacoes"],1)
        self.assertEqual(sum(h["acao"]=="monitorar" for h in estado()["historico"]),1)
        agir("configurar", niveis=dict.fromkeys(evolution.NIVEIS, 0), automatico=False)
        self.t += 60
        self.s.executar(ciclos=1)
        self.assertEqual(sum(h["acao"]=="monitorar" for h in estado()["historico"]),1)
        self.s.revogar("roda")
        self.assertEqual(self.s.executar(ciclos=1),0)

    def test_cli_automatico_e_parada(self):
        svc = Servico(self.pasta)
        def cli(*args):
            proc = subprocess.run([sys.executable,"-I","-B","-S",str(Path(__file__).resolve().parents[1] / "wolf_servico.py"),
                                   "--pasta",self.pasta,*args],capture_output=True,timeout=15,check=True)
            return json.loads(proc.stdout)["resultado"]
        agora = datetime.now(timezone.utc)
        cli("autorizar","amostra","--tipo","evento","--inicio",agora.isoformat(),
            "--fim",(agora+timedelta(seconds=90)).isoformat(),"--responsavel","teste","--limite","1",
            "--confirmar","--automatico")
        cli("perfis-locais","--confirmar")
        cli("evento","amostra","lote1")
        proc = iniciar_automatico(self.pasta)
        self.assertIsNotNone(proc)
        try:
            fim = time.monotonic()+20
            while time.monotonic()<fim and not any(a["estado"]=="aprovacao" for a in svc.painel()["alertas"]):
                time.sleep(.1)
            self.assertEqual(svc.painel()["saude"],"ativo")
            self.assertEqual(cli("fila")["missoes"][0]["estado"],"aprovacao")
            self.assertEqual(svc.executar(ciclos=1),0)
            cli("parar")
            self.assertEqual(proc.wait(timeout=10),0)
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=10)
        self.assertIsNone(iniciar_automatico(self.pasta))
        self.assertFalse(cli("evento","amostra","lote1"))
        self.assertEqual(cli("fila")["missoes"][0]["tentativas"],9)
