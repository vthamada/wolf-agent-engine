"""Roteamento transacional do Hermes. Transporte determinístico em memória."""

from contextlib import closing
from copy import deepcopy
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from extensions.local.analistas import analisar
from packages.core import execucao
from packages.memory.copia import restaurar, salvar
from packages.orchestration.fila import Fila


PAR = ("exemplo", "revisao")
PERFIS = {
    "integridade": dict(provedor="hermes", modelo="cobertura", alternativa="local",
                        timeout=30, triagem="bayes:padrao"),
    "variacao": dict(provedor="hermes", modelo="robusto", alternativa=None,
                     timeout=30, triagem="vizinhos:k3"),
}


def transporte(etapa, modelo, linhas, fim, *, consulta):
    return analisar(etapa, modelo, linhas, consulta=consulta)


class HermesTest(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.canal = Mock(side_effect=transporte)
        self.f = self.abrir(self.canal)
        for nome in ("base", *PAR):
            s = self.f.nova(nome, arquivo=Path(__file__).parents[1] / "fixtures" / f"catalogo-{nome}.csv")
            s = self.f.agir(nome, "autorizar", s["pedido"])
            s = self.f.processar(nome, s["pedido"])
            self.f.agir(nome, "aprovar", s["pedido"])

    def abrir(self, canal=None, raiz=None):
        return Fila(raiz or self.raiz, "local", "alpha", relogio=lambda: 100, hermes=canal)

    def criar(self, perfis=PERFIS):
        self.f.configurar_time("dupla", perfis, 3)
        return self.f.analise(*PAR, "criar", equipe="dupla", versao=1, base="base")

    def agir(self, estado, acao="processar", **opcoes):
        return self.f.analise(*PAR, acao, pedido=estado["pedido"], **opcoes)

    def formato(self):
        with closing(sqlite3.connect(self.f.indice)) as db:
            return db.execute("SELECT versao FROM projeto").fetchone()[0]

    def test_abertura_falha_sem_reserva_e_nova_sessao_preserva_orcamento(self):
        autorizacoes = []

        def negociar(*args, consulta, antes_de_enviar):
            autorizacoes.append(antes_de_enviar)
            if len(autorizacoes) == 1:
                antes_de_enviar.fase = "sessao"
                raise ConnectionError("marcador-privado")
            antes_de_enviar()
            return transporte(*args, consulta=consulta)

        self.f = self.abrir(execucao.CanalPreparavel(negociar))
        inicial = self.criar()
        with self.assertRaises(execucao.PreparoIndisponivel) as erro:
            self.agir(inicial)
        self.assertNotIn("marcador-privado", str(erro.exception))
        self.assertEqual(erro.exception.fase, "sessao")
        with self.assertRaises(PermissionError):
            autorizacoes[0]()
        self.assertEqual(self.abrir().analise(*PAR), inicial)
        final = self.agir(inicial)
        self.assertEqual((final["estado"], final["saldo"], final["pareceres"]), ("revisao", 1, 2))
        self.assertEqual([t["estado"] for t in final["tentativas"]], ["confirmada", "confirmada"])
        self.assertEqual(len(autorizacoes), 3)

    def test_estado_transitorio_e_recusa_de_disputa_sem_debito(self):
        from wolf_engine import WorkerBusy

        visoes = []

        def negociar(*args, consulta, antes_de_enviar):
            observador = self.abrir()
            for fase in ("preparando", "executando"):
                s = observador.analise(*PAR)
                visoes.append((s["estado"], s["etapas"]["integridade"], s["saldo"]))
                self.assertEqual(observador.revisoes()[0]["estado"], fase)
                self.assertIsNone(s["alternativa_disponivel"])
                with self.assertRaises(WorkerBusy):
                    observador.analise(*PAR, "cancelar", pedido=s["pedido"])
                if fase == "preparando":
                    antes_de_enviar()
            return transporte(*args, consulta=consulta)

        self.f = self.abrir(execucao.CanalPreparavel(negociar))
        final = self.agir(self.criar(), "passo")
        self.assertEqual(visoes, [("preparando", "preparando", 3), ("executando", "executando", 2)])
        self.assertEqual(final["tentativas"][0]["estado"], "confirmada")

    def test_falha_apos_reserva_nao_libera_alternativa(self):
        def negociar(*args, consulta, antes_de_enviar):
            antes_de_enviar()
            raise TimeoutError("marcador-privado")

        self.f = self.abrir(execucao.CanalPreparavel(negociar))
        with patch("packages.providers.processo.monotonic", return_value=10**15):
            fim = self.agir(self.criar())
        self.assertEqual((fim["estado"], fim["impedimento"], fim["saldo"]), ("bloqueada", "interrompida", 2))
        self.assertIsNone(fim["alternativa_disponivel"])
        self.assertNotIn("marcador-privado", repr(fim))

    def test_autorizacao_ausente_ou_duplicada_nao_confirma_parecer(self):
        def negociar(*args, consulta, antes_de_enviar):
            if tentar:
                antes_de_enviar()
                with self.assertRaises(PermissionError):
                    antes_de_enviar()
            else:
                antes_de_enviar.fase = "marcador-privado"
            return transporte(*args, consulta=consulta)

        self.f = self.abrir(execucao.CanalPreparavel(negociar))
        inicial = self.criar()
        tentar = False
        with self.assertRaises(execucao.PreparoIndisponivel) as erro:
            self.agir(inicial)
        self.assertNotIn("marcador-privado", str(erro.exception))
        self.assertEqual(self.f.analise(*PAR), inicial)
        tentar = True
        final = self.agir(inicial)
        self.assertEqual((final["estado"], final["pareceres"], final["saldo"]), ("bloqueada", 0, 2))

    def test_quedas_durante_e_apos_reserva_de_sessao(self):
        envios = []

        def negociar(*args, consulta, antes_de_enviar):
            antes_de_enviar()
            envios.append(1)
            return transporte(*args, consulta=consulta)

        def corte(fase, etapa):
            if fase == ponto:
                raise InterruptedError()

        self.f = self.abrir(execucao.CanalPreparavel(negociar))
        inicial = self.criar()
        for ponto in ("antes_commit", "apos_commit"):
            with self.assertRaises(InterruptedError):
                self.agir(inicial, corte=corte)
            s = self.abrir().analise(*PAR)
            if ponto == "antes_commit":
                self.assertEqual(s, inicial)
            else:
                self.assertEqual((s["estado"], s["saldo"]), ("incerta", 2))
                self.assertIsNone(s["tentativas"][0]["recibo"])
        self.assertEqual(envios, [])

    def test_vencimento_da_sessao_durante_preparo_recusa_envio(self):
        from secrets import token_urlsafe

        def negociar(*args, consulta, antes_de_enviar):
            self.f.relogio = lambda: 1000000000
            antes_de_enviar()
            self.fail("Sessão expirada autorizou envio.")

        inicial = self.criar()
        self.f.proteger("gestor", token_urlsafe(24))
        segredo = token_urlsafe(24)
        self.f.operador("criar", "operador", "operador", segredo)
        self.f = self.abrir(execucao.CanalPreparavel(negociar))
        self.f.entrar("operador", segredo)
        with self.assertRaises(PermissionError):
            self.agir(inicial)
        atual = Fila(self.raiz, "local", "alpha", relogio=lambda: 1000000000)
        atual.entrar("operador", segredo)
        self.assertEqual(atual.analise(*PAR), inicial)

    def test_sem_canal_nao_publica_nem_como_reserva(self):
        alternativa = deepcopy(PERFIS)
        for p in alternativa.values():
            p.update(provedor="local", alternativa="hermes")
        for perfis in (PERFIS, alternativa):
            with self.assertRaises(PermissionError):
                self.abrir().configurar_time("dupla", perfis, 3)
        self.assertEqual((self.formato(), self.f.times()), (1, []))
        self.f.configurar_time("dupla", alternativa, 3)
        self.assertEqual(self.formato(), 15)
        with self.assertRaises(ValueError):
            self.f.analise(*PAR, "criar", equipe="dupla", versao=1)
        self.assertEqual(self.f.revisoes(), [])
        self.canal.assert_not_called()

    def test_copia_sem_rodada_preserva_equipe_sem_transferir_canal(self):
        self.f.configurar_time("dupla", PERFIS, 3)
        salvar(self.f, self.raiz / "salva")
        restaurar(self.raiz / "salva", self.raiz / "nova", *self.f.escopo)
        nova = self.abrir(raiz=self.raiz / "nova")
        self.assertEqual(nova.times(), self.f.times())
        self.assertFalse(nova.hermes_disponivel)
        with self.assertRaises(PermissionError):
            nova.analise(*PAR, "criar", equipe="dupla", versao=1, base="base")
        self.assertEqual(nova.revisoes(), [])
        self.canal.assert_not_called()

    def test_mista_nao_avanca_em_lote_sem_canal_e_retoma_com_saldo_intacto(self):
        perfis = deepcopy(PERFIS)
        perfis["integridade"].update(provedor="local", alternativa=None)
        s = self.criar(perfis)
        self.f = self.abrir()
        with self.assertRaises(PermissionError):
            self.agir(s)
        self.assertEqual(self.f.analise(*PAR), s)
        parcial = self.agir(s, "passo")
        self.assertEqual((parcial["saldo"], parcial["proximo_provedor"]), (2, "hermes"))
        for acao in ("passo", "processar"):
            with self.assertRaises(PermissionError):
                self.agir(parcial, acao)
        self.assertEqual(self.f.analise(*PAR), parcial)
        self.f = self.abrir(self.canal)
        final = self.agir(parcial)
        self.canal.assert_called_once()
        self.assertEqual(self.canal.call_args.args[:2], ("variacao", "robusto"))
        self.assertEqual(self.canal.call_args.kwargs["consulta"], [["r00006", "known", 8, "known", 2]])
        self.assertEqual([t["executor"] for t in final["tentativas"]], ["wolf-local", "hermes-acp"])
        self.assertEqual((final["saldo"], final["leituras"]), (1, 0))

    def test_confirmacoes_sobrevivem_sem_canal_e_preservam_identidade_dupla(self):
        s = self.agir(self.criar())
        self.assertEqual((len(s["achados"]), len(s["consultas"]), self.canal.call_count), (5, 1, 2))
        self.assertNotIn("SKU", repr(self.canal.call_args_list))
        self.assertEqual(self.canal.call_args_list[0].kwargs["consulta"], [])
        self.f = self.abrir()
        for t in s["tentativas"]:
            e = self.f.conferir_tentativa(*PAR, 1, t["recibo"])
            self.assertEqual((e["executor"], e["modelo_ia"]), ("hermes-acp", "custom:synthetic"))
            self.assertEqual(t["triagem"], PERFIS[t["etapa"]]["triagem"])
            self.assertEqual(e["estado_triagem"], "confirmada")
        final = self.agir(s, "aprovar")
        self.assertEqual(final["estado"], "concluida")
        self.assertEqual(self.f.analise(*PAR), final)
        self.assertEqual(self.canal.call_count, 2)

    def test_reserva_hermes_depois_de_prazo_local(self):
        perfis = deepcopy(PERFIS)
        perfis["integridade"].update(provedor="local", alternativa="hermes")
        perfis["variacao"]["provedor"] = "local"
        s = self.criar(perfis)
        with patch("packages.agents.analise.despachar", side_effect=TimeoutError):
            s = self.agir(s, "passo")
        self.assertEqual(s["proximo_provedor"], "hermes")
        self.f = self.abrir()
        with self.assertRaises(PermissionError):
            self.agir(s)
        self.assertEqual(self.f.analise(*PAR), s)
        self.f = self.abrir(self.canal)
        s = self.agir(s)
        self.canal.assert_called_once()
        self.assertEqual([t["provedor"] for t in s["tentativas"]], ["local", "hermes", "local"])
        self.assertEqual(s["saldo"], 0)

    def test_queda_depois_da_resposta_exige_resolucao_sem_reenvio(self):
        def corte(ponto, etapa):
            if ponto == "apos_retorno":
                raise InterruptedError()

        perfis = deepcopy(PERFIS)
        perfis["variacao"]["provedor"] = "local"
        s = self.criar(perfis)
        with self.assertRaises(InterruptedError):
            self.agir(s, corte=corte)
        self.f = self.abrir()
        s = self.f.analise(*PAR)
        self.assertEqual((s["estado"], s["saldo"]), ("incerta", 2))
        with self.assertRaises(PermissionError):
            self.agir(s)
        final = self.agir(self.agir(s, "resolver"))
        self.assertEqual([t["estado"] for t in final["tentativas"]], ["incerta", "confirmada", "confirmada"])
        self.canal.assert_called_once()

    def test_resposta_tardia_nao_autoriza_nova_tentativa(self):
        s = self.criar()
        with patch("packages.providers.acp.monotonic", side_effect=[0, 1, 31]):
            s = self.agir(s)
        self.assertEqual((s["estado"], s["impedimento"], s["saldo"]), ("bloqueada", "interrompida", 2))
        self.canal.assert_called_once()

    def test_recusa_omissao_cancelamento_interrupcao_sem_vazamento_ou_alternativa(self):
        s = self.criar()
        for i, (erro, motivo) in enumerate(((RuntimeError, "rejeitada"), (execucao.RespostaOmitida, "omitida"),
                                           (execucao.TurnoCancelado, "turno_cancelado"), (EOFError, "interrompida"))):
            if i:
                s = self.agir(self.agir(s, "cancelar"), "reiniciar", equipe="dupla", versao=1, base="base")
            self.canal.side_effect = erro("marcador-privado")
            s = self.agir(s)
            self.assertEqual((s["estado"], s["impedimento"], s["saldo"]), ("bloqueada", motivo, 2))
            self.assertEqual(self.canal.call_count, i + 1)
            self.assertNotIn("marcador-privado", repr(s))
            self.assertNotIn(b"marcador-privado", self.f.indice.read_bytes())
