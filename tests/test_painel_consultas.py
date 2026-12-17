"""Seleção de base e leitura das mensagens dos especialistas sem carregar o Tk."""

import unittest
from unittest.mock import Mock

from apps.desktop.mesa import _achado, _consulta, _opcoes, _operar


PAR = ("anterior", "atual")
EQUIPE = dict(nome="revisores", versao=2)


class ConsultasPainelTest(unittest.TestCase):
    def test_bases_do_par_somente_com_equipe_publicada(self):
        fila = Mock()
        fila.times.return_value = []
        self.assertEqual(_opcoes(fila, PAR), ([], []))
        fila.bases.assert_not_called()
        fila.times.return_value = [EQUIPE]
        fila.bases.return_value = ["antigo", "origem"]
        self.assertEqual(_opcoes(fila, PAR), ([EQUIPE], ["antigo", "origem"]))
        fila.bases.assert_called_once_with(*PAR)
        fila.bases.side_effect = PermissionError
        with self.assertRaises(PermissionError):
            _opcoes(fila, PAR)

    def test_criar_com_base_e_reiniciar_sem_herdar_selecao(self):
        fila = Mock()
        _operar(fila, PAR, "criar", None, equipe=EQUIPE, base="antigo")
        fila.analise.assert_called_once_with(*PAR, "criar", pedido=None, equipe="revisores", versao=2, base="antigo")
        s = dict(estado="concluida", pedido="anterior", base="antigo")
        _operar(fila, PAR, "reiniciar", s, equipe=EQUIPE)
        fila.analise.assert_called_with(*PAR, "reiniciar", pedido="anterior", equipe="revisores", versao=2, base=None)
        _operar(fila, PAR, "reiniciar", s, equipe=EQUIPE, base="origem")
        fila.analise.assert_called_with(*PAR, "reiniciar", pedido="anterior", equipe="revisores", versao=2, base="origem")

    def test_base_fixa_sem_mudanca_na_retomada(self):
        fila = Mock()
        s = dict(estado="pronta", pedido="fixo", base="antigo")
        with self.assertRaises(PermissionError):
            _operar(fila, PAR, "criar", None, base="origem")
        for acao in ("atualizar", "passo", "processar", "cancelar"):
            with self.assertRaises(PermissionError):
                _operar(fila, PAR, acao, s, equipe=EQUIPE, base="origem")
        fila.analise.assert_not_called()
        _operar(fila, PAR, "processar", s)
        fila.analise.assert_called_once_with(*PAR, "processar", pedido="fixo")

    def test_consulta_distingue_estado_da_resposta_e_dos_valores(self):
        linha = dict(item="sku", valor_base=0, qualidade_base="known", origem="failed", depois=2.5,
                     estado="pendente", motivo=None)
        self.assertEqual(_consulta(linha), ("sku", "0", "Falha", "2,5", "Pendente", "—"))
        self.assertEqual(_consulta(dict(linha, estado="cancelada"))[-2:], ("Cancelada", "—"))
        for qualidade, texto in (("fora", "Sem registro"), ("missing", "Ausente"), ("failed", "Falha")):
            outra = dict(linha, estado="sem_base", valor_base=None, qualidade_base=qualidade,
                         depois=0, origem="missing")
            self.assertEqual(_consulta(outra), ("sku", texto, "Ausente", "0", "Sem referência", "—"))
        resposta = dict(linha, estado="respondida", motivo="deixou_zero")
        self.assertEqual(_consulta(resposta)[-2:], ("Respondida", "Deixou de ser zero"))
        self.assertEqual(_consulta(dict(resposta, valor_base=2.5, motivo="sem_alerta"))[-2:],
                         ("Respondida", "Sem alerta"))

    def test_achado_mostra_quando_a_comparacao_usa_a_base(self):
        alerta = dict(item="sku", motivo="queda", etapa="variacao", antes=None, qualidade_antes="missing",
                      depois=2, qualidade_depois="known", base="antigo", valor_base=8)
        self.assertEqual(_achado(alerta, True),
                         ("sku", "Queda de pelo menos 50%", "Variação", "8", "Ausente", "2"))
        sem_base = dict(item="sku", motivo="recuperado", etapa="supervisor", antes=None, qualidade_antes="failed",
                        depois=0, qualidade_depois="known")
        self.assertEqual(_achado(sem_base, True), ("sku", "Valor recuperado", "Supervisão", "—", "Falha", "0"))
        self.assertEqual(_achado(sem_base, False), ("sku", "Valor recuperado", "Supervisão", "Falha", "0"))
