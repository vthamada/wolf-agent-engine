"""Cortes reais em processos descartáveis. Usa somente o executor de treino local."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from unittest import TestCase
from unittest.mock import patch

from packages.orchestration import servico
from packages.orchestration.servico import Servico, iniciar_automatico


_CORTE = """
import os, sys
sys.path.insert(0, sys.argv[1])
from packages.enterprise import operacao
from packages.orchestration import servico
if sys.argv[3] == "reservada":
    operacao.Operacao._iniciar = lambda *a, **kw: os._exit(77)
elif sys.argv[3] == "enviada":
    operacao._simular = lambda *a: os._exit(77)
else:
    confirmar = operacao.Operacao._confirmar
    def cortar(*a, **kw):
        confirmar(*a, **kw)
        os._exit(77)
    operacao.Operacao._confirmar = cortar
servico.Servico(sys.argv[2]).executar(ciclos=1, automaticas=True)
"""


def _agendar(s, agora, nome="local"):
    inicio = datetime.fromtimestamp(agora, timezone.utc)
    s.autorizar(nome, "equipe", "alpha", "evento", inicio, inicio+timedelta(minutes=4),
                60, 1, confirmar=True, automatica=True)
    for agente in ("Nina", "Atlas"):
        s._fila().perfil(agente, "local")
    s.evento(nome, "unico")


class Continuidade048(TestCase):
    def _interromper(self, fase):
        with TemporaryDirectory() as pasta:
            s = Servico(pasta)
            _agendar(s, time.time())
            child = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", _CORTE,
                                    str(Path(__file__).resolve().parents[1]), pasta, fase], timeout=20)
            self.assertEqual(child.returncode, 77)
            inicio = time.monotonic()
            antes = s.painel()
            self.assertEqual(antes["saude"], "ativo")
            self.assertGreater(antes["validade_sinal_s"], 0)
            self.assertEqual(sum(antes["pendencias"].values()), int(fase != "confirmada"))
            if fase == "confirmada":
                with s._fila()._abrir() as (db, _):
                    recibo = tuple(db.execute("SELECT * FROM recibos").fetchone())
            proc = iniciar_automatico(pasta)
            self.assertIsNotNone(proc)
            try:
                while time.monotonic() - inicio < 95:
                    painel = s.painel()
                    self.assertIsNone(proc.poll())
                    if painel["ultimo"] != antes["ultimo"] and any(
                            r["estado"] in ("incerta", "aprovacao") for r in painel["alertas"]):
                        break
                    time.sleep(.25)
                else:
                    self.fail("Recuperação não ocorreu dentro do prazo.")
                self.assertFalse(s.evento("local", "unico"))
                missao, = s._fila().executar({"acao": "estado"})["missoes"]
                if fase == "enviada":
                    self.assertEqual((missao["estado"], missao["tentativas"]), ("incerta", 1))
                    self.assertEqual(painel["pendencias"]["incerta"], 1)
                else:
                    self.assertEqual((missao["estado"], missao["tentativas"], missao["entregas"]),
                                     ("aprovacao", 9, 8))
                    if fase == "reservada":
                        self.assertEqual(missao["historico"][0]["estado"], "liberada")
                    else:
                        with s._fila()._abrir() as (db, _):
                            self.assertEqual(tuple(db.execute("SELECT * FROM recibos WHERE seq=1").fetchone()),
                                             recibo)
                return fase, round(time.monotonic()-inicio, 2), missao["estado"], missao["tentativas"]
            finally:
                s.parar()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.terminate()
                    proc.wait(timeout=10)
                    raise

    def test_interrupcao_em_tres_processos(self):
        with ThreadPoolExecutor(3) as pool:
            for resumo in pool.map(self._interromper, ("reservada", "enviada", "confirmada")):
                print(resumo, flush=True)

    def setUp(self):
        self.t = 100
        self.s = Servico(self.enterContext(TemporaryDirectory()), relogio=lambda:self.t)

    def _posse(self):
        _agendar(self.s, self.t)
        with self.s._fila()._abrir() as (db, agora):
            db.execute("UPDATE trabalhador SET dono='original',ultimo=?", (agora,))
            t = db.execute("SELECT * FROM trabalhador").fetchone()
            return servico._sinal(t, servico._ativo(db, agora, True))

    def test_revalidar_painel_sem_ignorar_falha_persistente(self):
        self._posse()
        with patch.object(servico.operacao, "_arquivo_local", side_effect=ValueError) as validar:
            with self.assertRaises(ValueError):
                self.s.painel()
            self.assertEqual(validar.call_count, 3)
        original = self.s._painel
        with patch.object(self.s, "_painel", side_effect=[ValueError(), original(0)]) as validar:
            self.assertEqual(self.s.painel()["saude"], "ativo")
            self.assertEqual(validar.call_count, 2)

    def test_reabre_so_painel_em_disputa_e_propaga_erros_persistentes(self):
        ocupado = sqlite3.OperationalError("ocupado")
        ocupado.sqlite_errorcode = sqlite3.SQLITE_BUSY_RECOVERY
        falha = sqlite3.OperationalError("erro de leitura")
        falha.sqlite_errorcode = sqlite3.SQLITE_IOERR
        with patch.object(servico.time, "sleep"), patch.object(self.s, "_painel") as consultar:
            consultar.side_effect = [ocupado, {"saude": "ativo"}]
            self.assertEqual(self.s.painel(depois=8), {"saude": "ativo"})
            self.assertEqual([c.args for c in consultar.call_args_list], [(8,), (8,)])
            for erro, vezes in ((ocupado, 3), (falha, 1), (sqlite3.OperationalError(), 1)):
                consultar.reset_mock()
                consultar.side_effect = erro
                with self.assertRaises(sqlite3.OperationalError) as resultado:
                    self.s.painel()
                self.assertIs(resultado.exception, erro)
                self.assertEqual(consultar.call_count, vezes)

    def test_parada_durante_espera(self):
        sinal = self._posse()
        with patch.object(servico.time, "sleep", side_effect=lambda _:self.s.parar()):
            self.assertEqual(self.s.executar(ciclos=1, automaticas=True, aguardar_sinal=sinal), 0)
        self.assertTrue(self.s.painel()["parada_solicitada"])

    def test_renovacao_encerra_espera(self):
        sinal = self._posse()

        def renovar(_):
            self.t += 1
            with self.s._fila()._abrir() as (db, agora):
                db.execute("UPDATE trabalhador SET ultimo=?", (agora,))
        with patch.object(servico.time, "sleep", side_effect=renovar) as dormir:
            self.assertEqual(self.s.executar(ciclos=1, automaticas=True, aguardar_sinal=sinal), 0)
            dormir.assert_called_once()
        self.assertEqual(self.s.painel()["idade_sinal_s"], 0)

    def test_troca_de_agenda_entre_espera_e_posse(self):
        sinal = self._posse()
        self.t += 21

        def trocar(*_):
            self.s.revogar("local")
            _agendar(self.s, self.t, "outra")
            return True
        with patch.object(self.s, "_aguardar_sinal", side_effect=trocar):
            self.assertEqual(self.s.executar(ciclos=1, automaticas=True, aguardar_sinal=sinal), 0)
        self.assertEqual(self.s.painel()["saude"], "sem_sinal")
        with self.assertRaises(ValueError):
            self.s.executar(ciclos=1, aguardar_sinal=sinal)
