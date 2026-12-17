"""Conversas de assinatura com catálogo real descartável e transporte inteiramente substituído."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from estudio import preparar
from apps.studio.mesa_ui import ErroMesa


class LivreTest(TestCase):
    def setUp(self):
        from packages.orchestration import turno
        self.enterContext(patch.object(turno, "_enviar", turno.processar))
        self.pasta = Path(self.enterContext(TemporaryDirectory())) / "dados"
        self.enterContext(patch("packages.providers.assinaturas._cliente", side_effect=AssertionError))
        self.modelos = self.enterContext(patch("packages.providers.assinaturas.modelos_chatgpt",
                                               return_value=["gpt-teste", "gpt-outro"]))
        self.responder = self.enterContext(patch("packages.providers.assinaturas.responder_chatgpt",
                                                 return_value=("ParecerSinteticoX", 0, 12, 4)))
        self.mesa = preparar(self.pasta)
        estado = self.mesa.executar(dict(acao="equipe_livre", versao=0))
        self.a, self.b = [a["id"] for a in estado["agentes"]]
        self.grupo = estado["grupos"][0]["id"]
        self.assertEqual(estado["grupos"][0]["membros"], [self.a, self.b])
        self.responder.assert_not_called()
        self.modelos.assert_not_called()

    def catalogo(self):
        return self.mesa.executar(dict(acao="catalogo"))

    def uso(self):
        return self.catalogo()["uso"]

    def pedido(self, **opcoes):
        d = dict(acao="livre", canal="grupo", id=self.grupo, destino="", versao=self.catalogo()["versao"],
                 texto="PerguntaSinteticaX", maximo=2, teto=5, autorizo=True,
                 perfis={self.a: dict(modelo="gpt-teste", teto=3), self.b: dict(modelo="gpt-outro", teto=3)})
        d.update(opcoes)
        return d

    def direto(self, **opcoes):
        d = self.pedido(canal="direto", id=self.a, destino=self.a, maximo=1)
        d["perfis"].pop(self.b)
        d.update(opcoes)
        return d

    def executar(self, d):
        return self.mesa.livre.executar(d)

    def editar(self, agente, **opcoes):
        estado = self.catalogo()
        perfil = next(p for p in estado["agentes"] if p["id"] == agente)
        perfil.pop("gasto")
        self.mesa.executar(dict(acao="agente", versao=estado["versao"], dados=dict(perfil, **opcoes)))

    def test_encaminhamento_dinamico_modelos_e_saldos(self):
        self.responder.side_effect = [("PrimeiroParecerX", 2, 30, 5), ("SegundoParecerX", 0, 42, 6)]
        d = self.pedido()
        r = self.executar(d)
        self.assertEqual([x["agente"] for x in r["respostas"]], [self.a, self.b])
        self.assertEqual([x["texto"] for x in r["respostas"]], ["PrimeiroParecerX", "SegundoParecerX"])
        primeira, segunda = self.responder.call_args_list
        self.assertEqual((primeira.args[1], segunda.args[1]), ("gpt-teste", "gpt-outro"))
        self.assertIn(d["texto"], primeira.args[0])
        self.assertIn("PrimeiroParecerX", segunda.args[0])
        self.assertGreaterEqual(self.modelos.call_count, 2)
        self.mesa = preparar(self.pasta)
        u = self.uso()
        self.assertEqual((u["tentativas"], u["entrada"], u["saida"], u["pendente"]), (2, 72, 11, 0))
        self.assertEqual(u["agentes"], {self.a: 1, self.b: 1})
        self.assertEqual([a["gasto"] for a in self.catalogo()["agentes"]], [0, 0])
        for p in self.pasta.rglob("*"):
            if p.is_file():
                dados = p.read_bytes()
                for texto in (d["texto"], "PrimeiroParecerX", "SegundoParecerX"):
                    self.assertFalse(texto.encode() in dados, "A conversa foi persistida.")
        with self.assertRaises(ErroMesa):
            self.executar(d)
        self.assertEqual(self.responder.call_count, 2)

    def test_sem_autorizacao_ou_com_pedido_invalido(self):
        for mudanca in (dict(autorizo=False), dict(autorizo=1), dict(maximo=True), dict(maximo=0),
                        dict(maximo=9), dict(teto=1001), dict(teto=0), dict(teto=True), dict(texto="  "),
                        dict(texto="a" * 4001), dict(texto=123), dict(perfis={}), dict(ferramentas=["shell"]),
                        dict(id=self.a), dict(destino="f" * 32), dict(versao=-1)):
            with self.subTest(campos=list(mudanca)), self.assertRaises(ErroMesa):
                self.executar(self.pedido(**mudanca))
        for mudanca in (dict(id=self.grupo), dict(destino=self.b), dict(destino=""), dict(maximo=2)):
            with self.subTest(direto=list(mudanca)), self.assertRaises(ErroMesa):
                self.executar(self.direto(**mudanca))
        for mudanca in (dict(modelo="nao-listado"), dict(teto=True), dict(teto=0),
                        dict(teto=1001), dict(api=True)):
            d = self.direto()
            d["perfis"][self.a].update(mudanca)
            with self.subTest(perfil=list(mudanca)), self.assertRaises(ErroMesa):
                self.executar(d)
        self.responder.assert_not_called()
        self.assertEqual(self.uso()["tentativas"], 0)

    def test_contexto_da_conversa_e_limpeza(self):
        self.executar(self.direto(texto="MarcadorTemporarioX"))
        self.executar(self.direto(texto="Continuar"))
        self.assertIn("MarcadorTemporarioX", self.responder.call_args.args[0])
        self.assertIn("ParecerSinteticoX", self.responder.call_args.args[0])
        self.executar({"acao": "limpar_livre"})
        self.executar(self.direto(texto="Outra tarefa"))
        self.assertNotIn("MarcadorTemporarioX", self.responder.call_args.args[0])
        self.assertNotIn("ParecerSinteticoX", self.responder.call_args.args[0])

    def test_mudanca_durante_diagnostico_impede_envio(self):
        def mudar():
            self.editar(self.a, provedor="antigravity")
            return ["gpt-teste"]
        self.modelos.side_effect = mudar
        with self.assertRaises(ErroMesa):
            self.executar(self.direto())
        self.responder.assert_not_called()
        self.assertEqual(self.uso()["tentativas"], 0)

    def test_parar_entre_turnos_preserva_primeiro(self):
        def parar(prompt, modelo, cancelar):
            self.mesa.livre.sinal(True)
            return "Primeira", 2, 17, 4
        self.responder.side_effect = parar
        resultado = self.executar(self.pedido())
        self.assertEqual(len(resultado["respostas"]), 1)
        self.assertTrue(resultado["aviso"])
        self.assertEqual(self.uso()["tentativas"], 1)
        self.assertEqual(self.uso()["pendente"], 0)
        self.responder.assert_called_once()

    def test_conta_indisponivel_sem_reserva_ou_exposicao(self):
        self.modelos.side_effect = ValueError("ErroInternoTesteX")
        with self.assertRaises(ErroMesa) as falha:
            self.executar(self.direto())
        self.assertNotIn("ErroInternoTesteX", str(falha.exception))
        self.responder.assert_not_called()
        self.assertEqual(self.uso()["tentativas"], 0)

    def test_perda_de_franquia_entre_turnos(self):
        self.modelos.side_effect = [["gpt-teste", "gpt-outro"], ValueError("ErroInternoTesteX")]
        self.responder.return_value = ("Primeira", 2, 8, 3)
        r = self.executar(self.pedido())
        self.assertEqual([x["agente"] for x in r["respostas"]], [self.a])
        self.assertTrue(r["aviso"])
        self.assertNotIn("ErroInternoTesteX", r["aviso"])
        self.assertEqual(self.uso()["tentativas"], 1)
        self.responder.assert_called_once()

    def test_perfil_de_outro_provedor_nao_usa_chatgpt(self):
        anterior = self.direto()
        for provedor in ("claude-code", "antigravity"):
            self.editar(self.a, provedor=provedor)
            for pedido in (anterior, self.direto(), self.pedido(destino=self.a)):
                with self.assertRaises(ErroMesa):
                    self.executar(pedido)
        self.responder.assert_not_called()
        self.assertEqual(self.uso()["tentativas"], 0)

    def test_ciclo_e_posicao_externa_nao_criam_outro_turno(self):
        for proximo in (1, 8):
            self.responder.return_value = ("Fim", proximo, 10, 1)
            r = self.executar(self.pedido())
            self.assertEqual([x["agente"] for x in r["respostas"]], [self.a])
        self.assertEqual(self.responder.call_count, 2)

    def test_revogacao_de_envio_e_recebimento(self):
        self.responder.return_value = ("Primeira", 2, 9, 1)
        for envio, recebimento in ((False, True), (True, False)):
            self.editar(self.a, permissoes=["ler", "receber"] + (["enviar"] if envio else []))
            self.editar(self.b, permissoes=["ler", "enviar"] + (["receber"] if recebimento else []))
            r = self.executar(self.pedido(destino=self.a))
            self.assertEqual([x["agente"] for x in r["respostas"]], [self.a])
        self.assertEqual(self.responder.call_count, 2)

    def test_teto_de_rodada_projeto_e_agente_entre_canais(self):
        self.responder.return_value = ("Uma resposta", 2, 12, 3)
        self.executar(self.pedido(maximo=1))
        self.responder.assert_called_once()
        d = self.direto()
        d["perfis"][self.a]["teto"] = 1
        for pedido in (d, self.pedido(teto=1, destino=self.b)):
            with self.assertRaises(ErroMesa):
                self.executar(pedido)
        self.responder.assert_called_once()
        self.assertEqual(self.uso()["tentativas"], 1)

    def test_destino_explicito_e_isolamento_do_direto(self):
        self.executar(self.direto(texto="MarcadorDiretoX"))
        r = self.executar(self.pedido(destino=self.b))
        self.assertEqual([x["agente"] for x in r["respostas"]], [self.b])
        self.assertNotIn("MarcadorDiretoX", self.responder.call_args.args[0])
        self.assertNotIn("ParecerSinteticoX", self.responder.call_args.args[0])

    def test_incerta_bloqueia_apos_reabertura_e_conciliacao_preserva_debito(self):
        self.responder.side_effect = ValueError("TransporteFalhouX")
        with self.assertRaises(ErroMesa) as falha:
            self.executar(self.direto())
        self.assertNotIn("TransporteFalhouX", str(falha.exception))
        self.mesa = preparar(self.pasta)
        u = self.uso()
        self.assertEqual(u["tentativas"], 1)
        self.assertEqual(u["sem_medicao"], 1)
        self.assertGreater(u["pendente"], 0)
        with self.assertRaises(ErroMesa):
            self.executar(self.pedido(destino=self.b))
        baixa = dict(acao="baixar_livre", pendente=u["pendente"])
        with self.assertRaises(ErroMesa):
            self.executar(dict(baixa, pendente=u["pendente"] + 1))
        self.executar(baixa)
        self.assertEqual(self.uso()["pendente"], 0)
        self.assertEqual(self.uso()["sem_medicao"], 1)
        with self.assertRaises(ErroMesa):
            self.executar(self.direto(teto=1))
        self.assertEqual(self.uso()["tentativas"], 1)
        self.responder.assert_called_once()
