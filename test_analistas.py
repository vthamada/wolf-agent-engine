"""Avaliação com rótulos retidos pelo verificador, exclusivamente sobre números fictícios."""

from copy import deepcopy
from random import Random
import unittest

from ensaios.extensoes.analistas import MODELOS, MOTIVOS, ROTULOS, analisar, validar
from ensaios.extensoes.catalogo import propostas


def _caso(habituais, injetadas):
    # Os grupos e rótulos são definidos sem consultar as funções em avaliação.
    casos = [("known", 100, "known", 100 + d, False) for d in habituais * 3]
    casos.extend(("known", 100, "known", 100 + d, True) for d in injetadas)
    casos.extend([
        ("known", 100, "known", 0, True),
        ("known", 0, "known", 100, True),
        ("known", 0, "known", 0, False),
        ("known", 100, "known", -10, True),
        ("known", 100, "missing", None, True),
        ("known", 100, "failed", None, True),
        ("known", 100, "fora", None, True),
        ("fora", None, "known", 100, True),
    ])
    Random(310).shuffle(casos)
    atual, mascaradas, pares, gabarito = [], [], [], set()
    for numero, (qa, a, qb, b, revisar) in enumerate(casos, 1):
        ref = f"r{numero:05d}"
        if revisar:
            gabarito.add(ref)
        if qb != "fora":
            atual.append(dict(item=ref, quality=qb, value=b))
        mascaradas.append([ref, qa, None, qb, None])
        if qa == qb == "known":
            pares.append([ref, qa, a, qb, b])
    return atual, mascaradas, pares, gabarito


def avaliar():
    """Conta acertos por referência. Cada especialista recebe somente sua projeção."""
    cenarios = {
        "estavel": ([-2, -1, 0, 1, 2], [18, -34, 75, -70]),
        "coletivo": ([58, 59, 60, 61, 62], [23, 87, 1, -31]),
        "disperso": ([-40, -20, 0, 20, 40], [27, -29, 70, -75]),
    }
    metricas = {}
    for nome, parametros in cenarios.items():
        atual, mascaradas, pares, gabarito = _caso(*parametros)
        filas = {"triagem": {p["item"] for p in propostas(atual, "qualidade")}}
        for integridade in MODELOS["integridade"]:
            for variacao in MODELOS["variacao"]:
                parecer = analisar("integridade", integridade, mascaradas) + analisar("variacao", variacao, pares)
                filas[integridade + "+" + variacao] = {p["ref"] for p in parecer}
        metricas[nome] = {regra: (len(refs & gabarito), len(refs - gabarito), len(gabarito - refs))
                          for regra, refs in filas.items()}
    return metricas


def _pares(*valores):
    return [[f"r{i:05d}", "known", a, "known", b] for i, (a, b) in enumerate(valores, 1)]


class AnalistasTest(unittest.TestCase):
    def test_escopos_vazios_e_rotulos(self):
        self.assertEqual(set(ROTULOS), set(MOTIVOS["integridade"] + MOTIVOS["variacao"]))
        for etapa, opcoes in MODELOS.items():
            for modelo in opcoes:
                self.assertEqual(analisar(etapa, modelo, []), [])

    def test_integridade_com_valores_ocultos_e_ids_esparsos(self):
        linhas = [
            ["r10000", "fora", None, "known", None],
            ["r00099", "failed", None, "missing", None],
            ["r00001", "missing", None, "fora", None],
            ["r00008", "fora", None, "failed", None],
            ["r00005", "failed", None, "known", None],
        ]
        original = deepcopy(linhas)
        achados = [dict(ref="r00001", motivo="saiu"), dict(ref="r00008", motivo="falhou"),
                   dict(ref="r00099", motivo="ausente")]
        self.assertEqual(analisar("integridade", "cobertura", linhas), achados)
        self.assertEqual(analisar("integridade", "cadastro", linhas), achados + [dict(ref="r10000", motivo="entrou")])
        self.assertEqual(linhas, original)

    def test_caudas_zeros_sinais_e_recuo_por_amostra_curta(self):
        linhas = _pares((0, 0), (-1, 0), (0, -1), (-1, 1), (0.2, 0.3), (-2, -3), (100, 149), (100, 51))
        esperado = [dict(ref="r00002", motivo="ficou_zero"), dict(ref="r00003", motivo="deixou_zero"),
                    dict(ref="r00004", motivo="mudou_sinal"), dict(ref="r00005", motivo="alta"),
                    dict(ref="r00006", motivo="queda")]
        for modelo in MODELOS["variacao"]:
            self.assertEqual(analisar("variacao", modelo, linhas[::-1]), esperado)

    def test_piso_quando_desvio_mediano_e_zero(self):
        linhas = _pares(*([(100, 100)] * 4), (100, 109), (100, 110), (100, 90))
        self.assertEqual(analisar("variacao", "robusto", linhas), [
            dict(ref="r00006", motivo="acima_padrao"), dict(ref="r00007", motivo="abaixo_padrao")])

    def test_desvio_mediano_e_limite_inclusivo(self):
        linhas = _pares((100, 80), (100, 90), (100, 100), (100, 110), (100, 145))
        self.assertEqual(analisar("variacao", "robusto", linhas), [dict(ref="r00005", motivo="acima_padrao")])
        linhas[-1][-1] = 144.99
        self.assertEqual(analisar("variacao", "robusto", linhas), [])

    def test_recusa_entrada_extemporanea_ou_valor_sem_autorizacao(self):
        ok = _pares((1, 2))[0]
        for linhas in ([ok, ok], [ok + ["texto"]], [ok[:4]], [ok] * 10001,
                       [[None, *ok[1:]]], [["r00000", *ok[1:]]], [["r10001", *ok[1:]]],
                       [["sku-1", *ok[1:]]], [["r00001", "missing", None, "known", 1]]):
            with self.assertRaises(ValueError):
                analisar("variacao", "limiar", linhas)
        for valor in (True, 2**63, None, float("inf"), float("nan"), "1"):
            with self.assertRaises(ValueError):
                validar("variacao", "robusto", _pares((1, valor)))
        for linha in (ok, ["r00001", "fora", None, "fora", None], ["r00001", "erro", None, "known", None]):
            with self.assertRaises(ValueError):
                validar("integridade", "cadastro", [linha])
        with self.assertRaises(ValueError):
            analisar("variacao", "cadastro", [])

    def test_avaliacao_sem_fornecer_rotulos_aos_especialistas(self):
        resultados = avaliar()
        for cenario in resultados.values():
            self.assertEqual(cenario["triagem"], (3, 1, 8))
        self.assertEqual(resultados["estavel"]["cadastro+robusto"], (11, 0, 0))
        self.assertEqual(resultados["coletivo"]["cadastro+limiar"], (8, 15, 3))
        self.assertEqual(resultados["coletivo"]["cadastro+robusto"], (10, 0, 1))
        self.assertEqual(resultados["disperso"]["cadastro+robusto"], (7, 0, 4))
        self.assertEqual(resultados["disperso"]["cadastro+limiar"], (9, 0, 2))
