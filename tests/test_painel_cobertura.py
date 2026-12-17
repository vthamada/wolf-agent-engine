"""Contrato de apresentação e seleção da cobertura, sem Tk ou projeto persistente."""

import unittest

from apps.desktop import painel_cobertura as painel


class PainelCoberturaTest(unittest.TestCase):
    def test_consulta_disponivel_desde_a_primeira_rodada_inclusive_historica(self):
        for estado in ("revisao", "concluida"):
            self.assertTrue(painel.disponivel(dict(estado=estado, rodada=1, vigente=False, expirou=True)))
        self.assertFalse(painel.disponivel(None))
        for estado in ("cancelada", "pronta", "incerta", "executando", "bloqueada"):
            self.assertFalse(painel.disponivel(dict(estado=estado)))

    def test_filtros_exclusivos_preservam_a_ordem_do_controlador(self):
        grupos = ("sem_alerta", "anterior", "manual", "automatica")
        linhas = [dict(item=i, situacao=g) for i, g in enumerate((*grupos, "sem_alerta"))]
        filtros = list(painel._FILTROS)
        self.assertEqual(filtros[0], "Sem alerta em nenhuma rodada")
        self.assertEqual(painel._filtrar(linhas, filtros[0]), [linhas[0], linhas[-1]])
        for i in range(1, 4):
            self.assertEqual(painel._filtrar(linhas, filtros[i]), [linhas[i]])
        self.assertEqual(painel._filtrar(linhas, "Todas as mudanças"), linhas)

    def test_lote_exige_selecao_explicita_de_um_a_cem_sem_repetir(self):
        s = dict(estado="revisao", expirou=False)
        linhas = [dict(item=str(i), incluivel=True, situacao="sem_alerta") for i in range(101)]
        linhas[0]["situacao"] = "anterior"
        self.assertEqual(painel._itens(s, linhas[:1]), ["0"])
        self.assertEqual(painel._itens(s, linhas[:100]), [str(i) for i in range(100)])
        for invalida in ([], linhas, [linhas[1]] * 2):
            self.assertEqual(painel._itens(s, invalida), [])

    def test_uma_invalida_impede_a_inclusao_inteira(self):
        s = dict(estado="revisao", expirou=False)
        livre = dict(item="A", incluivel=True, situacao="sem_alerta")
        for estado in (None, dict(s, expirou=True), dict(s, estado="concluida")):
            self.assertEqual(painel._itens(estado, [livre]), [])
        for proibida in (dict(livre, incluivel=False), dict(livre, situacao="manual"),
                         dict(livre, situacao="automatica")):
            self.assertEqual(painel._itens(s, [livre, dict(proibida, item="B")]), [])

    def test_diferenca_indisponivel_nao_vira_zero(self):
        linha = dict(item="A", antes=1.5, depois=0, motivo="ficou_zero", variacao=-1.5, situacao="automatica",
                     qualidade_antes="known", qualidade_depois="known", historico=[])
        self.assertEqual(painel._linha(linha)[2:5], ("1,5", "0", "-1,5"))
        self.assertEqual(painel._linha(dict(linha, variacao=2))[4], "+2")
        self.assertEqual(painel._linha(dict(linha, antes=-1e308, depois=1e308, variacao=None))[4], "—")
        for q, texto in (("missing", "Ausente"), ("failed", "Falha"), ("fora", "Sem registro")):
            l = dict(linha, antes=None, qualidade_antes=q, variacao=None)
            self.assertEqual(painel._linha(l)[2:5], (texto, "0", "—"))

    def test_historico_separa_marca_humana_e_ausencia_sem_inventar_rodadas(self):
        a = dict(rodada=1, equipe="dupla", versao=2, base="inicio", etapa="integridade", motivo="entrou",
                 prioridade="normal", prioridade_humana="alta")
        b = dict(a, rodada=4, equipe=None, versao=None, base=None, etapa="supervisor", prioridade=None,
                 prioridade_humana=None)
        linhas = list(painel._historico(dict(historico=[a, b]), [1, 3, 4]))
        self.assertEqual(linhas[0], (1, "dupla v2", "inicio", "Integridade · Novo identificador com valor",
                                     "Normal / Alta"))
        self.assertEqual(linhas[1], (3, "—", "—", "Sem achado", "—"))
        self.assertEqual(linhas[2], (4, "Perfis individuais", "Sem base", "Manual · Novo item", "— / —"))

    def test_confirmacao_identifica_par_rodada_limites_e_quantidade(self):
        s = dict(anterior="antes", atual="agora", rodada=7)
        texto = painel._mensagem(s, ["A", "B"])
        for trecho in ("antes → agora", "Rodada 7", "A, B", "2 mudanças", "sem prioridade"):
            self.assertIn(trecho, texto)
        grande = painel._mensagem(s, [str(i).zfill(64) for i in range(100)])
        self.assertIn("e mais 96", grande)
        self.assertIn("100 mudanças", grande)
        self.assertLess(len(grande), 500)


if __name__ == "__main__":
    unittest.main()
