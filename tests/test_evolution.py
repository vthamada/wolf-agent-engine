"""Ciclo local de melhoria declarativa com dados e permissões sintéticos."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from packages.evolution.evolution import ErroEvolution, ESCOPO, NIVEIS, classificar, executar


class TestEvolution(TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.s = executar(self.raiz, {"acao": "estado"}, supervisor=True)

    def acao(self, acao, supervisor=True, **campos):
        d = dict(acao=acao, versao=self.s["versao"], **campos)
        self.s = executar(self.raiz, d, supervisor=supervisor)
        return self.s

    def configurar(self, n, auto=False):
        self.acao("configurar", niveis=dict.fromkeys(NIVEIS, n), automatico=auto)

    def test_retencao_e_esquecimento(self):
        with patch("packages.evolution.evolution.time", return_value=1000) as tempo:
            self.configurar(4, True)
            dados = dict(evidencia="amostra-a", diferenca=14, prioridade=True)
            self.acao("feedback", **dados)
            prazo = self.s["expira"]
            self.acao("aprender")
            self.acao("avaliar")
            self.assertEqual(self.s["limiar"], 10)
            tempo.return_value = prazo
            self.s = executar(self.raiz, {"acao":"estado"}, supervisor=True)
            self.assertEqual((self.s["feedbacks"], self.s["limiar"], self.s["automatico"]), (0, 18, False))
            self.assertEqual(self.s["historico"][0]["acao"], "expirar")
            self.acao("feedback", **dados)
            self.configurar(0)
            self.acao("esquecer")
            self.assertEqual(self.s["experiencias"], 0)
            with closing(sqlite3.connect(self.raiz / "evolution.sqlite")) as db:
                self.assertFalse(any(json.loads(v).get("correcoes") for v, in db.execute("SELECT estado FROM evolucao")))

    def test_desativado(self):
        self.assertEqual(self.s["nivel"], 0)
        self.assertEqual(self.s["acoes"], ["configurar"])
        for acao in ["aprender", "avaliar", "reverter", "aprovar", "diagnosticar"]:
            with self.assertRaises(ErroEvolution):
                self.acao(acao)
        self.assertEqual(self.s["versao"], 0)
        self.assertIsNone(classificar(self.raiz, None)["prioridade"])
        self.assertFalse(classificar(self.raiz, 0)["prioridade"])
        self.assertTrue(classificar(self.raiz, -18)["prioridade"])

    def test_observar_e_recomendar(self):
        self.configurar(1)
        self.acao("aprender", False)
        self.assertEqual(self.s["experiencias"], 5)
        self.assertIsNone(self.s["proposta"])
        self.configurar(2)
        self.acao("aprender", False)
        self.assertEqual(self.s["proposta"]["manifesto"]["limiar"], 10)
        for acao in ("avaliar", "aprovar"):
            with self.assertRaises(ErroEvolution):
                self.acao(acao)
        self.acao("rejeitar")
        self.assertEqual(self.s["proposta"]["estado"], "rejeitada")

    def test_aprovacao_humana_necessaria_e_reversao(self):
        self.configurar(3)
        self.acao("aprender", False)
        self.acao("avaliar", False)
        m = self.s["proposta"]["metricas"]
        self.assertEqual((m["antes"], m["depois"], m["regressoes"]), (6, 10, 0))
        self.assertEqual((m["custo_antes"], m["custo_depois"]), (10, 10))
        self.assertFalse(classificar(self.raiz, 11)["prioridade"])
        with self.assertRaises(ErroEvolution):
            self.acao("aprovar", False)
        self.acao("aprovar")
        self.assertTrue(classificar(self.raiz, -11, versao=2)["prioridade"])
        with self.assertRaises(ErroEvolution):
            classificar(self.raiz, -11, versao=1)
        self.acao("monitorar", False)
        self.assertEqual(self.s["monitoramento"]["regressoes"], 0)
        self.acao("reverter")
        self.assertFalse(classificar(self.raiz, 11)["prioridade"])
        with self.assertRaises(ErroEvolution):
            self.acao("aprovar")

    def test_regressao_impede_promocao(self):
        self.configurar(5, True)
        self.acao("aprender", cenario="ruidoso")
        self.acao("avaliar")
        self.assertEqual(self.s["proposta"]["estado"], "reprovada")
        self.assertGreater(self.s["proposta"]["metricas"]["regressoes"], 0)
        with self.assertRaises(ErroEvolution):
            self.acao("aprovar")
        self.acao("diagnosticar")
        self.assertTrue(self.s["diagnostico"])
        self.assertEqual(self.s["ativa"], 1)

    def test_automatico_exige_autorizacao_e_recua_apos_mudanca(self):
        self.configurar(4)
        self.acao("aprender")
        self.acao("avaliar")
        self.assertEqual(self.s["ativa"], 1)
        self.acao("rejeitar")
        self.configurar(4, True)
        self.acao("aprender", False)
        self.acao("avaliar", False)
        self.assertEqual(self.s["ativa"], 3)
        self.assertEqual(self.s["historico"][0]["acao"], "adaptar")
        self.acao("monitorar", cenario="mudanca")
        self.assertEqual(self.s["ativa"], 1)
        self.assertFalse(self.s["automatico"])
        self.assertEqual(self.s["historico"][0]["acao"], "reverter_regressao")

    def test_limites_herdados_e_isolamento(self):
        self.configurar(5, True)
        self.acao("aprender")
        self.acao("avaliar")
        outro = ("local", "outro", "conselho", "analista")
        e = executar(self.raiz, dict(acao="estado"), escopo=outro)
        self.assertEqual(e["niveis"]["organizacao"], 5)
        self.assertEqual((e["nivel"], e["experiencias"], e["historico"]), (0, 0, []))
        self.assertFalse(classificar(self.raiz, 11, escopo=outro)["prioridade"])
        outra = ("externa", *ESCOPO[1:])
        self.assertEqual(executar(self.raiz, dict(acao="estado"), escopo=outra)["versao"], 0)
        limites = dict(organizacao=1, projeto=5, grupo=5, agente=5)
        executar(self.raiz, dict(acao="configurar", versao=e["versao"], niveis=limites, automatico=False),
                 supervisor=True, escopo=outro)
        with self.assertRaises(ErroEvolution):
            self.acao("diagnosticar")
        e = executar(self.raiz, {"acao": "estado"})
        self.assertEqual(e["nivel"], 1)
        self.assertFalse(e["automatico"])
        self.assertNotIn("diagnosticar", e["acoes"])
        executar(self.raiz, dict(acao="configurar", versao=e["versao"],
                                 niveis=dict.fromkeys(NIVEIS, 5), automatico=False),
                 supervisor=True, escopo=outro)
        e = executar(self.raiz, {"acao": "estado"})
        self.assertEqual(e["nivel"], 5)
        self.assertFalse(e["automatico"])

    def test_dados_indevidos_ou_ampliacao_de_permissoes(self):
        for n in [True, 6, -1, 0.5]:
            with self.assertRaises(ErroEvolution):
                self.configurar(n)
        with self.assertRaises(ErroEvolution):
            self.configurar(3, True)
        with self.assertRaises(ErroEvolution):
            self.acao("configurar", False, niveis=dict.fromkeys(NIVEIS, 5), automatico=True)
        self.configurar(5, True)
        for k in ["orcamento", "comando", "permissoes", "escopo", "supervisor", "ferramentas", "codigo"]:
            with self.assertRaises(ErroEvolution):
                executar(self.raiz, {"acao": "aprender", "versao": self.s["versao"], k: "controle"})
        self.assertEqual(len(self.s["historico"]), 1)

    def test_feedback_isolado_corrigivel_e_sem_ativacao_fora_do_permitido(self):
        self.configurar(4, True)
        dados = dict(evidencia="amostra-x", diferenca=10, prioridade=False)
        with self.assertRaises(ErroEvolution):
            self.acao("feedback", False, **dados)
        self.acao("aprender")
        self.acao("feedback", **dados)
        self.assertEqual(self.s["proposta"]["estado"], "desatualizada")
        with self.assertRaises(ErroEvolution):
            self.acao("avaliar")
        anterior = self.s
        self.acao("feedback", **dados)
        self.assertEqual(anterior, self.s)
        with self.assertRaises(ErroEvolution):
            self.acao("feedback", **dict(dados, diferenca=20))
        self.acao("feedback", evidencia="amostra-y", diferenca=11, prioridade=True)
        self.acao("aprender")
        self.acao("avaliar")
        self.assertEqual(self.s["proposta"]["manifesto"]["limiar"], 11)
        self.assertEqual(self.s["proposta"]["estado"], "avaliada")
        self.assertEqual(self.s["ativa"], 1)
        self.acao("feedback", **dict(dados, prioridade=True))
        self.assertEqual(self.s["feedbacks"], 2)
        self.assertNotIn("amostra-x", json.dumps(self.s))
        self.assertNotIn(b"amostra-x", (self.raiz / "evolution.sqlite").read_bytes())

    def test_concorrencia(self):
        self.configurar(3)
        d = dict(acao="aprender", versao=self.s["versao"])
        def tentar(_):
            try:
                executar(self.raiz, d)
            except ErroEvolution:
                return False
            return True
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(tentar, range(2))), 1)
        self.assertEqual(len(executar(self.raiz, {"acao": "estado"})["historico"]), 2)

    def test_alteracao_do_registro(self):
        self.configurar(3)
        self.acao("aprender")
        with closing(sqlite3.connect(self.raiz / "evolution.sqlite")) as db, db:
            db.execute("UPDATE evolucao SET estado='{}'")
        with self.assertRaises(ErroEvolution):
            self.acao("avaliar")
