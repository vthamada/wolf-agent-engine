"""Revisões sintéticas de lotes já aprovados, sem criar outra coleta."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from packages.missions.equipe import Equipe


class EquipeTest(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.escopo = ("org-a", "alpha", "batch-01", "v1")
        self.itens = [
            {"item": "i02", "quality": "known", "value": 0},
            {"item": "i05", "quality": "failed", "value": None},
            {"item": "i06", "quality": "missing", "value": None},
            {"item": "i5000", "quality": "missing", "value": None},
        ]

    def abrir(self, **opcoes):
        return Equipe(self.pasta, self.escopo, self.itens, **opcoes)

    def test_duas_delegacoes_e_uma_consolidacao_sem_releitura(self):
        e = self.abrir()
        inicio = e.ver()
        self.assertEqual("bloqueada", inicio["etapas"]["consolidacao"]["estado"])
        self.assertEqual([(m["para"], m["referencias"]) for m in inicio["mensagens"]],
                         [("tecnico", ["i05"]), ("cadastro", ["i06", "i5000"])])
        fim = e.executar()
        self.assertEqual(fim["estado"], "concluida")
        self.assertEqual(fim["achados"], {"falhas": ["i05"], "ausencias": ["i06", "i5000"]})
        self.assertEqual(fim["metricas"], dict(mensagens=4, leituras=0, unidades=4,
                         chamadas_simuladas=3, consolidacoes=1, igual_deterministico=True))
        self.assertEqual([m["tipo"] for m in fim["mensagens"]], ["delegacao"] * 2 + ["resposta"] * 2)
        self.assertEqual(self.abrir().executar(), fim)

    def test_configuracao_persistente_e_dependencia_entre_revisoes(self):
        perfil = {"modelo": "sim-b", "provedor": "direto"}
        e = self.abrir(perfis={"tecnico": perfil}, dependencias={"ausencias": ["falhas"]})
        s = e.ver()
        self.assertEqual(len(s["mensagens"]), 1)
        for nome in ("ausencias", "consolidacao"):
            etapa = s["etapas"][nome]
            with self.assertRaises(PermissionError):
                e.agir("concluir", nome, etapa["dono"], etapa["pedido"])
        com_falhas = e.agir("concluir", "falhas", "tecnico", s["etapas"]["falhas"]["pedido"])
        self.assertEqual(self.abrir().ver(), com_falhas)
        self.assertEqual(com_falhas["etapas"]["ausencias"]["estado"], "pronta")
        with self.assertRaises(PermissionError):
            e.agir("concluir", "ausencias", "cadastro", s["etapas"]["ausencias"]["pedido"])
        self.assertEqual(com_falhas["perfis"]["tecnico"], perfil)
        self.assertEqual(self.abrir().executar()["metricas"]["unidades"], 3)
        with self.assertRaises(ValueError):
            self.abrir(perfis={"tecnico": {"modelo": "sim-b", "provedor": "eventos"}})
        with self.assertRaises(ValueError):
            self.abrir(dependencias={"ausencias": []})

    def test_recusa_ciclo_e_alteracoes_de_perfil(self):
        for grafo in ({"falhas": ["ausencias"], "ausencias": ["falhas"]},
                      {"ausencias": ["consolidacao"]}, {"falhas": ["outro"]},
                      {"consolidacao": ["ausencias"]}, {"falhas": ["falhas"]}):
            with self.subTest(grafo=grafo), self.assertRaises(ValueError):
                self.abrir(dependencias=grafo)
        for perfil in ({"modelo": "sim-a", "provedor": "remoto"},
                       {"modelo": "outro", "provedor": "direto"},
                       {"modelo": "sim-a", "provedor": "direto", "texto": "write_item"}):
            with self.subTest(perfil=perfil), self.assertRaises(ValueError):
                self.abrir(perfis={"tecnico": perfil})

    def test_reatribuicao_invalida_respostas_antigas_inclusive_na_volta(self):
        e = self.abrir()
        antigo = e.ver()["etapas"]["falhas"]["pedido"]
        with self.assertRaises(PermissionError):
            e.agir("transferir", "falhas", "tecnico", antigo, destino="reserva")
        with self.assertRaises(PermissionError):
            e.agir("transferir", "falhas", "coordenador", antigo, destino="cadastro")
        s = e.agir("transferir", "falhas", "coordenador", antigo, destino="reserva")
        atual = s["etapas"]["falhas"]["pedido"]
        for pedido in (antigo, atual):
            with self.assertRaises(PermissionError):
                self.abrir().agir("concluir", "falhas", "tecnico", pedido)
        s = e.agir("transferir", "falhas", "coordenador", atual, destino="tecnico")
        with self.assertRaises(PermissionError):
            e.agir("concluir", "falhas", "tecnico", antigo)
        self.assertEqual([(h["anterior"], h["dono"]) for h in s["historico"] if h["acao"] == "transferencia"],
                         [("tecnico", "reserva"), ("reserva", "tecnico")])
        novo = s["etapas"]["falhas"]["pedido"]
        aceito = e.agir("concluir", "falhas", "tecnico", novo, referencias=["i05"])
        repetido = self.abrir().agir("concluir", "falhas", "tecnico", novo, referencias=["i05"])
        self.assertEqual(aceito, repetido)
        self.assertEqual(self.abrir().executar()["metricas"]["consolidacoes"], 1)

    def test_cancelamento_preserva_parecer_e_impede_consolidacao(self):
        e = self.abrir()
        s = e.ver()
        e.agir("concluir", "falhas", "tecnico", s["etapas"]["falhas"]["pedido"])
        antigo = s["etapas"]["ausencias"]["pedido"]
        t = e.agir("cancelar", "ausencias", "coordenador", antigo)
        self.assertEqual({k: v["estado"] for k, v in t["etapas"].items()},
                         dict(falhas="concluida", ausencias="cancelada", consolidacao="cancelada"))
        self.assertEqual(t["mensagens"][-1]["referencias"], [])
        self.assertIsNone(t["achados"])
        with self.assertRaises(PermissionError):
            e.agir("concluir", "ausencias", "cadastro", antigo)
        self.assertEqual(self.abrir().executar(), t)

    def test_bloqueia_mensagem_fora_do_pedido_sem_persistir_texto(self):
        e = self.abrir()
        inicio = e.ver()
        pedido = inicio["etapas"]["falhas"]["pedido"]
        for refs in ([], ["i05", "i05"], ["i02"], ["i06"], ["i05", "write_item"], "write_item"):
            with self.subTest(refs=refs), self.assertRaises(ValueError):
                e.agir("concluir", "falhas", "tecnico", pedido, referencias=refs)
        self.assertEqual(inicio, e.ver())
        self.assertNotIn(b"write_item", e.banco.read_bytes())

    def test_fluxo_interrompido_nao_publica_parecer_parcial(self):
        e = self.abrir()
        inicio = e.ver()
        for eventos in ([("item", "i05")], [("fim", None), ("item", "i05")],
                        [("item", "i06"), ("fim", None)], [("erro", None)]):
            with patch("packages.missions.equipe._eventos", return_value=eventos), self.assertRaises(ValueError):
                e.executar()
            self.assertEqual(self.abrir().ver(), inicio)
        self.assertEqual(self.abrir().executar()["achados"]["falhas"], ["i05"])

    def test_pedido_vinculado_a_quatro_ids_e_resumo_imutavel(self):
        e = self.abrir()
        pedido = e.ver()["etapas"]["falhas"]["pedido"]
        for posicao in range(4):
            escopo = list(self.escopo)
            escopo[posicao] = "outro"
            outro = Equipe(self.pasta, escopo, self.itens[:1])
            with self.assertRaises(PermissionError):
                outro.agir("concluir", "falhas", "tecnico", pedido)
            self.assertEqual(outro.executar()["achados"], {"falhas": [], "ausencias": []})
        self.assertEqual(e.ver()["estado"], "ativa")
        self.itens[0]["value"] = 1
        with self.assertRaises(ValueError):
            self.abrir()

    def test_nao_aceita_resultado_bruto_ou_contraditorio(self):
        for invalido in (dict(self.itens[0], value=True), dict(self.itens[1], value=0),
                         dict(self.itens[0], item="write_item"), dict(self.itens[1], texto="write_item")):
            with self.subTest(invalido=invalido), self.assertRaises(ValueError):
                Equipe(self.pasta, self.escopo, [invalido])
