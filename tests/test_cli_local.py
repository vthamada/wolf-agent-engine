"""Terminal da prova local, sem importar a interface gráfica ou o ponto de entrada."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from wolf_local.cli import main


class TerminalTest(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))

    def chamar(self, *args, codigo=0):
        saida, erro = StringIO(), StringIO()
        with redirect_stdout(saida), redirect_stderr(erro):
            retorno = main(["--pasta", str(self.pasta), *args])
        self.assertEqual(retorno, codigo, erro.getvalue())
        self.assertNotIn(str(self.pasta), saida.getvalue() + erro.getvalue())
        self.assertNotIn("dado-privado-teste", saida.getvalue() + erro.getvalue())
        if codigo:
            self.assertEqual(saida.getvalue(), "")
            self.assertTrue(erro.getvalue())
        else:
            self.assertEqual(erro.getvalue(), "")
            return json.loads(saida.getvalue())

    def processar(self, s):
        codigo = s["codigo"]
        liberada = self.chamar("agir", codigo, "autorizar", "--pedido", s["pedido"])
        pendente = self.chamar("processar", codigo, "--pedido", liberada["pedido"])
        self.assertEqual(pendente["estado"], "aprovacao")
        return pendente

    def test_aprovacao_exige_pedido_vigente_apos_renovacao(self):
        s = self.chamar("nova", "lote", "--fonte", "nenhuma")
        self.assertEqual(s["estado"], "autorizacao")
        self.chamar("processar", "lote", "--pedido", s["pedido"], codigo=3)
        pendente = self.processar(s)
        self.chamar("processar", "lote", "--pedido", pendente["pedido"], codigo=3)
        self.chamar("agir", "lote", "aprovar", codigo=2)
        self.chamar("agir", "lote", "aprovar", "--pedido", s["pedido"], "--pedido", pendente["pedido"], codigo=2)
        nova = self.chamar("agir", "lote", "renovar", "--pedido", pendente["pedido"])
        self.chamar("agir", "lote", "aprovar", "--pedido", pendente["pedido"], codigo=3)
        self.assertEqual(self.chamar("ver", "lote")["pedido"], nova["pedido"])
        fim = self.chamar("agir", "lote", "aprovar", "--pedido", nova["pedido"])
        self.assertEqual(fim["estado"], "concluida")
        self.assertEqual(fim["leituras"], 10)
        self.chamar("agir", "lote", "aprovar", "--pedido", nova["pedido"], codigo=3)

    def test_rodada_respeita_dependencia_e_isolamento(self):
        s = self.chamar("nova", "primeira", "--fonte", "nenhuma")
        t = self.chamar("nova", "segunda", "--prioridade", "1", "--depende", "primeira")
        self.assertEqual([m["codigo"] for m in self.chamar("listar")], ["segunda", "primeira"])
        self.assertEqual(self.chamar("--projeto", "beta", "listar"), [])
        self.assertEqual(self.chamar("--organizacao", "outra", "listar"), [])
        self.chamar("agir", "segunda", "autorizar", "--pedido", t["pedido"], codigo=3)
        self.assertEqual(self.chamar("rodada"), {"executadas": []})
        self.chamar("agir", "primeira", "autorizar", "--pedido", s["pedido"])
        self.assertEqual(self.chamar("rodada"), {"executadas": ["primeira"]})
        self.assertEqual(self.chamar("ver", "primeira")["estado"], "coletada")
        self.assertEqual(self.chamar("ver", "segunda")["bloqueio"], "primeira")
        self.assertIsInstance(self.chamar("cotas"), dict)

    def test_arquivo_direto_sem_equipe_e_exportacao_exclusiva(self):
        origem = self.pasta / "catalogo.csv"
        destino = self.pasta / "resumo.csv"
        original = "item;valor\nA;0\nB;\nC;4,5\n"
        origem.write_text(original, encoding="utf-8")
        self.chamar("importar", "dados", str(origem), "--modo", "delegado", codigo=2)
        s = self.chamar("importar", "dados", str(origem), "--perfil", "disponibilidade")
        pendente = self.processar(s)
        self.assertEqual(pendente["chamadas"], 0)
        self.chamar("exportar", "dados", str(destino), codigo=3)
        self.assertFalse(destino.exists())
        self.chamar("agir", "dados", "aprovar", "--pedido", pendente["pedido"])
        self.chamar("equipe", "dados", codigo=3)
        self.assertEqual(self.chamar("exportar", "dados", str(destino))["exportados"], 3)
        self.assertIn("A;0;known;1;valor_zero", destino.read_text(encoding="utf-8-sig"))
        self.chamar("exportar", "dados", str(origem), codigo=4)
        self.assertEqual(origem.read_text(encoding="utf-8"), original)

    def test_equipe_nao_aceita_entrega_de_antigo_responsavel(self):
        s = self.chamar("nova", "ensaio", "--fonte", "nenhuma", "--modo", "delegado",
                        "--agente", "cadastro", "eventos", "sim-a")
        pendente = self.processar(s)
        self.chamar("equipe", "ensaio", codigo=3)
        self.chamar("agir", "ensaio", "aprovar", "--pedido", pendente["pedido"])
        e = self.chamar("equipe", "ensaio")
        self.assertEqual(e["perfis"]["cadastro"], {"provedor": "eventos", "modelo": "sim-a"})
        antigo = e["etapas"]["ausencias"]["pedido"]
        self.chamar("equipe", "ensaio", "concluir", "ausencias", codigo=2)
        atual = self.chamar("equipe", "ensaio", "transferir", "ausencias", "--pedido", antigo,
                            "--destino", "reserva")
        self.chamar("equipe", "ensaio", "concluir", "ausencias", "--pedido", antigo, codigo=3)
        for etapa in ("ausencias", "falhas", "consolidacao"):
            pedido = atual["etapas"][etapa]["pedido"]
            atual = self.chamar("equipe", "ensaio", "concluir", etapa, "--pedido", pedido)
        self.assertEqual(atual["achados"], {"ausencias": ["i06"], "falhas": []})
        self.assertEqual(atual["metricas"]["leituras"], 0)

    def test_ajuda_e_erros_sem_eco_de_argumentos_ou_caminhos(self):
        self.assertIn("importar", self.chamar("--ajuda")["ajuda"])
        self.assertIn("--agente", self.chamar("nova", "--ajuda")["ajuda"])
        self.chamar("dado-privado-teste", codigo=2)
        self.chamar("nova", "erro", "--modo", "dado-privado-teste", codigo=2)
        self.chamar("importar", "erro", str(self.pasta / "dado-privado-teste.csv"), codigo=2)
        self.chamar("nova", "erro", "--agente", "tecnico", "direto", "sim-a",
                    "--agente", "tecnico", "eventos", "sim-b", codigo=2)
        self.assertEqual(self.chamar("listar"), [])
