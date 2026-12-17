"""Prova local dos perfis de revisão nas trilhas 003 e 005."""

import json
from pathlib import Path
import unittest
from unittest.mock import patch

from packages.missions.revisao import conferir, revisar


def _ids():
    fixture = Path(__file__).parents[1] / "fixtures" / "estudo-001.json"
    dados = json.loads(fixture.read_text(encoding="utf-8"))
    if dados["synthetic"] is not True:
        raise ValueError("fonte não sintética")
    return tuple(row["id"] for row in dados["project_a"]["items"])


IDS = _ids()
ROTAS = (("direto", "eventos"), ("eventos", "direto"))


def medir():
    """Três rodadas alternando a ordem, sem incluir a leitura da fixture."""
    from time import perf_counter_ns

    perfis = [None, "direto", "eventos"]
    dados = [tuple(i for pos, i in enumerate(IDS) if mascara & (1 << pos))
             for mascara in range(1 << len(IDS))]
    for rodada in range(3):
        for nome in perfis[rodada:] + perfis[:rodada]:
            chamadas = omitidos = 0
            inicio = perf_counter_ns()
            for recebidos in dados:
                if nome is None:
                    omitidos += len(conferir(IDS, recebidos))
                else:
                    resultado = revisar(IDS, recebidos, provedor=nome)
                    if resultado["estado"] != "ok":
                        raise RuntimeError("revisão inconclusiva")
                    chamadas += resultado["chamadas"]
                    omitidos += len(resultado["omitidos"])
            ms = (perf_counter_ns() - inicio) / 1e6
            print(rodada + 1, nome or "local", chamadas, omitidos, round(ms, 3))


class TestRevisao(unittest.TestCase):
    def test_todas_as_combinacoes_de_cobertura(self):
        self.assertEqual(len(IDS), 10)
        for mascara in range(1 << len(IDS)):
            omitidos = [item for pos, item in enumerate(IDS) if mascara & (1 << pos)]
            recebidos = tuple(i for i in reversed(IDS) if i not in omitidos)
            self.assertEqual(conferir(IDS, recebidos), omitidos)
            for origem, outra in ROTAS:
                saida = revisar(IDS, recebidos, provedor=origem, alternativa=outra)
                self.assertEqual(saida, dict(
                    estado="ok", omitidos=omitidos, chamadas=1, provedor=origem,
                    tentativas=[dict(numero=1, provedor=origem, desfecho="ok")],
                ))

    def test_rejeita_duplicata_extra_e_conteudo_livre_sem_despacho(self):
        for esperados, recebidos in (
            (IDS, IDS + ("i01",)), (IDS + ("i01",), IDS), (IDS, ("i11",)),
            (IDS, ("texto externo",)), (("i０１",), ()), (IDS, ({"item": "i01"},)),
        ):
            with self.assertRaises(ValueError):
                conferir(esperados, recebidos)
            saida = revisar(esperados, recebidos, provedor="direto", alternativa="eventos")
            self.assertEqual(saida, dict(estado="revisao", omitidos=[], chamadas=0,
                                         provedor="direto", tentativas=[]))

    def test_troca_autorizada_sem_reiniciar_orcamento(self):
        for origem, outra in ROTAS:
            for falha in ("quota", "timeout", "tardia"):
                saida = revisar(IDS, IDS[1:], provedor=origem, alternativa=outra, falha=falha, limite=5)
                primeiro = "tardia_descartada" if falha == "tardia" else falha
                self.assertEqual(saida, dict(
                    estado="ok", omitidos=["i01"], chamadas=2, provedor=outra,
                    tentativas=[dict(numero=1, provedor=origem, desfecho=primeiro),
                                dict(numero=2, provedor=outra, desfecho="ok")],
                ))

    def test_sem_alternativa_ou_sem_saldo(self):
        for origem, outra in ROTAS:
            for falha in ("quota", "timeout", "tardia"):
                for limite, alternativa in ((0, outra), (1, outra), (2, None)):
                    saida = revisar(IDS, IDS[1:], provedor=origem, alternativa=alternativa,
                                    falha=falha, limite=limite)
                    self.assertEqual(saida["estado"], "revisao")
                    self.assertEqual(saida["omitidos"], [])
                    self.assertEqual(saida["provedor"], origem)
                    self.assertEqual(saida["chamadas"], min(1, limite))
                    self.assertEqual(len(saida["tentativas"]), saida["chamadas"])

    def test_resposta_invalida_ou_erro_terminal_descarta_progresso(self):
        for origem, outra in ROTAS:
            saida = revisar(IDS, IDS[2:], provedor=origem, alternativa=outra, falha="invalida")
            self.assertEqual(saida["estado"], "revisao")
            self.assertEqual(saida["omitidos"], [])
            self.assertEqual(saida["chamadas"], 1)
            self.assertEqual(saida["tentativas"][0]["desfecho"], "invalida")

    def test_nao_aceita_omissao_inventada_nem_campo_extra(self):
        for resposta in ({"omitidos": ["i02"]}, {"omitidos": ["i01"], "pedido": "texto externo"}):
            with patch("packages.missions.revisao._simular", return_value=resposta):
                saida = revisar(IDS, IDS[1:], provedor="direto", alternativa="eventos")
            self.assertEqual(saida["estado"], "revisao")
            self.assertEqual(saida["chamadas"], 1)
            self.assertNotIn("texto externo", str(saida))

    def test_resposta_antiga_valida_nao_substitui_falha_da_vigente(self):
        with patch("packages.missions.revisao._simular", side_effect=[{"omitidos": ["i01"]}, None]):
            saida = revisar(IDS, IDS[1:], provedor="direto", alternativa="eventos", falha="tardia")
        self.assertEqual(saida["estado"], "revisao")
        self.assertEqual(saida["omitidos"], [])
        self.assertEqual([t["desfecho"] for t in saida["tentativas"]], ["tardia_descartada", "invalida"])

    def test_politica_desconhecida_e_rejeitada(self):
        for opcoes in (dict(alternativa="direto"), dict(alternativa="externo"), dict(falha="outra"),
                       dict(limite=True), dict(limite=-1), dict(limite=1.5)):
            with self.assertRaises(ValueError):
                revisar(IDS, IDS, provedor="direto", **opcoes)
        with self.assertRaises(ValueError):
            revisar(IDS, IDS, provedor="externo")
