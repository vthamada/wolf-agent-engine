"""Contrato da interface sintética com dados e relógio descartáveis."""

from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tests.test_ia import LOCAL, perfis
from packages.orchestration.fila import Fila
from packages.providers.ia import Homologacao
from apps.studio.mesa_ui import ErroMesa, Mesa


class TestMesaUI(TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.agora = 100
        self.fila = Fila(self.raiz, "local", "piloto", relogio=lambda: self.agora)
        self.fila.configurar_time("piloto", LOCAL, 2)
        self.h = Homologacao(self.fila)
        self.perfis = perfis(("claude-code", 1), ("antigravity", 1))
        self.h.salvar("piloto", 1, 0, 0, self.perfis)
        self.mesa = Mesa(self.fila)
        self.nova = dict(acao="nova", codigo="lote-1", prioridade=2, fonte="nenhuma")
        self.config = dict(acao="configurar", versao=1, revisao=1, topo=1, perfis=self.perfis)
        self.enterContext(patch("packages.providers.assinaturas._cliente", side_effect=AssertionError))

    def agir(self, estado, etapa):
        detalhe = estado["detalhe"]
        return self.mesa.executar(dict(acao="agir", codigo=detalhe["codigo"],
                                       pedido=detalhe["pedido"], etapa=etapa))

    def test_operar_e_reabrir_sem_repetir(self):
        vazio = self.mesa.executar(dict(acao="estado"))
        self.assertEqual(set(vazio), {"equipe", "painel", "dialogo", "historico", "consumo", "missoes", "detalhe"})
        self.assertIsNone(vazio["detalhe"])
        s = self.mesa.executar(self.nova)
        self.assertEqual(s, self.mesa.executar(self.nova))
        pronta = self.agir(s, "autorizar")
        with self.assertRaises(ErroMesa):
            self.agir(s, "autorizar")
        revisao = self.agir(pronta, "processar")
        self.assertEqual(revisao["detalhe"]["estado"], "aprovacao")
        final = self.agir(revisao, "aprovar")
        self.assertEqual(final["detalhe"]["estado"], "concluida")
        self.assertEqual(final["detalhe"]["leituras"], 10)
        self.assertEqual(len(final["detalhe"]["resultados"]), 10)
        self.assertNotIn("escopo", final["detalhe"])
        for evento in final["detalhe"]["trilha"]:
            self.assertLessEqual(evento.keys(), {"item", "attempt", "outcome", "time", "acao"})
        self.assertEqual(Mesa(self.fila).executar(dict(acao="estado", codigo="lote-1")), final)

    def test_espera_429_e_pedido_antigo(self):
        s = self.mesa.executar(dict(self.nova, fonte="transitoria"))
        pronta = self.agir(s, "autorizar")
        espera = self.agir(pronta, "processar")
        self.assertEqual(espera["detalhe"]["estado"], "espera")
        with self.assertRaises(ErroMesa):
            self.agir(espera, "processar")
        self.agora = espera["detalhe"]["proximo"]
        with self.assertRaises(ErroMesa):
            self.agir(pronta, "processar")
        self.assertEqual(self.agir(espera, "processar")["detalhe"]["leituras"], 11)

    def test_recusa_leitura_que_tem_recibo_recuperavel(self):
        estado = self.agir(self.mesa.executar(self.nova), "autorizar")
        atual = self.fila.ver("lote-1")
        with patch.object(Fila, "ver", return_value=dict(atual, leitura_recuperavel=True)):
            self.assertEqual(self.mesa.executar(dict(acao="estado", codigo="lote-1"))["detalhe"]["acoes"], [])
            for etapa in ("processar", "avancar", "cancelar"):
                with self.assertRaises(ErroMesa):
                    self.agir(estado, etapa)
        self.assertEqual(self.fila.ver("lote-1"), atual)

    def test_consultar_rodada_arquivada_sem_reexecutar(self):
        self.mesa.executar(dict(acao="cooperar", agente="integridade", versao=1, revisao=1))
        atual = self.mesa.executar(dict(self.config, perfis=perfis(("codex", 3), ("antigravity", 3))))
        with patch("packages.providers.dupla_ia.integridade", side_effect=AssertionError):
            anterior = Mesa(self.fila).executar(dict(acao="rodada", revisao=1))
        self.assertEqual(anterior["estado"], "arquivada")
        self.assertIsNone(anterior["proximo"])
        self.assertNotIn("variacao", anterior["passos"])
        passo = anterior["passos"]["integridade"]
        self.assertEqual(passo["recibo"]["provedor"], "claude-code")
        self.assertEqual(set(passo["recibo"]), {"provedor", "estado", "instante"})
        self.assertEqual(passo["parecer"]["pedidos"], ["r00005"])
        self.assertEqual(self.mesa.executar(dict(acao="estado")), atual)

    def test_limites_da_consulta_de_rodada(self):
        for rev in (None, True, "1", 0, -1, 2, 2**63):
            with self.assertRaises(ErroMesa):
                self.mesa.executar(dict(acao="rodada", revisao=rev))
        for extra in (dict(equipe="outra"), dict(agente="integridade"), dict(codigo="lote-1")):
            with self.assertRaises(ErroMesa):
                self.mesa.executar(dict(acao="rodada", revisao=1, **extra))

    def test_cooperar_alterar_e_impedir_sobrescrita(self):
        d = dict(acao="cooperar", agente="integridade", versao=1, revisao=1)
        s = self.mesa.executar(d)
        self.assertEqual(s, self.mesa.executar(d))
        self.assertEqual(s["dialogo"]["proximo"], "variacao")
        final = self.mesa.executar(dict(d, agente="variacao"))
        self.assertEqual(final["dialogo"]["estado"], "concluida")
        self.assertEqual(len(final["historico"]), 2)
        self.assertEqual(final["consumo"]["grupos"], [])
        nova = dict(self.config, perfis=perfis(("codex", 2), ("antigravity", 3)))
        alterada = self.mesa.executar(nova)
        self.assertEqual(alterada["painel"]["revisao"], 2)
        self.assertEqual(alterada["painel"]["perfis"]["variacao"]["saldo"], 2)
        self.assertEqual(alterada["painel"]["externo"]["saldo"], 0)
        for pedido in (nova, d):
            with self.assertRaises(ErroMesa):
                self.mesa.executar(pedido)

    def test_sem_acesso_a_limites_reais_ou_api(self):
        self.h.salvar("piloto", 1, 1, 34, perfis(("codex", 1), ("claude-code", 2)))
        antes = self.h.limitar("piloto", 1, 2, 0, 2, 1, 0)
        with self.assertRaises(ErroMesa):
            self.mesa.executar(dict(self.config, topo=2, revisao=2))
        self.assertEqual(self.h.painel("piloto"), antes)
        self.h.limitar("piloto", 1, 2, 1, 0, 0, 0)
        atual = self.mesa.executar(dict(self.config, topo=2, revisao=2))
        self.assertEqual(atual["painel"]["teto"], 34)

    def test_recusa_campos_livres_e_tipos_invalidos(self):
        for dados in (None, [], {}, dict(acao=[]), dict(acao="estado", codigo=None),
                      dict(acao="estado", projeto="outro"), dict(self.nova, prioridade=True),
                      dict(self.nova, codigo="../arquivo"), dict(self.nova, arquivo="isca"),
                      dict(self.nova, fonte="arquivo"), dict(acao="clientes"), dict(acao="provar-codex"),
                      dict(self.config, topo=None), dict(self.config, versao=True), dict(self.config, teto=500),
                      dict(self.config, perfis=perfis(("openai", 1), ("claude-code", 1))),
                      dict(self.config, perfis=perfis(("codex", True), ("claude-code", 1))),
                      dict(self.config, perfis=perfis(("codex", 1), ("antigravity", 1001))),
                      dict(self.config, perfis={"integridade": dict(provedor="codex", teto=1, chave="isca"),
                                                "variacao": self.perfis["variacao"]})):
            with self.assertRaises(ErroMesa) as erro:
                self.mesa.executar(dados)
            self.assertNotIn("isca", str(erro.exception))
        self.assertFalse(self.fila.listar())
        self.assertEqual(self.h.painel("piloto")["revisao"], 1)

    def test_recusa_outro_projeto_canal_externo_e_protecao_posterior(self):
        for f in (Fila(self.raiz, "local", "outro"), Fila(self.raiz, "outra", "piloto"),
                  Fila(self.raiz, "local", "piloto", hermes=lambda: None)):
            with self.assertRaises(ErroMesa):
                Mesa(f)
        self.fila.proteger("gestor", token_urlsafe(24))
        with self.assertRaises(ErroMesa):
            Mesa(self.fila)
        for d in (dict(acao="estado"), self.nova, self.config):
            with self.assertRaises(ErroMesa):
                self.mesa.executar(d)
        self.assertFalse(self.fila.listar())

    def test_missao_de_arquivo_bloqueia_toda_a_fila(self):
        arquivo = self.raiz / "entrada.csv"
        arquivo.write_text("item,valor\nisca,100\n", encoding="utf-8")
        self.fila.nova("interna", arquivo=arquivo)
        with self.assertRaises(ErroMesa):
            Mesa(self.fila)
        for d in (dict(acao="estado"), self.nova, self.config):
            with self.assertRaises(ErroMesa) as erro:
                self.mesa.executar(d)
            self.assertNotIn("isca", str(erro.exception))
        self.assertEqual(len(self.fila.listar()), 1)
