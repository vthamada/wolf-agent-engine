"""A referência independente e o quadro de erros do ensaio de consultas."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ensaios.avaliar_consultas import LOTES, comparar, gerar, pontuar
from packages.core.arquivos import importar


class AvaliacaoConsultasTest(unittest.TestCase):
    def test_lotes_sem_rotulos_distinguem_zero_ausencia_e_fora(self):
        with TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            gerar(pasta)
            base, antes, depois = [dict(importar(pasta / f"{nome}.csv")) for nome in LOTES]
            self.assertEqual([len(d) for d in (base, antes, depois)], [22, 23, 23])
            self.assertEqual((base["i13"], antes["i13"], depois["i13"]), (0, None, 0))
            self.assertIsNone(base["i22"])
            self.assertNotIn("i23", base)
            self.assertNotIn("i08", antes)
            self.assertNotIn("i07", depois)

    def test_gabarito_recusa_duplicacao_e_item_externo(self):
        self.assertEqual(pontuar(["i04", "i05"]), dict(vp=1, fp=1, fn=11, vn=11))
        for ids in (["i05", "i05"], ["i25"]):
            with self.assertRaises(ValueError):
                pontuar(ids)

    def test_mesmos_alertas_com_os_mesmos_lotes_sem_releitura(self):
        from ensaios.avaliar_consultas import medir

        def sem_releitura(fila, modo):
            with patch("wolf_engine.LocalConnector.call", side_effect=AssertionError("nova leitura")):
                return medir(fila, modo)

        with TemporaryDirectory() as tmp, patch("ensaios.avaliar_consultas.medir", sem_releitura):
            dados = comparar(Path(tmp), 1)
        for nome in ("regra", "dupla"):
            for lotes, esperado in (("2", (5, 2, 7, 10)), ("3", (9, 4, 3, 8))):
                r = dados[nome + lotes]
                self.assertEqual(tuple(r[k] for k in ("vp", "fp", "fn", "vn")), esperado)
                self.assertEqual(r["ms"], [r["mediana_ms"]])
                self.assertGreaterEqual(r["mediana_ms"], 0)
