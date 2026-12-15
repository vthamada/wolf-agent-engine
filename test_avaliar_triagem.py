"""Garantias do ensaio de prioridades. Os dados de teste não entram no treino."""

import unittest
from unittest.mock import patch

from ensaios import avaliar_triagem as prova
from ensaios.extensoes import triagem


class AvaliacaoTriagemTest(unittest.TestCase):
    def test_renomear_nao_muda_casos_nem_introduz_rotulos(self):
        ordens = []
        for permutacao in prova.ORDEM:
            casos = prova.preparar(*permutacao)
            ids, integridade, a, variacao, historico, b = casos
            self.assertEqual(len(set(ids.values())), 32)
            self.assertEqual((len(a["achados"]), len(b["achados"]), len(a["pedidos"])), (12, 12, 8))
            self.assertEqual([r[0] for r in historico], a["pedidos"])
            sem = {ids[r["ref"]] for r in b["respostas"] if r["motivo"] == "sem_alerta"}
            self.assertEqual(sem, {31, 32})
            self.assertTrue(all(x is y is None for _, _, x, _, y in integridade))
            self.assertTrue(all(set(r) == {"ref", "motivo"} for r in a["achados"] + b["achados"] + b["respostas"]))
            for linhas, inicio, fonte in ((variacao, 13, prova.PARES), (historico, 25, prova.BASE)):
                for ref, qa, x, qb, y in linhas:
                    self.assertEqual((qa, qb), ("known", "known"))
                    self.assertEqual((x, y), fonte[ids[ref] - inicio])
            ordem, rotulos = prova._classificar((None, None), casos)
            self.assertFalse(rotulos)
            self.assertEqual(set(ordem), set(range(1, 31)))
            ordens.append(tuple(ordem))
        self.assertEqual(len(set(ordens)), 4)
        with self.assertRaises(ValueError):
            prova.preparar(2, 0)

    def test_criterio_inteiro_independente_dos_modelos_e_do_gabarito(self):
        with patch.object(triagem, "classificar", side_effect=AssertionError("classificador")):
            for r in prova.controle():
                self.assertEqual((r["vp"], r["fp"], r["fn"], r["vn"]), (15, 0, 0, 15))
                self.assertEqual((r["criticos_topo"], r["criticos_fora_topo"]), (10, 5))
        with patch.object(prova, "gabarito", side_effect=AssertionError("gabarito")):
            ids, integridade, _, variacao, historico, _ = prova.preparar(*prova.ORDEM[0])
            altas = {ids[ref] for ref in prova._criterio(integridade, variacao, historico)}
        self.assertEqual(altas, prova.gabarito())
        self.assertTrue({15, 19, 23, 26}.issubset(altas))
        self.assertTrue({14, 20, 27, 31, 32}.isdisjoint(altas))

    def test_regra_de_impacto_concorda_item_a_item_com_o_controle(self):
        self.assertIn("regra:impacto", triagem.METODOS)
        self.assertNotIn("regra:impacto", triagem.OPCOES)
        self.assertEqual(prova.controle(conferir_regra=True), prova.controle())
        classificar = triagem.classificar

        def trocar(*args, **kwargs):
            propostas = classificar(*args, **kwargs)
            # Trocar duas classes sem alterar a quantidade de prioridades altas.
            a, b = propostas[0], propostas[2]
            a["prioridade"], b["prioridade"] = b["prioridade"], a["prioridade"]
            return propostas

        with patch.object(triagem, "classificar", side_effect=trocar), \
                self.assertRaisesRegex(ValueError, "divergiu"):
            prova.controle(conferir_regra=True)

    def test_rejeita_duplicacao_omissao_controles_e_classes_extras(self):
        fila = list(range(1, 31))
        for invalida in (fila[:-1], fila[:-1] + [1], fila[:-1] + [31], [True] + fila[1:]):
            with self.assertRaises(ValueError):
                prova.pontuar(invalida, {})
        for rotulos in ({31: "normal"}, {1: "outra"}, {True: "alta"}):
            with self.assertRaises(ValueError):
                prova.pontuar(fila, rotulos)

    def test_rotulo_alto_e_presenca_no_topo_sao_medidas_diferentes(self):
        r = prova.pontuar(list(range(1, 31)), {1: "alta", 15: "normal", 19: "alta"})
        self.assertEqual((r["vp"], r["fp"], r["fn"], r["vn"]), (1, 1, 1, 0))
        self.assertEqual((r["sem_classe"], r["criticos_sem_classe"]), (27, 13))
        # 19 sobe e desloca o caso crítico 10. Os outros oito sem prioridade mantêm a ordem.
        self.assertEqual((r["criticos_topo"], r["criticos_fora_topo"]), (4, 11))

    def test_modelo_nao_pode_ocultar_repetir_ou_adicionar_referencias(self):
        casos = prova.preparar(*prova.ORDEM[0])
        validos = [dict(ref=r["ref"], prioridade="normal") for r in casos[2]["achados"]]
        for invalidos in (validos[:-1], validos[1:] + validos[:1], validos[1:] + validos[-1:],
                          validos[:-1] + [dict(validos[-1], ref="r00032")],
                          [dict(validos[0], extra=True)] + validos[1:]):
            with patch.object(triagem, "classificar", return_value=invalidos), self.assertRaises(ValueError):
                prova._classificar((triagem.OPCOES[0], None), casos)

    def test_modelo_que_depende_da_referencia_e_recusado(self):
        classificar = triagem.classificar

        def enviesado(*args, **kwargs):
            propostas = classificar(*args, **kwargs)
            for r in propostas:
                r["prioridade"] = "alta" if int(r["ref"][1:]) % 2 else "normal"
            return propostas

        with patch.object(triagem, "classificar", side_effect=enviesado), \
                self.assertRaisesRegex(ValueError, "identificador"):
            prova.comparar()

    def test_combinacoes_cobertura_e_quadro_de_erros(self):
        resultados = prova.comparar()
        self.assertEqual(len(resultados), 25)
        self.assertEqual(resultados[0]["topo"], [4, 6, 4, 4])
        self.assertEqual(resultados[0]["media_topo"], 4.5)
        self.assertEqual(len({(r["integridade"], r["variacao"]) for r in resultados}), 25)
        for r in resultados:
            self.assertEqual(r["itens"], 30)
            self.assertEqual(r["sem_classe"], (0 if r["integridade"] else 12) + (0 if r["variacao"] else 18))
            self.assertEqual(r["vp"] + r["fn"] + r["criticos_sem_classe"], 15)
            self.assertEqual(r["vp"] + r["fp"] + r["vn"] + r["fn"] + r["sem_classe"], 30)
            self.assertEqual(r["fp"], len(r["falsos_positivos"]))
            self.assertEqual(r["fn"], len(r["falsos_negativos"]))
            self.assertEqual(r["fora_topo"], [15 - c for c in r["topo"]])
            self.assertEqual(r["ganho_medio"], sum(r["topo"]) / 4 - 4.5)
            self.assertEqual(r["perdas"], sum(c < b for c, b in zip(r["topo"], [4, 6, 4, 4], strict=True)))
