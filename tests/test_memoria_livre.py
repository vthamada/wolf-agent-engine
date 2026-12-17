"""Continuidade por canal, com provedores substituídos e a DPAPI local."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from estudio import preparar
from apps.studio.mesa_ui import ErroMesa


class MemoriaTest(TestCase):
    def setUp(self):
        from packages.orchestration import turno
        self.enterContext(patch.object(turno, "_enviar", turno.processar))
        self.pasta = Path(self.enterContext(TemporaryDirectory())) / "dados"
        self.enterContext(patch("packages.providers.assinaturas._cliente", side_effect=AssertionError))
        self.modelos = self.enterContext(patch("packages.providers.assinaturas.modelos_chatgpt", return_value=["gpt-a", "gpt-b"]))
        self.cliente = self.enterContext(patch("packages.providers.assinaturas.responder_chatgpt",
                                               return_value=("PrimeiroX", 0, 7, 1)))
        self.reabrir()
        c = self.mesa.executar(dict(acao="equipe_livre", versao=0))
        self.a, self.b = c["grupos"][0]["membros"]
        self.grupo = dict(canal="grupo", id=c["grupos"][0]["id"])
        self.direto = dict(canal="direto", id=self.a)
        self.perfis = {a: dict(modelo=m, teto=12, confirmado=True, provedor="codex")
                       for a, m in zip((self.a, self.b), ("gpt-a", "gpt-b"))}

    def reabrir(self):
        self.mesa = preparar(self.pasta)
        self.executar = self.mesa.livre.executar

    def catalogo(self):
        return self.mesa.executar(dict(acao="catalogo"))

    def enviar(self, texto="ExemploX", direto=False):
        escopo = self.direto if direto else self.grupo
        return self.executar(dict(acao="livre", **escopo, versao=self.catalogo()["versao"],
                                  destino=self.a, texto=texto, maximo=1 if direto else 2, teto=20,
                                  perfis={self.a: self.perfis[self.a]} if direto else self.perfis, autorizo=True))

    def historico(self, direto=False):
        return self.executar(dict(acao="historico_livre", **(self.direto if direto else self.grupo)))

    def memoria(self):
        return json.loads(self.cliente.call_args.args[0].rsplit("\n", 1)[1])["historico_pessoal"]

    def pausar(self):
        def parar(*args):
            self.mesa.livre.sinal(True)
            return "EntregaX", 2, 21, 3
        self.cliente.side_effect = parar
        r = self.enviar()
        self.assertTrue(r["aviso"])
        self.cliente.side_effect = None
        self.reabrir()
        h = self.historico()
        self.assertEqual(h["trocas"][0]["estado"], "pausada")
        return dict(acao="retomar_livre", **self.grupo, versao=h["versao"], rodada=r["rodada"], autorizo=True)

    def test_retomar_sequencia_sem_reler_origem(self):
        d = self.pausar()
        self.assertEqual(self.historico()["trocas"][0]["restantes"], 1)
        self.modelos.reset_mock()
        r = self.executar(d)
        self.assertEqual([x["agente"] for x in r["respostas"]], [self.a, self.b])
        self.assertEqual(self.cliente.call_args.args[1], "gpt-b")
        self.assertIn("EntregaX", self.cliente.call_args.args[0])
        self.assertEqual(self.memoria(), [])
        self.reabrir()
        self.assertEqual(self.executar(d)["respostas"][-1]["texto"], "PrimeiroX")
        self.assertEqual((self.cliente.call_count, self.modelos.call_count), (2, 1))
        self.assertEqual(self.catalogo()["uso"]["tentativas"], 2)

    def test_historico_sem_cliente_e_memoria_por_canal(self):
        self.enviar("IndividualX", True)
        self.reabrir()
        self.enviar("GrupoX")
        self.assertFalse(self.memoria())
        self.reabrir()
        self.assertEqual(self.historico(True)["trocas"][0]["pergunta"], "IndividualX")
        self.assertEqual(self.historico()["trocas"][0]["pergunta"], "GrupoX")
        self.assertEqual(self.modelos.call_count, 2)
        self.enviar("ContinuarX", True)
        self.assertEqual(self.memoria(), [dict(pedido="IndividualX", resposta="PrimeiroX")])

    def test_limite_de_quatro_trocas(self):
        for n in range(5):
            self.enviar("Pergunta" + str(n), True)
        self.reabrir()
        self.enviar("Sexta", True)
        self.assertEqual([r["pedido"] for r in self.memoria()], ["Pergunta" + str(n) for n in range(1, 5)])

    def test_escopo_autorizacao_e_versao(self):
        d = self.pausar()
        for campos in (dict(autorizo=False), dict(autorizo=1), self.direto, dict(rodada=50),
                       dict(versao=d["versao"] - 1), dict(texto="Alterado"), dict(teto=100)):
            with self.assertRaises(ErroMesa):
                self.executar(dict(d, **campos))
        with self.assertRaises(ErroMesa):
            self.enviar()
        self.assertEqual(self.cliente.call_count, 1)

    def test_permissao_revogada(self):
        d = self.pausar()
        c = self.catalogo()
        perfil = c["agentes"][1]
        perfil.pop("gasto")
        perfil["permissoes"] = ["ler"]
        self.mesa.executar(dict(acao="agente", versao=c["versao"], dados=perfil))
        with self.assertRaises(ErroMesa):
            self.executar(dict(d, versao=self.catalogo()["versao"]))
        self.assertEqual(self.cliente.call_count, 1)

    def test_sem_reenvio_apos_resultado_perdido(self):
        self.cliente.side_effect = ValueError("PrivadoX")
        with self.assertRaises(ErroMesa):
            self.enviar()
        self.reabrir()
        h = self.historico()
        t, = h["trocas"]
        self.assertEqual(t["estado"], "incerta")
        with self.assertRaises(ErroMesa):
            self.executar(dict(acao="apagar_livre", **self.grupo, versao=h["versao"], confirmo=True))
        self.executar(dict(acao="baixar_livre", pendente=self.catalogo()["uso"]["pendente"]))
        h = self.historico()
        self.assertEqual(h["trocas"][0]["estado"], "bloqueada")
        with self.assertRaises(ErroMesa):
            self.executar(dict(acao="retomar_livre", **self.grupo, versao=h["versao"],
                               rodada=t["rodada"], autorizo=True))
        self.assertEqual(self.cliente.call_count, 1)

    def test_apagar_isola_canal_e_preserva_contagem(self):
        self.enviar()
        self.enviar("OutroX", True)
        d = dict(acao="apagar_livre", **self.grupo, versao=self.catalogo()["versao"])
        with self.assertRaises(ErroMesa):
            self.executar(dict(d, confirmo=False))
        self.executar(dict(d, confirmo=True))
        self.reabrir()
        self.assertEqual(self.historico()["trocas"], [])
        self.assertEqual(len(self.historico(True)["trocas"]), 1)
        self.assertEqual(self.catalogo()["uso"]["tentativas"], 2)
        self.enviar()
        self.assertEqual(self.memoria(), [])

    def test_alteracao_do_cifrado_bloqueia(self):
        self.enviar()
        with self.mesa.livre.catalogo._abrir(True) as db:
            db.execute("UPDATE passos_memoria SET resultado=zeroblob(64)")
        self.reabrir()
        with self.assertRaises(ErroMesa):
            self.historico()
        with self.assertRaises(ErroMesa):
            self.enviar()
        self.assertEqual(self.cliente.call_count, 1)

    def test_pacote_de_turno_integro_e_uso_unico(self):
        from packages.orchestration import turno
        with patch.object(turno, "_enviar") as enviar:
            with self.assertRaises(ErroMesa):
                self.enviar("MensagemSintetica", True)
        controle, seq, pacote = enviar.call_args.args
        self.assertNotIn(b"MensagemSintetica", pacote)
        with self.assertRaises(ErroMesa):
            turno.processar(controle, seq, pacote[:-1])
        self.cliente.assert_not_called()
        turno.processar(controle, seq, pacote)
        with self.assertRaises(ErroMesa):
            turno.processar(controle, seq, pacote)
        self.cliente.assert_called_once()
        self.assertEqual(self.catalogo()["uso"]["tentativas"], 1)

    def test_sair_deixa_terminar_apenas_o_turno_iniciado(self):
        def sair(prompt, modelo, cancelar):
            self.mesa.livre.sinal(sair=True)
            self.assertFalse(cancelar.is_set())
            return "EntregaX", 2, 21, 3
        self.cliente.side_effect = sair
        r = self.enviar()
        self.assertEqual(len(r["respostas"]), 1)
        self.reabrir()
        t, = self.historico()["trocas"]
        self.assertEqual((t["estado"], t["restantes"]), ("pausada", 1))
        self.cliente.assert_called_once()

    def test_disputa_na_gravacao_nao_repete_cliente(self):
        from wolf_engine import WorkerBusy
        fechar = self.mesa.livre._fechar
        def disputar(*args, **kwargs):
            if gravar.call_count == 1:
                raise WorkerBusy()
            fechar(*args, **kwargs)
        with patch.object(self.mesa.livre, "_fechar", side_effect=disputar) as gravar:
            r = self.enviar(direto=True)
        self.assertEqual(gravar.call_count, 2)
        self.assertEqual(r["respostas"][0]["texto"], "PrimeiroX")
        self.cliente.assert_called_once()
