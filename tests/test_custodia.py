"""Custódia em perfil descartável, dados sintéticos e sem chamadas externas."""
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from packages.memory import conhecimento
from packages.security import custodia
from packages.providers.consumo import Consumo, Rota
from packages.orchestration.fila import Fila
from packages.agents.equipes import Equipes
from tests.test_equipes import plano


class CustodiaTeste(TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory()))
        self.raiz = self.tmp / "dados"
        self.g = Fila(self.raiz, "org", "alpha")
        self.senha = token_urlsafe(24)
        self.g.proteger("gestor", self.senha)
        self.g.operador("criar", "lia", "operador", self.senha)
        self.seguro = token_urlsafe(24)
        self.copia = self.tmp / "arquivo.wolf15"
        self.volta = self.tmp / "volta"
        self.nova = token_urlsafe(24)

    def operador(self, raiz=None):
        a = Fila(raiz or self.raiz, "org", "alpha", existente=True)
        a.entrar("lia", self.senha)
        return a

    def restaurar(self, info, **opcoes):
        kw = dict(origem=self.copia, destino=self.volta, organizacao="org", projeto="alpha",
                  senha=self.seguro, digest=info["sha256"], gestor="novo", nova_senha=self.nova)
        return custodia.restaurar(**(kw | opcoes))

    def test_cofre(self):
        c = custodia.Cofre(self.g)
        a = self.operador()
        op = custodia.Cofre(a)
        v = token_urlsafe(20)
        self.assertEqual(c.rotacionar("lia", "fonte", 0, v, 1)["revisao"], 1)
        segredo = (self.g.pasta / "segredos.sqlite").read_bytes()
        self.assertNotIn(v.encode(), segredo)
        with self.assertRaises(PermissionError):
            op.revogar("lia", "fonte", 1)
        with self.assertRaises(PermissionError):
            c.usar("fonte", 1, lambda _: None)
        chamado = []
        self.assertIsNone(op.usar("fonte", 1, lambda x: chamado.append(bytes(x) == v.encode())))
        self.assertEqual(chamado, [True])
        with self.assertRaises(ValueError):
            c.rotacionar("lia", "fonte", 0, "outro", 1)
        c.rotacionar("lia", "fonte", 1, token_urlsafe(24), 1)
        with self.assertRaises(PermissionError):
            op.usar("fonte", 1, self.fail)
        c.revogar("lia", "fonte", 2)
        self.assertFalse(c.estado("lia", "fonte")["ativa"])
        with self.assertRaises(PermissionError):
            op.usar("fonte", 2, self.fail)
        self.assertNotIn(v, str(self.g.auditoria()))

    def test_revogacao_conta_e_expiracao(self):
        a = self.operador()
        c = custodia.Cofre(self.g)
        validade = c.rotacionar("lia", "fonte", 0, token_urlsafe(24), 1)["validade"]
        self.g.operador("suspender", "lia")
        with self.assertRaises(PermissionError):
            custodia.Cofre(a).usar("fonte", 1, self.fail)
        self.g.relogio = lambda: validade
        self.g.entrar("gestor", self.senha)
        self.assertFalse(c.estado("lia", "fonte")["ativa"])

    def test_restaurar(self):
        c = custodia.Cofre(self.g)
        c.rotacionar("lia", "fonte", 0, token_urlsafe(20), 1)
        self.operador().nova("lote", fonte="nenhuma")
        Equipes(self.g.pasta, "org", "alpha").executar(
            dict(acao="criar", missao="equipe", evento="pedido", **plano(True)), ator="op", papel="operador")
        i = conhecimento.Identidade("org", "alpha", "grupo", "lia", True, "canal")
        conhecimento.executar(self.g.pasta, dict(acao="registrar", tipo="conversa", classe="conversa",
                              texto="MemoriaFicticia", fonte="Prova", dias=1), identidade=i)
        escopo = ("alpha", "grupo", "lia")
        consumo = Consumo(self.raiz, "org")
        consumo.limitar("dia", 2)
        consumo.autorizar(escopo, Rota("wolf","soma","local","local",1,100,"internos",0), validade=2100000000)
        def somar(c, chave):
            return c.somar(escopo, "missao", chave, dispositivo="pc", fonte="v1", valores=[3, -3])
        self.assertEqual(somar(consumo, "a"), 0)
        recibo = consumo.consultar(escopo, "missao", "a")
        info = custodia.exportar(self.g, self.copia, self.seguro)
        self.assertNotIn(b"MemoriaFicticia", self.copia.read_bytes())
        self.g.operador("suspender", "lia")
        self.restaurar(info)
        f = Fila(self.volta, "org", "alpha", existente=True)
        with self.assertRaises(PermissionError):
            self.operador(self.volta)
        with self.assertRaises(PermissionError):
            f.entrar("gestor", self.senha)
        f.entrar("novo", self.nova)
        self.assertEqual(len(f.listar()), 1)
        equipe = Equipes(f.pasta, "org", "alpha")
        self.assertNotIn(b"Conferir saldo de", equipe.arquivo.read_bytes())
        self.assertEqual(equipe.executar(dict(acao="estado", missao="equipe"),
                                          ator="op", papel="operador")["versao"], 1)
        self.assertFalse(custodia.Cofre(f).estado("lia", "fonte")["ativa"])
        self.assertNotIn(b"MemoriaFicticia", (f.pasta / "conhecimento.sqlite").read_bytes())
        notas = conhecimento.executar(f.pasta, dict(acao="estado"), identidade=i)
        self.assertEqual(notas["itens"][0]["texto"], "MemoriaFicticia")
        cc = Consumo(self.volta, "org")
        self.assertEqual(cc.consultar(escopo, "missao", "a"), recibo)
        self.assertEqual(cc.resumo("dia")["turnos"], 1)
        with self.assertRaises(ValueError):
            somar(cc, "b")
        with self.assertRaises(ValueError):
            self.restaurar(info)

    def test_integridade(self):
        with self.assertRaises(PermissionError):
            custodia.exportar(self.operador(), self.copia, self.seguro)
        info = custodia.exportar(self.g, self.copia, self.seguro)
        for opcoes in (dict(projeto="beta"), dict(senha=token_urlsafe(24)), dict(digest="f"*64)):
            with self.assertRaises(ValueError):
                self.restaurar(info, **opcoes)
        with patch("packages.security.custodia.time.time",return_value=info["validade"]):
            with self.assertRaises(ValueError):
                self.restaurar(info)
        dados = self.copia.read_bytes()
        self.copia.write_bytes(dados[:-1] + bytes([dados[-1] ^ 1]))
        with self.assertRaises(ValueError):
            self.restaurar(info)
        self.assertFalse(self.volta.exists())

    def test_isolamento(self):
        i = conhecimento.Identidade("org", "beta", "grupo", "lia", True, "canal")
        conhecimento.executar(self.g.pasta, dict(acao="registrar", tipo="grupo",
                              texto="OutroProjeto", fonte="Prova", dias=1), identidade=i)
        with self.assertRaises(ValueError):
            custodia.exportar(self.g, self.copia, self.seguro)
        self.assertFalse(self.copia.exists())

    def test_exclusao_identificada(self):
        info = custodia.exportar(self.g, self.copia, self.seguro)
        for digest, confirmar in ((info["sha256"], False), ("0"*64, True)):
            with self.assertRaises(ValueError):
                custodia.excluir(self.g, self.copia, self.seguro, digest=digest, confirmar=confirmar)
        self.assertTrue(self.copia.exists())
        custodia.excluir(self.g, self.copia, self.seguro, digest=info["sha256"], confirmar=True)
        self.assertFalse(self.copia.exists())
        self.assertTrue(self.g.indice.exists())
