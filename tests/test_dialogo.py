"""Conferência histórica com referências sintéticas em dois pareceres isolados."""

from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
import os
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from extensions.local.analistas import analisar, validar
from packages.core import VERSAO
from packages.providers import acp, processo


QUALIDADES = [
    ["r00009", "failed", None, "known", None],
    ["r00002", "missing", None, "failed", None],
    ["r00007", "missing", None, "known", None],
    ["r00004", "fora", None, "known", None],
    ["r00001", "known", None, "known", None],
]
PARES = [["r00001", "known", 1, "known", 0]]
HISTORICO = [["r00009", "known", 0, "known", 7], ["r00007", "known", 1, "known", 1.1]]
PRIMEIRO = dict(achados=[dict(ref="r00002", motivo="falhou")], pedidos=["r00007", "r00009"])
SEGUNDO = dict(achados=[dict(ref="r00001", motivo="ficou_zero")],
               respostas=[dict(ref="r00007", motivo="sem_alerta"), dict(ref="r00009", motivo="deixou_zero")])


def _despachar(modo, etapa, modelo, linhas, consulta):
    if modo == "acp":
        return acp.despachar(etapa, modelo, linhas, consulta=consulta)
    return processo.despachar(modo, etapa, modelo, linhas, consulta=consulta)


def _mensagens(mensagens):
    canal = BytesIO()
    for mensagem in mensagens:
        acp._enviar(canal, mensagem)
    canal.seek(0)
    return canal


class DialogoTest(unittest.TestCase):
    def test_dois_pareceres_em_tres_modos_com_mesmo_contrato(self):
        iniciais = deepcopy((QUALIDADES, PARES, HISTORICO))
        for modo in ("local", "processo", "acp"):
            with self.subTest(modo=modo):
                a = _despachar(modo, "integridade", "cobertura", QUALIDADES, [])
                self.assertEqual(a, PRIMEIRO)
                self.assertEqual(sorted(l[0] for l in HISTORICO), a["pedidos"])
                b = _despachar(modo, "variacao", "limiar", PARES, HISTORICO)
                self.assertEqual(b, SEGUNDO)
                self.assertEqual([r["ref"] for r in b["respostas"]], a["pedidos"])
        self.assertEqual((QUALIDADES, PARES, HISTORICO), iniciais)

    def test_sem_consulta_preserva_v1_e_lista_vazia_ativa_v2(self):
        for etapa, modelo, linhas, campo in (
            ("integridade", "cadastro", QUALIDADES, "pedidos"),
            ("variacao", "robusto", PARES, "respostas"),
        ):
            primeiro = analisar(etapa, modelo, linhas)
            self.assertIs(type(primeiro), list)
            self.assertEqual(analisar(etapa, modelo, linhas, consulta=None), primeiro)
            self.assertEqual(analisar(etapa, modelo, [], consulta=[]), {"achados": [], campo: []})
        self.assertEqual(analisar("integridade", "cadastro", QUALIDADES, consulta=[]),
                         dict(achados=PRIMEIRO["achados"] + [dict(ref="r00004", motivo="entrou")],
                              pedidos=PRIMEIRO["pedidos"]))

    def test_modelo_robusto_separa_periodos_e_preserva_achados(self):
        # Juntar as duas distribuições apagaria os dois desvios do respectivo grupo.
        linhas = [[f"r{i:05d}", "known", 100, "known", v] for i, v in enumerate([100] * 4 + [115], 1)]
        historico = [[f"r{i:05d}", "known", 100, "known", v] for i, v in enumerate([160] * 4 + [145], 6)]
        self.assertEqual(analisar("variacao", "robusto", linhas + historico), [])
        aguardado = dict(achados=[dict(ref="r00005", motivo="acima_padrao")],
                         respostas=[dict(ref=l[0], motivo="sem_alerta") for l in historico[:4]]
                         + [dict(ref="r00010", motivo="abaixo_padrao")])
        for modo in ("local", "processo", "acp"):
            self.assertEqual(_despachar(modo, "variacao", "robusto", linhas, historico), aguardado)

    def test_valida_consulta_antes_de_iniciar_processo(self):
        invalidas = [
            {}, (), False, "texto-externo", PARES, HISTORICO * 2, [HISTORICO[0] + ["texto-externo"]],
            [["texto-externo", "known", 1, "known", 2]], [["r00005", "missing", None, "known", 2]],
            [["r00005", "known", 1, "failed", None]], [["r00005", "known", 1, "known", True]],
            [["r00005", "known", float("nan"), "known", 2]], [["r00005", "known", 1, "known", 2**63]],
        ]
        with patch.object(processo, "_executar") as direto, patch.object(acp, "_executar") as agente:
            for modo in ("local", "processo", "acp"):
                for etapa, modelo, linhas in (("integridade", "cadastro", QUALIDADES),
                                             ("variacao", "robusto", PARES)):
                    for consulta in invalidas:
                        with self.assertRaises(ValueError) as erro:
                            _despachar(modo, etapa, modelo, linhas, consulta)
                        self.assertNotIn("texto-externo", str(erro.exception))
            direto.assert_not_called()
            agente.assert_not_called()

    def test_limite_compartilhado_de_dez_mil_referencias(self):
        dados = [[f"r{i:05d}", "known", 1, "known", 0] for i in range(1, 10001)]
        with self.assertRaises(ValueError):
            validar("variacao", "limiar", PARES, consulta=dados)
        for modo in ("local", "processo", "acp"):
            resultado = _despachar(modo, "variacao", "limiar", dados[:5000], dados[5000:])
            self.assertEqual(resultado["achados"], [dict(ref=r[0], motivo="ficou_zero") for r in dados[:5000]])
            self.assertEqual(resultado["respostas"], [dict(ref=r[0], motivo="ficou_zero") for r in dados[5000:]])

    def test_recusa_pedido_adicional_ou_sem_referencia_recuperada(self):
        for pedidos in ([], ["r00007"], ["r00007", "r00007"], ["r00004", *PRIMEIRO["pedidos"]],
                        PRIMEIRO["pedidos"][::-1], ["texto-externo"]):
            with self.assertRaises(ValueError):
                processo._conferir("integridade", "cobertura", QUALIDADES,
                                   dict(PRIMEIRO, pedidos=pedidos), consulta=[])

    def test_recusa_omissoes_resposta_adicional_e_motivo_incorreto(self):
        a, b = SEGUNDO["respostas"]
        for falso in ([], None, dict(SEGUNDO, achados=[]), dict(SEGUNDO, pedidos=[]),
                      dict(SEGUNDO, respostas=[b]), dict(SEGUNDO, respostas=[a, b, b]),
                      dict(SEGUNDO, respostas=[b, a]), dict(SEGUNDO, respostas=[a, dict(b, motivo="alta")]),
                      dict(SEGUNDO, respostas=[dict(a, ref="r00002"), b]),
                      dict(SEGUNDO, respostas=[dict(a, outro="texto-externo"), b])):
            with self.assertRaises(ValueError):
                processo._conferir("variacao", "limiar", PARES, falso, consulta=HISTORICO)
            with patch.object(processo, "analisar", return_value=falso), self.assertRaises(RuntimeError):
                _despachar("local", "variacao", "limiar", PARES, HISTORICO)


