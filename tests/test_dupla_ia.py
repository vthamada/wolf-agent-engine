"""Ensaio de cooperação local com assinaturas simuladas e sem rede."""

from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tests.test_ia import LOCAL, perfis, Queda
from packages.orchestration.fila import Fila
from packages.providers import dupla_ia
from packages.providers.ia import Homologacao, ErroIA


class DuplaTest(TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.f = Fila(self.pasta, "org", "piloto")
        self.f.configurar_time("dupla", LOCAL, 2)
        self.h = Homologacao(self.f)
        self.perfis = perfis(("claude-code", 1), ("antigravity", 1))
        self.h.salvar("dupla", 1, 0, 0, self.perfis)
        self.enterContext(patch("packages.providers.assinaturas._cliente", side_effect=AssertionError))
        self.enterContext(patch("packages.providers.assinaturas._provar", side_effect=AssertionError))

    def passo(self, agente, **kw):
        return self.h.cooperar("dupla", 1, 1, agente, **kw)

    def test_encaminhamento_e_reabertura(self):
        self.assertEqual(self.h.dialogo("dupla")["proximo"], "integridade")
        self.assertEqual(self.h.painel("dupla")["formato"], 2)
        primeiro = self.passo("integridade")
        self.assertEqual(self.h.painel("dupla")["formato"], 3)
        etapa = primeiro["passos"]["integridade"]
        self.assertEqual(etapa["recibo"]["provedor"], "claude-code")
        self.assertEqual(etapa["parecer"], dict(achados=[dict(ref="r00006", motivo="ausente")],
                         pedidos=["r00005"], conhecidos=9, zeros=2, leituras=[10, 12, 11]))
        self.assertNotIn("entrega", etapa)
        self.h = Homologacao(Fila(self.pasta, "org", "piloto", existente=True))
        with patch("packages.providers.dupla_ia.run_job", side_effect=AssertionError):
            self.assertEqual(primeiro, self.passo("integridade"))
            segundo = self.passo("variacao")
            self.assertEqual(segundo, self.passo("variacao"))
        self.assertEqual(segundo["estado"], "concluida")
        etapa = segundo["passos"]["variacao"]
        self.assertEqual(etapa["recibo"]["provedor"], "antigravity")
        self.assertEqual(etapa["parecer"], dict(achados=[], respostas=[dict(ref="r00005", motivo="sem_alerta")]))
        self.assertEqual(self.h.consumo("dupla")["grupos"], [])
        recibos = self.h.historico("dupla")
        self.assertEqual(len(recibos), 2)
        for r in recibos:
            self.assertEqual((r["consumo"], r["real"], r["custo"]), (1, 0, None))
            with self.assertRaises(ErroIA):
                self.h.simular("dupla", 1, 1, r["agente"], r["pedido"])

    def test_sem_entrada_confirmada_nao_debita_variacao(self):
        with self.assertRaises(ErroIA):
            self.passo("variacao")
        self.assertEqual(self.h.historico("dupla"), [])
        self.assertEqual(self.h.painel("dupla")["formato"], 2)

    def test_simulacao_avulsa_preserva_o_ultimo_turno_da_resposta(self):
        self.passo("integridade")
        with self.assertRaises(ErroIA):
            self.h.simular("dupla", 1, 1, "variacao", "ab" * 16)
        self.assertEqual(self.passo("variacao")["estado"], "concluida")
        self.assertEqual(len(self.h.historico("dupla")), 2)
        self.assertNotIn("encaminhamento", self.h.painel("dupla")["perfis"]["variacao"])

    def test_saldo_do_segundo_e_perfil_api_bloqueiam_inicio(self):
        for i, segundo in enumerate([("codex", 0), ("gemini", 900)], 1):
            self.h.salvar("dupla", 1, i, 1000, perfis(("claude-code", 2), segundo))
            with self.assertRaises(ErroIA):
                self.h.cooperar("dupla", 1, i+1, "integridade")
        self.assertFalse(self.h.historico("dupla"))

    def test_parecer_e_debito_atomicos(self):
        def cortar(ponto):
            if ponto == "antes_parecer":
                raise Queda

        with self.assertRaises(Queda):
            self.passo("integridade", corte=cortar)
        r, = self.h.historico("dupla")
        self.assertEqual((r["estado"], r["consumo"]), ("incerta", None))
        self.h.conciliar("dupla", r["pedido"])
        estado = self.passo("integridade")
        self.assertEqual(estado["estado"], "bloqueada")
        self.assertIsNone(estado["passos"]["integridade"]["parecer"])
        with self.assertRaises(ErroIA):
            self.passo("variacao")

    def test_formatos_de_clientes_e_recusa_de_erros(self):
        dados = dict(achados=[], respostas=[])
        for provedor in ("codex", "claude-code", "antigravity"):
            resposta = dupla_ia._simular_cliente(provedor, dados)
            self.assertEqual(dupla_ia._extrair(provedor, resposta), dados)
            with self.assertRaises(ValueError):
                dupla_ia._extrair(provedor, dict(resposta, error="descartar"))
        with self.assertRaises(ValueError):
            dupla_ia._extrair("claude-code", dict(type="result", subtype="success", is_error=True))
        with self.assertRaises(ValueError):
            dupla_ia._extrair("codex", dict(type="item.completed", item=dict(type="command_execution")))
        with self.assertRaises(ValueError):
            dupla_ia._extrair("antigravity", dict(status="FAILED", structured_output=dados))

    def test_sem_resposta_ao_pedido_nao_conclui(self):
        self.passo("integridade")
        sem_resposta = dict(status="SUCCESS", structured_output=dict(achados=[], respostas=[]), response="descartar")
        with (patch("packages.providers.dupla_ia._simular_cliente", return_value=sem_resposta),
              self.assertRaises(ErroIA)):
            self.passo("variacao")
        self.assertNotIn(b"descartar", self.h.arquivo.read_bytes())
        self.assertEqual(self.h.dialogo("dupla")["estado"], "bloqueada")

    def test_perfil_novo_nao_reutiliza_parecer_de_outra_revisao(self):
        self.passo("integridade")
        novo = self.h.salvar("dupla", 1, 1, 0, self.perfis)
        self.assertEqual(novo, self.h.painel("dupla"))
        self.assertEqual(self.h.dialogo("dupla", 1)["estado"], "arquivada")
        self.assertEqual(self.h.dialogo("dupla")["passos"], {})
        with self.assertRaises(ErroIA):
            self.passo("variacao")
        with self.assertRaises(ErroIA):
            self.h.cooperar("dupla", 1, 2, "variacao")
        self.assertEqual(novo["perfis"]["integridade"]["saldo"], 0)

    def test_outro_projeto_ou_equipe_nao_recebe_parecer(self):
        self.passo("integridade")
        self.f.configurar_time("outra", LOCAL, 2)
        self.h.salvar("outra", 1, 0, 0, self.perfis)
        with self.assertRaises(ErroIA):
            self.h.dialogo("outra", 1)
        outro = Fila(self.pasta, "org", "outro")
        outro.configurar_time("dupla", LOCAL, 2)
        h = Homologacao(outro)
        h.salvar("dupla", 1, 0, 0, self.perfis)
        self.assertFalse(h.dialogo("dupla")["passos"])
        with self.assertRaises(ErroIA):
            h.cooperar("dupla", 1, 1, "variacao")

    def test_acesso_e_politica_real_preservados(self):
        self.h.salvar("dupla", 1, 1, 0, perfis(("codex", 1), ("claude-code", 1)))
        self.h.limitar("dupla", 1, 2, 0, 2, 2, 0)
        antes = self.h.consumo("dupla")
        self.f.proteger("gestor", token_urlsafe(24))
        with self.assertRaises(PermissionError):
            self.h.cooperar("dupla", 1, 2, "integridade")
        senha = token_urlsafe(24)
        self.f.operador("criar", "op", "operador", senha)
        f = Fila(self.pasta, "org", "piloto", existente=True)
        f.entrar("op", senha)
        Homologacao(f).cooperar("dupla", 1, 2, "integridade")
        self.f.operador("suspender", "op")
        with self.assertRaises(PermissionError):
            Homologacao(f).cooperar("dupla", 1, 2, "variacao")
        self.assertEqual(antes, self.h.consumo("dupla"))
