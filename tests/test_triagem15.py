from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from integrations.olist.triagem_olist import conferir, ensaiar
from integrations.olist.conferencia_estoque import relatorio


class TriagemTeste(TestCase):
    def test_separacao(self):
        t = "2026-12-14T12:00:00Z"
        a = dict(sku="a",variante="38",ml=0,olist=0,quando_ml=t,quando_olist=t,motivo="comparavel")
        f = Path(self.enterContext(TemporaryDirectory())) / "base.html"
        relatorio([a],f)
        h = f.read_bytes()
        soma = sha256(h).hexdigest()
        self.assertEqual(conferir(h,soma,[a,a]),[])
        self.assertEqual(conferir(h,soma,[dict(a,variante="39")]),[])
        self.assertEqual(conferir(h,soma,[dict(a,olist=1)]),[("igual","divergente")])
        with self.assertRaises(ValueError):
            conferir(h,"", [a])
        with self.assertRaises(ValueError):
            ensaiar([("igual","texto")])

    def test_sem_ganho_e_omissao(self):
        r = ensaiar([("igual","igual")]*6)
        self.assertFalse(r["recomendar_revisao"] or r["ativada"])
        self.assertEqual(r["teste"],2)
        r = ensaiar([("igual","divergente"),("igual","igual"),("igual","igual")])
        self.assertEqual(r["candidata"]["omissoes"],1)
