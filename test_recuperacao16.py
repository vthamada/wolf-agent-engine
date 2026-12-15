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
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from wolf_local import recuperacao as rec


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
        from ensaios.empacotar_estudio import ESTUDIO, montar
        self.assertIn("wolf_local/recuperacao.py", ESTUDIO)
        app = self.base / "estudio.pyz"
        app.write_bytes(montar())
        cmd = [sys.executable, "-I", "-B", "-S", app, "recuperacao"]
        r = subprocess.run([*cmd, "preparar", "amostra"], cwd=self.base, capture_output=True, timeout=60)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(json.loads(r.stdout)["chamadas"], 1)
        r = subprocess.run([*cmd, "retomar", "amostra"], cwd=self.base, capture_output=True, timeout=60)
        self.assertEqual(r.returncode, 1)
        self.assertNotIn(str(self.base).encode(), r.stderr)
        self.assertFalse(r.stdout)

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
        with patch.object(rec, "_maquina", return_value="f"*64):
            with self.assertRaises(ValueError):
                rec.restaurar(origem, destino, senha, soma)
            self.assertFalse(destino.exists())
            meta = json.loads(rec.cifra.decifrar((origem / "prova.bin").read_bytes(), senha))
            abrir = rec.protecao_local.abrir

            def outra_protecao(blob, contexto):
                if blob.hex() == meta["desafio"] and contexto == rec._CONTEXT:
                    raise ValueError()
                return abrir(blob, contexto)

            with patch.object(rec.protecao_local, "abrir", side_effect=outra_protecao):
                r = rec.restaurar(origem, destino, senha, soma)
            self.assertTrue(r["nova_chamada_negada"])
            self.assertTrue(r["credencial_antiga_recusada"])
            self.assertEqual(r["confirmacoes_perdidas"], 0)
            self.assertNotIn(senha, json.dumps(r))
            self.assertNotIn(meta["sal"], json.dumps(r))


if __name__ == "__main__":
    import unittest
    unittest.main()
