"""Controlador da mesa sem monitor, processos externos ou credenciais."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from threading import Event, get_ident
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from wolf_engine import WorkerBusy
from packages.core import VERSAO_EXECUTOR
from apps.cli import cli
from apps.desktop.mesa import (_FALHAS, _PADRAO, _PREPARANDO, _SITUACOES, _acoes, _aviso_pronta, _despachar,
                             _aviso_treino, _detalhe_execucao, _executor, _operar, _pode_treinar, _restricao_treino,
                             _situacao, _triagem, _valor)


PAR = ("primeiro", "segundo")


class TestMesa(unittest.TestCase):
    def test_executor_real_separa_regra_modelo_e_modo_de_execucao(self):
        legado = dict(provedor="acp", modelo="robusto")
        self.assertEqual(_executor(legado), "Não registrado")
        self.assertIn("ACP", _detalhe_execucao(legado))
        self.assertIn("sem registro", _detalhe_execucao(legado))
        for nome in ("WOLF", "Hermes", "Robusto", "0.7.0"):
            self.assertNotIn(nome, _detalhe_execucao(legado))
        for executor, nome in (("wolf-local", "WOLF local"), ("wolf-processo", "Processo WOLF"),
                               ("wolf-acp", "WOLF ACP")):
            registro = dict(legado, executor=executor, revisao_executor="0.7.0", modelo_ia=None)
            self.assertEqual(_executor(registro), nome)
            self.assertIn("Revisão 0.7.0", _detalhe_execucao(registro))
            self.assertIn("Sem modelo de IA", _detalhe_execucao(registro))
        revisao = "0123456789abcdef" * 2 + "abcdef12"
        registro = dict(legado, executor="hermes-acp", revisao_executor=revisao, modelo_ia="custom:synthetic")
        self.assertEqual(_executor(registro), "Hermes ACP")
        self.assertIn(revisao, _detalhe_execucao(registro))
        self.assertIn("custom:synthetic", _detalhe_execucao(registro))
        self.assertNotIn("robusto", _detalhe_execucao(registro))
        detalhe = _detalhe_execucao(dict(registro, provedor="hermes", triagem="bayes:padrao",
                                         classificados=3, altas=1))
        self.assertIn("Modelo do executor · custom:synthetic (simulado)", detalhe)
        self.assertIn("Triagem local · Bayes · Padrão", detalhe)
        self.assertIn("1 de 3 com prioridade alta", detalhe)

    def test_consumo_distingue_cancelamento_do_turno_e_da_rodada(self):
        motivos = ("omitida", "interrompida", "turno_cancelado", "rejeitada")
        self.assertEqual(len({_FALHAS[m] for m in motivos}), 4)
        for motivo in motivos:
            self.assertEqual(_acoes(dict(estado="bloqueada", impedimento=motivo)), ("cancelar",))
        contagem = dict(omitida=1, interrompida=2, turno_cancelado=3, cancelada=4, confirmada=0)
        resumo = _detalhe_execucao(dict(provedor="acp", desfechos=contagem))
        for nome in ("Resposta omitida (1)", "Fluxo interrompido (2)", "Turno cancelado (3)", "Rodada cancelada (4)"):
            self.assertIn(nome, resumo)
        self.assertNotIn(_SITUACOES["confirmada"], resumo)

    def test_aviso_de_migracao_antes_da_primeira_tentativa_identificada(self):
        self.assertNotIn("0.13", _aviso_pronta({}))
        for tentativas in ([], [dict(provedor="acp", estado="confirmada")],
                           [dict(executor="wolf-acp", revisao_executor="0.7.0")],
                           [dict(executor="wolf-acp", revisao_executor="0.8.0")],
                           [dict(executor="wolf-acp", revisao_executor="0.9.0")],
                           [dict(executor="wolf-acp", revisao_executor="0.10.0")],
                           [dict(executor="wolf-acp", revisao_executor="0.11.0")],
                           [dict(executor="wolf-acp", revisao_executor="0.12.0")]):
            aviso = _aviso_pronta(dict(proximo_provedor="local", tentativas=tentativas))
            self.assertIn("cópia", aviso)
            self.assertIn("0.13 ou posterior", aviso)
        atual = dict(executor="wolf-local", revisao_executor=VERSAO_EXECUTOR)
        aviso = _aviso_pronta(dict(proximo_provedor="acp", tentativas=[atual]))
        self.assertNotIn("cópia", aviso)
        self.assertIn("ACP", aviso)
        perfis = {"integridade": dict(triagem="bayes:padrao")}
        aviso = _aviso_pronta(dict(proximo_provedor="acp", tentativas=[], perfis=perfis))
        self.assertIn("0.13 ou posterior", aviso)
        perfis = {"integridade": dict(provedor="local", alternativa="hermes")}
        s = dict(proximo_provedor="local", tentativas=[], perfis=perfis)
        self.assertIn("0.13 ou posterior", _aviso_pronta(s))
        self.assertIn("0.13 ou posterior", _aviso_pronta(s, "Apenas um passo local"))
        self.assertIn("Apenas um passo local", _aviso_pronta(s, "Apenas um passo local"))

    def test_preparando_so_permite_consultar_e_preserva_a_tentativa_anterior(self):
        primeira = dict(estado="confirmada", etapa="integridade")
        s = dict(estado="preparando", tentativas=[primeira], pedido="p", saldo=1,
                 etapas=dict(integridade="concluida", variacao="preparando"))
        self.assertEqual(_acoes(s), ())
        self.assertEqual(_situacao(s, primeira), "Confirmada")
        self.assertIn("Hermes ACP", _PREPARANDO)
        self.assertIn("ainda não foi reservada", _PREPARANDO)
        fila = Mock()
        for acao in ("resolver", "cancelar", "passo", "processar", "reiniciar", "redirecionar",
                     "aprovar", "incluir", "marcar-alta", "renovar", "exportar"):
            with self.assertRaises(PermissionError):
                _operar(fila, PAR, acao, s)
        fila.analise.assert_not_called()
        fila.analise.return_value = dict(s, estado="executando")
        self.assertEqual(_operar(fila, PAR, "atualizar", s)["estado"], "executando")
        fila.analise.assert_called_once_with(*PAR)

    def test_turno_vivo_permite_consulta_e_distingue_reserva_interrompida(self):
        reserva = dict(estado="reservada", recibo=None)
        pronta = dict(estado="confirmada")
        viva = dict(estado="executando", tentativas=[pronta, reserva], pedido="p")
        orfa = dict(viva, estado="incerta")
        self.assertEqual(_situacao(viva, reserva), "Em execução")
        self.assertEqual(_situacao(viva, pronta), "Confirmada")
        self.assertEqual(_situacao(orfa, reserva), "Sem recibo")
        self.assertEqual(_acoes(viva), ())
        self.assertEqual(_acoes(orfa), ("resolver", "cancelar"))
        fila = Mock()
        for acao in ("resolver", "cancelar", "passo", "processar", "reiniciar", "aprovar", "incluir", "marcar-alta"):
            with self.assertRaises(PermissionError):
                _operar(fila, PAR, acao, viva)
        fila.analise.assert_not_called()
        fila.analise.return_value = orfa
        self.assertEqual(_operar(fila, PAR, "atualizar", viva), orfa)
        fila.analise.assert_called_once_with(*PAR)

    def test_ajuda_informa_quando_resolver_sem_expor_detalhes_de_outra_operacao(self):
        saida, erro = StringIO(), StringIO()
        with redirect_stdout(saida), redirect_stderr(erro):
            self.assertEqual(cli.main(["analise", "--ajuda"]), 0)
            with patch.object(cli, "_executar", side_effect=WorkerBusy("marcador-sintetico")):
                self.assertEqual(cli.main(["--pasta", ".", "analise", *PAR]), 4)
        ajuda = " ".join(json.loads(saida.getvalue())["ajuda"].split())
        self.assertIn("executando", ajuda)
        self.assertIn("reserva incerta", ajuda)
        self.assertIn("0.13 ou posterior", ajuda)
        self.assertIn("operação em andamento", erro.getvalue())
        self.assertNotIn("marcador-sintetico", erro.getvalue())

    def test_hermes_como_alternativa_tambem_exige_base_e_canal_para_iniciar(self):
        equipe = dict(nome="revisores", versao=1, perfis={"integridade": dict(provedor="local", alternativa="hermes")})
        for acao, s in (("criar", None), ("reiniciar", dict(estado="cancelada", pedido="anterior"))):
            fila = Mock(hermes_disponivel=False)
            with self.assertRaisesRegex(PermissionError, "Canal Hermes"):
                _operar(fila, PAR, acao, s, equipe=equipe, base="base")
            fila.hermes_disponivel = True
            with self.assertRaisesRegex(PermissionError, "base histórica"):
                _operar(fila, PAR, acao, s, equipe=equipe)
            fila.analise.assert_not_called()
            _operar(fila, PAR, acao, s, equipe=equipe, base="base")
            fila.analise.assert_called_once_with(*PAR, acao, pedido="anterior" if s else None,
                                                 equipe="revisores", versao=1, base="base")

    def test_criacao_de_treino_exige_conferencia_e_confirma_origem(self):
        c = dict(pendentes=0, altas=2, normais=3)
        s = dict(anterior="a", atual="b", base="inicio", rodada=3, estado="concluida", conferencia=c)
        for caso in (None, dict(estado="concluida"), dict(s, estado="revisao"),
                     dict(s, conferencia=dict(c, pendentes=1)), dict(s, conferencia=dict(c, altas=0)),
                     dict(s, conferencia=dict(c, normais=0))):
            self.assertFalse(_pode_treinar(caso))
        self.assertTrue(_pode_treinar(s))
        for texto in ("a → b", "Rodada 3", "inicio", "cópia", "0.12", "prioridades humanas"):
            self.assertIn(texto, _aviso_treino(s))

    def test_treino_nao_pode_compartilhar_relatorio_incluindo_base(self):
        fontes = {1: dict(anterior="a", atual="b", base="c"), 2: dict(anterior="d", atual="e", base=None)}
        perfis = dict(integridade=dict(treino=1), variacao=dict(treino=2))
        self.assertIsNone(_restricao_treino(perfis, fontes, PAR, None))
        self.assertIsNone(_restricao_treino(perfis, fontes, PAR, "x"))
        self.assertIn("indisponível", _restricao_treino(perfis, {}, PAR, None))
        for relatorio in "abcde":
            for par, base in ((PAR, relatorio), ((relatorio, "x"), None), (("x", relatorio), "y")):
                aviso = _restricao_treino(perfis, fontes, par, base)
                self.assertIn("treino 1" if relatorio in "abc" else "treino 2", aviso)

    def test_origem_do_treino_no_recibo_consumo_e_avaliacao(self):
        from apps.desktop.painel_avaliacao import _legenda, _linha
        t = dict(etapa="variacao", executor="hermes-acp", revisao_executor="v1", modelo_ia="custom:synthetic",
                 triagem="vizinhos:k3", treino=27, classificados=3, altas=2, estado="confirmada")
        for registro in (t, dict(t, desfechos=dict(confirmada=1))):
            detalhe = _detalhe_execucao(registro)
            self.assertIn("Treino 27", detalhe)
            self.assertIn("custom:synthetic", detalhe)
        legenda = _legenda(dict(tentativas=[dict(t, estado="incerta", treino=12), t]))
        self.assertNotIn("treino 12", legenda)
        self.assertIn("Variação com treino 27", legenda)
        self.assertIn("sem treino do projeto", legenda)
        dados = dict(integridade=None, variacao="vizinhos:k3", altas_no_topo=1, acertos_altas=2,
                     falsos_positivos=0, falsos_negativos=1, altas_sem_classe=0, sem_classe=0)
        gravada = _linha("Gravada", dict(dados, treinos={"variacao": 27}))
        padrao = _linha("1", dados)
        self.assertEqual(gravada[2], "3 vizinhos · T27")
        self.assertEqual(padrao[2], "3 vizinhos")

    def test_sem_hermes_avanca_so_etapa_local_e_mantem_decisoes(self):
        fila = Mock(hermes_disponivel=False)
        pronta = dict(estado="pronta", pedido="pedido", proximo_provedor="hermes",
                      perfis={"integridade": dict(provedor="local"), "variacao": dict(provedor="hermes")})
        for acao in ("passo", "processar"):
            with self.assertRaisesRegex(PermissionError, "Canal Hermes"):
                _operar(fila, PAR, acao, pronta)
        local = dict(pronta, proximo_provedor="local")
        with self.assertRaisesRegex(PermissionError, "Um passo"):
            _operar(fila, PAR, "processar", local)
        fila.analise.assert_not_called()
        for acao, s in (("passo", local), ("processar", dict(pronta, proximo_provedor=None)),
                        ("processar", dict(local, etapas={"integridade": "concluida", "variacao": "pronta"})),
                        ("resolver", dict(pronta, estado="incerta")), ("aprovar", dict(pronta, estado="revisao"))):
            _operar(fila, PAR, acao, s)
            fila.analise.assert_called_with(*PAR, acao, pedido="pedido")

    def test_triagem_preserva_manuais_ordem_original_e_ausencia_de_prioridade(self):
        def registro(item, etapa, motivo, **opcoes):
            return dict(item=item, etapa=etapa, motivo=motivo, antes=2, depois=0,
                        qualidade_antes="known", qualidade_depois="known", **opcoes)

        achados = [registro("a", "integridade", "entrou", prioridade="normal"),
                   registro("b", "integridade", "saiu", prioridade="alta"),
                   registro("c", "variacao", "ficou_zero"),
                   registro("d", "integridade", "falhou", prioridade="alta"),
                   registro("e", "supervisor", "aumentou")]
        perfis = dict(integridade=dict(triagem="vizinhos:k5"), variacao={})
        linhas, resumo = _triagem(dict(achados=achados, tentativas=[], perfis=perfis))
        self.assertEqual([a["item"] for a in achados], list("abcde"))
        self.assertEqual([l[0] for l in linhas], list(range(1, 6)))
        self.assertEqual([l[1] for l in linhas], list("bdace"))
        self.assertEqual([l[2] for l in linhas], ["Alta", "Alta", "Normal", "Sem triagem", "Sem triagem"])
        self.assertEqual([l[-1] for l in linhas], ["Vizinhos · k=5"] * 3 + ["—", "—"])
        self.assertEqual(linhas[-1][3], "Supervisão")
        self.assertIn("2 de 3", resumo)
        self.assertIn("2 sem triagem", resumo)

    def test_falha_de_triagem_nao_indica_perda_do_parecer(self):
        perfil = dict(triagem="bayes:cauteloso")
        dados = dict(executor="wolf-acp", modelo_ia=perfil["triagem"], revisao_executor=VERSAO_EXECUTOR,
                     etapa="variacao", classificados=None, altas=None)
        for estado, texto in ((None, "Sem classificação confirmada"), ("falha", "Falha na triagem"),
                              ("tempo", "Prazo da triagem esgotado")):
            tentativa = dict(dados, estado_triagem=estado)
            detalhe = _detalhe_execucao(tentativa)
            self.assertIn("Triagem local · Bayes · Cauteloso", detalhe)
            self.assertIn(texto, detalhe)
            self.assertNotIn("0 de 0", detalhe)
            if estado:
                s = dict(achados=[], tentativas=[tentativa], perfis={"variacao": perfil})
                self.assertIn("Variação · " + texto + ". O parecer foi preservado.", _triagem(s)[1])
        uso = dict(dados, classificados=4, altas=0, desfechos={"confirmada": 3},
                   triagens={"confirmada": 1, "falha": 1, "tempo": 1})
        detalhe = _detalhe_execucao(uso)
        for texto in ("Confirmada (3)", "0 de 4", "Falha na triagem (1)", "Prazo da triagem esgotado (1)"):
            self.assertIn(texto, detalhe)
        regra = _detalhe_execucao(dict(uso, triagem="regra:impacto", modelo_ia=None))
        self.assertIn("Triagem local · Regra de impacto", regra)
        self.assertNotIn("Modelo de IA", regra)
        self.assertNotIn("Modelo do executor", regra)

    def test_reserva_sem_recibo_nao_recebe_confirmacao_visual(self):
        tentativa = dict(executor="wolf-acp", revisao_executor="0.7.0", modelo_ia=None,
                         reserva="a" * 64, recibo=None)
        texto = _detalhe_execucao(tentativa)
        self.assertIn("Reserva " + "a" * 12, texto)
        self.assertIn("Sem recibo", texto)
        recusada = _detalhe_execucao(dict(tentativa, recibo="b" * 64, estado="omitida"))
        self.assertNotIn("Confirmada", recusada)
        self.assertIn("Recibo " + "b" * 12, recusada)

    def test_perfis_e_rodada_com_revisao_fixada(self):
        fila = Mock()
        self.assertEqual(_acoes(None), ("criar",))
        _operar(fila, PAR, "criar", None, _PADRAO)
        fila.analise.assert_called_once_with(*PAR, "criar", perfis={
            "integridade": {"provedor": "local", "modelo": "cobertura"},
            "variacao": {"provedor": "processo", "modelo": "robusto"},
        })
        alterados = {"integridade": {"provedor": "processo", "modelo": "cadastro"},
                     "variacao": {"provedor": "local", "modelo": "limiar"}}
        s = dict(estado="cancelada", pedido="anterior")
        _operar(fila, PAR, "reiniciar", s, alterados)
        fila.analise.assert_called_with(*PAR, "reiniciar", pedido="anterior", perfis=alterados)

    def test_processar_para_na_decisao_e_aprovacao_vencida_exige_renovar(self):
        fila = Mock()
        pronta = dict(estado="pronta", pedido="inicio")
        revisao = dict(estado="revisao", pedido="conferir")
        fila.analise.return_value = revisao
        self.assertEqual(_operar(fila, PAR, "processar", pronta), revisao)
        fila.analise.assert_called_once_with(*PAR, "processar", pedido="inicio")
        self.assertEqual(_acoes(revisao), ("aprovar", "cancelar"))
        vencida = dict(revisao, expirou=True)
        self.assertEqual(_acoes(vencida), ("renovar", "cancelar"))
        for acao in ("aprovar", "exportar", "processar"):
            with self.assertRaises(PermissionError):
                _operar(fila, PAR, acao, vencida)
        fila.analise.assert_called_once()
        _operar(fila, PAR, "renovar", vencida)
        fila.analise.assert_called_with(*PAR, "renovar", pedido="conferir")

    def test_decisao_obsoleta_nao_se_repete(self):
        fila = Mock()
        fila.analise.side_effect = PermissionError()
        with self.assertRaises(PermissionError):
            _operar(fila, PAR, "aprovar", dict(estado="revisao", pedido="exibido"))
        fila.analise.assert_called_once_with(*PAR, "aprovar", pedido="exibido")

    def test_exportar_apenas_rodada_exibida_e_aprovada(self):
        fila = Mock()
        s = dict(estado="concluida", pedido="exibido", rodada=3)
        fila.analise.return_value = dict(s, pedido="outro")
        with self.assertRaises(PermissionError):
            _operar(fila, PAR, "exportar", s, destino="teste.csv")
        fila.exportar_analise.assert_not_called()
        fila.analise.return_value = s
        _operar(fila, PAR, "exportar", s, destino="teste.csv")
        fila.exportar_analise.assert_called_once_with(*PAR, "teste.csv", rodada=3, pedido="exibido")

    def test_qualidades_distinguem_zero_ausencia_falha_e_item_fora_do_lote(self):
        for q, v, rotulo in (("known", 0, "0"), ("known", 2.5, "2,5"), ("missing", None, "Ausente"),
                             ("failed", None, "Falha"), ("fora", None, "Sem registro")):
            self.assertEqual(_valor(dict(antes=v, qualidade_antes=q), "antes"), rotulo)

    def test_despacho_bloqueia_duplicata_e_entrega_na_thread_da_interface(self):
        fila_tk = []
        tela = SimpleNamespace(after=lambda ms, fn: fila_tk.append(fn), winfo_exists=lambda: True)
        aguardar = Event()
        executor = self.enterContext(ThreadPoolExecutor(max_workers=1))
        app = SimpleNamespace(pool=executor, ocupada=False)
        entregas = []

        def trabalho():
            aguardar.wait(timeout=5)
            return get_ident()

        def receber(dados, erro):
            entregas.append((dados, erro, get_ident()))

        _despachar(app, tela, trabalho, receber)
        self.assertTrue(app.ocupada)
        _despachar(app, tela, trabalho, receber)
        self.assertEqual(len(fila_tk), 1)
        fila_tk.pop()()
        self.assertTrue(app.ocupada)
        aguardar.set()
        executor.submit(lambda: None).result(timeout=5)
        fila_tk.pop()()
        self.assertEqual(len(entregas), 1)
        origem, erro, destino = entregas[0]
        self.assertNotEqual(origem, destino)
        self.assertEqual(destino, get_ident())
        self.assertIsNone(erro)
        self.assertFalse(app.ocupada)

        _despachar(app, tela, Mock(side_effect=PermissionError()), receber)
        executor.submit(lambda: None).result(timeout=5)
        fila_tk.pop()()
        self.assertIsInstance(entregas[-1][1], PermissionError)
        self.assertFalse(app.ocupada)
