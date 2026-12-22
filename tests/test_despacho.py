"""Assinaturas simuladas, projetos temporários e nenhuma chamada externa."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from packages.providers.assinaturas import responder_chatgpt
from packages.providers.claude import responder
from packages.providers.consumo import Consumo, Rota
from packages.providers.contas import Contas
from packages.orchestration.despacho import Despacho
from packages.providers.recibos import LivroDespacho
from packages.orchestration.fila import Fila


class Queda(BaseException):
    pass


class DespachoTeste(TestCase):
    def setUp(self):
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError))
        self.sonda = self.enterContext(patch("packages.providers.assinaturas.modelos_chatgpt",
                                             return_value=("teste@example.invalid", ["modelo-a"])))
        self.codex = self.enterContext(patch("packages.providers.assinaturas.responder_chatgpt",
                                             return_value=("prova-sintetica", 7, 13, 7)))
        self.claude = self.enterContext(patch("packages.providers.claude.responder",
                                              return_value=("resultado-claude", 0, 10, 2)))
        self.enterContext(patch("packages.providers.claude._cliente", return_value=[]))
        self.enterContext(patch("packages.providers.claude._conta", return_value="outro@example.invalid"))
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.t = 1704067200
        self.senha = token_urlsafe(24)
        self.contas, self.revisor = self.projeto("alpha")
        self.livro = Consumo(self.pasta, "org", relogio=lambda: self.t)
        self.livro.limitar("mes", 1)
        self.despacho = Despacho(self.contas.fila)
        self.consulta = dict(acao="consultar", grupo="grupo", agente="lia", missao="m1", chave="x", versao=2)
        self.pedido = dict(self.consulta, acao="enviar", dispositivo="pc", dados="publicos", teto=30,
                           complexidade=2, qualidade=75, texto="pergunta-sintetica", autorizar=True, sem_excedente=True)
        self.vincular("lia", "codex", "modelo-a")

    def projeto(self, nome, org="org"):
        f = Fila(self.pasta, org, nome, relogio=lambda: self.t)
        f.proteger("gestor", self.senha)
        for usuario, papel in (("iris", "supervisor"), ("leo", "operador")):
            f.operador("criar", usuario, papel, self.senha)
        return Contas.assinaturas(self.entrar("leo", nome, org)), Contas.assinaturas(self.entrar("iris", nome, org))

    def entrar(self, nome, projeto="alpha", org="org"):
        fila = Fila(self.pasta, org, projeto, existente=True, relogio=lambda: self.t)
        fila.entrar(nome, self.senha)
        return fila

    def vincular(self, agente, provedor, modelo, projeto=None):
        operador, revisor = projeto or (self.contas, self.revisor)
        campos = dict(grupo="grupo", agente=agente, consultar_cliente=True)
        rota = Rota(provedor, modelo, "ref-0123456789abcdef", "assinatura", 4, 90, "publicos")
        operador.executar(dict(campos, acao="propor", versao=0, rota=asdict(rota), validade=self.t+100000))
        revisor.executar(dict(campos, acao="atestar", versao=1, evidencia="c"*64))

    def test_confirmada_sem_repetir_nem_sondar(self):
        r = self.despacho.executar(self.pedido)
        self.assertEqual((r["estado"], r["tokens"], r["texto"]), ("confirmada", 20, "prova-sintetica"))
        self.assertIsNone(r["pago"])
        self.sonda.side_effect = AssertionError
        outro = Despacho(self.entrar("leo"))
        self.assertEqual(outro.executar(self.consulta), r)
        self.assertEqual(outro.executar(self.pedido), r)
        for campo in (dict(texto="outra"), dict(dispositivo="pc2"), dict(teto=31)):
            with self.assertRaises(ValueError):
                outro.executar(self.pedido | campo)
        self.codex.assert_called_once()
        self.assertEqual(self.livro.resumo("dia", agente="lia")["turnos"], 1)
        for arquivo in self.pasta.rglob("*.sqlite"):
            for dado in (b"pergunta-sintetica", b"prova-sintetica", b"example.invalid"):
                self.assertNotIn(dado, arquivo.read_bytes())
        self.t += 86401
        self.assertNotIn("texto", Despacho(self.entrar("leo")).executar(self.pedido))
        self.codex.assert_called_once()

    def test_queda_antes_do_commit_de_envio(self):
        with patch.object(LivroDespacho, "despachar", side_effect=Queda), self.assertRaises(Queda):
            self.despacho.executar(self.pedido)
        self.codex.assert_not_called()
        self.assertEqual(self.despacho.executar(self.consulta)["estado"], "reservada")
        self.assertEqual(Despacho(self.entrar("leo")).executar(self.pedido)["estado"], "confirmada")
        self.codex.assert_called_once()

    def test_queda_antes_de_gravar_resposta(self):
        with patch.object(LivroDespacho, "confirmar", side_effect=Queda), self.assertRaises(Queda):
            self.despacho.executar(self.pedido)
        outro = Despacho(self.entrar("leo"))
        self.assertEqual(outro.executar(self.pedido)["estado"], "enviada")
        self.t += 301
        self.assertEqual(outro.executar(self.pedido)["estado"], "incerta")
        with self.assertRaises(ValueError):
            outro.executar(dict(self.pedido, chave="outra"))
        self.codex.assert_called_once()
        self.assertEqual(self.livro.resumo("mes")["sem_medicao"], 1)

    def test_falha_do_cliente_sem_reenvio(self):
        self.codex.side_effect = ValueError("segredo")
        self.assertEqual(self.despacho.executar(self.pedido)["estado"], "incerta")
        self.assertEqual(self.despacho.executar(self.pedido)["estado"], "incerta")
        self.codex.assert_called_once()

    def test_recusa_politica_e_troca_de_conta_antes_do_envio(self):
        for campo in (dict(dados="internos"), dict(sem_excedente=False), dict(autorizar=1),
                      dict(versao=1), dict(provedor="api"), dict(qualidade=91)):
            with self.assertRaises(ValueError):
                self.despacho.executar(self.pedido | campo)
        self.sonda.side_effect = [self.sonda.return_value, ("outro@example.invalid", ["modelo-a"])]
        with self.assertRaises(ValueError):
            self.despacho.executar(self.pedido)
        self.assertEqual(self.livro.resumo("mes")["reservas"], 1)
        self.codex.assert_not_called()

    def test_revogacao_durante_turno_preserva_medicao(self):
        def revogar(*_, **kwargs):
            self.revisor.executar(dict(grupo="grupo", agente="lia", acao="revogar", versao=2))
            return "resposta", 0, 10, 3
        self.codex.side_effect = revogar
        with self.assertRaises(ValueError):
            self.despacho.executar(self.pedido)
        with self.assertRaises(ValueError):
            self.despacho.executar(self.consulta)
        self.assertEqual(self.livro.resumo("mes")["tokens_medidos"], 13)

    def test_limite_compartilhado_dois_dispositivos(self):
        beta = self.projeto("beta")
        self.vincular("bob", "claude-code", "sonnet", beta)
        def enviar(tarefa):
            operador, pedido = tarefa
            try:
                return Despacho(operador.fila).executar(pedido)["estado"]
            except ValueError:
                return "negada"
        with ThreadPoolExecutor(2) as pool:
            tarefas = [(self.contas, self.pedido), (beta[0], dict(self.pedido, agente="bob", dispositivo="pc2"))]
            estados = list(pool.map(enviar, tarefas))
        self.assertCountEqual(estados, ["negada", "confirmada"])
        self.assertEqual(self.codex.call_count + self.claude.call_count, 1)
        self.assertEqual(self.livro.resumo("mes")["turnos"], 1)

    def test_claude_sem_desvio_para_codex(self):
        self.vincular("bob", "claude-code", "sonnet")
        r = self.despacho.executar(dict(self.pedido, agente="bob"))
        self.assertEqual((r["provedor"], r["tokens"], r["texto"]), ("claude-code", 12, "resultado-claude"))
        self.claude.assert_called_once()
        self.codex.assert_not_called()

    def test_codex_troca_na_ultima_sonda_do_cliente(self):
        self.codex.side_effect = responder_chatgpt
        self.sonda.side_effect = [self.sonda.return_value] * 2 + [("troca@example.invalid", ["modelo-a"])]
        with patch("packages.providers.assinaturas._comando", return_value=[]), patch("packages.providers.assinaturas._executar") as cli:
            self.assertEqual(self.despacho.executar(self.pedido)["estado"], "incerta")
            self.assertEqual(self.despacho.executar(self.pedido)["estado"], "incerta")
            cli.assert_not_called()
        self.codex.assert_called_once()
        self.assertEqual(self.sonda.call_count, 5)

    def test_claude_confere_vinculo_no_transporte(self):
        self.vincular("bob", "claude-code", "sonnet")
        self.claude.side_effect = responder
        with patch("packages.providers.assinaturas._executar", return_value=b"") as cli, \
             patch("packages.providers.claude._resultado", return_value=("texto", 0, 1, 1)):
            r = self.despacho.executar(dict(self.pedido, agente="bob"))
            self.assertEqual(r["estado"], "confirmada")
            cli.assert_called_once()

    def test_auditor_concilia_sem_enviar_ou_reativar(self):
        self.codex.side_effect = ValueError()
        r = self.despacho.executar(self.pedido)
        self.assertEqual(r["estado"], "incerta")
        escopo = ("alpha", "grupo", "lia")
        campos = dict(conta=r["conta"], provedor=r["provedor"], referencia="d"*64, micros=43, tokens=16)
        with self.assertRaises(ValueError):
            self.livro.conciliar(escopo, "m1", "x", **campos)
        with self.assertRaises(ValueError):
            self.livro.revogar(escopo)
        with self.assertRaises(ValueError):
            self.livro.finalizar(escopo, "m1", "x", "confirmada")
        self.revisor.executar(dict(grupo="grupo", agente="lia", acao="revogar", versao=2))
        pedido = dict(self.consulta, **campos, acao="conciliar", confirmar=True)
        gestor = self.entrar("gestor")
        gestor.operador("criar", "rui", "auditor", self.senha)
        auditor = Contas(self.entrar("rui"))
        for pessoa in (self.contas, self.revisor, Contas(gestor)):
            with self.assertRaises((PermissionError, ValueError)):
                pessoa.executar(pedido)
        for campo in (dict(versao=3), dict(confirmar=False), dict(micros=None), dict(referencia="bruta")):
            with self.assertRaises(ValueError):
                auditor.executar(pedido | campo)
        confirmado = auditor.executar(pedido)
        self.assertEqual(confirmado["estado"], "conciliada")
        self.assertEqual(confirmado["pago"], 43)
        self.assertEqual(auditor.executar(pedido), confirmado)
        with self.assertRaises(ValueError):
            auditor.executar(dict(pedido, micros=44))
        with self.assertRaises(ValueError):
            self.despacho.executar(self.pedido)
        self.assertTrue(any(e["acao"] == "conta_conciliar" and e["resultado"] == "concluida"
                            for e in auditor.fila.auditoria()))
        self.codex.assert_called_once()

    def test_mesmos_identificadores_em_duas_organizacoes(self):
        primeira = self.despacho.executar(self.pedido)
        outra = self.projeto("alpha", "outra")
        Consumo(self.pasta, "outra", relogio=lambda: self.t).limitar("mes", 1)
        self.vincular("lia", "codex", "modelo-a", outra)
        segundo = Despacho(outra[0].fila)
        with self.assertRaises(ValueError):
            segundo.executar(self.consulta)
        self.codex.return_value = ("independente", 0, 4, 3)
        segunda = segundo.executar(self.pedido)
        self.assertNotEqual(primeira["id"], segunda["id"])
        self.assertEqual(segunda["texto"], "independente")
        self.assertEqual(self.despacho.executar(self.consulta), primeira)
        self.assertEqual(self.codex.call_count, 2)
