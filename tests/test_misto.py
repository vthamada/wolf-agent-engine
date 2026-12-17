"""Integração de controladores com três clientes substituídos. Sem rede ou conta."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from estudio import preparar
from apps.studio.mesa_ui import ErroMesa


class MistoTest(TestCase):
    def setUp(self):
        from packages.orchestration import turno
        self.enterContext(patch.object(turno, "_enviar", turno.processar))
        self.pasta = Path(self.enterContext(TemporaryDirectory())) / "dados"
        self.mesa = preparar(self.pasta)
        estado = self.mesa.executar(dict(acao="equipe_mista", versao=0))
        self.grupo = estado["grupos"][0]["id"]
        self.ids = estado["grupos"][0]["membros"]
        self.perfis = {}
        self.enterContext(patch("packages.providers.assinaturas._cliente", side_effect=AssertionError))
        self.modelos, self.clientes = [], []
        for a, nome, modelo, saida in zip(estado["agentes"], ("claude", "assinaturas", "antigravity"),
                ("sonnet", "gpt-teste", "gemini-4-hydrogen-low"),
                (("PropostaX", 2, 110, 9), ("AnaliseX", 3, 250, 15), ("RevisaoX", 0, None, None))):
            self.perfis[a["id"]] = dict(provedor=a["provedor"], modelo=modelo, teto=1, confirmado=True)
            suf = "_chatgpt" if nome == "assinaturas" else ""
            self.modelos.append(self.enterContext(patch(f"packages.providers.{nome}.modelos{suf}", return_value=[modelo])))
            self.clientes.append(self.enterContext(patch(f"packages.providers.{nome}.responder{suf}", return_value=saida)))

    def consulta(self):
        return self.mesa.executar(dict(acao="catalogo"))

    def enviar(self, **opts):
        d = dict(acao="livre", id=self.grupo, canal="grupo", destino="", texto="PedidoFicticioX",
                 perfis=self.perfis, teto=3, maximo=3, versao=self.consulta()["versao"], autorizo=True)
        d.update(opts)
        return self.mesa.livre.executar(d)

    def test_cadeia_e_contabilidade(self):
        r = self.enviar()
        provedores = ["claude-code", "codex", "antigravity"]
        self.assertEqual([x["provedor"] for x in r["respostas"]], provedores)
        self.assertEqual([x["agente"] for x in r["respostas"]], self.ids)
        for c in self.clientes:
            c.assert_called_once()
        self.assertIn("PropostaX", self.clientes[1].call_args.args[0])
        self.assertIn("AnaliseX", self.clientes[2].call_args.args[0])
        self.assertNotIn("PropostaX", self.clientes[2].call_args.args[0])
        self.mesa = preparar(self.pasta)
        u = self.consulta()["uso"]
        self.assertEqual([u[k] for k in ("tentativas", "sem_medicao", "entrada", "saida", "pendente")],
                         [3, 1, 360, 24, 0])
        self.assertIsNone(u["provedores"]["antigravity"]["entrada"])
        for p in provedores:
            self.assertEqual(u["provedores"][p]["tentativas"], 1)
        with self.assertRaises(ErroMesa):
            self.enviar()
        for path in self.pasta.rglob("*"):
            if path.is_file():
                for marcador in (b"PropostaX", b"PedidoFicticioX", b"AnaliseX", b"RevisaoX"):
                    self.assertNotIn(marcador, path.read_bytes())

    def test_credencial_indisponivel_sem_troca(self):
        self.modelos[0].side_effect = ValueError("privado")
        r = self.mesa.livre.executar(dict(acao="consultar_provedores", provedores=["claude-code", "codex"]))
        self.assertIn("claude-code", r["avisos"])
        self.assertNotIn("privado", str(r))
        self.assertEqual(r["modelos"], {"codex": ["gpt-teste"]})
        self.modelos[2].assert_not_called()
        with self.assertRaises(ErroMesa):
            self.enviar()
        self.assertEqual(self.consulta()["uso"]["tentativas"], 0)
        for c in self.clientes:
            c.assert_not_called()

    def test_bloqueia_antes_de_reservar_modelo_de_outro_provedor(self):
        self.perfis[self.ids[0]]["modelo"] = "gpt-teste"
        with self.assertRaises(ErroMesa):
            self.enviar()
        self.assertFalse(self.consulta()["uso"]["tentativas"])

    def test_consentimento_e_perfil_vinculados(self):
        for mudanca in (dict(provedor="codex"), dict(confirmado=False), dict(confirmado=1)):
            perfis = self.perfis.copy()
            perfis[self.ids[0]] = dict(perfis[self.ids[0]], **mudanca)
            with self.assertRaises(ErroMesa):
                self.enviar(perfis=perfis)
        for c in self.modelos:
            c.assert_not_called()

    def test_antigravity_direto_nao_delega(self):
        self.clientes[2].return_value = ("Parecer", 1, 12, 3)
        r = self.enviar(canal="direto", id=self.ids[2], destino=self.ids[2], maximo=1,
                        perfis={self.ids[2]: self.perfis[self.ids[2]]})
        self.assertEqual([x["agente"] for x in r["respostas"]], [self.ids[2]])
        self.assertTrue(r["aviso"])
        self.clientes[0].assert_not_called()

    def test_antigravity_inicia_e_coordena(self):
        self.clientes[2].return_value = ("PropostaNina", 1, 100, 8)
        self.clientes[1].return_value = ("Fim", 0, 200, 7)
        r = self.enviar(destino=self.ids[2])
        self.assertEqual([x["provedor"] for x in r["respostas"]], ["antigravity", "claude-code", "codex"])
        self.assertIn("PropostaNina", self.clientes[0].call_args.args[0])
        self.assertIn("PropostaX", self.clientes[1].call_args.args[0])
        self.assertFalse(r["aviso"])

    def test_antigravity_primeiro_na_ordem_automatica(self):
        g = dict(id=self.grupo, nome="Ordem", membros=self.ids[::-1])
        self.mesa.executar(dict(acao="grupo", versao=self.consulta()["versao"], dados=g))
        self.assertEqual(self.enviar()["respostas"][0]["agente"], self.ids[2])

    def test_perda_da_franquia_na_terceira_etapa(self):
        self.modelos[2].side_effect = ValueError()
        r = self.enviar()
        self.assertEqual(len(r["respostas"]), 2)
        self.assertIn("Antigravity", r["aviso"])
        self.assertEqual(self.consulta()["uso"]["tentativas"], 2)
        self.clientes[2].assert_not_called()

    def test_perda_da_resposta_na_segunda_etapa(self):
        self.clientes[1].side_effect = ValueError("sem confirmação")
        r = self.enviar()
        self.assertEqual(len(r["respostas"]), 1)
        self.assertTrue(r["aviso"])
        self.assertGreater(self.consulta()["uso"]["pendente"], 0)
        self.clientes[2].assert_not_called()
        with self.assertRaises(ErroMesa):
            self.enviar()

    def test_sem_permissao_de_envio_nao_delega(self):
        a = self.consulta()["agentes"][2]
        a.pop("gasto")
        a["permissoes"] = ["receber"]
        self.mesa.executar(dict(acao="agente", versao=self.consulta()["versao"], dados=a))
        self.clientes[0].return_value = ("Parecer", 3, 5, 6)
        self.clientes[2].return_value = ("Final", 2, 7, 2)
        self.assertEqual(len(self.enviar()["respostas"]), 2)
        self.clientes[1].assert_not_called()
