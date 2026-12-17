"""Contrato de apresentação da seleção, sem exigir Tk no contêiner."""

import unittest
from unittest.mock import Mock

from apps.desktop import painel_lote as painel


class TestPainelLote(unittest.TestCase):
    def test_preserva_ordem_do_plano_e_revisoes_selecionadas(self):
        plano = {"urgente": dict(pedido="a", elegivel=True), "outro": dict(pedido="b", elegivel=True),
                 "aguarda": dict(pedido="c", elegivel=False), "baixa": dict(pedido="d", elegivel=True)}
        pedidos = painel._pedidos(plano, ("baixa", "urgente"))
        self.assertEqual(list(pedidos.items()), [("urgente", "a"), ("baixa", "d")])
        plano["baixa"]["pedido"] = "e"
        self.assertEqual(pedidos["baixa"], "d")
        for invalidos in ((), ("urgente", "aguarda"), ("inexistente",), ("urgente", "urgente")):
            with self.assertRaises(ValueError):
                painel._pedidos(plano, invalidos)

    def test_limite_de_selecao_sem_truncamento(self):
        plano = {f"m{i}": dict(pedido=str(i), elegivel=True) for i in range(101)}
        self.assertEqual(len(painel._pedidos(plano, list(plano)[1:])), 100)
        with self.assertRaises(ValueError):
            painel._pedidos(plano, tuple(plano))

    def test_espera_inteira_limitada(self):
        for entrada, esperado in (("0", 0), (" 30 ", 30), ("300", 300)):
            self.assertEqual(painel._segundos(entrada), esperado)
        for entrada in ("", " ", "301", "-1", "1.0", "2,5", "3e2", "٠", "1" * 5000):
            with self.assertRaises(ValueError):
                painel._segundos(entrada)

    def test_aviso_nao_exibe_pedidos_ou_valores(self):
        m = dict(codigo="alfa", total=10, confirmados=4, proximo=1800000003,
                 pedido="pedido-interno", valor="valor-privado", estado="espera")
        for fase in ("espera", "passo", "progresso"):
            aviso = painel._andamento(dict(m, fase=fase))
            self.assertIn("alfa", aviso)
            self.assertIn("4 de 10", aviso)
            self.assertEqual("Aguardando até" in aviso, fase == "espera")
            self.assertNotIn(m["pedido"], aviso)
            self.assertNotIn(m["valor"], aviso)
        self.assertEqual(painel._hora(None), "—")

    def test_resumo_distingue_interrupcao_espera_e_decisao(self):
        resumos = set()
        for motivo in ("concluida", "interrompida", "limite", "bloqueada", "alterada"):
            texto = painel._resumo(dict(motivo=motivo, espera_ms=1300, passos=7,
                                        missoes=[dict(estado="aprovacao"), dict(estado="espera")]))
            self.assertIn("1,30 s", texto)
            self.assertIn("Etapas executadas · 7", texto)
            self.assertIn("Relatórios para aprovação · 1", texto)
            resumos.add(texto)
        self.assertEqual(len(resumos), 5)

    def test_expiracao_impede_despacho_ou_devolucao_de_dados(self):
        fila = Mock()
        identidade = dict(protegido=True, papel="operador")
        alterada = dict(protegido=True, papel=None)
        for respostas, chamadas in (([alterada], 0), ([identidade, alterada], 1)):
            fila.identidade.side_effect = respostas
            executar = Mock(return_value="resultado")
            with self.assertRaises(painel._SessaoEncerrada):
                painel._conferir_sessao(fila, identidade, executar)
            self.assertEqual(executar.call_count, chamadas)
        fila.identidade.side_effect = [identidade, identidade]
        with self.assertRaisesRegex(PermissionError, "Seleção indisponível"):
            painel._conferir_sessao(fila, identidade, Mock(side_effect=PermissionError("Seleção indisponível")))
