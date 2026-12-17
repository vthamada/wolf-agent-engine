"""Promoção por organização de uma regra do Evolution, sem cópia de bancos."""
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from unittest import TestCase

from packages.memory import conhecimento
from packages.providers.consumo import Consumo, Rota
from packages.enterprise.empresa import Empresa
from packages.evolution.evolution import ErroEvolution, classificar


class PromocaoTeste(TestCase):
    def test_duas_ondas_e_retorno_sem_perda(self):
        raiz = Path(self.enterContext(TemporaryDirectory()))
        escopo = ("alpha", "equipe", "analista")
        rota = Rota("wolf", "soma", "local", "local", 1, 100, "internos", 0)
        contas = {"lia": "operador", "atlas": "auditor", "iris": "supervisor"}
        senhas = {}
        recibos = {}
        memorias = {}
        pastas = {}

        def livro(org):
            return Consumo(raiz, org, relogio=lambda: 1704067200)

        def notas(org, acao="estado", **campos):
            quem = conhecimento.Identidade(org, *escopo, True, "canal")
            r = conhecimento.executar(pastas[org], dict(acao=acao, **campos), identidade=quem)
            return r["itens"]

        def agir(org, usuario, acao="estado", **campos):
            sessao = Empresa(raiz, org, "alpha")
            sessao.fila.entrar(usuario, senhas[org, usuario])
            return sessao.executar("evolution", dict(acao=acao, **campos))

        def verificar(org, versao):
            resultado = classificar(pastas[org], 11, escopo=(org, *escopo), versao=versao)
            self.assertEqual(resultado["prioridade"], versao == 2)
            self.assertEqual(notas(org), memorias[org])
            c = livro(org)
            for chave, recibo in recibos[org].items():
                self.assertEqual(c.consultar(escopo, "lote", chave), recibo)
            self.assertEqual(c.resumo("dia")["turnos"], len(recibos[org]))

        def registrar(org, chave, numero):
            memorias[org] = notas(org, "registrar", tipo="grupo", texto=org + " " + chave,
                                  fonte="Prova", dias=1)
            c = livro(org)
            self.assertEqual(c.somar(escopo, "lote", chave, dispositivo="pc", fonte=chave,
                                     valores=[numero, 1]), numero + 1)
            recibos[org][chave] = c.consultar(escopo, "lote", chave)
            self.assertEqual(recibos[org][chave]["estado"], "confirmada")

        for i, org in enumerate(("piloto", "segunda")):
            gestor = Empresa(raiz, org, "alpha", criar=True)
            gestor.fila.proteger("gestor", token_urlsafe(20))
            pastas[org] = gestor.fila.pasta
            for usuario, papel in contas.items():
                senhas[org, usuario] = token_urlsafe(20)
                gestor.fila.operador("criar", usuario, papel, senhas[org, usuario])
            livro(org).limitar("dia", 2)
            livro(org).autorizar(escopo, rota, validade=1704153600, ttl=60)
            recibos[org] = {}
            registrar(org, "antes", i)
            r = agir(org, "iris")
            r = agir(org, "iris", "configurar", versao=r["versao"],
                     niveis=dict.fromkeys(r["niveis"], 3), automatico=False)
            r = agir(org, "lia", "aprender", versao=r["versao"])
            r = agir(org, "atlas", "avaliar", versao=r["versao"])
            self.assertEqual(r["proposta"]["metricas"]["regressoes"], 0)
            verificar(org, 1)

        for i, org in enumerate(("piloto", "segunda")):
            v = agir(org, "iris")["versao"]
            r = agir(org, "iris", "aprovar", versao=v)
            with self.assertRaises(ErroEvolution):
                agir(org, "iris", "aprovar", versao=v)
            verificar(org, 2)
            registrar(org, "durante", i + 10)
            self.assertEqual(len(memorias[org]), 2)
            if not i:
                verificar("segunda", 1)
            r = agir(org, "atlas", "monitorar", versao=r["versao"])
            self.assertEqual(r["monitoramento"]["regressoes"], 0)

        for org in ("segunda", "piloto"):
            v = agir(org, "iris")["versao"]
            r = agir(org, "iris", "reverter", versao=v)
            self.assertEqual(r["historico"][0]["acao"], "reverter")
            self.assertGreater(r["experiencias"], 0)
            verificar(org, 1)
            if org == "segunda":
                verificar("piloto", 2)
        verificar("segunda", 1)
