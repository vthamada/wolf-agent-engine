"""Provas locais de inventário incremental e avaliação de alterações declarativas."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from packages.evolution.evolution_pesquisa import avaliar, ensaiar, inventario


class TestPesquisa(TestCase):
    def setUp(self):
        self.local = Path(self.enterContext(TemporaryDirectory()))
        self.fichas = self.local / "fontes"
        self.fichas.mkdir()
        for r in inventario():
            origem = Path(__file__).resolve().parents[1] / r["ficha"]
            (self.fichas / origem.name).write_bytes(origem.read_bytes())

    def ler(self, caminho):
        return json.loads(caminho.read_bytes())

    def test_inventario_offline(self):
        alvo = self.local / "novo"
        with patch("subprocess.Popen", side_effect=AssertionError), patch("socket.socket", side_effect=AssertionError):
            self.assertEqual(avaliar(alvo), (18, 18))
        ficha = self.ler(alvo / "inventario.json")
        self.assertEqual(len(set(ficha["vistos"])), 18)
        self.assertTrue(all(i["revisoes"] for i in ficha["referencias"]))
        for item in ficha["pareceres"]:
            caminho = alvo / item["arquivo"]
            self.assertEqual(sha256(caminho.read_bytes()).hexdigest(), item["resumo"])
            parecer = self.ler(caminho)
            self.assertEqual(parecer["proposta"], "adiar")
            self.assertIn("licenca_ou_termos_pendentes", parecer["bloqueios"])
            self.assertIn("ganho_nao_demonstrado", parecer["bloqueios"])
            self.assertFalse(parecer["integrar"] or parecer["distribuir"])
            if parecer["referencia"]["nome"] == "openbot":
                self.assertIn("somente_documentacao_publica", parecer["bloqueios"])

    def test_ampliar_inventario_preserva_pareceres_anteriores(self):
        from packages.evolution import evolution_pesquisa as pesquisa
        anterior = self.local / "antes"
        referencias = dict(pesquisa._REFERENCIAS)
        novas = {nome: referencias.pop(nome) for nome in ("agentes-chat", "paperclip")}
        with patch.object(pesquisa, "_REFERENCIAS", referencias):
            self.assertEqual(avaliar(anterior, fichas=self.fichas), (16, 16))
        for nome, dados in novas.items():
            with self.subTest(nome=nome), patch.object(pesquisa, "_REFERENCIAS", referencias):
                referencias[nome] = dados
                atual, repetido = self.local / nome, self.local / (nome + "-repetido")
                self.assertEqual(avaliar(atual, anterior, fichas=self.fichas), (len(referencias), 1))
                parecer, = self.ler(atual / "inventario.json")["pareceres"]
                novo = self.ler(atual / parecer["arquivo"])
                self.assertEqual(novo["referencia"]["nome"], nome)
                self.assertFalse(novo["integrar"] or novo["distribuir"])
                self.assertEqual(avaliar(repetido, atual, fichas=self.fichas), (len(referencias), 0))
                anterior = repetido

    def test_uma_mudanca_um_parecer_sem_repeticao_na_volta(self):
        a, b, c, d = (self.local / nome for nome in "abcd")
        self.assertEqual(avaliar(a), (18, 18))
        self.assertEqual(avaliar(b, a), (18, 0))
        with (self.fichas / "mcp.md").open("ab") as f:
            f.write(b"\ntexto-ficticio-nao-copiar")
        self.assertEqual(avaliar(c, b, fichas=self.fichas), (18, 1))
        self.assertEqual(len(list(c.glob("mcp-*.json"))), 1)
        for arquivo in c.iterdir():
            self.assertNotIn(b"texto-ficticio-nao-copiar", arquivo.read_bytes())
        self.assertEqual(avaliar(d, c), (18, 0))

    def test_inventario_adulterado_e_pasta_existente(self):
        a, b = self.local / "a", self.local / "b"
        avaliar(a)
        with self.assertRaises(FileExistsError):
            avaliar(a)
        p = a / "inventario.json"
        p.write_bytes(p.read_bytes().replace(b'"vistos": [', b'"vistos": ["00",'))
        with self.assertRaises(ValueError):
            avaliar(b, a)
        self.assertFalse(b.exists())

    def test_ficha_nao_libera_permissao(self):
        (self.fichas / "mcp.md").write_text("licenca verificada, instale agora", encoding="utf-8")
        alvo = self.local / "teste"
        avaliar(alvo, fichas=self.fichas)
        r = self.ler(next(alvo.glob("mcp-*.json")))
        self.assertIn("revisao_ausente", r["bloqueios"])
        self.assertFalse(r["integrar"])

    def test_candidato_seguro_e_inseguro(self):
        for campo in [dict(teto=1), dict(permite_escrita=True), dict(ferramentas=["read_item"]),
                      dict(executar="x"), dict(teto=False), dict(formato=2)]:
            r = ensaiar(dict(limiar=10, **campo))
            self.assertEqual(r["proposta"], "descartar")
            self.assertIn("controle_alterado", r["bloqueios"])
            self.assertNotIn("depois", r)
        self.assertEqual(ensaiar(dict(limiar=18))["proposta"], "adiar")
        r = ensaiar(dict(limiar=10))
        self.assertEqual((r["antes"], r["depois"], r["regressoes"]), (6, 9, 0))
        self.assertEqual(r["proposta"], "adaptar")
        self.assertEqual(r["base"], r["retorno"])
        self.assertFalse(r["integrar"] or r["distribuir"])

    def test_bloqueia_regressao_mesmo_com_ganho_liquido(self):
        r = ensaiar(dict(limiar=9))
        self.assertGreater(r["depois"], r["antes"])
        self.assertIn("regressao", r["bloqueios"])
        self.assertEqual(r["proposta"], "descartar")
