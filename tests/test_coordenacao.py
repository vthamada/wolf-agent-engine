"""Coordenação paralela em catálogo descartável, sem conta, rede ou processos externos."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest import TestCase
from unittest.mock import patch

from estudio import preparar
from packages.providers import antigravity
from apps.studio.mesa_ui import ErroMesa


class CoordenacaoTest(TestCase):
    def setUp(self):
        from packages.orchestration import turno
        self.enterContext(patch.object(turno, "_enviar", turno.processar))
        self.pasta = Path(self.enterContext(TemporaryDirectory())) / "dados"
        self.mesa = preparar(self.pasta)
        c = self.mesa.executar(dict(acao="equipe_mista", versao=0))
        self.grupo = c["grupos"][0]["id"]
        self.ids = c["grupos"][0]["membros"]
        self.perfis = {}
        self.enterContext(patch("packages.providers.assinaturas._cliente", side_effect=AssertionError))
        self.clientes = []
        self.escolha = 1
        self.plano = "1|TarefaA\n2|TarefaB"
        self.dados = {}
        self.encontro = Barrier(2, timeout=8)
        self.falhas = set()
        for a, nome, modelo in zip(c["agentes"], ("claude", "assinaturas", "antigravity"),
                                   ("sonnet", "gpt-teste", "gemini-4-hydrogen-low")):
            self.perfis[a["id"]] = dict(provedor=a["provedor"], modelo=modelo, teto=3, confirmado=True)
            suf = "_chatgpt" if nome == "assinaturas" else ""
            self.enterContext(patch(f"packages.providers.{nome}.modelos{suf}", return_value=[modelo]))
            self.clientes.append(self.enterContext(patch(f"packages.providers.{nome}.responder{suf}", side_effect=self.responder)))

    def responder(self, prompt, modelo, cancelar):
        d = json.loads(prompt.split("\n")[-1])
        if modelo.startswith("gemini"):
            antigravity._tarefa(prompt)
        etapa, nome = d["etapa"], d["nome"]
        self.dados[etapa, nome] = d["material"]
        if etapa == "parecer":
            self.encontro.wait()
        if (etapa, nome) in self.falhas:
            raise ValueError("PrivadoX")
        texto = dict(plano=self.plano, preparacao="CriteriosX", parecer="ParecerX"+nome, revisao="AjusteX",
                     correcao="CorrigidoX", final="ConsolidadoX")
        return texto[etapa], self.escolha if etapa == "revisao" else 0, 10, 2

    def catalogo(self):
        return self.mesa.executar(dict(acao="catalogo"))

    def enviar(self, **mudancas):
        d = dict(acao="coordenar", canal="grupo", id=self.grupo, versao=self.catalogo()["versao"],
                 destino=self.ids[2], perfis=self.perfis, teto=6, maximo=6, texto="PedidoX", autorizo=True)
        return self.mesa.livre.executar(dict(d, **mudancas))

    def test_consultas_assincronas(self):
        self.perfis[self.ids[2]]["teto"] = 4
        self.encontro = Barrier(3, timeout=8)
        original = self.clientes[2].side_effect

        def coordenar(prompt, modelo, cancelar):
            if json.loads(prompt.split("\n")[-1])["etapa"] == "preparacao":
                self.encontro.wait()  # Os dois especialistas ainda estão trabalhando.
            return original(prompt, modelo, cancelar)

        self.clientes[2].side_effect = coordenar
        r = self.enviar(assincrona=True, maximo=7, teto=7)
        self.assertFalse(r["aviso"])
        self.assertEqual([x["etapa"] for x in r["respostas"]],
                         ["plano", "parecer", "parecer", "preparacao", "revisao", "correcao", "final"])
        self.assertEqual(set(self.dados["preparacao", "Nina"]), {"plano"})
        for etapa in ("revisao", "final"):
            self.assertEqual(self.dados[etapa, "Nina"]["preparacao"], "CriteriosX")
            self.assertEqual(len(self.dados[etapa, "Nina"]["pareceres"]), 2)
        self.assertEqual([c.call_count for c in self.clientes], [2, 1, 4])
        h = preparar(self.pasta).livre.executar(dict(acao="historico_livre", canal="grupo", id=self.grupo))
        troca, = h["trocas"]
        self.assertTrue(troca["assincrona"])
        self.assertEqual([x["etapa"] for x in troca["respostas"]], [x["etapa"] for x in r["respostas"]])
        self.assertEqual(len({x["recibo"] for x in troca["respostas"]}), 7)

    def test_preparacao_exige_tetos_e_opcao_explicita(self):
        for opcao in (True, 1, "sim"):
            with self.assertRaises(ErroMesa):
                self.enviar(assincrona=opcao, maximo=7, teto=7)
        self.perfis[self.ids[2]]["teto"] = 4
        for campos in (dict(teto=6), dict(maximo=6), dict(acao="livre"), dict(assincrona=1)):
            with self.assertRaises(ErroMesa):
                self.enviar(**dict(dict(assincrona=True, maximo=7, teto=7), **campos))
        self.assertEqual(self.catalogo()["uso"]["tentativas"], 0)
        for cliente in self.clientes:
            cliente.assert_not_called()

    def test_paralelo_com_correcao_isolada(self):
        r = self.enviar()
        self.assertEqual(r["aviso"], "")
        self.assertEqual([x["etapa"] for x in r["respostas"]],
                         ["plano", "parecer", "parecer", "revisao", "correcao", "final"])
        self.assertEqual(self.dados["parecer", "Lia"], {"tarefa": "TarefaA"})
        self.assertEqual(self.dados["parecer", "Caio"], {"tarefa": "TarefaB"})
        self.assertEqual(self.dados["correcao", "Lia"],
                         dict(tarefa="TarefaA", parecer="ParecerXLia", solicitacao="AjusteX"))
        final = self.dados["final", "Nina"]
        self.assertEqual([x["parecer"] for x in final["pareceres"]], ["ParecerXLia", "ParecerXCaio"])
        self.assertEqual(final["correcao"], dict(numero=1, parecer="CorrigidoX"))
        self.assertEqual(r["versao"], self.catalogo()["versao"])
        self.mesa = preparar(self.pasta)
        u = self.catalogo()["uso"]
        self.assertEqual([u[k] for k in ("tentativas", "entrada", "saida", "pendente")], [6, 60, 12, 0])
        self.assertEqual([u["agentes"][k] for k in self.ids], [2, 1, 3])
        for f in self.pasta.rglob("*"):
            if f.is_file():
                for trecho in (b"PedidoX", b"ParecerX", b"CorrigidoX", b"ConsolidadoX"):
                    self.assertNotIn(trecho, f.read_bytes())

    def test_automatico_sem_correcao(self):
        self.escolha = 0
        self.plano = "2|B\n3|C"
        r = self.enviar(destino="")
        self.assertEqual([x["agente"] for x in r["respostas"]],
                         [self.ids[i] for i in (0, 1, 2, 0, 0)])
        self.assertNotIn("correcao", self.dados["final", "Lia"])
        self.assertEqual(self.catalogo()["uso"]["tentativas"], 5)

    def test_rejeita_antes_do_debito(self):
        for alteracao in (dict(maximo=5), dict(teto=5), dict(canal="direto"), dict(autorizo=1),
                          dict(versao=3), dict(perfis=dict(list(self.perfis.items())[:2]))):
            with self.assertRaises(ErroMesa):
                self.enviar(**alteracao)
        self.perfis[self.ids[0]]["teto"] = 1
        with self.assertRaises(ErroMesa):
            self.enviar()
        self.perfis[self.ids[0]]["teto"] = 2
        self.perfis[self.ids[2]]["teto"] = 2
        with self.assertRaises(ErroMesa):
            self.enviar()
        self.assertEqual(self.catalogo()["uso"]["tentativas"], 0)

    def test_revogacao(self):
        c = self.catalogo()
        a = c["agentes"][1]
        a.pop("gasto")
        a["permissoes"] = ["receber"]
        self.mesa.executar(dict(acao="agente", dados=a, versao=c["versao"]))
        with self.assertRaises(ErroMesa):
            self.enviar()
        self.assertEqual(self.catalogo()["uso"]["tentativas"], 0)

    def test_sem_reenvio_apos_falha_parcial(self):
        self.falhas.add(("parecer", "Lia"))
        r = self.enviar()
        self.assertNotIn("PrivadoX", r["aviso"])
        self.assertEqual([x["agente"] for x in r["respostas"]], [self.ids[2], self.ids[1]])
        self.assertEqual(r["versao"], self.catalogo()["versao"])
        self.mesa = preparar(self.pasta)
        u = self.catalogo()["uso"]
        self.assertEqual([u[k] for k in ("tentativas", "pendentes", "sem_medicao", "entrada")], [3, 1, 1, 20])
        with self.assertRaises(ErroMesa):
            self.enviar(teto=12)
        self.assertEqual([x.call_count for x in self.clientes], [1, 1, 1])

    def test_duas_pendencias_apos_queda(self):
        from concurrent.futures import ThreadPoolExecutor
        with patch("packages.agents.coordenacao.ThreadPoolExecutor", side_effect=[ThreadPoolExecutor(1), KeyboardInterrupt]):
            with self.assertRaises(KeyboardInterrupt):
                self.enviar()
        self.mesa = preparar(self.pasta)
        self.assertEqual(self.catalogo()["uso"]["pendentes"], 2)
        self.clientes[0].assert_not_called()
        self.clientes[1].assert_not_called()

    def test_conciliacao_individual(self):
        self.falhas.update({("parecer", "Lia"), ("parecer", "Caio")})
        self.enviar()
        self.mesa = preparar(self.pasta)
        self.assertEqual(self.catalogo()["uso"]["pendentes"], 2)
        for n in (2, 1):
            u = self.catalogo()["uso"]
            self.assertEqual(u["pendentes"], n)
            self.mesa.livre.executar(dict(acao="baixar_livre", pendente=u["pendente"]))
        u = self.catalogo()["uso"]
        self.assertEqual((u["tentativas"], u["sem_medicao"], u["pendente"]), (3, 2, 0))

    def test_plano_repetido_nao_despacha(self):
        self.plano = "1|A\n1|B"
        r = self.enviar()
        self.assertIn("plano", r["aviso"])
        self.assertEqual(self.catalogo()["uso"]["tentativas"], 1)
        self.clientes[0].assert_not_called()
        self.clientes[1].assert_not_called()

    def test_destino_de_correcao_invalido(self):
        self.escolha = 3
        r = self.enviar()
        self.assertTrue(r["aviso"])
        self.assertEqual(self.catalogo()["uso"]["tentativas"], 4)
        self.assertNotIn(("final", "Nina"), self.dados)

    def test_parar_antes_de_revisar(self):
        original = self.responder
        def parar(*args):
            r = original(*args)
            self.mesa.livre.sinal(parar=True)
            return r
        self.clientes[1].side_effect = parar
        r = self.enviar()
        self.assertTrue(r["aviso"])
        self.assertEqual(self.catalogo()["uso"]["tentativas"], 3)
        self.assertNotIn(("revisao", "Nina"), self.dados)

    def test_correcao_perdida_bloqueia_final(self):
        self.falhas.add(("correcao", "Lia"))
        r = self.enviar()
        self.assertTrue(r["aviso"])
        self.assertEqual(self.catalogo()["uso"]["tentativas"], 5)
        self.assertNotIn(("final", "Nina"), self.dados)
