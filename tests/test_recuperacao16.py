"""Exercita os mecanismos locais reais. A mudança de estação e o boot são simulados."""
import json
from pathlib import Path
import subprocess
import sys
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.memory import recuperacao as rec


@skipUnless(sys.platform == "win32", "Requer DPAPI e CNG.")
class Recuperacao(TestCase):
    def setUp(self):
        local = TemporaryDirectory()
        self.addCleanup(local.cleanup)
        self.base = Path(local.name)

    def test_corte_real_boot_simulado(self):
        pasta = self.base / "ensaio"
        p = rec.preparar(pasta)
        with self.assertRaises(OSError):
            rec.preparar(pasta)
        with self.assertRaises(ValueError):
            rec.retomar(pasta)
        with patch.object(rec.time, "time", return_value=p["verificar_apos"]+30):
            with patch.object(rec, "_uptime", return_value=5000), self.assertRaises(ValueError):
                rec.retomar(pasta)
            with patch.object(rec, "_uptime", return_value=12):
                r = rec.retomar(pasta)
                self.assertFalse(r["releitura"])
                self.assertEqual((r["chamadas"],r["entregas"],r["resultado"]), (9,8,14))
                self.assertTrue(rec.retomar(pasta)["releitura"])
        with patch.object(rec.time, "time", return_value=p["validade"]), self.assertRaises(ValueError):
            rec.retomar(pasta)

    def test_preparar_em_arquivo_zip(self):
        from scripts.empacotar_estudio import ESTUDIO, montar
        self.assertIn("packages/memory/recuperacao.py", ESTUDIO)
        app = self.base / "estudio.pyz"
        app.write_bytes(montar())
        cmd = [sys.executable, "-I", "-B", "-S", app, "recuperacao"]
        r = subprocess.run([*cmd, "preparar", "amostra"], cwd=self.base, capture_output=True, timeout=60)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(json.loads(r.stdout)["chamadas"], 1)
        r = subprocess.run([*cmd, "situacao", "amostra"], cwd=self.base, capture_output=True, timeout=60)
        self.assertEqual(r.returncode, 0)
        self.assertIn(json.loads(r.stdout)["estado"], ("aguarda_prazo", "aguarda_reinicio"))
        r = subprocess.run([*cmd, "retomar", "amostra"], cwd=self.base, capture_output=True, timeout=60)
        self.assertEqual(r.returncode, 1)
        self.assertNotIn(str(self.base).encode(), r.stderr)
        self.assertFalse(r.stdout)

    def test_janela_tardia_somente_se_autorizada_no_preparo(self):
        pasta = self.base / "ensaio"
        for dias in (True, 1.5, 0, 8):
            with self.assertRaises(ValueError):
                rec.preparar(pasta, dias=dias)
            self.assertFalse(pasta.exists())
        d = rec.preparar(pasta, dias=7)
        fila = rec.Servico(pasta)._fila().arquivo
        antes = fila.read_bytes()
        with patch.object(rec.time, "time", return_value=d["verificar_apos"]+2*86400):
            with patch.object(rec, "_uptime", return_value=4*86400):
                self.assertEqual(rec.situacao(pasta)["estado"], "aguarda_reinicio")
                with self.assertRaises(ValueError):
                    rec.retomar(pasta)
            with patch.object(rec, "_uptime", return_value=86400):
                self.assertEqual(rec.situacao(pasta)["estado"], "pode_verificar")
                self.assertEqual(antes, fila.read_bytes())
                self.assertEqual(rec.retomar(pasta)["novas_chamadas"], 8)
        with patch.object(rec.time, "time", return_value=d["validade"]):
            self.assertEqual(rec.situacao(pasta)["estado"], "expirada")
            with self.assertRaises(ValueError):
                rec.retomar(pasta)

    def test_quedas_sucessivas_na_verificacao(self):
        pasta = self.base / "ensaio"
        p = rec.preparar(pasta)
        agora = p["verificar_apos"]
        # A cada inicialização, mata o trabalhador após a primeira nova gravação da fonte.
        filho = """import sys
sys.path.insert(0,sys.argv[1])
from packages.memory import recuperacao as r
r.time.time=lambda:int(sys.argv[3])
r._uptime=lambda:5
class Fonte(r._Fonte):
    def __init__(self,pasta):super().__init__(pasta,True)
r._Fonte=Fonte
r.retomar(r.Path(sys.argv[2]))"""
        for n in range(2, 10):
            r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", filho,
                                str(Path(__file__).resolve().parents[1]), pasta, str(agora)],
                               cwd=pasta, capture_output=True, timeout=45)
            self.assertEqual(r.returncode, 74, n)
            self.assertEqual(len(rec._Fonte(pasta).recibos()), n)
            agora += 61
        with patch.object(rec.time, "time", return_value=agora), patch.object(rec, "_uptime", return_value=5):
            fim = rec.retomar(pasta)
            self.assertEqual((fim["chamadas_anteriores"], fim["novas_chamadas"]), (9, 0))
            self.assertEqual((fim["entregas"], fim["resultado"]), (8, 14))
            self.assertFalse(fim["releitura"])
            self.assertTrue(rec.retomar(pasta)["releitura"])
            s = rec.Servico(pasta, relogio=rec.time.time)
            estado = s._fila().executar(dict(acao="estado"))
            self.assertEqual(estado["uso"]["sem_medicao"], 9)
            self.assertEqual(sum(x["estado"] == "falha" for x in estado["missoes"][0]["historico"]), 1)

    def test_recibo_incompativel_recusado_sem_envio(self):
        pasta = self.base / "ensaio"
        p = rec.preparar(pasta)
        with patch.object(rec.time, "time", return_value=p["verificar_apos"]), \
             patch.object(rec, "_uptime", return_value=5), \
             patch.object(rec._Fonte, "executar", side_effect=AssertionError):
            for resposta in (None, {"valor": None}, {"falha": False}, {"falha": 1},
                             {"valor": 12, "falha": True}):
                def ler(_, ref):
                    return None if resposta is None else dict(resposta, referencia=ref)
                with patch.object(rec._Fonte, "consultar", ler), self.assertRaises(ValueError):
                    rec.retomar(pasta)
            with rec.closing(rec._Fonte(pasta)._abrir()) as db, db:
                db.execute("INSERT INTO respostas VALUES('anomala', 0)")
            with self.assertRaises(ValueError):
                rec.retomar(pasta)

    def test_tempo_acima_da_meta(self):
        with patch.object(rec.time, "monotonic_ns", return_value=300000000001):
            self.assertFalse(rec._relatorio(0, 1)["dentro_da_meta_tecnica"])

    def test_duas_protecoes_simuladas(self):
        senha = token_urlsafe(24)
        raiz = self.base / "ensaio"
        origem = raiz / "transferencia"
        destino = self.base / "destino"
        soma = rec.exportar(raiz, senha)["sha256"]
        with self.assertRaises(ValueError):
            rec.restaurar(origem, destino, senha, "0"*64)
        with self.assertRaises(ValueError):
            rec.restaurar(origem, destino, senha, soma)
        with patch.object(rec.estacao, "identidade", return_value="f"*64):
            with self.assertRaises(ValueError):
                rec.restaurar(origem, destino, senha, soma)
            self.assertFalse(destino.exists())
            meta = json.loads(rec.cifra.decifrar((origem / "prova.bin").read_bytes(), senha))
            abrir = rec.protecao_local.abrir

            def outra_protecao(blob, contexto):
                if blob.hex() == meta["desafio"] and contexto == rec.estacao.CONTEXTO:
                    raise ValueError()
                return abrir(blob, contexto)

            with patch.object(rec.protecao_local, "abrir", side_effect=outra_protecao):
                with patch.object(rec, "_nota", return_value=[{"texto":"outro"}]), self.assertRaises(ValueError):
                    rec.restaurar(origem, destino, senha, soma)
                self.assertFalse(destino.exists())
                r = rec.restaurar(origem, destino, senha, soma)
            self.assertTrue(r["nova_chamada_negada"])
            self.assertTrue(r["credencial_antiga_recusada"])
            self.assertEqual(r["confirmacoes_perdidas"], 0)
            self.assertNotIn(senha, json.dumps(r))
            self.assertNotIn(meta["sal"], json.dumps(r))


if __name__ == "__main__":
    import unittest
    unittest.main()