class ProtocoloDialogoTest(unittest.TestCase):
    def test_processo_valida_versao_e_vinculo_inclusive_da_consulta(self):
        dados = [2, "variacao", "limiar", PARES, HISTORICO]
        pedido = processo._codificar(dados)
        resumo = sha256(pedido).hexdigest()
        outro = sha256(processo._codificar(dados[:4] + [HISTORICO[::-1]])).hexdigest()
        for versao, chave, retorno in ((1, resumo, SEGUNDO), (2, outro, SEGUNDO),
                                       (2, resumo, dict(SEGUNDO, respostas=[]))):
            with patch.object(processo, "_executar", return_value=processo._codificar([versao, chave, retorno])), \
                    self.assertRaises(RuntimeError):
                _despachar("processo", "variacao", "limiar", PARES, HISTORICO)
        for invalido in ([True, *dados[1:4]], [2.0, *dados[1:]], dados[:4], dados[:4] + [None],
                         [1, *dados[1:]], [3, *dados[1:]], dados + ["extra"]):
            entrada = SimpleNamespace(buffer=BytesIO(processo._codificar(invalido)))
            saida = SimpleNamespace(buffer=BytesIO())
            with patch("sys.stdin", entrada), patch("sys.stdout", saida):
                self.assertEqual(processo._worker(), 2)
                self.assertEqual(saida.buffer.getvalue(), b"")

    def test_agente_acp_recusa_versao_incompativel_antes_de_calcular(self):
        sid, chave = "a" * 32, "b" * 32
        inicio = [acp._pedido(1, "initialize", acp._CLIENTE),
                  acp._pedido(2, "session/new", dict(cwd=os.getcwd(), mcpServers=[])),
                  acp._escolha(sid, "limiar")]
        with patch.object(acp, "token_hex", return_value=sid), patch.object(acp, "analisar") as calcular:
            for alteracoes in (dict(versao=1), dict(versao=True), dict(versao=3), dict(consulta=None),
                               dict(caminho="texto-externo")):
                turno = acp._turno(sid, chave, "variacao", "limiar", PARES, consulta=HISTORICO)
                dados = json.loads(turno["params"]["prompt"][0]["text"])
                turno["params"]["prompt"] = [acp._texto(dict(dados, **alteracoes))]
                with self.assertRaises(ValueError):
                    acp._atender(_mensagens(inicio + [turno]), BytesIO())
            calcular.assert_not_called()

    def test_acp_recusa_entrega_de_outro_periodo_omissao_e_rebaixamento(self):
        self.assertEqual(acp._CLIENTE["clientInfo"]["version"], VERSAO)
        self.assertEqual(acp._AGENTE["agentInfo"]["version"], VERSAO)
        self.assertEqual(acp._AGENTE["protocolVersion"], 1)
        sid, chave = "a" * 32, "b" * 32
        dados = (sid, chave, "variacao", "limiar", PARES)
        turno = acp._turno(*dados, consulta=HISTORICO)
        outro = acp._turno(*dados, consulta=HISTORICO[::-1])
        antigo = acp._turno(*dados)
        self.assertNotIn("consulta", json.loads(antigo["params"]["prompt"][0]["text"]))
        self.assertEqual(json.loads(turno["params"]["prompt"][0]["text"])["versao"], 2)
        for fonte, retorno in ((outro, SEGUNDO), (turno, dict(SEGUNDO, respostas=[])),
                               (antigo, SEGUNDO["achados"]), (turno, SEGUNDO["achados"])):
            entrada = _mensagens([acp._resposta(1, acp._AGENTE), acp._sessao(sid),
                                  acp._resposta(3, dict(configOptions=acp._opcoes("limiar"))),
                                  acp._entrega(fonte, retorno), acp._resposta(4, dict(stopReason="end_turn"))])
            filho = SimpleNamespace(stdin=BytesIO(), stdout=entrada, wait=lambda: 0)
            with patch.object(acp, "token_hex", return_value=chave), self.assertRaises(ValueError):
                acp._cliente(filho, "temporario", "variacao", "limiar", PARES, consulta=HISTORICO)


if __name__ == "__main__":
    unittest.main()
