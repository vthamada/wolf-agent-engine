"""Conferência supervisionada da mesa sem depender da presença do Tk."""

import unittest
from unittest.mock import Mock

from apps.desktop.mesa import _acoes, _editavel, _operar
from apps.desktop.painel_conferencia import _alterados, _linha, _pendente, _resumo, confirmar

PAR = ("anterior", "atual")


class TestConferenciaPainel(unittest.TestCase):
    def test_editar_os_pendentes_sem_liberar_aprovacao(self):
        fila = Mock()
        s = dict(estado="revisao", pedido="atual", conferencia={"pendentes": 3})
        self.assertTrue(_editavel(s))
        self.assertNotIn("aprovar", _acoes(s))
        self.assertIn("cancelar", _acoes(s))
        with self.assertRaises(PermissionError):
            _operar(fila, PAR, "aprovar", s)
        fila.analise.assert_not_called()
        for acao in ("marcar-alta", "marcar-normal", "desmarcar"):
            _operar(fila, PAR, acao, s, itens=["a", "b"])
            fila.analise.assert_called_with(*PAR, acao, pedido="atual", itens=["a", "b"])
        for acao in ("incluir", "retirar"):
            _operar(fila, PAR, acao, s, item="a")
            fila.analise.assert_called_with(*PAR, acao, pedido="atual", item="a")
        s["conferencia"]["pendentes"] = 0
        self.assertIn("aprovar", _acoes(s))
        _operar(fila, PAR, "aprovar", s)
        fila.analise.assert_called_with(*PAR, "aprovar", pedido="atual")

    def test_edicao_somente_com_revisao_vigente(self):
        fila = Mock()
        vencida = dict(estado="revisao", expirou=True, pedido="atual", conferencia={"pendentes": 2})
        self.assertIn("renovar", _acoes(vencida))
        for s in (None, vencida, *[dict(estado=e) for e in
                                   ("pronta", "concluida", "cancelada", "incerta", "bloqueada")]):
            self.assertFalse(_editavel(s))
            for acao in ("marcar-alta", "marcar-normal", "desmarcar"):
                with self.assertRaises(PermissionError):
                    _operar(fila, PAR, acao, s, itens=["a"])
        fila.analise.assert_not_called()

    def test_sugestao_separada_da_prioridade_humana_e_valores_de_referencia(self):
        r = dict(item="a", etapa="variacao", motivo="queda", antes=None, depois=0, qualidade_antes="missing",
                 qualidade_depois="known", base="base", valor_base=5, prioridade="alta")
        self.assertEqual(_linha(r, True),
                         ("a", "Queda de pelo menos 50%", "5", "Ausente", "0", "Alta", "Pendente"))
        self.assertEqual(_linha(dict(r, prioridade_humana="normal"), True)[-2:], ("Alta", "Normal"))
        manual = dict(item="b", etapa="supervisor", motivo="falhou", antes=0, depois=None,
                      qualidade_antes="known", qualidade_depois="failed", prioridade_humana="alta")
        self.assertEqual(_linha(manual, False), ("b", "Falha", "0", "Falha", "Sem triagem", "Alta"))

    def test_proxima_pendencia_cruza_paginas_e_recomeca_no_inicio(self):
        achados = [dict(item=str(i), prioridade_humana="normal") for i in range(204)]
        self.assertIsNone(_pendente([]))
        self.assertIsNone(_pendente(achados))
        for i in (1, 201):
            del achados[i]["prioridade_humana"]
        self.assertEqual(_pendente(achados), 1)
        self.assertEqual(_pendente(achados, 1), 201)
        self.assertEqual(_pendente(achados, 200), 201)
        self.assertEqual(_pendente(achados, 201), 1)

    def test_multisselecao_so_envia_itens_alterados(self):
        r = [dict(item="a", prioridade="alta", prioridade_humana="normal"),
             dict(item="b", prioridade="normal", prioridade_humana="alta"), dict(item="c")]
        self.assertEqual(_alterados(r, "marcar-alta"), ["a", "c"])
        self.assertEqual(_alterados(r, "marcar-normal"), ["b", "c"])
        self.assertEqual(_alterados(r, "desmarcar"), ["a", "b"])
        self.assertEqual(_alterados([], "marcar-alta"), [])

    def test_confirmacao_de_ativacao_e_lotes_separada_da_aprovacao(self):
        self.assertIn("Opcional", _resumo({}))
        aviso = confirmar({}, "marcar-normal", ["a"])
        for termo in ("0.9", "cópia", "Todos os achados", "prioridade normal"):
            self.assertIn(termo, aviso)
        s = {"conferencia": dict(total=9, conferidos=6, pendentes=3, altas=4, normais=2, divergencias=1)}
        for termo in ("6/9", "Pendentes 3", "Altas 4", "Normais 2", "Divergências 1"):
            self.assertIn(termo, _resumo(s))
        self.assertIsNone(confirmar(s, "marcar-normal", ["a"]))
        self.assertIn("2 achados", confirmar(s, "marcar-alta", ["a", "b"]))
        self.assertIn("2 achados", confirmar(s, "desmarcar", ["a", "b"]))
