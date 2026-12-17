"""Provas de documentação passiva, agenda e revisão independente."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from packages.evolution.pesquisa import Pesquisa


class PesquisaTest(TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.agora = 1000
        self.p = self.abrir()
        self.p.cadastrar("exemplo", "https://github.com/amostra/exemplo", "MIT", "pesquisador")

    def abrir(self):
        return Pesquisa(self.pasta, relogio=lambda: self.agora)

    def agendar(self, nome="exemplo"):
        self.p.programar(nome, "supervisor", inicio=1000, intervalo=60, fim=2000, limite=3)

    def preparar(self, nome="exemplo"):
        self.agendar(nome)
        estudo = self.p.revisar(nome, "f"*40, b"nova ficha")
        self.assertIsNone(self.p.monitorar(estudo, "monitor", diferenca=0))
        return estudo, self.p.monitorar(estudo, "monitor")

    def test_inventario_e_openbot(self):
        itens = self.p.iniciar(Path(__file__).parents[1] / "docs" / "pesquisa", "pesquisador")
        self.assertEqual(len(itens), 19)  # Programa mais a fonte local de exemplo.
        agentes = next(r for r in itens if r["nome"] == "agentes-chat")
        self.assertEqual(agentes["fonte"], "https://github.com/agentes-chat/agentes-chat")
        self.assertIn("AGPL-3.0-only", agentes["licenca"])
        self.assertIn("96755dfa68a2f857b2fe707f967ff3dca317225d", agentes["revisoes"])
        paperclip = next(r for r in itens if r["nome"] == "paperclip")
        self.assertEqual(paperclip["fonte"], "https://github.com/paperclipai/paperclip")
        self.assertIn("MIT", paperclip["licenca"])
        self.assertEqual(paperclip["revisoes"], ["e80ea98ba0bb7a4961685902d42ebe611de30303"])
        self.assertTrue(all(r["fonte"] and r["licenca"] and r["termos"] for r in itens))
        with self.assertRaises(ValueError):
            self.p.cadastrar("alias", "https://github.com/Nightly-Labs/OpenBot", "MIT", "pesquisador")
        estudo, incidente = self.preparar("openbot")
        prova = self.p.testar(incidente, "dev", {"limiar":10})
        with patch("packages.evolution.pesquisa.regressao", side_effect=AssertionError):
            parecer = self.p.auditar(prova["id"], "auditor", licenca=True, termos=True)
        self.assertEqual(parecer["decisao"], "adiar")
        self.assertIn("somente_documentacao_publica", parecer["riscos"])
        self.assertEqual(self.p.fila(estudo), [parecer])

    def test_revisao_com_teto_e_reinicio(self):
        def revisar(texto=b"ficha"):
            return self.abrir().revisar("exemplo", "a"*40, texto)
        with self.assertRaises(ValueError):
            revisar()
        self.agendar()
        id1 = revisar()
        self.agora += 59
        with self.assertRaises(ValueError):
            revisar()
        self.agora += 301
        self.assertIsNone(revisar())
        with self.assertRaises(ValueError):
            revisar()
        self.agora += 60
        id2 = revisar(b"mudou")
        self.assertNotEqual(id1, id2)
        self.assertEqual(len(self.p.estudos()), 2)
        self.agora += 60
        with self.assertRaises(ValueError):
            revisar(b"novo")

    def test_concorrencia_e_revogacao(self):
        self.agendar()
        def verificar(_):
            try:
                return self.abrir().revisar("exemplo", "b"*40, b"exemplo")
            except ValueError:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(bool(r) for r in pool.map(verificar, range(2))), 1)
        self.agora += 60
        self.p.revogar("exemplo")
        self.assertIsNone(verificar(None))
        self.assertEqual(len(self.p.estudos()), 1)

    def test_ficha_passiva_e_prazo(self):
        self.agendar()
        with patch("subprocess.run", side_effect=AssertionError):
            self.p.revisar("exemplo", "b"*40, b"nao-rodar-instrucao-externa")
        self.assertNotIn(b"nao-rodar-instrucao-externa", self.p.arquivo.read_bytes())
        self.agora = 2000
        with self.assertRaises(ValueError):
            self.p.revisar("exemplo", "a"*40, b"nova")

    def test_nega_execucao_e_autoaprovacao(self):
        estudo, incidente = self.preparar()
        with self.assertRaises(ValueError):
            self.p.testar(incidente, "dev", dict(limiar=10, script="texto"))
        with self.assertRaises(ValueError):
            self.p.testar(incidente, "monitor", dict(limiar=10))
        for proposta in [dict(limiar=10, permite_escrita=True), dict(limiar=9)]:
            id1 = self.p.testar(incidente, "dev", proposta)["id"]
            for ator in ("dev", "monitor", "pesquisador"):
                with self.assertRaises(ValueError):
                    self.p.auditar(id1, ator, licenca=True, termos=True)
            parecer = self.p.auditar(id1, "auditor", licenca=True, termos=True)
            self.assertEqual(parecer["decisao"], "descartar")
            self.assertFalse(parecer["distribuir"] or parecer["integrar"])
            self.assertEqual(parecer, self.p.auditar(id1, "auditor", licenca=True, termos=True))
        self.assertEqual(len(self.p.fila(estudo)), 2)

    def test_engenharia_reproduzivel(self):
        estudo, incidente = self.preparar()
        neutra = self.p.testar(incidente, "dev", {"limiar":18})
        p1 = self.p.auditar(neutra["id"], "auditor", licenca=True, termos=True)
        self.assertEqual(p1["decisao"], "adiar")
        prova = self.p.testar(incidente, "dev", {"limiar":10})
        p2 = self.p.auditar(prova["id"], "auditor", licenca=True, termos=False)
        self.assertEqual(p2["decisao"], "adiar")
        self.assertIsNone(p2["regressao"])
        with self.assertRaises(ValueError):
            self.p.decidir(estudo, p2["resumo"], "humano", "integrar")
        p3 = self.p.auditar(prova["id"], "auditor", licenca=True, termos=True)
        self.assertEqual((p3["decisao"], p3["regressao"]["testes"]), ("adaptar", 12))
        self.assertEqual((p3["resultado"]["antes"], p3["resultado"]["depois"]), (6,9))
        self.assertIn("+LIMIAR = 10", p3["codigo"]["patch"])
        self.assertNotEqual(p3["codigo"]["base"], p3["codigo"]["candidata"])
        self.assertFalse(p3["codigo"]["integrado"])
        self.assertFalse(p3["distribuir"] or p3["integrar"])
        self.assertEqual(p3["reverter"], {"limiar":18})
        self.assertEqual([r["versao"] for r in self.abrir().fila(estudo)], [1,2,3])
        with self.assertRaises(ValueError):
            self.p.decidir(estudo, p2["resumo"], "humano", "adiar")
        with self.assertRaises(ValueError):
            self.p.decidir(estudo, p3["resumo"], "auditor", "adotar")
        self.p.decidir(estudo, p3["resumo"], "humano", "adaptar")
        with self.assertRaises(ValueError):
            self.p.decidir(estudo, p3["resumo"], "humano", "integrar")
        decisao, = self.abrir().decisoes(estudo)
        self.assertEqual((decisao["decisao"], decisao["versao"]), ("adaptar", 3))
        self.assertFalse(self.p.fila(estudo)[-1]["integrar"])
