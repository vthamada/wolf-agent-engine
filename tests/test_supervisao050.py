"""Supervisor real sobre perfil temporário, lembretes sem acesso a modelos ou à rede."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

from packages.core.estado import trava_rotinas
from packages.orchestration import rotinas
from packages.browser import supervisao050 as vigia


class SupervisaoDesktop(unittest.TestCase):
    def setUp(self):
        pasta = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, LOCALAPPDATA=pasta))
        self.s = rotinas.Rotinas()
        self.enterContext(patch.object(self.s, "iniciar"))

    def criar(self, **opcoes):
        d = dict(acao="criar", nome="Estudo", agente="Pessoal", id=str(uuid4()),
                 tipo="lembrete", alvo="", termo="", intervalo=0, limite=1, atraso=0,
                 confirmar=True)
        d.update(opcoes)
        self.s.executar(d)
        return d["id"]

    def painel(self):
        return self.s.executar(dict(acao="painel"))

    def test_inativo_sem_banco(self):
        with patch.object(vigia, "_filho") as criar:
            self.assertFalse(vigia.supervisionando(self.s))
            self.assertEqual(vigia.supervisionar(self.s), 0)
            criar.assert_not_called()
        self.assertFalse(self.s.raiz.exists())

    def test_supervisor_ou_executor_ja_ativo(self):
        self.criar()
        with patch.object(vigia, "_filho") as criar:
            with vigia._posse(self.s) as livre:
                self.assertTrue(livre)
                self.assertTrue(vigia.supervisionando(self.s))
                self.assertEqual(vigia.supervisionar(self.s), 0)
            self.assertFalse(vigia.supervisionando(self.s))
            with trava_rotinas(self.s.raiz) as livre:
                self.assertTrue(livre)
                self.assertEqual(vigia.supervisionar(self.s), 0)
            criar.assert_not_called()

    def test_limite_de_reinicios(self):
        self.criar()
        with patch.object(vigia, "_filho", side_effect=OSError) as criar, \
                patch.object(vigia.time, "sleep") as espera:
            self.assertEqual(vigia.supervisionar(self.s), 1)
            self.assertEqual([chamada.args[0] for chamada in espera.call_args_list], [1, 2, 4])
            self.assertEqual(criar.call_count, 4)
        self.assertFalse(vigia.supervisionando(self.s))
        self.assertFalse(self.painel()["avisos"])

    def test_revogacao_e_parada_durante_espera(self):
        for acao in ("revogar", "parar"):
            chave = self.criar()
            def interromper(segundos):
                self.assertEqual(segundos, 1)
                dados = dict(acao=acao)
                if acao == "revogar":
                    dados.update(id=chave, versao=1)
                self.s.executar(dados)
            with patch.object(vigia, "_filho", side_effect=OSError) as criar, \
                    patch.object(vigia.time, "sleep", side_effect=interromper):
                self.assertEqual(vigia.supervisionar(self.s), 0)
                criar.assert_called_once()
        self.assertFalse(self.painel()["avisos"])

    def test_expiracao_durante_espera(self):
        self.criar()
        vencimento = self.painel()["rotinas"][0]["validade"]
        def expirar(_):
            self.s.relogio = lambda: vencimento
        with patch.object(vigia, "_filho", side_effect=OSError) as criar, \
                patch.object(vigia.time, "sleep", side_effect=expirar):
            self.assertEqual(vigia.supervisionar(self.s), 0)
            criar.assert_called_once()
        self.assertEqual(self.painel()["rotinas"][0]["estado"], "concluida")

    def test_queda_apos_reserva_nao_reenvia(self):
        self.criar()
        script = """
import os, sys
sys.path.insert(0, sys.argv[1])
from packages.orchestration.rotinas import Rotinas
from packages.core.estado import trava_rotinas
s = Rotinas()
with trava_rotinas(s.raiz) as livre:
    assert livre
    with s._banco() as db:
        r = s._reservar(db)
    assert s._observar(r) == ""
    os._exit(77)
"""
        def interromper():
            return subprocess.Popen([sys.executable, "-I", "-B", "-S", "-c", script,
                                     str(Path(__file__).resolve().parents[1])])
        with patch.object(vigia, "_filho", side_effect=interromper) as criar:
            self.assertEqual(vigia.supervisionar(self.s), 0)
            criar.assert_called_once()
        self.assertFalse(self.painel()["avisos"])
        self.assertEqual(self.painel()["rotinas"][0]["estado"], "incerta")

    def test_executor_travado_com_reserva_nao_reenvia(self):
        self.criar()
        script = """
import os, sys, time
sys.path.insert(0, sys.argv[1])
from packages.orchestration.rotinas import Rotinas
from packages.core.estado import trava_rotinas
s = Rotinas()
with trava_rotinas(s.raiz) as livre:
    assert livre
    with s._banco() as db:
        s._reservar(db)
    os.write(sys.stdout.fileno(), b'.')
    time.sleep(45)
"""
        def travar():
            filho = subprocess.Popen([sys.executable, "-I", "-B", "-S", "-c", script,
                                      str(Path(__file__).resolve().parents[1])], stdout=subprocess.PIPE)
            self.assertEqual(filho.stdout.read(1), b".")
            return filho
        with patch.object(vigia, "_filho", side_effect=travar) as criar, \
                patch.object(vigia, "_SEM_PROGRESSO", .35):
            self.assertEqual(vigia.supervisionar(self.s), 0)
        criar.assert_called_once()
        self.assertFalse(self.painel()["avisos"])
        self.assertEqual(self.painel()["rotinas"][0]["estado"], "incerta")

    def test_morte_real_apos_commit_reinicia_e_conserva_recibo(self):
        primeira = self.criar(intervalo=5, limite=2)
        original = vigia._filho
        fases = []

        def disparar():
            filho = original()
            if not fases:
                try:
                    for _ in range(150):
                        self.assertIsNone(filho.poll())
                        painel = self.painel()
                        if painel["avisos"]:
                            self.assertTrue(painel["executor"])
                            self.assertTrue(vigia.supervisionando(self.s))
                            fases.append(painel["avisos"][0])
                            break
                        time.sleep(.1)
                    else:
                        self.fail("O primeiro executor não confirmou o lembrete a tempo.")
                finally:
                    # Apenas o processo criado por este teste, nunca por nome ou PID externo.
                    if filho.poll() is None:
                        filho.terminate()
                    self.assertNotEqual(filho.wait(timeout=10), 0)
            return filho

        def preparar_proxima(_):
            # A rotina original permanece elegível até a espera progressiva.
            r, = self.painel()["rotinas"]
            self.s.executar(dict(acao="pausar", id=primeira, versao=r["versao"]))
            fases.append(self.criar())

        with patch.object(vigia, "_filho", side_effect=disparar) as criar, \
                patch.object(vigia, "time") as relogio:
            relogio.sleep.side_effect = preparar_proxima
            self.assertEqual(vigia.supervisionar(self.s), 0)
            self.assertEqual(criar.call_count, 2)
            relogio.sleep.assert_called_once_with(1)
        self.assertFalse(vigia.supervisionando(self.s))
        segundo, original_preservado = self.painel()["avisos"]
        self.assertEqual(original_preservado, fases[0])
        self.assertEqual(segundo["id"], fases[1])
        self.assertEqual(original_preservado["id"], primeira)
        self.assertFalse(self.painel()["executor"])
