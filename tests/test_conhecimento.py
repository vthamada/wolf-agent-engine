"""Memória de produto com fontes e pessoas fictícias, sem assinaturas."""
from contextlib import closing
from dataclasses import replace
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from packages.memory import conhecimento as c


class ConhecimentoTest(TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.base = self.raiz / "conhecimento.sqlite"
        self.revisor = c.Identidade("empresa", "alpha", "equipe", "nina", True, "canal-1")
        self.membro = replace(self.revisor, agente="lia", supervisor=False)
        self.envio = dict(tipo="grupo", texto="Inventário inclui 0 unidades.", fonte="Lote A", dias=1)
        self.ref = dict(codigo=1, revisao=1)

    def executar(self, acao, quem=None, agora=100, **campos):
        return c.executar(self.raiz, dict(acao=acao, **campos), identidade=quem or self.revisor, agora=agora)

    def contexto(self, consulta, quem=None, limite=500, agora=100):
        return self.executar("contexto", quem, agora, consulta=consulta, limite=limite)

    def test_procedimento_aprovado_e_corrigido(self):
        d = dict(self.envio, classe="procedimento", evidencia="missao-001:v1:i04", confianca=94)
        self.assertEqual(self.executar("propor", self.membro, **d)["total"], 0)
        registro, = self.executar("estado")["itens"]
        self.assertEqual(registro["estado"], "pendente")
        self.assertEqual(registro["autor"], "lia")
        self.assertEqual(self.contexto("saldo")["total"], 0)
        with self.assertRaises(ValueError):
            self.executar("aprovar", self.membro, **self.ref)
        with self.assertRaises(ValueError):
            self.executar("aprovar", replace(self.membro, supervisor=True), **self.ref)
        aprovado, = self.executar("aprovar", **self.ref)["itens"]
        self.assertEqual((aprovado["revisao"], aprovado["revisor"], aprovado["confianca"]), (2, "nina", 94))
        self.assertEqual(self.contexto("saldo", self.membro)["itens"][0]["evidencia"], d["evidencia"])
        with self.assertRaises(ValueError):
            self.executar("aprovar", **self.ref)
        novo, = self.executar("corrigir", codigo=1, revisao=2, texto="Nova regra", fonte="A", dias=3)["itens"]
        self.assertEqual(novo["estado"], "pendente")
        self.assertEqual(self.contexto("regra")["total"], 0)
        self.assertEqual(self.contexto("saldo")["total"], 0)

    def test_isolamento_antes_da_decifracao(self):
        self.executar("registrar", **dict(self.envio, tipo="conversa", classe="conversa"))
        for pessoa in (self.membro, replace(self.revisor, conversa="canal-2"), replace(self.revisor, conversa=None),
                       replace(self.revisor, empresa="outra"), replace(self.revisor, grupo="outro"),
                       replace(self.revisor, projeto="beta")):
            with patch.object(c.protecao_local, "abrir", side_effect=AssertionError):
                self.assertEqual(self.contexto("saldo", pessoa)["total"], 0)
                with self.assertRaises(ValueError):
                    self.executar("excluir", pessoa, **self.ref)
        self.assertEqual(self.contexto("estoque")["total"], 1)

    def test_episodio_e_referencia(self):
        with self.assertRaises(ValueError):
            self.executar("registrar", **self.envio, classe="episodio")
        e, = self.executar("registrar", **self.envio, classe="episodio", evidencia="missao-1", confianca=0)["itens"]
        self.assertEqual((e["confianca"], e["fonte"], e["evidencia"], e["autor"]), (0, "Lote A", "missao-1", "nina"))
        self.assertEqual(self.contexto("inventario", self.membro)["total"], 1)

    def test_documento_protegido_e_reconstrucao(self):
        d = dict(self.envio, classe="documento", texto="VolumeInedito exemplo confidencial.")
        self.executar("registrar", **d)
        self.assertNotIn(b"VolumeInedito", self.base.read_bytes())
        with closing(sqlite3.connect(self.base)) as db, db:
            db.execute("UPDATE indice SET conteudo=X'00'")
        with self.assertRaises(ValueError):
            self.executar("buscar", consulta="VolumeInedito")
        with self.assertRaises(ValueError):
            self.executar("reconstruir", self.membro)
        self.assertIn("VolumeInedito", self.executar("reconstruir")["itens"][0]["resumo"])
        self.executar("corrigir", **self.ref, texto="Texto substituto", fonte="Documento", dias=3)
        self.assertFalse(self.contexto("VolumeInedito")["itens"])
        self.assertNotIn("VolumeInedito", str(self.executar("reconstruir")))
        self.executar("excluir", codigo=1, revisao=2)
        self.assertEqual(self.contexto("substituto")["total"], 0)
        with closing(sqlite3.connect(self.base)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM indice").fetchone()[0], 0)

    def test_resumir_conversa_longa_e_limitar_contexto(self):
        conversa = "\n".join([f"Pergunta e resposta {n}." for n in range(40)] + ["Inventário de A01 zerado."] +
                              [f"Troca {n} sobre outros assuntos." for n in range(200)])
        r, = self.executar("registrar", tipo="conversa", classe="conversa", texto=conversa,
                           fonte="Histórico", dias=1)["itens"]
        self.assertLessEqual(len(r["resumo"]), 480)
        for n in range(6):
            self.executar("registrar", **dict(self.envio, texto=f"Outro assunto {n}."))
        res = self.contexto("saldo", limite=250)
        self.assertEqual(res["itens"][0]["fonte"], "Histórico")
        self.assertIn("A01 zerado", res["itens"][0]["texto"])
        self.assertLessEqual(len(json.dumps(res, ensure_ascii=False, separators=(",", ":")).encode()), 250)
        self.assertFalse(self.contexto("saldo", agora=86500)["itens"])
        self.assertFalse(self.executar("reconstruir", agora=86500)["itens"])

    def test_ordem_lexical(self):
        for texto in ("Estoque conhecido", "Inventário do lote"):
            self.executar("registrar", **dict(self.envio, texto=texto))
        a, b = self.executar("buscar", consulta="estoque")["itens"]
        self.assertGreater(a["pontos"], b["pontos"])

    def test_contrato_fechado(self):
        for erro in (dict(supervisor=True), dict(classe="arquivo"), dict(caminho="outro"), dict(confianca=True),
                     dict(classe="documento", texto="x"*16001), dict(empresa="segunda"), dict(tipo="conversa")):
            with self.assertRaises(ValueError):
                self.executar("registrar", **dict(self.envio, **erro))
        for limite in (0, 127, 4001, True):
            with self.assertRaises(ValueError):
                self.contexto("saldo", limite=limite)

    def test_nota_legada(self):
        self.executar("registrar", **self.envio)
        legado = dict(texto="Volume antigo", fonte="Lote", instante=100, autor="nina")
        blob = c.protecao_local.selar(json.dumps(legado).encode(), c._contexto("empresa/alpha/equipe", 1, 1, 86500))
        with closing(sqlite3.connect(self.base)) as db, db:
            db.execute("DROP TABLE indice")
            db.execute("UPDATE fatos SET conteudo=?", (blob,))
        registro, = self.executar("estado")["itens"]
        self.assertEqual((registro["classe"], registro["texto"]), ("nota", "Volume antigo"))

    def test_troca_de_escopo_no_banco(self):
        self.executar("registrar", **self.envio)
        with closing(sqlite3.connect(self.base)) as db, db:
            db.execute("UPDATE fatos SET escopo='empresa/beta/equipe'")
        self.assertFalse(self.executar("estado")["itens"])
        with self.assertRaises(ValueError):
            self.contexto("saldo", replace(self.revisor, projeto="beta"))

    def test_aprovacao_desatualizada(self):
        self.executar("registrar", **self.envio, classe="procedimento", evidencia="caso-01")
        self.executar("corrigir", **self.ref, texto="Novo procedimento", fonte="Lote B", dias=5)
        with self.assertRaises(ValueError):
            self.executar("aprovar", **self.ref)
        self.assertFalse(self.contexto("novo")["itens"])
        self.executar("aprovar", codigo=1, revisao=2)
        self.assertEqual(self.contexto("novo")["itens"][0]["revisao"], 3)
