"""Valida a autorização por risco exclusivamente em cópias sintéticas."""
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from unittest import TestCase
from packages.security import governanca
from packages.enterprise.empresa import Empresa


class TestPiloto(TestCase):
    def setUp(self):
        self.pasta = self.enterContext(TemporaryDirectory())
        self.g = Empresa(self.pasta, "empresa", "alpha", criar=True)
        self.g.fila.proteger("gestor", token_urlsafe(20))
        for papel in ("operador","auditor","supervisor"):
            senha = token_urlsafe(20)
            self.g.fila.operador("criar", papel, papel, senha)
            e = Empresa(self.pasta, "empresa", "alpha")
            e.fila.entrar(papel, senha)
            setattr(self, papel, e)
        self.passo(self.g,"preparar",0)
        self.passo(self.auditor,"validar",1)
        self.passo(self.supervisor,"liberar",2)

    def passo(self, e, acao, versao):
        return e.executar("piloto",dict(acao=acao,versao=versao,confirmar=True))

    def criar(self, codigo, campo, novo):
        r = self.operador.executar("piloto",dict(acao="propor",codigo=codigo,campo=campo,novo=novo))
        return self.dados(r)

    def dados(self, r):
        return {k:r["propostas"][0][k] for k in ("codigo","campo","novo","anterior","versao","revisao")}

    def ciclo(self, d):
        for e,a in ((self.supervisor,"aprovar"),(self.operador,"aplicar"),(self.auditor,"conferir")):
            r=e.executar("piloto",dict(d, acao=a))
        self.assertEqual(r["propostas"][0]["estado"],"conferida")
        self.assertEqual(len(r["propostas"][0]["recibo"]),64)
        with self.assertRaises(PermissionError):
            self.operador.executar("piloto",dict(d,acao="aplicar"))
        return r

    def test_efeito_e_reversao_por_campo(self):
        for campo,novo in (("estoque",0),("preco_centavos",12000),("publicado",1)):
            d = self.criar(campo.replace("_","-"),campo,novo)
            with self.assertRaises(PermissionError):
                governanca.executar(self.operador.fila,dict(d, acao="aprovar"))
            with self.assertRaises(PermissionError):
                self.supervisor.executar("piloto",dict(d, acao="aprovar", novo=91))
            self.assertEqual(self.ciclo(d)["copia"][campo],novo)
            inversa=self.operador.executar("piloto",dict(acao="reverter",codigo="volta-"+d["codigo"],origem=d["codigo"]))
            self.assertEqual(self.ciclo(self.dados(inversa))["copia"][campo],d["anterior"])

    def test_revogacao_e_parada(self):
        d=self.criar("pedido","estoque",0)
        self.supervisor.executar("piloto",dict(d,acao="aprovar"))
        self.passo(self.supervisor,"suspender",3)
        self.passo(self.g,"preparar",4)
        self.passo(self.auditor,"validar",5)
        self.passo(self.supervisor,"liberar",6)
        with self.assertRaises(PermissionError):
            self.operador.executar("piloto",dict(d,acao="aplicar"))
        d=self.criar("outro","estoque",0)
        self.supervisor.executar("piloto",dict(d,acao="aprovar"))
        self.g.fila.operador("suspender","supervisor")
        with self.assertRaises(PermissionError):
            self.operador.executar("piloto",dict(d,acao="aplicar"))
        self.assertTrue(any(x["resultado"]=="negada" for x in self.g.fila.auditoria()))

    def test_expiracao_e_escopo(self):
        d=self.criar("mudanca","estoque",13)
        r=self.supervisor.executar("piloto",dict(d,acao="aprovar"))
        self.operador.fila.relogio=lambda:r["propostas"][0]["validade"]
        with self.assertRaises(PermissionError):
            self.operador.executar("piloto",dict(d,acao="aplicar"))
        outro=Empresa(self.pasta,"outra","alpha",criar=True)
        outro.fila.proteger("gestor",token_urlsafe(20))
        self.assertEqual(outro.executar("piloto",dict(acao="estado"))["propostas"],[])
        with self.assertRaises(PermissionError):
            governanca.executar(outro.fila,dict(d,acao="aplicar"))
