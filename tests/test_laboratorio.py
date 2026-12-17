"""Casos de autorização, persistência e supervisão sem clientes ou serviços externos."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import sqlite3

from estudio import preparar
from packages.memory.conhecimento import Identidade, executar
from packages.evolution.laboratorio import executar as laboratorio
from apps.studio.mesa_ui import ErroMesa


class ConhecimentoTest(TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.dono = Identidade("primeira", "alpha", "equipe", "lia", True)
        self.pedido = dict(acao="registrar", texto="Estoque ExemploInedito", fonte="FonteX", dias=7,
                           tipo="individual")

    def chamar(self, pedido, quem=None, instante=100):
        return executar(self.pasta, pedido, identidade=quem or self.dono, agora=instante)

    def test_escopos(self):
        for tipo in ("individual", "grupo", "projeto", "empresa"):
            self.chamar(dict(self.pedido, tipo=tipo))
        for contexto, total in (({}, 4), (dict(agente="caio"), 3), (dict(grupo="outro"), 2),
                                (dict(projeto="beta"), 1), (dict(empresa="segunda"), 0)):
            r = self.chamar(dict(acao="buscar", consulta="inventário"), replace(self.dono, **contexto))
            self.assertEqual(r["total"], total)
        with self.assertRaises(ValueError):
            self.chamar(dict(self.pedido, tipo="empresa"), replace(self.dono, supervisor=False))
        with self.assertRaises(ValueError):
            self.chamar(dict(acao="excluir", codigo=1, revisao=1), replace(self.dono, empresa="segunda"))
        for arq in self.pasta.iterdir():
            self.assertNotIn(b"ExemploInedito", arq.read_bytes())

    def test_correcao_prazo_e_exclusao(self):
        self.chamar(self.pedido)
        d = dict(acao="corrigir", codigo=1, revisao=1, texto="Novo volume", fonte="NovaX", dias=1)
        self.chamar(d)
        with self.assertRaises(ValueError):
            self.chamar(d)
        self.assertFalse(self.chamar(dict(acao="buscar", consulta="saldo"))["itens"])
        self.assertEqual(self.chamar(dict(acao="estado"))["itens"][0]["revisao"], 2)
        self.assertEqual(self.chamar(dict(acao="estado"), instante=86500)["total"], 0)
        self.chamar(self.pedido)
        self.chamar(dict(acao="excluir", codigo=2, revisao=1))
        self.assertFalse(self.chamar(dict(acao="estado"))["itens"])

    def test_mais_de_quatro_trocas(self):
        self.chamar(self.pedido)
        for n in range(7):
            self.chamar(dict(self.pedido, texto=f"Outro {n}"))
        self.assertEqual(self.chamar(dict(acao="buscar", consulta="saldo"))["total"], 1)


class LaboratorioTest(TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory())) / "dados"
        self.enterContext(patch("packages.providers.assinaturas._cliente", side_effect=AssertionError))
        self.mesa = preparar(self.pasta)

    def pedir(self, area, acao="estado", **kw):
        return laboratorio(self.mesa, dict(area=area, pedido=dict(acao=acao, **kw)))

    def test_recusa(self):
        for area in ["memoria", "evolution", "fila", "estoque", "mcp", "outro"]:
            with self.assertRaises(ErroMesa):
                self.pedir(area, supervisor=True)
        with self.assertRaises(ErroMesa):
            self.pedir("evolution", "feedback", versao=0, prioridade=True, diferenca=1, evidencia="x")

    def test_supervisao(self):
        e = self.pedir("evolution")
        e = self.pedir("evolution", "configurar", versao=e["versao"], niveis=dict.fromkeys(e["niveis"], 3),
                       automatico=False)
        antes = self.pedir("estoque")
        self.assertEqual([r["prioridade"] for r in antes["itens"]], [False, False, True, None, None, None])
        self.assertEqual(antes["itens"][1]["diferenca"], 0)
        for n in (3, -1, 99, True):
            with self.assertRaises(ErroMesa):
                self.pedir("estoque", "feedback", linha=n, prioridade=True, versao=e["versao"])
        e = self.pedir("estoque", "feedback", linha=0, prioridade=True, versao=e["versao"])
        for acao in ("aprender", "avaliar", "aprovar"):
            e = self.pedir("evolution", acao, versao=e["versao"])
        self.mesa = preparar(self.pasta)
        self.assertTrue(self.pedir("estoque")["itens"][0]["prioridade"])
        self.pedir("evolution", "monitorar", cenario="mudanca", versao=e["versao"])
        self.assertEqual(self.pedir("estoque")["itens"], antes["itens"])

    def test_isolamento_estoque(self):
        a = self.pedir("estoque", projeto="alpha")["itens"]
        b = self.pedir("estoque", projeto="beta")["itens"]
        self.assertEqual((a[0]["mestre"], b[0]["mestre"], b[1]["mestre"]), (20, 8, 0))
        self.assertEqual([i["prioridade"] for i in b], [True, False, False])
        self.assertEqual([i["qualidade"] for i in a[3:]], ["failed", "missing", "missing"])
        self.assertEqual(sum("ajuste" in i for i in a), 2)
        with self.assertRaises(ErroMesa):
            self.pedir("estoque", "autorizar", projeto="beta", chave=a[0]["ajuste"]["chave"])
        with self.assertRaises(ErroMesa):
            self.pedir("estoque", "feedback", projeto="beta", linha=0, prioridade=True, versao=0)

    def test_ajuste_atomico(self):
        def passo(acao, chave, **kw):
            return self.pedir("estoque", acao, projeto="alpha", chave=chave, **kw)["itens"][0]["ajuste"]

        with patch("extensions.local.ajuste.time.time", return_value=1000) as tempo:
            inicial = self.pedir("estoque")["itens"][0]["ajuste"]["chave"]
            with self.assertRaises(ErroMesa):
                passo("aplicar", inicial)
            antiga = passo("autorizar", inicial)["chave"]
            nova = passo("revogar", antiga)["chave"]
            chave = passo("autorizar", nova)["chave"]
            with self.assertRaises(ErroMesa):
                passo("aplicar", antiga)
            with self.assertRaises(ErroMesa):
                passo("aplicar", chave, valor=10)
            tempo.return_value = 1300
            with self.assertRaises(ErroMesa):
                passo("aplicar", chave)
            chave = passo("autorizar", chave)["chave"]
            r = passo("aplicar", chave)
            self.assertEqual(r["saldo"], 20)
            self.assertEqual(len(r["recibo"]), 64)
            self.mesa = preparar(self.pasta)
            with self.assertRaises(ErroMesa):
                passo("aplicar", chave)
            item = self.pedir("estoque")["itens"][0]
            self.assertEqual(item["canal"], 6)
            self.assertEqual(item["ajuste"], r)
            db = sqlite3.connect(self.mesa.livre.catalogo.arquivo.parent / "ajustes.sqlite")
            try:
                with db:
                    db.execute("UPDATE ajustes SET saldo=0 WHERE recibo IS NOT NULL")
            finally:
                db.close()
            with self.assertRaises(ErroMesa):
                self.pedir("estoque")

    def test_comparacao_por_grupo(self):
        def comparar(grupo="alpha"):
            return self.pedir("fila", "comparar", grupo=grupo)["comparacao"]
        with self.assertRaises(ErroMesa):
            comparar()
        e = self.pedir("evolution")
        for solo in (True, False):
            r = self.pedir("fila", "criar", evento="livros-" + str(int(solo)), grupo="alpha", prioridade=5, solo=solo)
            for _ in range(18):
                m = r["missoes"][0]
                if not m["acoes"]:
                    break
                r = self.pedir("fila", m["acoes"][0], id=m["id"], versao=m["versao"])
        for n in (1, 2):
            e = self.pedir("evolution", "configurar", versao=e["versao"], niveis=dict.fromkeys(e["niveis"], n),
                           automatico=False)
            c = comparar()
            self.assertEqual([m["turnos"] for m in c["amostras"]], [8,9])
            self.assertEqual(sum(p["falhas"] for p in c["participantes"]), 1)
            self.assertIn("observação" if n == 1 else "um agente", c["parecer"])
            self.assertFalse(comparar("beta")["amostras"])
            self.assertEqual(self.pedir("fila")["uso"], r["uso"])

    def test_fila(self):
        r = self.pedir("fila", "criar", evento="livros-01", grupo="alpha", prioridade=5)
        for _ in range(18):
            m, = r["missoes"]
            if m["estado"] == "aprovacao":
                break
            r = self.pedir("fila", "avancar", id=m["id"], versao=m["versao"])
        self.assertEqual(m["resultado"], 14)
        self.assertEqual(self.pedir("fila", "aprovar", id=m["id"], versao=m["versao"])["missoes"][0]["estado"],
                         "concluida")
