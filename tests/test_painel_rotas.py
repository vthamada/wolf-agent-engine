"""Regras de exibição e de confirmação de rotas, sem iniciar a janela."""

import unittest
from unittest.mock import Mock

from apps.desktop import mesa


PAR = "antes", "agora"


def pronta():
    perfis = dict(integridade=dict(provedor="hermes", alternativa="local", modelo="cadastro", timeout=15),
                  variacao=dict(provedor="processo", alternativa="acp", modelo="limiar", timeout=20))
    rota = dict(etapa="integridade", de="hermes", para="local", modelo="cadastro", timeout=15)
    return dict(anterior="antes", atual="agora", base="inicio", estado="pronta", rodada=3, pedido="visto",
                equipe="dupla", versao=2, perfis=perfis, saldo=2, teto=2, tentativas=[],
                etapas=dict(integridade="pronta", variacao="pronta"), proximo_provedor="hermes",
                alternativa_disponivel=rota, redirecionamentos=[])


class TestPainelRotas(unittest.TestCase):
    def test_mostra_a_opcao_publicada_apenas_na_etapa_vigente(self):
        s = pronta()
        rota = s["alternativa_disponivel"]
        self.assertEqual(mesa._alternativa(s), rota)
        for proibida in (None, dict(s, equipe=None), dict(s, vigente=False), dict(s, alternativa_disponivel=None),
                         dict(s, proximo_provedor="local"), dict(s, tentativas=[dict(etapa="integridade")])):
            self.assertIsNone(mesa._alternativa(proibida))
        for estado in ("incerta", "preparando", "executando", "bloqueada", "revisao", "concluida", "cancelada"):
            self.assertIsNone(mesa._alternativa(dict(s, estado=estado)))
        for mudanca in (dict(etapa="variacao"), dict(de="acp"), dict(para="processo"),
                        dict(modelo="cobertura"), dict(timeout=60)):
            self.assertIsNone(mesa._alternativa(dict(s, alternativa_disponivel=dict(rota, **mudanca))))

    def test_preparo_de_alternativa_mostra_o_provedor_atual_sem_permitir_troca(self):
        s = pronta()
        s["perfis"]["integridade"].update(provedor="processo", alternativa="hermes")
        s["etapas"]["integridade"] = s["estado"] = "preparando"
        s["tentativas"] = [dict(etapa="integridade", provedor="processo", estado="tempo")]
        self.assertEqual(mesa._rota_etapa(s, "integridade"), ("hermes", "Alternativa após tentativa"))
        self.assertEqual(mesa._rota_etapa(s, "variacao"), ("processo", None))
        self.assertIsNone(mesa._alternativa(s))

    def test_confirmacao_explicita_regra_saldo_prazo_e_efeito(self):
        s = pronta()
        texto = mesa._aviso_rota(s, s["alternativa_disponivel"])
        for trecho in ("antes → agora", "Rodada 3", "dupla v2", "Base inicio", "Integridade", "Cadastro",
                       "15 s", "Hermes ACP → No aplicativo", "WOLF local", "irreversível", "2 de 2",
                       "nem consome tentativa", "bloqueada", "0.18", "cópia"):
            self.assertIn(trecho, texto)

    def test_atuar_somente_no_pedido_e_na_rodada_vistos(self):
        s = pronta()
        fila = Mock(hermes_disponivel=False)
        mesa._operar(fila, PAR, "redirecionar", s, item="integridade")
        fila.analise.assert_called_once_with(*PAR, "redirecionar", pedido="visto", rodada=3, item="integridade")
        for dados in (dict(item=None), dict(item="variacao"), dict(item="integridade", itens=["A"]),
                      dict(item="integridade", perfis=s["perfis"]), dict(item="integridade", equipe={})):
            with self.assertRaises(PermissionError):
                mesa._operar(fila, PAR, "redirecionar", s, **dados)
        fila.analise.assert_called_once()

    def test_sem_canal_nao_redireciona_para_hermes(self):
        s = pronta()
        rota = s["alternativa_disponivel"]
        rota.update(de="local", para="hermes")
        s["perfis"]["integridade"].update(provedor="local", alternativa="hermes")
        s["proximo_provedor"] = "local"
        fila = Mock(hermes_disponivel=False)
        self.assertIn("desativado", mesa._restricao_rota(fila, s, rota))
        with self.assertRaises(PermissionError):
            mesa._operar(fila, PAR, "redirecionar", s, item="integridade")
        fila.analise.assert_not_called()
        fila.hermes_disponivel = True
        self.assertIsNotNone(mesa._restricao_rota(fila, dict(s, base=None), rota))
        self.assertIsNone(mesa._restricao_rota(fila, s, rota))
        mesa._operar(fila, PAR, "redirecionar", s, item="integridade")
        fila.analise.assert_called_once()

    def test_troca_prevista_e_historico_diferem_da_recuperacao_automatica(self):
        s = pronta()
        fila = Mock(hermes_disponivel=False)
        self.assertIn("alternativa", mesa._restricao_passo(fila, s, "passo"))
        s.update(proximo_provedor="local", alternativa_disponivel=None)
        self.assertIsNone(mesa._restricao_passo(fila, s, "passo"))
        s["tentativas"] = [dict(etapa="integridade", provedor="hermes", estado="tempo")]
        self.assertEqual(mesa._rota_etapa(s, "integridade"), ("local", "Alternativa após tentativa"))
        troca = dict(acao="redirecionar", etapa="integridade", de="hermes", para="local")
        s.update(tentativas=[], redirecionamentos=[troca])
        texto = "Supervisão · Hermes ACP → No aplicativo"
        self.assertEqual(mesa._rota_etapa(s, "integridade"), ("local", texto))
        self.assertEqual(mesa._acao_historico(troca), texto)
        self.assertIn("Executor previsto · WOLF local", mesa._aviso_pronta(s))
        self.assertIn("Um passo", mesa._aviso_pronta(s))
        self.assertNotIn("0.13", mesa._aviso_pronta(s))
        s.update(tentativas=[dict(etapa="integridade", provedor="local")], impedimento="sem_alternativa")
        self.assertIn("excedeu o prazo", mesa._motivo_bloqueio(s))
        s["tentativas"].append(dict(etapa="variacao", provedor="processo"))
        self.assertEqual(mesa._motivo_bloqueio(s), mesa._FALHAS["sem_alternativa"])

    def test_pedido_obsoleto_nao_reexecuta_com_a_ultima_versao(self):
        fila = Mock(hermes_disponivel=False)
        fila.analise.side_effect = PermissionError()
        with self.assertRaises(PermissionError):
            mesa._operar(fila, PAR, "redirecionar", pronta(), item="integridade")
        fila.analise.assert_called_once_with(*PAR, "redirecionar", rodada=3, pedido="visto", item="integridade")


if __name__ == "__main__":
    unittest.main()
