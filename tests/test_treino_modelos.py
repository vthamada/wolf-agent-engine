"""Treino local a partir de prioridades humanas sintéticas em relatórios separados."""

from copy import deepcopy
import json
import sys
import unittest
from unittest.mock import patch

from ensaios.extensoes.analistas import analisar
from ensaios.extensoes import triagem as t


def pares(inicio, valores):
    return [[f"r{i:05d}", "known", a, "known", b] for i, (a, b) in enumerate(valores, inicio)]


def cobertura(inicio, qualidades):
    return [[f"r{i:05d}", a, None, b, None] for i, (a, b) in enumerate(qualidades, inicio)]


def carga():
    """Dois períodos com medianas opostas e todos os percentuais discretos do robusto."""
    faixas = [(100, 100 + i) if i != -100 else (-100, -200)
              for i in range(-100, 101) if abs(i) >= 10]
    bordas = [(1, 0), (0, -1), (-1, 1), (-1, 0), (0, 1), (1, -1)]
    # 2.628 pares no centro. Os outros 2.372 resultam em achados por período.
    linhas = pares(1, [(-100, -300)] * 2628 + faixas * 13 + bordas)
    consulta = pares(5001, [(100, 300)] * 2628 + faixas * 13 + bordas)
    entrega = analisar("variacao", "robusto", linhas, consulta=consulta)
    return linhas, entrega["achados"], dict(consulta=consulta, respostas=entrega["respostas"])


