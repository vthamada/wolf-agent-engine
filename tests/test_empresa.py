"""Sessões autenticadas, atribuições e conferência por amostra local."""
from hashlib import sha256
import json
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase

from integrations.olist.conferir_avaliacao import conferir
from tests.test_equipes import plano
from packages.enterprise.empresa import Empresa
from integrations.olist.conferencia_estoque import avaliar, relatorio


class EmpresaTeste(TestCase):
    def setUp(self):
        self.pasta = self.enterContext(TemporaryDirectory())
        self.senha = token_urlsafe(20)
        self.g = Empresa(self.pasta, "empresa", "alpha", criar=True)
        self.g.fila.proteger("gestor", self.senha)
        for nome, papel in (("nina","operador"), ("lia","operador"), ("atlas","auditor"), ("iris","supervisor")):
            self.g.fila.operador("criar", nome, papel, self.senha)

    def entrar(self, nome):
        e = Empresa(self.pasta, "empresa", "alpha")
        e.fila.entrar(nome, self.senha)
        return e

    def test_identidade_protegida(self):
        sem = Empresa(self.pasta, "empresa", "alpha")
        with self.assertRaises(PermissionError):
            sem.executar("equipe", {"acao":"estado", "missao":"lote"})
        d = dict(acao="criar", evento="evt", missao="lote", **plano(True))
        with self.assertRaises(PermissionError):
            self.g.executar("equipe", dict(d, aprovador="lia"))
        r = self.g.executar("equipe", dict(d, aprovador="iris"))
        self.assertEqual(r["versao"], 1)
        q = dict(acao="estado", missao="lote")
        a = self.entrar("lia")
        self.assertIn("insumos", a.executar("equipe", q))
        with self.assertRaises(PermissionError):
            a.executar("equipe", dict(q, acao="decidir"))
        self.g.fila.operador("suspender", "lia")
        with self.assertRaises(PermissionError):
            a.executar("equipe", q)
        self.assertTrue(any(x["resultado"]=="negada" for x in self.g.fila.auditoria()))

    def test_aprovacao_independente(self):
        a, b, c = (self.entrar(n) for n in ("lia", "atlas", "iris"))
        for nivel in range(6):
            r = c.executar("evolution", dict(acao="estado"))
            d = dict(acao="configurar", versao=r["versao"], niveis=dict.fromkeys(r["niveis"], nivel), automatico=False)
            for x in (a,b):
                with self.assertRaises(PermissionError):
                    x.executar("evolution", d)
            r = c.executar("evolution", d)
            self.assertEqual(r["nivel"], nivel)
        r = a.executar("evolution", dict(acao="aprender", versao=r["versao"]))
        r = b.executar("evolution", dict(acao="avaliar", versao=r["versao"]))
        d = dict(acao="aprovar", versao=r["versao"])
        with self.assertRaises(PermissionError):
            a.executar("evolution", d)
        self.assertEqual(c.executar("evolution", d)["limiar"], 10)
        outro = Empresa(self.pasta, "outra", "alpha", criar=True)
        outro.fila.proteger("gestor", self.senha)
        self.assertEqual(outro.executar("evolution", dict(acao="estado"))["nivel"], 0)
        c.fila.sair()
        with self.assertRaises(PermissionError):
            c.executar("evolution", dict(acao="estado"))

    def test_biblioteca(self):
        a, b, c = (self.entrar(n) for n in ("lia", "atlas", "iris"))
        v = 0
        for x, acao in ((a, "propor"), (b, "testar"), (c, "aprovar"), (c, "instalar"), (a, "executar")):
            d = dict(acao=acao, nome="margem", versao=v)
            r = x.executar("biblioteca",d)
            v = r["versao"]
        self.assertIn("v1", r["resultado"])


class ConferenciaTeste(TestCase):
    def test_recalcular_revisao_privada(self):
        t = "2026-12-14T00:00:00Z"
        r = dict(sku="a", variante="38", ml=0, olist=0, quando_ml=t, quando_olist=t, motivo="comparavel")
        f = Path(self.enterContext(TemporaryDirectory())) / "prova.html"
        meta = relatorio([r, dict(r, sku="b", olist=None, motivo="falha")], f)
        html = f.read_bytes()
        digest = sha256(html).hexdigest()
        m = dict(acertos=1, pendentes=0, omissoes=0, falsos_positivos=0, inconclusivos=1)
        a = dict(referencia=meta["referencia"], decisao="corrigir", segundos=12, data=t, metricas=m,
                 observacoes="texto fictício", avaliacoes=["igual", "divergente"])
        resumo = conferir(html, json.dumps(a), digest)
        self.assertEqual(resumo["sem_previsao_com_referencia"], {"divergente": 1})
        self.assertNotIn("observacoes", resumo)
        for d in [dict(decisao="aceitar"), dict(decisao="aceitar", segundos=0, avaliacoes=["igual", "incerto"]),
                  dict(referencia="outra"), dict(segundos=True), dict(avaliacoes=["igual"]),
                  dict(metricas=dict(m, acertos=2)), dict(avaliacoes=["divergente","incerto"],
                  metricas=dict(m, acertos=0, omissoes=1), decisao="aceitar")]:
            with self.assertRaises(ValueError):
                conferir(html, json.dumps(dict(a, **d)), digest)
        with self.assertRaises(ValueError):
            conferir(html+b"X", json.dumps(a), digest)

    def test_comparar(self):
        t = "2026-12-14T00:00:00Z"
        r = dict(sku="a", variante="38", ml=0, olist=0, quando_ml=t, quando_olist=t, motivo="comparavel")
        linhas = [r, dict(r, sku="b", olist=1), dict(r, sku=None, olist=None, motivo="falha")]
        self.assertEqual(avaliar(linhas)["contagens"], dict(igual=1, divergente=1, falha=1))
        self.assertEqual(avaliar([r,r])["contagens"], dict(duplicado=2))
        for invalida in ([r]*101, [dict(r, olist=None)], [dict(r, preco=1)], [dict(r, ml=True)]):
            with self.assertRaises(ValueError):
                avaliar(invalida)
        f = Path(self.enterContext(TemporaryDirectory())) / "prova.html"
        relatorio([dict(r, sku="<script>alert(1)</script>")], f)
        self.assertNotIn("<script>alert(1)", f.read_text(encoding="utf8"))
        with self.assertRaises(FileExistsError):
            relatorio([r], f)
