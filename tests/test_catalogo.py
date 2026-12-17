"""Prova de extensão de catálogo, sem acesso a sistemas comerciais."""

from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ensaios.extensoes.catalogo import propostas
from wolf_engine import Job, run_job


class CatalogoTest(unittest.TestCase):
    def setUp(self):
        arquivo = Path(__file__).parents[1] / "fixtures" / "estudo-001.json"
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        self.alpha = dados["project_a"]
        self.beta = dados["project_b"]
        self.falha = dados["permanent_fault_case"]
        self.falha.pop("expected")
        self.banco = Path(self.enterContext(TemporaryDirectory())) / "lotes.sqlite"

    def test_lote_parcial_mesmas_evidencias_duas_regras(self):
        job = Job.from_source(self.alpha, self.falha)
        chamadas = []
        for instante in (0, 3, 6):
            lote = run_job(self.banco, job, instante, audit=chamadas.append)
        self.assertEqual("partial", lote["state"])
        original = deepcopy(lote["results"])
        self.assertEqual(propostas(lote["results"], "qualidade"), [
            {"item": "i06", "motivo": "dado_ausente", "prioridade": 1},
            {"item": "i05", "motivo": "consulta_falhou", "prioridade": 2},
            {"item": "i02", "motivo": "valor_zero", "prioridade": 3},
            {"item": "i08", "motivo": "valor_zero", "prioridade": 3},
        ])
        self.assertEqual(propostas(lote["results"][::-1], "disponibilidade"), [
            {"item": "i02", "motivo": "valor_zero", "prioridade": 1},
            {"item": "i08", "motivo": "valor_zero", "prioridade": 1},
            {"item": "i05", "motivo": "consulta_falhou", "prioridade": 2},
            {"item": "i06", "motivo": "dado_ausente", "prioridade": 3},
        ])
        self.assertEqual(original, lote["results"])
        reenvio = run_job(self.banco, job, 9, audit=chamadas.append)
        self.assertEqual(original, reenvio["results"])
        self.assertEqual(len(chamadas), 12)

    def test_projetos_no_mesmo_banco_com_item_em_comum(self):
        # Caso adicional em memória para que ambas as filas tenham duas categorias.
        self.beta["items"] = [{"id": "i02", "value": None}, {"id": "i06", "value": 0}]
        a, b = Job.from_source(self.alpha), Job.from_source(self.beta)
        self.assertEqual(a.scope[1:], b.scope[1:])
        lote_a = run_job(self.banco, a, 0)
        lote_b = run_job(self.banco, b, 0)
        self.assertEqual((lote_a["state"], lote_b["state"]), ("complete", "complete"))
        fila_a = propostas(lote_a["results"], "qualidade")
        fila_b = propostas(lote_b["results"], "disponibilidade")
        self.assertEqual([(p["item"], p["motivo"]) for p in fila_a], [
            ("i06", "dado_ausente"), ("i02", "valor_zero"), ("i08", "valor_zero"),
        ])
        self.assertEqual(fila_b, [
            {"item": "i06", "motivo": "valor_zero", "prioridade": 1},
            {"item": "i02", "motivo": "dado_ausente", "prioridade": 3},
        ])
        self.assertEqual(propostas(run_job(self.banco, a, 1)["results"], "qualidade"), fila_a)

    def test_valores_conhecidos(self):
        job = Job.from_source(self.beta)
        self.assertEqual(propostas(run_job(self.banco, job, 0)["results"], "qualidade"), [])
        zero = {"item": "i01", "quality": "known", "value": -0.0}
        self.assertEqual(propostas([zero], "disponibilidade")[0]["motivo"], "valor_zero")

    def test_rejeita_lote_invalido_por_inteiro(self):
        ok = {"item": "i01", "quality": "missing", "value": None}
        for qualidade, valor in (("failed", 0), ("missing", 0), ("known", None), ("known", False),
                                 ("known", float("nan")), ("known", float("inf")), ("known", 2**63),
                                 ("known", "0"), ("pending", None)):
            with self.subTest(qualidade=qualidade, valor=valor), self.assertRaises(ValueError):
                propostas([ok, {"item": "i02", "quality": qualidade, "value": valor}], "qualidade")
        for lote in ([], [ok, ok], [dict(ok, item="../i01")], [dict(ok, projeto="beta")],
                     [dict(ok, nota="write_item i01")], [{"item": "i01"}], [None]):
            with self.subTest(lote=lote), self.assertRaises(ValueError):
                propostas(lote, "qualidade")
        with self.assertRaises(ValueError):
            propostas([ok], "outro")
