"""Homologação local. Sem chaves, sessões externas ou consumo de saldo real."""

from pathlib import Path
from contextlib import closing
from secrets import token_urlsafe
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

from packages.providers.contratos_ia import simulada
from packages.orchestration.fila import Fila
from packages.providers.ia import CATALOGO, ErroIA, Homologacao


LOCAL = {
    "integridade": dict(provedor="local", modelo="cobertura", alternativa=None, timeout=15),
    "variacao": dict(provedor="local", modelo="robusto", alternativa=None, timeout=15),
}


def perfis(primeiro, segundo):
    return {agente: dict(provedor=provedor, teto=teto)
            for agente, (provedor, teto) in zip(LOCAL, (primeiro, segundo), strict=True)}


class Queda(Exception):
    pass


class HomologacaoTest(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory(prefix="wolf-ia-")))
        self.agora = 100
        self.fila = self.abrir()
        self.fila.configurar_time("dupla", LOCAL, 2)
        self.h = Homologacao(self.fila)

    def abrir(self, projeto="alpha"):
        return Fila(self.pasta, "local", projeto, relogio=lambda: self.agora)

    def configurar(self, primeiro=("codex", 1), segundo=("claude-code", 1), teto=0, equipe="dupla"):
        atual = self.h.painel(equipe)
        return self.h.salvar(equipe, atual["versao"], atual["revisao"], teto, perfis(primeiro, segundo))

    def executar(self, agente="integridade", pedido=None, *, equipe="dupla", corte=None):
        atual = self.h.painel(equipe)
        return self.h.simular(equipe, atual["versao"], atual["revisao"], agente, pedido or uuid4().hex,
                              corte=corte)

    @staticmethod
    def interromper_reserva(fase):
        if fase == "reserva":
            raise Queda

    def saldo(self, painel, teto, gasto, reservado=0):
        self.assertEqual([painel[k] for k in ("teto", "gasto", "reservado", "saldo")],
                         [teto, gasto, reservado, teto - gasto - reservado])

    def test_sugestao_sem_publicacao_e_limites_zero(self):
        inicial = self.h.painel("dupla")
        self.assertEqual((inicial["equipe"], inicial["versao"], inicial["revisao"]), ("dupla", 1, 0))
        self.saldo(inicial, 0, 0)
        for agente in LOCAL:
            self.saldo(inicial["perfis"][agente], 0, 0)
            with self.assertRaises(ErroIA):
                self.executar(agente)
        self.assertEqual(Homologacao(self.abrir()).painel("dupla"), inicial)
        self.configurar(("codex", 0), ("openai", 0))
        for agente in LOCAL:
            with self.assertRaises(ErroIA):
                self.executar(agente)
        self.saldo(self.h.painel("dupla"), 0, 0)

    def test_livro_ausente_nao_renova_saldo(self):
        self.configurar()
        self.executar()
        self.h.arquivo.rename(self.pasta / "guardado.sqlite")
        with self.assertRaises(ErroIA):
            self.h.painel("dupla")
        with self.assertRaises(ErroIA):
            self.h.salvar("dupla", 1, 0, 0, perfis(("codex", 1), ("codex", 1)))
        self.assertFalse(self.h.arquivo.exists())

    def test_outra_equipe_nao_sobrescreve_teto_atualizado(self):
        self.fila.configurar_time("outra", LOCAL, 2)
        a = self.configurar(teto=500)
        self.h.salvar("outra", 1, 0, 100, perfis(("codex", 1), ("antigravity", 1)), topo=a["topo"])
        with self.assertRaises(ErroIA):
            self.h.salvar("dupla", 1, a["revisao"], 500, perfis(("codex", 1), ("codex", 1)), topo=a["topo"])
        self.assertEqual(self.h.painel("dupla")["teto"], 100)

    def test_assinaturas_separadas_da_verba_e_sem_renovacao_por_troca(self):
        self.configurar()
        pedido = uuid4().hex
        recibo = self.executar(pedido=pedido)
        self.assertIsNone(recibo["custo"])
        self.assertIsNone(recibo["entrada"])
        self.assertIsNone(recibo["saida"])
        self.assertEqual(self.executar(pedido=pedido), recibo)
        self.assertEqual(self.h.historico("dupla"), [recibo])
        with self.assertRaises(ErroIA):
            self.executar("variacao", pedido=pedido)
        self.h = Homologacao(self.abrir())
        self.configurar(("antigravity", 1), ("claude-code", 1))
        with self.assertRaises(ErroIA):
            self.executar()
        self.executar("variacao")
        painel = self.h.painel("dupla")
        self.saldo(painel, 0, 0)
        for agente in LOCAL:
            self.saldo(painel["perfis"][agente], 1, 1)
            self.saldo(painel["perfis"][agente]["externo"], 0, 0)
        self.assertEqual(self.fila.times()[0]["perfis"], LOCAL)

    def test_tres_tarifas_com_arredondamento_por_sonda(self):
        # Base independente. 24 tokens de entrada e 4 de saída, incluindo raciocínio.
        teto = 10_000
        total = 0
        for provedor, custo in (("openai", 5), ("anthropic", 44), ("gemini", 18)):
            with self.subTest(provedor=provedor):
                self.configurar((provedor, teto), ("codex", 1), teto)
                r = self.executar()
                self.assertEqual((r["entrada"], r["saida"], r["custo"]), (24, 4, custo))
                total += custo
                painel = self.h.painel("dupla")
                self.saldo(painel, teto, total)
                self.saldo(painel["perfis"]["integridade"], teto, total)
                self.saldo(painel["perfis"]["variacao"], 1, 0)
        self.executar("variacao")
        self.saldo(self.h.painel("dupla"), teto, total)

    def test_reserva_exige_teto_suficiente_antes_da_sonda(self):
        reserva = CATALOGO["openai"]["reserva"]
        self.assertGreater(reserva, 5)
        antes = self.configurar(("openai", reserva), ("openai", 2 * reserva), 2 * reserva)
        self.executar()
        self.saldo(self.h.painel("dupla"), 2 * reserva, 5)
        with self.assertRaises(ErroIA):
            self.executar()
        self.executar("variacao")
        self.saldo(self.h.painel("dupla"), antes["teto"], 10)

    def test_reserva_em_uma_equipe_bloqueia_outra_mas_nao_outro_projeto(self):
        reserva = CATALOGO["anthropic"]["reserva"]
        self.fila.configurar_time("outra", LOCAL, 2)
        for equipe in ("dupla", "outra"):
            self.configurar(("anthropic", reserva), ("codex", 1), reserva, equipe)
        pedido = uuid4().hex

        with self.assertRaises(Queda):
            self.executar(pedido=pedido, corte=self.interromper_reserva)
        self.h = Homologacao(self.abrir())
        for equipe in ("dupla", "outra"):
            self.saldo(self.h.painel(equipe), reserva, 0, reserva)
            with self.assertRaises(ErroIA):
                self.executar(equipe=equipe)
        self.assertEqual(self.executar(pedido=pedido)["estado"], "incerta")
        self.executar("variacao")
        self.saldo(self.h.painel("dupla"), reserva, 0, reserva)
        beta = self.abrir("beta")
        beta.configurar_time("dupla", LOCAL, 2)
        self.h = Homologacao(beta)
        self.configurar(("anthropic", reserva), ("codex", 1), reserva)
        self.assertEqual(self.executar(pedido=pedido)["custo"], 44)
        self.saldo(self.h.painel("dupla"), reserva, 44)
        self.saldo(Homologacao(self.fila).painel("dupla"), reserva, 0, reserva)

    def test_incerta_bloqueia_mesmo_com_saldo(self):
        self.configurar(("codex", 3), ("antigravity", 1))
        pedido = uuid4().hex

        with self.assertRaises(Queda):
            self.executar(pedido=pedido, corte=self.interromper_reserva)
        self.h = Homologacao(self.abrir())
        self.assertEqual(self.executar(pedido=pedido)["estado"], "incerta")
        with self.assertRaises(ErroIA):
            self.executar()
        self.executar("variacao")
        painel = self.h.painel("dupla")
        self.saldo(painel, 0, 0)
        self.saldo(painel["perfis"]["integridade"], 3, 0, 1)
        self.saldo(painel["perfis"]["variacao"], 1, 1)
        with self.assertRaises(ErroIA):
            self.configurar()
        recibo = self.h.conciliar("dupla", pedido)
        self.assertEqual((recibo["estado"], recibo["consumo"], recibo["custo"]), ("conciliada", 1, None))
        self.assertEqual(self.executar(pedido=pedido), recibo)
        self.executar()
        self.saldo(self.h.painel("dupla")["perfis"]["integridade"], 3, 2)

    def test_resposta_sem_uso_bloqueia_e_conciliacao_desconta_maximo(self):
        reserva = CATALOGO["openai"]["reserva"]
        self.configurar(("openai", reserva), ("codex", 1), reserva)
        pedido = uuid4().hex
        with (patch("packages.providers.contratos_ia.simulada", return_value={"error": "nao-gravar"}),
              self.assertRaises(ErroIA) as falha):
            self.executar(pedido=pedido)
        self.assertNotIn("nao-gravar", str(falha.exception))
        self.h = Homologacao(self.abrir())
        incerta, = self.h.historico("dupla")
        self.assertEqual((incerta["estado"], incerta["custo"]), ("incerta", None))
        self.saldo(self.h.painel("dupla"), reserva, 0, reserva)
        recibo = self.h.conciliar("dupla", pedido)
        self.assertEqual((recibo["estado"], recibo["custo"], recibo["saida"]), ("conciliada", reserva, None))
        with self.assertRaises(ErroIA):
            self.h.conciliar("dupla", pedido)
        with self.assertRaises(ErroIA):
            self.executar()
        self.saldo(self.h.painel("dupla"), reserva, reserva)
        self.assertEqual(self.h.historico("dupla"), [recibo])
        self.assertNotIn(b"nao-gravar", self.h.arquivo.read_bytes())

    def test_uso_valido_com_resposta_errada_consume_sem_guardar_texto(self):
        reserva = CATALOGO["anthropic"]["reserva"]
        self.configurar(("anthropic", reserva), ("codex", 1), reserva)
        r = simulada("anthropic", CATALOGO["anthropic"]["modelo"])
        r["content"][0]["text"] = "nao-gravar"
        with patch("packages.providers.contratos_ia.simulada", return_value=r):
            recibo = self.executar()
        self.assertEqual((recibo["estado"], recibo["custo"]), ("invalida", 44))
        self.saldo(self.h.painel("dupla"), reserva, 44)
        self.assertNotIn(b"nao-gravar", self.h.arquivo.read_bytes())

    def test_corte_na_confirmacao_reenvio_sem_nova_reserva(self):
        reserva = CATALOGO["gemini"]["reserva"]
        self.configurar(("gemini", reserva), ("antigravity", 1), reserva)
        pedido = uuid4().hex
        fases = []

        def corte(fase):
            fases.append(fase)
            if fase == "confirmacao":
                raise Queda

        with self.assertRaises(Queda):
            self.executar(pedido=pedido, corte=corte)
        self.h = Homologacao(self.abrir())
        recibo = self.executar(pedido=pedido, corte=corte)
        self.assertEqual(fases, ["reserva", "confirmacao"])
        self.assertEqual((recibo["entrada"], recibo["saida"], recibo["custo"]), (24, 4, 18))
        self.saldo(self.h.painel("dupla"), reserva, 18)
        with self.assertRaises(ErroIA):
            self.executar()

    def test_perfis_antigos_nao_autorizam_simulacao_ou_sobrescrita(self):
        a = self.configurar()
        b = self.configurar(("codex", 2), ("claude-code", 1))
        self.assertGreater(b["revisao"], a["revisao"])
        janela = Homologacao(self.abrir())
        with self.assertRaises(ErroIA):
            janela.salvar("dupla", 1, a["revisao"], 0, perfis(("codex", 4), ("claude-code", 1)))
        with self.assertRaises(ErroIA):
            janela.simular("dupla", 1, a["revisao"], "integridade", uuid4().hex)
        self.assertEqual(janela.painel("dupla"), b)
        self.fila.configurar_time("dupla", LOCAL, 3, versao=1)
        with self.assertRaises(ErroIA):
            janela.simular("dupla", 1, b["revisao"], "integridade", uuid4().hex)

    def test_perfis_recusam_credenciais_carga_e_limites_invalidos(self):
        for campo, valor in (("chave", "nao-gravar"), ("url", "nao-gravar"), ("provedor", "nao-gravar"),
                             ("teto", -1), ("teto", True), ("teto", 0.1)):
            p = perfis(("codex", 1), ("claude-code", 1))
            p["integridade"][campo] = valor
            with self.assertRaises((ErroIA, ValueError)) as falha:
                self.h.salvar("dupla", 1, 0, 0, p)
            self.assertNotIn("nao-gravar", str(falha.exception))
        self.assertEqual(self.h.painel("dupla")["revisao"], 0)
        for arquivo in self.pasta.rglob("*.sqlite"):
            self.assertNotIn(b"nao-gravar", arquivo.read_bytes())

    def test_protegido_gestor_configura_operador_simula_auditor_le(self):
        self.fila.proteger("gestor", token_urlsafe(24))
        contas = {}
        for papel in ("operador", "auditor", "supervisor"):
            senha = token_urlsafe(24)
            self.fila.operador("criar", papel, papel, senha)
            conta = self.abrir()
            conta.entrar(papel, senha)
            contas[papel] = Homologacao(conta)
        s = self.configurar()
        op, auditor = contas["operador"], contas["auditor"]
        self.h.limitar("dupla", 1, 1, 0, 1, 1, 0)
        self.assertEqual(auditor.consumo("dupla")["projeto"]["teto"], 1)
        for h in contas.values():
            with self.assertRaises(PermissionError):
                h.limitar("dupla", 1, 1, 1, 20, 20, 0)
        for h in (op, auditor):
            with self.assertRaises(PermissionError):
                h.salvar("dupla", 1, s["revisao"], 0, perfis(("codex", 3), ("claude-code", 3)))
        for h in (self.h, auditor):
            with self.assertRaises(PermissionError):
                h.simular("dupla", 1, s["revisao"], "integridade", uuid4().hex)
        op.simular("dupla", 1, s["revisao"], "integridade", uuid4().hex)
        self.saldo(auditor.painel("dupla")["perfis"]["integridade"], 1, 1)
        pedido = uuid4().hex
        with self.assertRaises(Queda):
            op.simular("dupla", 1, s["revisao"], "variacao", pedido, corte=self.interromper_reserva)
        for h in (self.h, op, auditor):
            with self.assertRaises(PermissionError):
                h.conciliar("dupla", pedido)
        self.saldo(auditor.painel("dupla")["perfis"]["variacao"], 1, 0, 1)
        contas["supervisor"].conciliar("dupla", pedido)
        self.fila.operador("suspender", "operador")
        with self.assertRaises(PermissionError):
            op.simular("dupla", 1, s["revisao"], "variacao", uuid4().hex)
        self.saldo(auditor.painel("dupla")["perfis"]["variacao"], 1, 1)

    def cliente(self):
        quota = self.enterContext(patch("packages.providers.assinaturas.exigir_franquia"))
        chamada = self.enterContext(patch("packages.providers.assinaturas._provar", return_value=(9, 2, True)))
        return quota, chamada

    def test_ultimo_turno_nao_pode_ser_gasto_por_duas_equipes(self):
        quota, chamada = self.cliente()
        self.configurar()
        self.fila.configurar_time("outra", LOCAL, 2)
        self.configurar(equipe="outra")
        self.h.limitar("dupla", 1, 1, 0, 1, 2, 0)
        self.h.limitar("outra", 1, 2, 1, 1, 1, 0)
        with self.assertRaises(ErroIA):
            self.h.limitar("dupla", 1, 1, 1, 5, 3, 0)
        with self.assertRaises(ErroIA):
            self.h.provar_codex("dupla", 1, 1, "integridade", uuid4().hex, politica=1)
        quota.assert_not_called()
        pedido = uuid4().hex
        recibo = self.h.provar_codex("dupla", 1, 1, "integridade", pedido, politica=2)
        self.assertEqual(recibo["politica"], 2)
        self.h = Homologacao(self.abrir())
        self.assertEqual(self.h.historico("dupla"), [recibo])
        for equipe, revisao in (("dupla", 1), ("outra", 2)):
            painel = self.h.painel(equipe)
            self.saldo(painel["externo"], 1, 1)
            externo = painel["perfis"]["integridade"]["externo"]
            self.assertEqual((externo["saldo"], externo["disponivel"]), (1, 0))
            with self.assertRaises(ErroIA):
                self.h.provar_codex(equipe, 1, revisao, "integridade", uuid4().hex, politica=2)
        self.executar(equipe="outra")
        quota.assert_called_once()
        chamada.assert_called_once()

    def test_alterar_simulacao_nao_autoriza_turnos_reais(self):
        quota, chamada = self.cliente()
        self.configurar()
        self.h.limitar("dupla", 1, 1, 0, 3, 1, 0)
        painel = self.configurar(("codex", 1000), ("codex", 1000))
        for agente in LOCAL:
            self.saldo(painel["perfis"][agente]["externo"], 0, 0)
            with self.assertRaises(ErroIA):
                self.h.provar_codex("dupla", 1, 2, agente, uuid4().hex, politica=1)
        quota.assert_not_called()
        chamada.assert_not_called()

    def test_limites_invalidos_e_outras_assinaturas(self):
        self.configurar()
        for limites in ((0, 1, True, 0), (0, 1, 0, 1), (0, 1001, 0, 0), (False, 1, 1, 0), (0, -1, 0, 0)):
            with self.assertRaises(ErroIA):
                self.h.limitar("dupla", 1, 1, *limites)
        self.assertEqual(self.h.painel("dupla")["externo"]["politica"], 0)

    def test_sem_recibo_bloqueia_projeto_ate_conciliar(self):
        quota, chamada = self.cliente()
        self.configurar(("codex", 0), ("codex", 0))
        self.h.limitar("dupla", 1, 1, 0, 2, 1, 1)
        pedido = uuid4().hex
        chamada.side_effect = TimeoutError()
        with self.assertRaises(ErroIA):
            self.h.provar_codex("dupla", 1, 1, "integridade", pedido, politica=1)
        self.h = Homologacao(self.abrir())
        self.saldo(self.h.painel("dupla")["externo"], 2, 0, 1)
        with self.assertRaises(ErroIA):
            self.h.provar_codex("dupla", 1, 1, "variacao", uuid4().hex, politica=1)
        quota.assert_called_once()
        self.h.conciliar("dupla", pedido)
        chamada.side_effect = None
        self.h.provar_codex("dupla", 1, 1, "variacao", uuid4().hex, politica=1)
        self.saldo(self.h.painel("dupla")["externo"], 2, 2)
        a, b = self.h.consumo("dupla")["grupos"]
        self.assertEqual((a["sem_medicao"], a["entrada_medida"], b["entrada_medida"]), (1, None, 9))

    def test_migracao_sem_renovacao_e_historico_acima_de_cem(self):
        self.configurar()
        # Reconstruir localmente o esquema anterior sem depender de uma conta ou de arquivo do piloto.
        with closing(sqlite3.connect(self.h.arquivo)) as db, db:
            db.execute("BEGIN")
            db.execute("DROP TABLE autorizacoes")
            db.execute("DROP TABLE limites")
            db.execute("UPDATE origem SET formato=1")
            for i, estado in enumerate(["incerta", "conciliada", "conciliada", "confirmada"] + ["confirmada"] * 101):
                db.execute("""INSERT INTO provas(pedido,revisao,equipe,agente,provedor,modo,real,instante,
                              estado,reserva,consumo,modelo) VALUES (?,1,'dupla',?,'codex','assinatura',
                              ?,100,?,1,?,'cliente')""", (f"{i:032x}", "integridade" if not i else "variacao",
                                                        int(i < 4), estado, 1 if i else None))
        anterior = self.h.arquivo.read_bytes()
        self.assertEqual(self.h.painel("dupla")["formato"], 1)
        self.assertEqual(self.h.historico("dupla")[0]["estado"], "incerta")
        self.assertEqual(self.h.arquivo.read_bytes(), anterior)
        with self.assertRaises(ErroIA):
            self.h.limitar("dupla", 1, 1, 0, 4, 4, 2)
        self.assertEqual(self.h.painel("dupla")["formato"], 1)
        painel = self.h.limitar("dupla", 1, 1, 0, 4, 4, 0)
        self.assertEqual(painel["formato"], 2)
        self.saldo(painel["externo"], 4, 3, 1)
        self.assertEqual(sum(g["conciliadas"] for g in self.h.consumo("dupla")["grupos"]), 2)
        self.h.conciliar("dupla", "0" * 32)
        self.saldo(Homologacao(self.abrir()).painel("dupla")["externo"], 4, 4)
        with closing(sqlite3.connect(self.h.arquivo)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM provas").fetchone()[0], 105)
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
