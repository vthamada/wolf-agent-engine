"""Controles do ensaio ACP sem Docker, rede ou execução do Hermes."""

from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from ensaios.hermes_001 import ambiente
from ensaios.hermes_acp import operador, prova


class ProvaHermes(unittest.TestCase):
    def test_provedor_publicado_e_modelo_explicitos_por_etapa(self):
        for fase, provedores in (("iniciar", ("hermes", "hermes")),
                                 ("iniciar_controle", ("acp", "acp")),
                                 ("iniciar_integridade", ("local", "hermes")),
                                 ("iniciar_variacao", ("hermes", "processo"))):
            perfis = operador.perfis_para(fase)
            self.assertEqual(tuple(perfis[k]["provedor"] for k in prova.ETAPAS), provedores)
            for e, p, m in zip(prova.ETAPAS, provedores, ("bayes:padrao", "vizinhos:k3"), strict=True):
                self.assertEqual(perfis[e]["triagem"], m)
                identidade = operador.identidade(dict(etapa=e, provedor=p), "local-teste")
                self.assertEqual(identidade["modelo_ia"], "custom:synthetic" if p == "hermes" else m)
            perfis["integridade"].clear()
            self.assertEqual(operador.PERFIS["integridade"]["modelo"], "cobertura")

    def test_controle_de_corte_distingue_tentativa_incerta_e_repeticao_indevida(self):
        final = dict(estado="concluida", confirmados=2, saldo=0, locais=0, despachos=0, classificacoes=0,
                     conferidos=5, comparacoes=36, divergencias=1, provedores=["hermes", "local", "hermes"],
                     desfechos=["incerta", "confirmada", "confirmada"],
                     executores=["hermes-acp", "wolf-local", "hermes-acp"],
                     modelos=["custom:synthetic", "bayes:padrao", "custom:synthetic"],
                     triagens=["bayes:padrao", "bayes:padrao", "vizinhos:k3"])
        args = ("corte", "integridade", "antes_commit")
        self.assertEqual(prova.conferir_rodada(final, *args), final)
        for campo, valor in final.items():
            alterado = deepcopy(final)
            if type(valor) is list:
                alterado[campo][0] = "acp"
            else:
                alterado[campo] = valor + 1 if type(valor) is int else "pronta"
            with self.subTest(campo=campo), self.assertRaises(AssertionError):
                prova.conferir_rodada(alterado, *args)
        with self.assertRaises(AssertionError):
            prova.conferir_rodada(final, "corte", "integridade", "apos_commit")

    def test_falhas_bloqueiam_antes_da_supervisao(self):
        for caso, falha in operador.MOTIVOS.items():
            final = dict(estado="bloqueada", confirmados=1, saldo=1, locais=0, despachos=1, classificacoes=0,
                         conferidos=0, comparacoes=0, divergencias=0, provedores=["hermes", "hermes"],
                         desfechos=["confirmada", falha], executores=["hermes-acp", "hermes-acp"],
                         modelos=["custom:synthetic", "custom:synthetic"], triagens=["bayes:padrao", "vizinhos:k3"])
            self.assertEqual(prova.conferir_rodada(final, caso, None, "-"), final)
            with self.assertRaises(AssertionError):
                prova.conferir_rodada(dict(final, conferidos=1), caso, None, "-")

    def test_rodada_sem_canal_na_reabertura_em_memoria_de_teste(self):
        from extensions.local.analistas import analisar
        from extensions.local import triagem
        from packages.orchestration.fila import Fila

        raiz = Path(self.enterContext(TemporaryDirectory()))
        chamadas = []

        def abrir(canal=None):
            return Fila(raiz, "sintetico", "alpha", relogio=lambda: 0, hermes=canal)

        def transportar(etapa, modelo, linhas, fim, *, consulta=None):
            self.assertNotIn("SKU", repr((linhas, consulta)))
            self.assertEqual(consulta, [] if etapa == "integridade" else [["r00006", "known", 8, "known", 2]])
            chamadas.append(etapa)
            return analisar(etapa, modelo, linhas, consulta=consulta)

        fila = abrir(transportar)
        for nome in (*operador.PAR, "base"):
            s = fila.nova(nome, arquivo=Path(__file__).parents[1] / "fixtures" / f"catalogo-{nome}.csv")
            s = fila.agir(nome, "autorizar", s["pedido"])
            s = fila.processar(nome, s["pedido"])
            fila.agir(nome, "aprovar", s["pedido"])
        fila.configurar_time("dupla", operador.perfis_para("iniciar"), 3)
        s = fila.analise(*operador.PAR, "criar", equipe="dupla", versao=1, base="base")
        with patch.object(triagem, "classificar", wraps=triagem.classificar) as classificar:
            for nome in prova.ETAPAS:
                operador.negar(abrir(), s)
                self.assertEqual(abrir().analise(*operador.PAR), s)
                s = abrir(transportar).analise(*operador.PAR, "passo", pedido=s["pedido"])
                t = s["tentativas"][-1]
                self.assertEqual((t["etapa"], t["provedor"], t["estado"]), (nome, "hermes", "confirmada"))
                self.assertEqual(t["triagem"], operador.PERFIS[nome]["triagem"])
                self.assertEqual((t["classificados"], t["altas"]), (2 if nome == "integridade" else 3, 2))
                recibo = abrir().conferir_tentativa(*operador.PAR, 1, t["recibo"])
                self.assertEqual({k: recibo[k] for k in operador.HERMES}, operador.HERMES)
            s = abrir().analise(*operador.PAR, "processar", pedido=s["pedido"])
            s = operador.supervisionar(abrir(), s)
            self.assertEqual(classificar.call_count, 2)
            self.assertEqual(operador.comparar(abrir(), s), 36)
            self.assertEqual(classificar.call_count, 12)
        self.assertEqual(chamadas, list(prova.ETAPAS))

    def sondar(self, *eventos):
        resposta = dict(jsonrpc="2.0", id=4, result=dict(configOptions=[]))
        fluxo = b"".join(json.dumps(r).encode() + b"\n" for r in (*eventos, resposta))
        hermes = SimpleNamespace(stdout=BytesIO(fluxo), stdin=BytesIO())
        uso = prova.sondar_opcao(hermes, "sessao-teste")
        requisicao = json.loads(hermes.stdin.getvalue())
        self.assertEqual(requisicao["method"], "session/set_config_option")
        self.assertEqual(requisicao["params"], dict(sessionId="sessao-teste", configId="model",
                                                   value="custom:outro-sintetico"))
        self.assertEqual(hermes.stdout.read(), b"")
        return uso

    def test_opcao_conserva_o_aviso_de_uso_da_sessao(self):
        aviso = dict(jsonrpc="2.0", method="session/update", params=dict(
            sessionId="sessao-teste", update=dict(sessionUpdate="usage_update", used=1, size=128)))
        self.assertIsNone(self.sondar())
        self.assertEqual(json.loads(self.sondar(aviso)), aviso)
        for alterados in (
            [aviso, aviso],
            [dict(aviso, params=dict(aviso["params"], sessionId="outra"))],
            [dict(aviso, method="session/request_permission")],
            [dict(aviso, params=dict(aviso["params"], update=dict(sessionUpdate="tool_call")))],
            [dict(jsonrpc="2.0", result=dict(configOptions=[]), id=3)],
        ):
            with self.assertRaises(AssertionError):
                self.sondar(*alterados)

    def test_descarte_so_repete_volume_em_desmontagem(self):
        ocupado = SimpleNamespace(returncode=1, stderr=b"volume is in use")
        sucesso = SimpleNamespace(returncode=0, stderr=b"")
        erro = SimpleNamespace(returncode=1, stderr=b"erro")
        with patch.object(ambiente.subprocess, "run", side_effect=[ocupado, sucesso, erro]) as run, \
                patch.object(ambiente.time, "sleep") as espera:
            ambiente._release("descartavel")
            with self.assertRaises(RuntimeError):
                ambiente._release("descartavel")
        self.assertEqual([c.args[0] for c in run.call_args_list], [["docker", "volume", "rm", "descartavel"]] * 3)
        espera.assert_called_once()

    def test_descarte_nao_forca_nem_repete_indefinidamente(self):
        with patch.object(ambiente.subprocess, "run", return_value=SimpleNamespace(
                returncode=1, stderr=b"volume is in use")) as run, patch.object(ambiente.time, "sleep"):
            with self.assertRaises(RuntimeError):
                ambiente._release("descartavel")
        self.assertEqual(run.call_count, 8)
