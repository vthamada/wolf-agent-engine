"""Versões fictícias de catálogo, com IDs iguais e mudanças de conteúdo."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from packages.missions.revisao import conferir
from packages.orchestration.comparacao import comparar
from packages.orchestration.fila import Fila


def lote(codigo, *linhas, fonte="nenhuma"):
    return dict(codigo=codigo, escopo=["local", "alpha", codigo, "v1"], fonte=fonte, estado="concluida",
                consolidacoes=1, total=len(linhas), resultados=[
                    dict(item=item, quality=qualidade, value=valor) for item, qualidade, valor in linhas
                ])


class ComparacaoTest(unittest.TestCase):
    def test_mesmos_dez_ids_seis_mudancas(self):
        a = lote("antes", ("i01", "known", 1), ("i02", "known", 4), ("i03", "known", 8),
                 ("i04", "known", 0), ("i05", "known", 5), ("i06", "missing", None),
                 ("i07", "known", 0), ("i08", "known", 5), ("i09", "missing", None), ("i10", "failed", None))
        b = lote("depois", ("i01", "known", 2), ("i02", "known", 3), ("i03", "known", 0),
                 ("i04", "missing", None), ("i05", "failed", None), ("i06", "known", 0),
                 ("i07", "known", 0), ("i08", "known", 5.0), ("i09", "missing", None),
                 ("i10", "failed", None), fonte="permanente")
        b["resultados"].reverse()
        originais = deepcopy((a, b))
        ids_a, ids_b = (tuple(r["item"] for r in s["resultados"]) for s in (a, b))
        self.assertEqual(conferir(ids_a, ids_b), [])
        resultado = comparar(a, b)
        self.assertEqual((resultado["total"], resultado["iguais"]), (10, 4))
        self.assertEqual(resultado["contagens"], dict(entrou=0, saiu=0, ausente=1, falhou=1, recuperado=1,
                                                      ficou_zero=1, aumentou=1, diminuiu=1))
        self.assertEqual(resultado["alteracoes"], [
            dict(item="i01", tipo="aumentou", antes=1, depois=2),
            dict(item="i02", tipo="diminuiu", antes=4, depois=3),
            dict(item="i03", tipo="ficou_zero", antes=8, depois=0),
            dict(item="i04", tipo="ausente", antes=0, depois=None),
            dict(item="i05", tipo="falhou", antes=5, depois=None),
            dict(item="i06", tipo="recuperado", antes=None, depois=0),
        ])
        self.assertEqual((a, b), originais)

    def test_troca_de_qualidade_entre_dois_nulos(self):
        a = lote("a", ("i01", "missing", None), ("i02", "failed", None))
        b = lote("b", ("i01", "failed", None), ("i02", "missing", None))
        self.assertEqual(comparar(a, b)["alteracoes"], [
            dict(item="i01", tipo="falhou", antes=None, depois=None),
            dict(item="i02", tipo="ausente", antes=None, depois=None),
        ])

    def test_variacao_numerica_e_inversao_dos_lotes(self):
        a = lote("a", ("a", "known", -1.5), ("b", "known", 2**53 + 1), ("c", "known", 0))
        b = lote("b", ("a", "known", 0), ("b", "known", 2**53), ("d", "missing", None))
        ida = comparar(a, b)
        self.assertEqual((ida["iguais"], ida["total"]), (0, 4))
        self.assertEqual([x["tipo"] for x in ida["alteracoes"]], ["ficou_zero", "diminuiu", "saiu", "entrou"])
        self.assertEqual([x["tipo"] for x in comparar(b, a)["alteracoes"]],
                         ["diminuiu", "aumentou", "entrou", "saiu"])

    def test_rejeita_fora_do_escopo_nao_aprovados_e_fontes_mistas(self):
        a = lote("a", ("i01", "known", 1))
        b = lote("b", ("i01", "known", 2))
        for mudanca in (dict(escopo=["outra", "alpha", "b", "v1"]), dict(escopo=["local", "beta", "b", "v1"]),
                        dict(estado="aprovacao"), dict(estado="cancelada"), dict(consolidacoes=True),
                        dict(consolidacoes=0), dict(consolidacoes=2)):
            with self.subTest(mudanca=mudanca), self.assertRaises(PermissionError):
                comparar(a, b | mudanca)
        for invalido in (a, b | dict(escopo=[]), b | dict(codigo="x"), b | dict(fonte="arquivo"),
                         b | dict(fonte="outro"), b | dict(escopo=["local", "alpha", "b", "v2"])):
            with self.assertRaises(ValueError):
                comparar(a, invalido)

    def test_rejeita_lotes_incompletos_contraditorios_ou_duplicados(self):
        a = lote("a", ("i01", "known", 1))
        b = lote("b", ("i01", "known", 2))
        linha = b["resultados"][0]
        for invalido in (dict(linha, value=True), dict(linha, value=float("inf")), dict(linha, value=None),
                         dict(linha, quality="missing"), dict(linha, quality="failed", value=0),
                         dict(linha, mensagem="write_item"), dict(linha, item="=1+1")):
            with self.assertRaises(ValueError):
                comparar(a, b | dict(resultados=[invalido]))
        for lista, total in (([], 0), ([linha], 2), ([linha, linha], 2)):
            with self.assertRaises(ValueError):
                comparar(a, b | dict(resultados=lista, total=total))

    def test_duas_listas_no_limite_de_entrada(self):
        a = lote("a", *((f"A{i}", "known", i) for i in range(5000)))
        b = lote("b", *((f"B{i}", "known", i) for i in range(5000)))
        resposta = comparar(a, b)
        self.assertEqual(resposta["total"], 10000)
        self.assertEqual(resposta["contagens"]["saiu"], 5000)
        self.assertEqual(resposta["contagens"]["entrou"], 5000)

    def test_fila_usa_recibos_sem_reler_csv_modelo_ou_conector(self):
        pasta = Path(self.enterContext(TemporaryDirectory()))
        fila = Fila(pasta, "local", "alpha", relogio=lambda: 100)
        for codigo, linhas in (("a", "A;0\nB;3\n"), ("b", "B;3\nC;\n")):
            arquivo = pasta / f"{codigo}.csv"
            arquivo.write_text("item;valor\n" + linhas, encoding="utf-8")
            s = fila.nova(codigo, arquivo=arquivo)
            s = fila.agir(codigo, "autorizar", s["pedido"])
            s = fila.processar(codigo, s["pedido"])
            if codigo == "b":
                with self.assertRaises(PermissionError):
                    fila.comparar("a", "b")
            s = fila.agir(codigo, "aprovar", s["pedido"])
            self.assertEqual((s["leituras"], s["chamadas"]), (2, 0))

        with patch("packages.orchestration.fila.importar", side_effect=AssertionError), \
                patch("wolf_engine.SyntheticConnector.call", side_effect=AssertionError), \
                patch("packages.missions.fluxo.revisar", side_effect=AssertionError):
            resultado = fila.comparar("a", "b")
            self.assertEqual((resultado["iguais"], resultado["total"]), (1, 3))
            self.assertEqual(resultado["alteracoes"], [
                dict(item="A", tipo="saiu", antes=0, depois=None),
                dict(item="C", tipo="entrou", antes=None, depois=None),
            ])
            self.assertEqual(comparar(fila.ver("a"), fila.ver("b")), resultado)
