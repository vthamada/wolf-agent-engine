"""Roteiro do diário pela mesma fronteira acionada pelo navegador, sem dados reais."""
from base64 import b64encode
import json
from unittest import TestCase
from unittest.mock import patch

import test_homologacao16 as base
from wolf_local.diario_ui import executar
from wolf_local.fila import Fila


def anexar(**itens):
    return {nome: b64encode(dados).decode("ascii") for nome, dados in itens.items()}


class DiarioTeste(TestCase):
    setUp = base.HomologacaoTeste.setUp

    def registrar(self, papel, acao, **campos):
        pedido = dict(acao=acao, versao=self.v, **campos)
        evento = executar(self.usuarios[papel], pedido)
        self.assertEqual(evento["versao"], self.v + 1)
        self.assertFalse(evento["implantado"] or evento["aceite_registrado"])
        self.v += 1
        return evento

    def test_rota_completa_sem_devolver_arquivos(self):
        gesto = self.usuarios["gestor"]
        inicial = executar(gesto, dict(acao="estado"))
        self.assertEqual({p["papel"] for p in inicial["responsaveis"]}, {"operador", "auditor", "supervisor"})
        self.assertNotIn("responsaveis", executar(self.usuarios["operador"], dict(acao="estado")))
        self.registrar("gestor", "preparar", **self.avaliar, confirmar=True)
        self.registrar("operador", "iniciar")
        self.t += 31
        self.registrar("operador", "concluir", erros=0, dificuldades=[])
        conferencia = self.registrar("auditor", "conferir", confirmar=True, custo_micros_usd=0,
            arquivos=anexar(relatorio=self.html, avaliacao=json.dumps(self.revisao).encode()))
        self.assertEqual(conferencia["conferencia"]["ensaio"]["teste"], 4)
        self.assertNotIn("avaliacao", conferencia["conferencia"])
        self.assertFalse(conferencia["conferencia"]["ensaio"]["ativada"])
        resultado = self.registrar("auditor", "auditar", confirmar=True,
                                  arquivos=anexar(**self.provas), **self.auditar)
        self.assertEqual(resultado["pendencias"], [])
        self.assertNotIn("provas", resultado)
        self.registrar("supervisor", "decidir", decisao="aceitar", confirmar=True)
        historia = executar(gesto, dict(acao="estado", evento=6))
        self.assertEqual(historia["estado"], "piloto")
        self.assertNotIn("responsaveis", historia)
        for proibido in ("produto-restrito", "nota-privada", "equipe", "arquivos", "escopo"):
            self.assertNotIn(proibido, json.dumps(historia))

    def test_importacao_e_acesso(self):
        g = self.usuarios["gestor"]
        a = self.usuarios["auditor"]
        pedido = dict(acao="conferir", versao=0, custo_micros_usd=None, confirmar=True)
        with patch("wolf_local.diario_ui._arquivos", side_effect=AssertionError):
            with self.assertRaises(PermissionError):
                executar(g, pedido)
            with self.assertRaises(PermissionError):
                executar(Fila(self.raiz, "empresa", "alpha", existente=True, relogio=lambda:self.t), pedido)
        with patch("wolf_local.homologacao.executar", side_effect=AssertionError):
            for anexos in (None, {}, dict(relatorio="../arquivo", avaliacao="AAAA"),
                           dict(relatorio="AQ==", avaliacao="Zh=="),
                           anexar(relatorio=b"x", avaliacao=b"x"*16385),
                           anexar(relatorio=b"x"*(2**20+1), avaliacao=b"x"),
                           anexar(relatorio=b"x", avaliacao=b"x", auxiliar=b"x")):
                with self.assertRaises(ValueError):
                    executar(a, dict(pedido, arquivos=anexos))
            with self.assertRaises(ValueError):
                executar(g, dict(acao="estado", arquivos={}))
            with self.assertRaises(ValueError):
                executar(g, dict(acao="preparar", versao=0, confirmar=1, **self.avaliar))
        self.assertEqual(executar(g, dict(acao="estado"))["versao"], 0)

    def test_separacao_incidente_e_concorrencia(self):
        self.registrar("gestor", "preparar", **self.avaliar, confirmar=True)
        self.registrar("operador", "incidente", motivo="rede", confirmar=True)
        with self.assertRaises(ValueError):
            executar(self.usuarios["auditor"], dict(acao="resolver", versao=1, perda_s=0,
                     arquivos=anexar(recuperacao=b"ok"), confirmar=True))
        with self.assertRaises(ValueError):
            self.registrar("operador", "iniciar")
        self.t += 62
        fim = self.registrar("auditor", "resolver", perda_s=0, arquivos=anexar(recuperacao=b"ok"), confirmar=True)
        self.assertEqual(fim["estado"], "suspensa")
        self.assertFalse(fim["dentro_das_metas"])
        self.assertNotIn("resolucao", fim)
        self.usuarios["gestor"].operador("suspender", "auditor")
        with self.assertRaises(PermissionError):
            executar(self.usuarios["auditor"], dict(acao="estado"))
        declarados = executar(self.usuarios["gestor"], dict(acao="estado"))["responsaveis"]
        self.assertNotIn("auditor", {r["papel"] for r in declarados})
