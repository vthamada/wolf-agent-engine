"""Regressão de recuperação em estação única, sem chamadas ou aceite externos."""
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from packages.security import custodia, governanca
from packages.enterprise import homologacao, implantacao
from packages.providers.consumo import Consumo, Rota
from packages.orchestration.fila import Fila
from packages.core.identidade import chave_registro
from apps.studio.empresa_ui import Central


class CustodiaOrganizacao(TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory()))
        self.raiz = self.tmp / "origem"
        self.copia = self.tmp / "arquivo.wolforg"
        self.volta = self.tmp / "restaurada"
        self.senha, self.chave = token_urlsafe(24), token_urlsafe(24)
        central = Central(self.raiz)
        self.filas, self.gestores = [], {}
        for projeto in ("administracao", "azul", "verde"):
            if projeto == "administracao":
                sessao = central.executar("acesso", dict(acao="instalar", organizacao="org",
                                          projeto=projeto, usuario="gestor", senha=self.senha))
            else:
                central.executar("acesso", dict(acao="projeto", projeto=projeto,
                                 usuario="gestor", senha=self.senha), sessao["token"])
            f = Fila(self.raiz, "org", projeto, existente=True)
            f.entrar("gestor", self.senha)
            self.filas.append(f)
            self.gestores[projeto] = ("novo", token_urlsafe(24))
        self.livro = Consumo(self.raiz, "org")
        self.livro.limitar("mes", 5)
        for f in self.filas[1:]:
            projeto = f.escopo[1]
            self.livro.limitar("mes", 2, projeto=projeto)
            self.livro.autorizar((projeto,"grupo","lia"),
                                 Rota("wolf","soma","local","local",1,100,"internos",0), validade=2100000000)

    def exportar(self):
        return custodia.exportar_organizacao(self.filas, self.copia, self.chave)

    def restaurar(self, digest, **extras):
        opcoes = dict(digest=digest, gestores=self.gestores)
        return custodia.restaurar_organizacao(self.copia, self.volta, "org", self.chave, **(opcoes | extras))

    def test_reconstituir(self):
        for f in self.filas[1:]:
            projeto = f.escopo[1]
            self.livro.somar((projeto,"grupo","lia"), "leitura", "um",
                             dispositivo="pc", fonte="v1", valores=[1])
        azul = self.filas[1]
        for papel in ("operador", "auditor", "supervisor"):
            azul.operador("criar", papel, papel, token_urlsafe(24))
        governanca.executar(azul, dict(acao="preparar", versao=0, confirmar=True))
        avaliacao = dict(acao="preparar", versao=0, modo="empresarial", operador="operador",
                         auditor="auditor", supervisor="supervisor", relatorio="a"*64, revisao="b"*40,
                         percentual=40, avaliar_regra=False, metas=dict(disponibilidade_bp=9950,
                         rto_s=300, rpo_s=0, cobertura_bp=10000, tempo_s=100))
        homologacao.executar(azul, avaliacao)
        info = self.exportar()
        digest = info["sha256"]
        self.assertEqual(info["bases"], 6)
        self.assertEqual(self.restaurar(digest)["projetos"], 3)
        self.assertEqual((self.volta / "WOLF-organizacao").read_text(), chave_registro("org"))
        self.assertEqual(len(list(self.volta.glob("consumo-*.sqlite"))), 1)
        livro = Consumo(self.volta, "org")
        self.assertEqual(livro.resumo("mes")["turnos"], 2)
        for projeto in self.gestores:
            f = Fila(self.volta, "org", projeto, existente=True)
            with self.assertRaises(PermissionError):
                f.entrar("gestor", self.senha)
            f.entrar(*self.gestores[projeto])
            self.assertTrue(any(e["acao"] == "custodia_restaurar_org" for e in f.auditoria()))
            if projeto != "administracao":
                self.assertEqual(livro.resumo("mes", projeto=projeto)["turnos"], 1)
                with self.assertRaises(ValueError):
                    livro.somar((projeto,"grupo","lia"), "leitura", "dois", dispositivo="pc",
                                fonte="v1", valores=[1])
            if projeto == "azul":
                self.assertEqual(homologacao.executar(f, dict(acao="estado", evento=1))["estado"], "preparada")
                self.assertEqual(implantacao.executar(f, dict(acao="estado"))["estado"], "suspensa")
                self.assertEqual(governanca.executar(f, dict(acao="estado"))["estado"], "suspenso")
                equipe = {}
                for papel in ("operador", "auditor", "supervisor"):
                    equipe[papel] = "novo-" + papel
                    f.operador("criar", equipe[papel], papel, token_urlsafe(24))
                self.assertEqual(homologacao.executar(f, dict(avaliacao, versao=2, **equipe))["estado"], "preparada")
        with self.assertRaises(ValueError):
            self.restaurar(digest)
        self.assertEqual(livro.resumo("mes")["turnos"], 2)
        self.assertTrue(custodia.excluir_organizacao(self.filas, self.copia, self.chave, digest=digest,
                                                    confirmar=True)["excluida"])

    def test_ensaio_e_prova_exigem_evidencia_distinta(self):
        self.livro.somar(("azul", "grupo", "lia"), "leitura", "um",
                         dispositivo="pc", fonte="v1", valores=[0])
        digest = self.exportar()["sha256"]
        estrutura = set(self.tmp.iterdir())
        with self.assertRaises(ValueError):
            self.restaurar(digest, exigir_outra_estacao=True)
        prova = self.restaurar(digest, ensaio=True)
        self.assertFalse(prova["publicada"])
        self.assertFalse(prova["estacao_distinta_verificada"])
        self.assertEqual((prova["recibos"], prova["limites"], prova["incertas"]), (1, 3, 0))
        self.assertGreater(prova["eventos_auditoria"], 0)
        self.assertGreater(prova["tempo_tecnico_ms"], 0)
        self.assertEqual(set(self.tmp.iterdir()), estrutura)
        with self.assertRaises(ValueError):
            self.restaurar(digest, ensaio=1)
        self.assertFalse(self.volta.exists())

    def test_recusa_perda_de_recibo_e_expiracao_no_fim(self):
        import sqlite3
        from contextlib import closing

        self.livro.somar(("azul", "grupo", "lia"), "leitura", "um",
                         dispositivo="pc", fonte="v1", valores=[0])
        info = self.exportar()
        digest = info["sha256"]
        estrutura = set(self.tmp.iterdir())
        conferir = custodia._conferir_restauracao

        def perder(raiz, obj, gestores):
            with closing(sqlite3.connect(next(raiz.glob("consumo-*.sqlite")))) as db, db:
                self.assertEqual(db.execute("DELETE FROM recibos").rowcount, 1)
            return conferir(raiz, obj, gestores)

        with patch.object(custodia, "_conferir_restauracao", perder), self.assertRaises(ValueError):
            self.restaurar(digest)
        self.assertEqual(set(self.tmp.iterdir()), estrutura)

        def expirar(*args):
            resultado = conferir(*args)
            relogio.return_value = info["validade"]
            return resultado

        agora = custodia.time.time()
        with patch.object(custodia.time, "time", return_value=agora) as relogio, \
                patch.object(custodia, "_conferir_restauracao", expirar), self.assertRaises(ValueError):
            self.restaurar(digest)
        self.assertEqual(set(self.tmp.iterdir()), estrutura)
        self.assertEqual(self.livro.resumo("mes")["turnos"], 1)
        self.assertEqual(self.restaurar(digest)["recibos"], 1)

    def test_falha_de_escrita_descarta_destino(self):
        import errno
        digest = self.exportar()["sha256"]
        gravar = custodia._gravar_novo
        estrutura = set(self.tmp.iterdir())

        def falhar(alvo, dados):
            if alvo.name == "indice.sqlite":
                gravar(alvo, dados[:128])
                raise OSError(errno.ENOSPC, "Espaço insuficiente")
            gravar(alvo, dados)

        with patch.object(custodia, "_gravar_novo", falhar), self.assertRaises(OSError) as erro:
            self.restaurar(digest)
        self.assertEqual(erro.exception.errno, errno.ENOSPC)
        self.assertEqual(set(self.tmp.iterdir()), estrutura)
        self.assertTrue(self.restaurar(digest)["publicada"])

    def test_pendencia_e_autorizacao(self):
        with self.assertRaises(ValueError):
            custodia.exportar_organizacao(self.filas[:2], self.copia, self.chave)
        pedido = (("azul","grupo","lia"), "leitura", "um")
        self.livro.reservar(*pedido, dispositivo="pc", fonte="v1", digest="a"*64,
                            dados="internos", complexidade=1, qualidade=1, teto=1)
        with self.assertRaises(ValueError):
            self.exportar()
        self.livro.despachar(*pedido)
        with self.assertRaises(ValueError):
            self.exportar()
        self.livro.finalizar(*pedido, "incerta")
        self.filas[1].sair()
        with self.assertRaises(PermissionError):
            self.exportar()
        self.assertFalse(self.copia.exists())
        self.filas[1].entrar("gestor", self.senha)
        digest = self.exportar()["sha256"]
        with self.assertRaises(ValueError):
            self.restaurar("0"*64)
        with self.assertRaises(ValueError):
            self.restaurar(digest, gestores={"administracao": self.gestores["administracao"]})
        self.assertFalse(self.volta.exists())
        self.restaurar(digest)
        self.assertEqual(Consumo(self.volta, "org").consultar(*pedido)["estado"], "incerta")

    def test_preserva_liberacao_historica_sem_reativar(self):
        from tests import test_homologacao16
        import sqlite3
        from contextlib import closing

        d = test_homologacao16.HomologacaoTeste()
        self.addCleanup(d.doCleanups)
        d.setUp()
        (d.raiz / "leitura.html").unlink()  # insumo do teste, fora da raiz dedicada
        (d.raiz / "WOLF-organizacao").write_bytes(chave_registro("empresa").encode())
        adm = Fila(d.raiz, "empresa", "administracao", relogio=lambda: d.t)
        adm.proteger("gestor", self.senha)
        gestor, sup = d.usuarios["gestor"], d.usuarios["supervisor"]
        gestor.operador("criar", "segundo", "operador", token_urlsafe(24))
        d.avaliar.update(modo="empresarial", percentual=50)
        d.percorrer()
        d.conferir()
        d.acao("auditor", "auditar", **d.auditar)
        aceite = homologacao.executar(sup, dict(acao="decidir", versao=d.v, decisao="aceitar", confirmar=True))
        d.v = aceite["versao"]
        self.assertTrue(aceite["aceite_registrado"])
        implantacao.executar(sup, dict(acao="liberar", versao=d.v, confirmar=True,
                                        revisao=d.avaliar["revisao"], operadores=["operador"]))
        Consumo(d.raiz, "empresa", relogio=lambda:d.t).limitar("mes", 1)
        antes = implantacao._arquivo(gestor)
        with closing(sqlite3.connect(antes)) as db:
            recibos = db.execute("SELECT * FROM liberacoes").fetchall()
        self.assertEqual(len(recibos), 1)
        info = custodia.exportar_organizacao([adm,gestor], self.copia, self.chave)
        cred = {"administracao": self.gestores["administracao"], "alpha": self.gestores["azul"]}
        custodia.restaurar_organizacao(self.copia, self.volta, "empresa", self.chave,
                                        digest=info["sha256"], gestores=cred)
        f = Fila(self.volta, "empresa", "alpha", existente=True)
        f.entrar(*cred["alpha"])
        self.assertFalse(implantacao.executar(f, dict(acao="estado"))["liberado"])
        with closing(sqlite3.connect(implantacao._arquivo(f))) as db:
            self.assertEqual(db.execute("SELECT * FROM liberacoes").fetchall(), recibos)
