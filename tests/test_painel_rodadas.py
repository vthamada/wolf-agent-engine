"""Contrato de leitura do painel sem exigir o Tk no contêiner."""

import unittest

from apps.desktop import painel_rodadas as painel


class TestPainelRodadas(unittest.TestCase):
    def test_selecao_exige_mesmo_par_anterior_aprovada(self):
        c = dict(anterior="a", atual="b", estado="revisao", rodada=5)
        pronta = dict(c, estado="concluida", rodada=2)
        revisoes = [pronta, dict(pronta, anterior="outra"), dict(pronta, atual="c"),
                    dict(pronta, rodada=1, estado="cancelada"), dict(pronta, rodada=6),
                    dict(pronta, rodada=3, estado="pronta"), dict(pronta, rodada=4), c]
        for candidata in (c, dict(c, estado="concluida")):
            self.assertEqual([s["rodada"] for s in painel.referencias(candidata, revisoes)], [4, 2])
        for invalida in (None, dict(c, estado="pronta"), dict(c, estado="cancelada"), pronta):
            self.assertEqual(painel.referencias(invalida, revisoes), [])

    def test_filtros_preservam_ordem_e_distinguem_alta_de_ausencia(self):
        linhas = [dict(divergente=True, alta_ausente=True), dict(divergente=True, alta_ausente=False),
                  dict(divergente=False, alta_ausente=False)]
        for filtro, tamanho in zip(painel._FILTROS, (2, 1, 3)):
            self.assertEqual(painel._filtrar(linhas, filtro), linhas[:tamanho])
        self.assertEqual(len(linhas), 3)

    def test_detalhe_distingue_zero_ausencia_falha_e_base(self):
        a = dict(etapa="variacao", motivo="ficou_zero", base="origem", valor_base=8,
                 prioridade="normal", prioridade_humana="alta")
        l = dict(item="A", antes=None, depois=0, qualidade_antes="missing", qualidade_depois="known",
                 candidata=None, referencia=a, situacao="so_referencia", alta_ausente=True)
        self.assertEqual(painel._linha(l), ("A", "Alta ausente", "Variação · Passou a zero", "Normal / Alta",
                                           "Sem achado", "—"))
        self.assertIn("Base origem com 8", painel._detalhe(l))
        for qualidade, legenda in (("missing", "Ausente"), ("failed", "Falha"), ("fora", "Sem registro")):
            detalhe = painel._detalhe(dict(l, qualidade_antes=qualidade))
            self.assertIn(legenda + " → 0", detalhe)

    def test_inclusao_manual_nao_parece_um_parecer(self):
        a = dict(etapa="supervisor", motivo="recuperado", prioridade_humana="alta")
        self.assertEqual(painel._achado(a), "Manual · Valor recuperado")
        self.assertEqual(painel._prioridades(a), "— / Alta")
        self.assertEqual(painel._prioridades(dict(a, prioridade_humana=None)), "— / —")

    def test_incluir_somente_omissao_elegivel_antes_da_aprovacao(self):
        s = dict(estado="revisao", expirou=False)
        linha = dict(incluivel=True, candidata=None)
        self.assertTrue(painel._pode_incluir(s, linha))
        for r in (None, dict(s, expirou=True), dict(s, estado="concluida")):
            self.assertFalse(painel._pode_incluir(r, linha))
        for l in (None, dict(linha, candidata={}), dict(linha, incluivel=False)):
            self.assertFalse(painel._pode_incluir(s, l))

    def test_consumo_desconhecido_distinto_de_zero_e_provedor_alternativo(self):
        s = dict(equipe=None, manuais=1, automaticos=2, duracao_ms=None, sem_tempo=None, base=None,
                 tentativas=None, provedores={"integridade": "local", "variacao": "local"},
                 perfis={"integridade": dict(provedor="acp", modelo="cadastro"),
                         "variacao": dict(provedor="local", modelo="limiar")})
        antigo = painel._perfil(s)
        self.assertIn(("Tempo medido", "Sem medição"), antigo)
        self.assertIn(("Tentativas", "Sem registro"), antigo)
        novo = painel._perfil(dict(s, equipe="dupla", versao=1, duracao_ms=0, sem_tempo=1,
                                  tentativas=3, teto=3, saldo=0))
        self.assertIn(("Provedor configurado", "ACP simulado"), novo)
        self.assertIn(("Provedor efetivo", "No aplicativo"), novo)
        self.assertIn(("Tempo medido", "0 ms    ·    Sem medição em 1"), novo)
        self.assertIn(("Tentativas", "3 de 3    ·    Saldo 0"), novo)
