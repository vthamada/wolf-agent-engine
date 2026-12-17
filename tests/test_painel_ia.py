"""Contrato da tela de provedores com números fictícios e sem clientes instalados."""

from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from apps.desktop.painel_ia import (_consumo, _dados, _disponivel, _historico, _limite, _opcoes, _permite,
                                _medicao, _resultado, _saldo, _salvos, _simular, _usd)


CATALOGO = {
    "openai": dict(modo="api", reserva=500),
    "codex": dict(modo="assinatura", reserva=None),
    "claude-code": dict(modo="assinatura", reserva=None),
}


class PainelIATest(unittest.TestCase):
    def setUp(self):
        self.painel = dict(
            equipe="dupla", versao=3, revisao=2, teto=1500, gasto=200, reservado=800, saldo=500,
            perfis={
                "integridade": dict(provedor="codex", teto=2, gasto=1, reservado=0, saldo=1),
                "variacao": dict(provedor="openai", teto=700, gasto=200, reservado=0, saldo=500),
            })
        self.sessao = dict(protegido=True, nome="op", papel="operador", validade=100)
        self.fila = Mock()
        self.fila.identidade.return_value = self.sessao
        self.app = SimpleNamespace(fila=self.fila, ocupada=False)
        self.h = Mock()

    def test_limite_em_micros_sem_arredondar(self):
        for texto, micros in (("0", 0), ("0,000001", 1), ("0.01", 10_000), ("100", 100_000_000)):
            self.assertEqual(_limite(texto), micros)
            self.assertEqual(_limite(_usd(micros)), micros)
        for texto in ("0,0000001", "100,000001", "1e-3", "1.0.0", "０", " 1", "-1", "NaN", "", True):
            with self.assertRaises(ValueError):
                _limite(texto)
        for invalido in (True, 0.1, None, -1):
            with self.assertRaises(ValueError):
                _usd(invalido)

    def test_turnos_sem_conversao_monetaria(self):
        for n in (0, 1, 1000):
            self.assertEqual(_limite(str(n), True), n)
        for texto in ("1001", "1,0", "0.5", "-1", "+1", "1e2", "１", ""):
            with self.assertRaises(ValueError):
                _limite(texto, True)
        saldo = _saldo(self.painel["perfis"]["integridade"], True)
        self.assertIn("Saldo 1 turno", saldo)
        self.assertNotIn("USD", saldo)
        self.assertIn("Saldo 0,000500 USD", _saldo(self.painel))

    def test_controles_so_aceitam_os_agentes_e_provedores_do_catalogo(self):
        self.assertEqual(list(_opcoes(CATALOGO).values()), ["codex", "claude-code", "openai"])
        campos = dict(integridade=("codex", "2"), variacao=("openai", "0.000700"))
        self.assertEqual(_dados("0,0015", campos, CATALOGO), _salvos(self.painel))
        for invalido in ({}, dict(campos, extra="descartar"), dict(campos, variacao=("outro", "1")),
                         dict(campos, integridade=("codex", "0.1"))):
            with self.assertRaises(ValueError):
                _dados("0", invalido, CATALOGO)

    def test_codex_mostra_o_saldo_local_e_o_do_terminal_em_separado(self):
        perfil = self.painel["perfis"]["integridade"]
        perfil["externo"] = dict(teto=2, gasto=0, reservado=0, saldo=2, disponivel=2)
        texto = _consumo(perfil, True)
        self.assertIn("Saldo 1 turno", texto)
        self.assertIn("Sonda real no terminal · saldo 2 de 2", texto)
        self.assertNotIn("USD", texto)
        self.assertTrue(_disponivel(self.painel, "integridade", CATALOGO))
        perfil["externo"].update(reservado=1, saldo=1)
        self.assertFalse(_disponivel(self.painel, "integridade", CATALOGO))
        self.assertNotIn("terminal", _consumo(dict(perfil, provedor="claude-code"), True))

    def test_saldo_do_projeto_limita_somente_api(self):
        def pode(agente):
            return _disponivel(self.painel, agente, CATALOGO)

        self.assertTrue(pode("variacao"))
        self.painel["saldo"] = 499
        self.assertFalse(pode("variacao"))
        self.painel.update(teto=0, saldo=0)
        self.assertTrue(pode("integridade"))
        self.assertFalse(pode("variacao"))
        self.painel["perfis"]["integridade"].update(saldo=0, reservado=1)
        self.assertFalse(pode("integridade"))
        self.painel.update(teto=1500, saldo=500)
        self.painel["perfis"]["variacao"]["saldo"] = 499
        self.assertFalse(pode("variacao"))

    def test_resultado_separa_franquia_custo_zero_e_incerteza(self):
        r = dict(estado="confirmada", custo=None, entrada=None, saida=None, bruto="descartar")
        texto = _resultado("integridade", r)
        self.assertIn("turno local", texto)
        self.assertNotIn("USD", texto)
        self.assertNotIn("descartar", texto)
        r.update(custo=0, entrada=10, saida=3)
        self.assertIn("0,000000 USD", _resultado("variacao", r))
        for estado in ("invalida", "incerta"):
            texto = _resultado("variacao", dict(r, estado=estado))
            self.assertNotIn("USD", texto)
            self.assertNotIn("concluída", texto)

    def test_permissoes_da_tela(self):
        for papel in ("gestor", "operador", "supervisor", "auditor", None):
            s = dict(self.sessao, papel=papel)
            self.assertEqual(_permite(s, "configurar"), papel == "gestor")
            self.assertEqual(_permite(s, "operar"), papel == "operador")
        for acao in ("operar", "configurar"):
            self.assertFalse(_permite({}, acao))
            self.assertFalse(_permite(dict(self.sessao, nome=None), acao))
            self.assertTrue(_permite(dict(protegido=False), acao))

    def test_medicao_separa_uso_ausente_de_simulado(self):
        r = dict(modo="assinatura", real=1, entrada=42, saida=3)
        self.assertIn("42 tokens de entrada e 3 de saída", _medicao(r))
        self.assertIn("indisponível", _medicao(dict(r, saida=None)))
        self.assertIn("sem consulta", _medicao(dict(r, real=0)))
        with self.assertRaises(ValueError):
            _medicao(dict(r, entrada="isca"))

    def test_historico_distingue_reserva_simulacao_e_sonda(self):
        prova = dict(equipe="dupla", pedido="a" * 32, agente="integridade", instante=100000, revisao=2,
                     provedor="codex", modo="assinatura", estado="confirmada", real=1, consumo=1,
                     reserva=1, bruto="descartar")
        api = dict(prova, pedido="b" * 32, provedor="openai", modo="api", real=0, estado="incerta",
                   consumo=None, reserva=100)
        linhas = _historico("dupla", [api, prova])
        self.assertEqual(linhas[0][1][-3:], ("Simulação", "Incerta", "0,000100 USD"))
        self.assertEqual(linhas[1][1][-3:], ("Terminal real", "Confirmada", "1 turno"))
        self.assertNotIn("descartar", str(linhas))
        self.assertEqual(len(_historico("dupla", [prova] * 101)), 100)
        with self.assertRaises(ValueError):
            _historico("outra", [prova])
        with self.assertRaises(ValueError):
            _historico("dupla", [dict(prova, pedido="descartar")])

    def simular(self, dados=None):
        return _simular(self.app, self.fila, self.sessao, self.h, self.painel, "integridade",
                        dados or _salvos(self.painel), CATALOGO)

    def test_simular_conserva_versao_e_identifica_cada_pedido(self):
        self.simular()
        self.simular()
        ids = set()
        for chamada in self.h.simular.call_args_list:
            self.assertEqual(chamada.args[:-1], ("dupla", 3, 2, "integridade"))
            self.assertRegex(chamada.args[-1], "^[0-9a-f]{32}$")
            ids.add(chamada.args[-1])
        self.assertEqual(len(ids), 2)

    def test_sem_simulacao_se_edicao_sessao_projeto_ou_permissao_mudou(self):
        with self.assertRaises(PermissionError):
            self.simular((0, {}))
        self.painel["revisao"] = 0
        with self.assertRaises(PermissionError):
            self.simular()
        self.painel["revisao"] = 2
        self.fila.identidade.return_value = dict(self.sessao, validade=200)
        with self.assertRaises(PermissionError):
            self.simular()
        self.fila.identidade.return_value = self.sessao
        self.app.fila = Mock()
        with self.assertRaises(PermissionError):
            self.simular()
        self.app.fila = self.fila
        self.app.ocupada = True
        with self.assertRaises(PermissionError):
            self.simular()
        self.h.simular.assert_not_called()
