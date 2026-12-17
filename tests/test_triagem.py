"""Contrato dos classificadores de prioridade sobre evidências sintéticas."""

from copy import deepcopy
import sys
import unittest
from unittest.mock import patch

from ensaios.extensoes.triagem import METODOS, OPCOES, _vizinhos, classificar


def _achado(i, motivo):
    return dict(ref=f"r{i:05d}", motivo=motivo)


def _par(i, antes, depois):
    return [f"r{i:05d}", "known", antes, "known", depois]


def _cobertura(i, antes, depois):
    return [f"r{i:05d}", antes, None, depois, None]


class TriagemTest(unittest.TestCase):
    def test_regra_e_quatro_modelos_sem_efeitos_em_lotes_vazios(self):
        self.assertEqual(OPCOES, ("bayes:padrao", "bayes:cauteloso", "vizinhos:k3", "vizinhos:k5"))
        self.assertEqual(METODOS, ("regra:impacto", *OPCOES))
        for escolha in METODOS:
            for etapa in ("integridade", "variacao"):
                self.assertEqual(classificar(escolha, etapa, [], []), [])
            self.assertEqual(classificar(escolha, "integridade", [], [], consulta=[]), [])
            self.assertEqual(classificar(escolha, "variacao", [], [], consulta=[], respostas=[]), [])

    def test_regra_de_impacto_usa_limiar_exato_na_base_e_no_par_inclusive_negativos(self):
        linhas = [_par(1, 10, 3), _par(2, 10, 3.0000000000000004), _par(3, -10, -17),
                  _par(4, -10, -16.999999999999996), _par(5, 3, 300)]
        achados = [_achado(1, "queda"), _achado(2, "queda"), _achado(3, "abaixo_padrao"),
                   _achado(4, "queda"), _achado(5, "alta")]
        opcoes = dict(consulta=[_par(6, 0.1, 0.03), _par(7, 1, 0.30000000000000004)],
                      respostas=[_achado(6, "queda"), _achado(7, "queda")])
        with patch("ensaios.extensoes.triagem._bayes", side_effect=AssertionError), \
                patch("ensaios.extensoes.triagem._vizinhos", side_effect=AssertionError):
            r = classificar("regra:impacto", "variacao", linhas, achados, **opcoes)
        self.assertEqual([s["prioridade"] for s in r], ["alta", "normal", "alta", "normal",
                                                          "normal", "alta", "normal"])

    def test_regra_de_impacto_distingue_falha_atual_e_perda_de_dado_conhecido(self):
        linhas = [_cobertura(1, "known", "fora"), _cobertura(2, "known", "missing"),
                  _cobertura(3, "missing", "failed"), _cobertura(4, "failed", "missing"),
                  _cobertura(5, "missing", "fora"), _cobertura(6, "fora", "known")]
        achados = [_achado(i, m) for i, m in enumerate(
            ("saiu", "ausente", "falhou", "ausente", "saiu", "entrou"), 1)]
        r = classificar("regra:impacto", "integridade", linhas, achados, consulta=[])
        self.assertEqual([s["prioridade"] for s in r], ["alta"] * 3 + ["normal"] * 3)

    def test_bayes_limites_distintos_para_a_mesma_falha_e_qualidades_ocultas(self):
        linhas = [_cobertura(13, "missing", "failed"), _cobertura(8, "known", "missing")]
        achados = [_achado(8, "ausente"), _achado(13, "falhou")]
        for escolha in OPCOES:
            # Para missing → failed os pesos de Bayes têm razão 85/44.
            p = "normal" if escolha == "bayes:cauteloso" else "alta"
            self.assertEqual(classificar(escolha, "integridade", linhas, achados), [
                dict(ref="r00008", prioridade="alta"), dict(ref="r00013", prioridade=p)])

    def test_vizinhos_mudam_voto_com_k_e_nao_usam_ref_como_atributo(self):
        for i in (1, 2468, 10000):
            linhas = [_par(i, 200, 58)]
            achados = [_achado(i, "queda")]
            # Em -71%, os três vizinhos de -72 têm dois votos altos. Os dois
            # vizinhos adicionais de -65 têm ambos prioridade normal.
            for escolha, ordem in (("vizinhos:k3", "alta"), ("vizinhos:k5", "normal")):
                self.assertEqual(classificar(escolha, "variacao", linhas, achados),
                                 [dict(ref=linhas[0][0], prioridade=ordem)])

    def test_empate_no_corte_dos_vizinhos_independe_da_ordem_de_treino(self):
        treino = (("queda", -80, 1, 2), ("queda", -60, 2, 1))
        for k in (3, 5):
            for dados in (treino, treino[::-1]):
                self.assertFalse(_vizinhos(dados, k)(("queda", -70)))

    def test_prioridade_da_base_se_intercala_sem_recalcular_ou_inventar_achados(self):
        linhas = [_par(5, 0, 2), _par(1, 9, 0), _par(2, 5, 5)]
        achados = [_achado(1, "ficou_zero"), _achado(5, "deixou_zero")]
        opcoes = dict(consulta=[_par(4, 5, 5), _par(3, 8, 2)],
                      respostas=[_achado(3, "queda"), _achado(4, "sem_alerta")])
        original = deepcopy((linhas, achados, opcoes))
        with patch("ensaios.extensoes.analistas.analisar", side_effect=AssertionError("reexecução")):
            for escolha in METODOS:
                principal = classificar(escolha, "variacao", linhas, achados)
                r = classificar(escolha, "variacao", linhas, achados, **opcoes)
                self.assertEqual([r[0], r[2]], principal)
                self.assertEqual(principal, [dict(ref="r00001", prioridade="alta"),
                                             dict(ref="r00005", prioridade="normal")])
                prioridade = "normal" if escolha == "bayes:cauteloso" else "alta"
                self.assertEqual(r[1], dict(ref="r00003", prioridade=prioridade))
                self.assertEqual(len(r), 3)
        self.assertEqual(original, (linhas, achados, opcoes))

    def test_extremos_numericos_sinal_e_zero_preservam_sentido(self):
        linhas = [_par(1, 5e-324, sys.float_info.max), _par(2, -5e-324, -sys.float_info.max),
                  _par(3, 2**63 - 1, -(2**63)), _par(4, -9.2, -0.0), _par(5, -0.0, -21)]
        achados = [_achado(i, m) for i, m in enumerate(
            ("alta", "queda", "mudou_sinal", "ficou_zero", "deixou_zero"), 1)]
        for escolha in METODOS:
            saida = classificar(escolha, "variacao", linhas, achados)
            self.assertEqual([r["prioridade"] for r in saida], ["normal", "alta", "alta", "alta", "normal"])

    def test_divergencias_ou_dados_nao_permitidos_sao_recusados(self):
        for escolha in ("bayes", None, [], "BAYES:PADRAO", "vizinhos:k7", "https://invalido"):
            with self.assertRaises(ValueError):
                classificar(escolha, "integridade", [], [])
        for etapa in ([], "supervisor", None):
            with self.assertRaises(ValueError):
                classificar("bayes:padrao", etapa, [], [])
        for linha, motivo in (
                (_par(1, 2, 0), "alta"), (_par(1, 0, 0), "ficou_zero"),
                (_par(1, -4, 5), "alta"), (_par(1, 3, 4), "queda"),
                (_par(1, 3, 4), "sem_alerta"), (_par(1, 3, 4), "saiu"),
                (_par(1, float("nan"), 3), "alta"), (_par(1, 3, float("inf")), "alta"),
                (_par(1, False, 2), "deixou_zero"), (_par(1, 2**63, 2), "queda"),
                (_par(0, 3, 4), "alta"), (_par(10001, 3, 4), "alta"),
                (["SKU-EXEMPLO", "known", 3, "known", 4], "alta"),
                (["r00001", "failed", None, "known", 4], "alta")):
            with self.assertRaises(ValueError):
                classificar("vizinhos:k3", "variacao", [linha], [dict(ref=linha[0], motivo=motivo)])
        for linha, motivo in ((_par(1, 3, 4), "entrou"), (_cobertura(1, "known", "known"), "entrou"),
                              (_cobertura(1, "known", "failed"), "ausente"),
                              (_cobertura(1, "known", "missing"), "falhou")):
            with self.assertRaises(ValueError):
                classificar("bayes:padrao", "integridade", [linha], [_achado(1, motivo)])

    def test_lote_inteiro_recusado_se_houver_duplicata_omissao_ou_chave_extra(self):
        um, dois = _achado(1, "alta"), _achado(2, "queda")
        linhas = [_par(1, 1, 2), _par(2, 4, 1)]
        for achados in (None, [um, um], [dois, um], [dict(um, texto="nao-persistir")], [dict(um, ref=[])],
                        [dict(um, motivo=[])], [_achado(3, "alta")], [um, None]):
            with self.assertRaises(ValueError):
                classificar("vizinhos:k5", "variacao", linhas, achados)
        for consulta, respostas in ((linhas[:1], [um]), (linhas[1:], []), (linhas[1:], [um]),
                                    (linhas[1:], None), (None, []), ([], [dois])):
            with self.assertRaises(ValueError):
                classificar("bayes:padrao", "variacao", linhas[:1], [um],
                            consulta=consulta, respostas=respostas)
        with self.assertRaises(ValueError):
            classificar("bayes:padrao", "integridade", [], [], consulta=[], respostas=[])

    def test_limite_de_dez_mil_e_ausencia_de_estado_entre_despachos(self):
        linhas = [_par(i, 0, 20) for i in range(1, 10001)]
        achados = [_achado(i, "deixou_zero") for i in range(1, 10001)]
        for escolha in METODOS:
            saida = classificar(escolha, "variacao", linhas, achados)
            self.assertEqual(len(saida), 10000)
            self.assertTrue(all(r["prioridade"] == "normal" for r in saida))
            with self.assertRaises(ValueError):
                classificar(escolha, "variacao", linhas, achados, consulta=[_par(1, 2, 0)], respostas=[])
            saida = classificar(escolha, "variacao", [_par(1, 20, 0)], [_achado(1, "ficou_zero")])
            self.assertEqual(saida, [dict(ref="r00001", prioridade="alta")])
