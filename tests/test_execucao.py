"""Evidência de despacho no projeto, inclusive sem resposta e após mudança de versão."""

from contextlib import closing
import json
from pathlib import Path
from secrets import token_urlsafe
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from packages.core import VERSAO_EXECUTOR, execucao
from packages.memory.copia import salvar
from packages.orchestration.fila import Fila
from packages.core.identidade import chave_registro
from packages.agents.roteamento import consumo


PAR = ("primeiro", "segundo")
PERFIS = {
    "integridade": dict(provedor="local", modelo="cobertura", alternativa="acp", timeout=15),
    "variacao": dict(provedor="local", modelo="limiar", alternativa="processo", timeout=15),
}


class ExecucaoTest(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.f = self.preparar("alpha")

    def abrir(self, projeto="alpha"):
        return Fila(self.pasta, "local", projeto, relogio=lambda: 100)

    def preparar(self, projeto):
        fila = self.abrir(projeto)
        for nome, valor in zip(("base", *PAR), ("8", "", "2")):
            caminho = self.pasta / (nome + ".csv")
            caminho.write_text("item;valor\nA;" + valor + "\nB;0\n", encoding="utf-8")
            s = fila.nova(nome, arquivo=caminho)
            s = fila.agir(nome, "autorizar", s["pedido"])
            s = fila.processar(nome, s["pedido"])
            fila.agir(nome, "aprovar", s["pedido"])
        fila.configurar_time("dupla", PERFIS, 3)
        return fila

    def criar(self, anterior=None):
        opcoes = dict(equipe="dupla", versao=1, base="base")
        if anterior is None:
            return self.f.analise(*PAR, "criar", **opcoes)
        return self.agir(anterior, "reiniciar", **opcoes)

    def agir(self, s, acao="processar", **extras):
        return self.f.analise(*PAR, acao, pedido=s["pedido"], **extras)

    def test_recibos_diferentes_entre_rodadas_e_projetos_releitura_sem_envio(self):
        s = self.agir(self.criar())
        um, dois = s["tentativas"]
        self.assertEqual((um["executor"], um["revisao_executor"], um["modelo_ia"]), ("wolf-local", VERSAO_EXECUTOR, None))
        codigos = {t[k] for t in (um, dois) for k in ("reserva", "recibo")}
        self.assertEqual(len(codigos), 4)
        nova = self.agir(self.criar(self.agir(s, "aprovar")))
        self.assertNotEqual(nova["tentativas"][0]["reserva"], um["reserva"])
        self.f = self.preparar("beta")
        outra = self.agir(self.criar())
        self.assertNotEqual(outra["tentativas"][0]["reserva"], um["reserva"])
        f = self.abrir()
        with patch("wolf_engine.LocalConnector.call", side_effect=AssertionError("coleta")), \
                patch("packages.agents.analise.despachar", side_effect=AssertionError("repetição")):
            for campo in ("reserva", "recibo"):
                codigo = um[campo]
                self.assertRegex(codigo, "^[0-9a-f]{64}$")
                r = f.conferir_tentativa(*PAR, 1, codigo)
                self.assertEqual((r["tipo"], r["numero"], r["regra"], r["tem_recibo"], r["desfecho"]),
                                 (campo, 1, "cobertura", True, "confirmada"))
                self.assertFalse({"usuario", "achados", "consultas", "itens"}.intersection(r))
                with self.assertRaises(ValueError):
                    self.f.conferir_tentativa(*PAR, 1, codigo)
                for n, invalido in ((2, codigo), (True, codigo), (0, codigo), (1, codigo[:12]),
                                    (1, "g" * 64), (1, None), (1, "0" * 64)):
                    with self.subTest(n=n, campo=campo), self.assertRaises(ValueError):
                        f.conferir_tentativa(*PAR, n, invalido)
        f.proteger("gestor", token_urlsafe(24))
        with self.assertRaises(PermissionError):
            self.abrir().conferir_tentativa(*PAR, 1, um["recibo"])
        self.assertTrue(f.conferir_tentativa(*PAR, 1, um["recibo"])["tem_recibo"])

    def test_falha_conhecida_tem_recibo_e_bloqueia_alternativa(self):
        anterior = None
        motivos = ((execucao.TurnoCancelado, "turno_cancelado"), (execucao.RespostaOmitida, "omitida"),
                   (execucao.TurnoInterrompido, "interrompida"), (RuntimeError, "rejeitada"))
        for erro, motivo in motivos:
            s = self.criar(anterior)
            with self.subTest(motivo=motivo), patch("packages.agents.analise.despachar",
                                                    side_effect=erro("conteudo-privado")) as enviar:
                r = self.agir(s)
                self.assertEqual((r["estado"], r["impedimento"], r["saldo"]), ("bloqueada", motivo, 2))
                tentativa, = r["tentativas"]
                recibo = self.abrir().conferir_tentativa(*PAR, r["rodada"], tentativa["recibo"])
                self.assertEqual((recibo["desfecho"], recibo["tem_recibo"]), (motivo, True))
                for acao in ("resolver", "passo", "processar"):
                    with self.assertRaises(PermissionError):
                        self.agir(r, acao)
                enviar.assert_called_once()
                anterior = self.agir(r, "cancelar")
        grupo, = consumo(self.abrir().revisoes())
        self.assertEqual(grupo["desfechos"], {motivo: 1 for _, motivo in motivos})
        self.assertEqual((grupo["falhas"], grupo["sem_recibo"], grupo["reservas"]), (4, 0, 4))
        with closing(sqlite3.connect(self.f.indice)) as db:
            for dados, in db.execute("SELECT dados FROM analises"):
                self.assertNotIn("conteudo-privado", dados)

    def test_retorno_sem_commit_mantem_reserva_sem_recibo_apos_resolucao(self):
        def cortar(fase, etapa):
            if fase == "apos_retorno":
                raise InterruptedError()

        with self.assertRaises(InterruptedError):
            self.agir(self.criar(), corte=cortar)
        self.f = self.abrir()
        s = self.f.analise(*PAR)
        t, = s["tentativas"]
        self.assertIsNone(t["recibo"])
        r = self.f.conferir_tentativa(*PAR, 1, t["reserva"])
        self.assertEqual((r["estado_rodada"], r["tem_recibo"], r["duracao_ms"]), ("incerta", False, None))
        resolvida = self.agir(s, "resolver")
        self.assertEqual((resolvida["saldo"], resolvida["proximo_provedor"]), (2, "acp"))
        r = self.f.conferir_tentativa(*PAR, 1, t["reserva"])
        self.assertEqual((r["desfecho"], r["tem_recibo"]), ("incerta", False))

    def test_recusa_lacuna_antes_de_conferir_exportar_ou_reservar_outro_turno(self):
        with self.assertRaises(ValueError):
            self.f.conferir_tentativa(*PAR, 1, "0" * 64)
        anterior = self.agir(self.criar(), "cancelar")
        s = self.agir(self.criar(anterior), "passo")
        codigo = s["tentativas"][0]["recibo"]
        with closing(sqlite3.connect(self.f.indice)) as db, db:
            db.execute("DELETE FROM analises WHERE rodada=1")
        with patch("packages.agents.analise.despachar", side_effect=AssertionError("envio")):
            with self.assertRaises(ValueError):
                self.f.revisoes()
            with self.assertRaises(ValueError):
                self.f.conferir_tentativa(*PAR, 2, codigo)
            with self.assertRaises(ValueError):
                self.f.exportar_analise(*PAR, self.pasta / "invalido.csv", rodada=2)
            with self.assertRaises(ValueError):
                self.agir(s)
        with closing(sqlite3.connect(self.f.indice)) as db:
            self.assertEqual(db.execute("SELECT resumo FROM analises").fetchone(), (s["pedido"],))

    def test_recusa_evento_futuro_ao_consultar_rodada_mais_antiga(self):
        anterior = self.agir(self.agir(self.criar(), "passo"), "cancelar")
        codigo = anterior["tentativas"][0]["recibo"]
        self.f = Fila(self.pasta, "local", "alpha", relogio=lambda: 200)
        self.criar(anterior)
        # Índice incoerente, embora o relógio externo não tenha regredido em relação ao projeto.
        with closing(sqlite3.connect(self.f.indice)) as db, db:
            db.execute("UPDATE projeto SET instante=100")
        with self.assertRaises(ValueError):
            self.abrir().conferir_tentativa(*PAR, 1, codigo)

    def test_executor_incompativel_nao_consumira_tentativa(self):
        s = self.criar()
        falso = dict(execucao.identidade("local"), modelo_ia="desconhecido")
        with patch("packages.core.execucao.identidade", return_value=falso), \
                patch("packages.agents.analise.despachar", side_effect=AssertionError("envio")), self.assertRaises(ValueError):
            self.agir(s)
        self.assertEqual(self.abrir().analise(*PAR), s)
        with closing(sqlite3.connect(self.f.indice)) as db:
            self.assertEqual(db.execute("SELECT versao FROM projeto").fetchone(), (5,))

    def test_edicao_ou_troca_de_recibo_mesmo_com_novo_resumo_externo(self):
        s = self.agir(self.criar())
        with closing(sqlite3.connect(self.f.indice)) as db:
            inicial, = db.execute("SELECT dados FROM analises").fetchone()
            for alvo, chave, valor in ((1, "modelo_ia", "outro"), (2, "duracao_ms", 99999),
                                       (2, "selo", s["tentativas"][1]["recibo"]),
                                       (0, "instante", 99), (None, "inicio_execucao", True)):
                dados = json.loads(inicial)
                trecho = dados if alvo is None else dados["eventos"][alvo]
                trecho[chave] = valor
                with db:
                    db.execute("UPDATE analises SET dados=?,resumo=?", (json.dumps(dados), chave_registro(dados)))
                with self.subTest(chave=chave), self.assertRaises(ValueError):
                    self.abrir().conferir_tentativa(*PAR, 1, s["tentativas"][0]["reserva"])
                with self.assertRaises(ValueError):
                    self.abrir().revisoes()
                with self.assertRaises(ValueError):
                    salvar(self.f, self.pasta / chave)


class ConsumoTest(unittest.TestCase):
    def test_acp_nao_identifica_executor(self):
        comum = dict(etapa="integridade", provedor="acp", modelo="cobertura", estado="confirmada", duracao_ms=3)
        atual = dict(comum, **execucao.identidade("acp"))
        referencia = dict(comum, executor="hermes-acp", revisao_executor="rev", modelo_ia="custom:synthetic")
        grupos = consumo([dict(equipe="dupla", versao=1, tentativas=[comum, atual, atual, referencia])])
        self.assertEqual({g["executor"]: g["confirmadas"] for g in grupos},
                         {None: 1, "wolf-acp": 2, "hermes-acp": 1})