class TreinoModelosTest(unittest.TestCase):
    def test_integridade_agrega_divergencias_sem_ids_ou_rotulos_de_outras_etapas(self):
        linhas = cobertura(1, [("known", "missing"), ("known", "failed"), ("known", "missing"),
                               ("fora", "known"), ("missing", "missing"), ("known", "known")])
        entrega = analisar("integridade", "cadastro", linhas, consulta=[])
        altas = {"r00001", "r00002", "r00006", "r10000"}
        original = deepcopy((linhas, entrega, altas))
        treino = t.exemplos("integridade", linhas, entrega["achados"], altas, consulta=[])
        self.assertEqual(treino, [["ausente", "known", 1, 1], ["ausente", "missing", 0, 1],
                                  ["entrou", "fora", 0, 1], ["falhou", "known", 1, 0]])
        self.assertEqual(t.validar_treino("integridade", treino), dict(altas=2, normais=3))
        self.assertEqual(treino, t.exemplos("integridade", linhas[::-1], entrega["achados"], altas))
        self.assertEqual(original, (linhas, entrega, altas))

    def test_variacao_agrega_base_sem_contar_sem_alerta_ou_reter_numeros_brutos(self):
        linhas = pares(10, [(12340, 3085), (0, -913), (9, 0), (-8, 7), (-8, -14), (2, 6)])
        consulta = pares(1, [(100, 25), (9, 10), (-17, -9)])
        entrega = analisar("variacao", "limiar", linhas, consulta=consulta)
        original = deepcopy((linhas, consulta, entrega))
        treino = t.exemplos("variacao", linhas, entrega["achados"], {"r00001", "r00002", "r00015"},
                            consulta=consulta, respostas=entrega["respostas"])
        self.assertEqual(treino, [["alta", 100, 1, 0], ["deixou_zero", "negativo", 0, 1],
                                  ["ficou_zero", "positivo", 0, 1], ["mudou_sinal", "positivo", 0, 1],
                                  ["queda", -75, 1, 2]])
        self.assertEqual(t.validar_treino("variacao", json.loads(json.dumps(treino))), dict(altas=2, normais=5))
        self.assertEqual(original, (linhas, consulta, entrega))

    def test_robusto_aceita_sinais_contrarios_ao_sentido_do_desvio(self):
        treino = []
        for a, b in ((70, 90), (130, 110)):
            linhas = pares(1, [(100, a)] * 4 + [(100, b)])
            alertas = analisar("variacao", "robusto", linhas)
            treino.extend(t.exemplos("variacao", linhas, alertas, {"r00005"}))
        self.assertEqual(treino, [["acima_padrao", -10, 1, 0], ["abaixo_padrao", 10, 1, 0]])
        self.assertEqual(t.validar_treino("variacao", sorted(treino)), dict(altas=2, normais=0))

    def test_limiar_com_negativos_limites_decimais_e_extremos_numericos_reais(self):
        linhas = pares(1, [(-10, -5), (-10, -15), (10, 15), (10, 5), (-10, -14.999999999999998),
                           (10, 14.999999999999998), (0.1, 0.05), (-0.1, -0.05), (0, 0),
                           (5e-324, sys.float_info.max), (-5e-324, -sys.float_info.max),
                           (-(2**63), 2**63 - 1), (-1, -0.0), (-0.0, -1)])
        alertas = analisar("variacao", "limiar", linhas)
        treino = t.exemplos("variacao", linhas, alertas, {"r00001", "r00002", "r00005", "r00006"})
        self.assertEqual(treino, [["alta", 50, 1, 2], ["alta", 100, 0, 1], ["deixou_zero", "negativo", 0, 1],
                                  ["ficou_zero", "negativo", 0, 1], ["mudou_sinal", "positivo", 0, 1],
                                  ["queda", -100, 0, 1], ["queda", -50, 1, 2]])

    def test_seis_direcoes_distintas_no_projeto_sem_mudar_classificadores_distribuidos(self):
        padrao = [(1, 0), (-1, 0), (0, 1), (0, -1), (-1, 1), (1, -1)]
        origem = pares(1, padrao * 5)
        alertas = analisar("variacao", "limiar", origem)
        treino = t.exemplos("variacao", origem, alertas, {x[0] for x in origem[::2]})
        self.assertEqual(treino, [[motivo, sinal, a, n]
                                  for motivo in ("deixou_zero", "ficou_zero", "mudou_sinal")
                                  for sinal, a, n in (("negativo", 0, 5), ("positivo", 5, 0))])
        linhas = pares(41, [(x * 10, y * 15) for x, y in padrao[:4]])
        base = pares(45, [(-9, 4), (2, -7)])
        entrega = analisar("variacao", "limiar", linhas, consulta=base)
        for escolha in t.OPCOES:
            for dados in (None, treino):
                resultado = t.classificar(escolha, "variacao", linhas, entrega["achados"],
                                           consulta=base, respostas=entrega["respostas"], treino=dados)
                prioridades = [r["prioridade"] for r in resultado]
                if dados is None:
                    self.assertEqual(prioridades[::2], prioridades[1::2])
                else:
                    self.assertEqual(prioridades, ["alta", "normal"] * 3)

    def test_quatro_transicoes_da_integridade_cobrem_todos_os_grupos_validos(self):
        estados = ("known", "missing", "failed", "fora")
        linhas = cobertura(1, [(a, b) for a in estados for b in estados if (a, b) != ("fora", "fora")])
        treino = t.exemplos("integridade", linhas, analisar("integridade", "cadastro", linhas), set())
        self.assertEqual(len(treino), 12)
        self.assertEqual(t.validar_treino("integridade", treino), dict(altas=0, normais=12))

    def test_recusa_referencias_invalidas_omissoes_repeticoes_e_dados_extras(self):
        linhas = pares(1, [(4, 2)])
        achados = analisar("variacao", "limiar", linhas)
        for altas in (None, [], ["r00001"], {None}, {True}, {"r00000"}, {"r10001"}, {"r００００１"}, {"item"}):
            with self.subTest(altas=altas), self.assertRaises(ValueError):
                t.exemplos("variacao", linhas, achados, altas)
        for consulta, respostas in ((None, []), (linhas, achados), (pares(2, [(6, 3)]), []),
                                    (pares(2, [(6, 3)]), achados), ([], None)):
            with self.assertRaises(ValueError):
                t.exemplos("variacao", linhas, achados, set(), consulta=consulta, respostas=respostas)
        for lote in ([dict(achados[0], prioridade="alta")], [dict(ref="r00001", motivo="alta")], achados * 2):
            with self.assertRaises(ValueError):
                t.exemplos("variacao", linhas, lote, set())
        with self.assertRaises(ValueError):
            t.exemplos("variacao", pares(1, [(100, 99)]), achados, set())

    def test_validacao_exige_listas_json_canonicas_e_contagens_inteiras(self):
        a, b = ["alta", 50, 1, 0], ["queda", -55, 1, 2]
        for invalido in (None, {}, (a,), [None], [tuple(a)], [a[:3]], [a + [0]], [a, a],
                         [b, a], [a, ["alta", 50, 2, 1]], [["queda", -54, 1, 1], b],
                         [["alta", 50, 0, 0]], [["alta", 50, -1, 2]], [["alta", 50, 1, True]],
                         [["alta", 50, False, 2]], [["alta", 50, 1.0, 0]], [["alta", 50, 1, "1"]],
                         [[[], 50, 1, 2]], [["alta", 50, 10000, 1]], [a, ["queda", -55, 9999, 1]]):
            with self.subTest(invalido=invalido), self.assertRaises(ValueError):
                t.validar_treino("variacao", invalido)
        for etapa in (None, "supervisor", []):
            with self.assertRaises(ValueError):
                t.validar_treino(etapa, [])
        self.assertEqual(t.validar_treino("variacao", [a, b]), dict(altas=2, normais=2))

    def test_validacao_recusa_atributos_impossiveis_ou_de_outro_especialista(self):
        for motivo, atributo in (("saiu", "fora"), ("entrou", "known"), ("falhou", None),
                                 ("ausente", "desconhecido"), ("alta", 50), ("sem_alerta", "failed")):
            with self.assertRaises(ValueError):
                t.validar_treino("integridade", [[motivo, atributo, 1, 2]])
        for motivo, atributo in (("saiu", "known"), ("ficou_zero", 0), ("deixou_zero", False),
                                 ("mudou_sinal", None), ("ficou_zero", "neutro"), ("queda", "negativo"),
                                 ("mudou_sinal", -100), ("queda", -49), ("alta", 49), ("queda", 100),
                                 ("alta", -90), ("alta", 101), ("queda", -101), ("alta", 50.0),
                                 ("alta", None), ("abaixo_padrao", 9), ("acima_padrao", -9),
                                 ("sem_alerta", None), ("alta", True), ("queda", float("nan"))):
            with self.subTest(motivo=motivo, atributo=atributo), self.assertRaises(ValueError):
                t.validar_treino("variacao", [[motivo, atributo, 1, 2]])

    def test_treino_vazio_ou_classe_unica_nao_recorre_ao_padrao(self):
        for altas, normais in ((0, 0), (6, 0), (0, 7)):
            treino = [["mudou_sinal", "negativo", altas, normais]] if altas + normais else []
            self.assertEqual(t.validar_treino("variacao", treino), dict(altas=altas, normais=normais))
            for metodo in t.OPCOES:
                with self.assertRaises(ValueError):
                    t.classificar(metodo, "variacao", [], [], treino=treino)
        for metodo in ("regra:impacto", "vizinhos:k2", "bayes", None, []):
            with self.assertRaises(ValueError):
                t.validar_escolha("variacao", [["mudou_sinal", "positivo", 3, 3]], metodo)
        with self.assertRaises(ValueError):
            t.classificar("regra:impacto", "variacao", [], [], treino=[["mudou_sinal", "positivo", 3, 3]])

    def test_vizinhos_exigem_k_observacoes_independentemente_do_numero_de_grupos(self):
        for metodo, minimo in (("bayes:padrao", 2), ("bayes:cauteloso", 2), ("vizinhos:k3", 3), ("vizinhos:k5", 5)):
            treino = [["entrou", "fora", 1, minimo - 1]]
            self.assertEqual(t.validar_escolha("integridade", treino, metodo), dict(altas=1, normais=minimo - 1))
            treino[0][3] -= 1
            with self.assertRaises(ValueError):
                t.validar_escolha("integridade", treino, metodo)

    def test_troca_de_treino_entre_chamadas_nao_contamina_padroes_ou_proximo_despacho(self):
        linhas = pares(19, [(2, 0)])
        achados = analisar("variacao", "limiar", linhas)
        for metodo in t.OPCOES:
            for voto, treino in (("alta", None), ("normal", [["ficou_zero", "positivo", 1, 8]]),
                                 ("alta", [["ficou_zero", "positivo", 8, 1]]), ("alta", None)):
                original = deepcopy(treino)
                self.assertEqual(t.classificar(metodo, "variacao", linhas, achados, treino=treino),
                                 [dict(ref="r00019", prioridade=voto)])
                self.assertEqual(original, treino)

    def test_previsao_em_novo_lote_com_politica_sintetica_de_aumentos(self):
        # O avaliador prioriza altas, ao contrário da regra de impacto. IDs e
        # valores de previsão são separados do treino, incluindo a referência histórica.
        linhas = pares(1, [(10, 18), (16, 29), (25, 46), (50, 93), (100, 187),
                           (10, 2), (16, 3), (25, 4), (50, 7), (100, 13)])
        treino = t.exemplos("variacao", linhas, analisar("variacao", "limiar", linhas),
                            {f"r{i:05d}" for i in range(1, 6)})
        teste = pares(51, [(200, 34), (200, 370), (200, 24), (200, 376)])
        consulta = pares(55, [(400, 728), (400, 72), (400, 401)])
        entrega = analisar("variacao", "limiar", teste, consulta=consulta)
        resultado = ["normal", "alta", "normal", "alta", "alta", "normal"]

        def prever(metodo, treino=None):
            saida = t.classificar(metodo, "variacao", teste, entrega["achados"], treino=treino,
                                  consulta=consulta, respostas=entrega["respostas"])
            self.assertEqual([x["ref"] for x in saida], [f"r{i:05d}" for i in range(51, 57)])
            return [x["prioridade"] for x in saida]

        self.assertTrue(all(a != b for a, b in zip(prever("regra:impacto"), resultado, strict=True)))
        for metodo in t.OPCOES:
            self.assertEqual(prever(metodo, treino), resultado)

    def test_dez_mil_observacoes_sem_expandir_grupos_no_modelo(self):
        linhas = cobertura(1, [("known", "missing")] * 10000)
        achados = analisar("integridade", "cobertura", linhas)
        treino = t.exemplos("integridade", linhas, achados, {"r00001"})
        self.assertEqual(treino, [["ausente", "known", 1, 9999]])
        with patch.object(t, "_vizinhos", wraps=t._vizinhos) as modelo:
            resultado = t.classificar("vizinhos:k5", "integridade", linhas, achados, treino=treino)
            modelo.assert_called_once_with(treino, 5)
        self.assertEqual(len(resultado), 10000)
        self.assertTrue(all(r["prioridade"] == "normal" for r in resultado))

    def test_lote_e_consulta_com_todas_as_faixas_do_robusto_reusam_calculo_por_grupo(self):
        linhas, achados, opcoes = carga()
        self.assertEqual(len(linhas) + len(opcoes["consulta"]), 10000)
        treino = t.exemplos("variacao", linhas, achados, {"r10000"}, **opcoes)
        self.assertEqual(len(treino), 370)
        self.assertEqual(t.validar_treino("variacao", treino), dict(altas=1, normais=4743))
        # Conta chamadas, sem impor tempos de máquina como critério de aprovação.
        calcular = t._vizinhos(treino, 5)
        consultas = []

        def contar(atributos):
            consultas.append(atributos)
            return calcular(atributos)

        with patch.object(t, "_vizinhos", return_value=contar):
            resultado = t.classificar("vizinhos:k5", "variacao", linhas, achados, treino=treino, **opcoes)
        self.assertEqual(len(resultado), 4744)
        self.assertEqual(len(consultas), 370)
        self.assertEqual(set(consultas), {(g[0], g[1]) for g in treino})
