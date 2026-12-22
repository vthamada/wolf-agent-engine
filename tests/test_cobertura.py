"""Cobertura por mudança e decisão atômica de supervisão em uma única rodada."""

from contextlib import closing, redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from secrets import token_urlsafe
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from packages.orchestration import cobertura, conferencia
from apps.cli.cli import main
from packages.memory.copia import restaurar, salvar
from packages.orchestration.fila import Fila
from packages.core.identidade import chave_registro


PAR = ("antes", "depois")


class CoberturaTest(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.agora = 100
        self.f = self.abrir()

    def abrir(self, pasta=None, projeto="alpha"):
        return Fila(pasta or self.raiz, "local", projeto, relogio=lambda: self.agora)

    def fontes(self, antes="A;100\nB;\nC;50\nD;9\nE;7\nF;\nG;4\n", depois="A;91\nB;0\nC;51\nD;0\nE;7\nF;\nH;3\n"):
        for nome, dados in zip(PAR, (antes, depois), strict=True):
            arquivo = self.raiz / (nome + ".csv")
            arquivo.write_text("item;valor\n" + dados, encoding="utf8")
            s = self.f.nova(nome, arquivo=arquivo)
            s = self.f.agir(nome, "autorizar", s["pedido"])
            s = self.f.processar(nome, s["pedido"])
            self.f.agir(nome, "aprovar", s["pedido"])

    def agir(self, s, acao, **kw):
        return self.f.analise(*PAR, acao, pedido=s["pedido"], **kw)

    def rodada(self, anterior=None, cadastro=False):
        perfis = dict(integridade=dict(provedor="local", modelo="cadastro" if cadastro else "cobertura"),
                      variacao=dict(provedor="local", modelo="limiar"))
        s = (self.agir(anterior, "reiniciar", perfis=perfis) if anterior else
             self.f.analise(*PAR, "criar", perfis=perfis))
        return self.agir(s, "processar")

    def ver(self, s):
        return self.f.cobertura(*PAR, s["rodada"], pedido=s["pedido"])

    def test_primeira_rodada_so_mudancas_reais_zero_fora_e_recuperado(self):
        self.fontes()
        s = self.rodada()
        r = self.ver(s)
        self.assertEqual(r["rodadas"], [1])
        self.assertEqual(r["resumo"], dict(itens=8, mudancas=6, estaveis=2, automaticas=2, manuais=0,
                                          anteriores=0, sem_alerta=4, disponiveis=4))
        self.assertEqual([l["item"] for l in r["linhas"]], ["B", "H", "A", "C", "G", "D"])
        linhas = {l["item"]: l for l in r["linhas"]}
        self.assertEqual([linhas[k]["variacao"] for k in "BHACGD"], [None, None, -9, 1, None, -9])
        self.assertEqual(linhas["B"]["motivo"], "recuperado")
        self.assertEqual((linhas["B"]["qualidade_antes"], linhas["B"]["depois"]), ("missing", 0))
        self.assertEqual(linhas["H"]["qualidade_antes"], "fora")
        self.assertEqual(linhas["G"]["qualidade_depois"], "fora")
        self.assertEqual(linhas["D"]["historico"][0]["motivo"], "ficou_zero")
        # A ausência nas duas fontes é um alerta de integridade, mas não uma mudança.
        self.assertIn("F", [a["item"] for a in s["achados"]])

    def test_estaveis_sem_mudancas_e_variacao_extrema(self):
        self.fontes("I;7\nJ;\n", "J;\nI;7\n")
        r = self.ver(self.rodada())
        self.assertEqual(r["linhas"], [])
        self.assertEqual(r["resumo"]["estaveis"], 2)
        def delta(a, b):
            return cobertura._variacao(dict(antes=a, depois=b, qualidade_antes="known", qualidade_depois="known"))
        self.assertEqual(delta(9007199254740993, 9007199254740992.0), -1)
        self.assertEqual(delta(0.1, 0.3), 0.2)
        self.assertIsNone(delta(-1e308, 1e308))

    def test_descarta_canceladas_futuras_e_respeita_marca_de_origem(self):
        self.fontes()
        a = self.agir(self.rodada(cadastro=True), "cancelar")
        b = self.agir(self.rodada(a, cadastro=True), "incluir-lote", itens=["B"])
        b = self.agir(b, "marcar-alta", item="B")
        b = self.agir(b, "marcar-normal", itens=["G", "D", "F", "H"])
        b = self.agir(b, "aprovar")
        antes = self.ver(b)
        c = self.rodada(b)
        with self.assertRaises(PermissionError):
            self.ver(a)
        r = self.ver(c)
        self.assertEqual(r["rodadas"], [2, 3])
        self.assertEqual(r["resumo"]["anteriores"], 2)
        linha = next(l for l in r["linhas"] if l["item"] == "B")
        self.assertEqual(linha["situacao"], "anterior")
        self.assertEqual(linha["historico"][0]["prioridade_humana"], "alta")
        s = self.agir(c, "incluir-lote", itens=["B", "C"])
        linha = next(l for l in self.ver(s)["linhas"] if l["item"] == "B")
        self.assertEqual(linha["situacao"], "manual")
        self.assertFalse(linha["incluivel"])
        self.assertEqual([a["prioridade_humana"] for a in linha["historico"]], ["alta", None])
        self.assertEqual(self.ver(b), antes)
        self.assertFalse(any(l["incluivel"] for l in antes["linhas"]))

    def test_cem_atomicas_refusa_conflito_e_excesso(self):
        self.fontes("base;1\n", "base;1\n" + "".join(f"X{i:03};{i}\n" for i in range(101)))
        s = self.rodada()
        ids = [l["item"] for l in self.ver(s)["linhas"]]
        self.assertEqual(len(ids), 101)
        for invalidos in ([], ids, ["base", *ids[:99]], ["Y", *ids[:99]], [ids[0]] * 2, [False], "X000", None):
            with self.assertRaises((ValueError, PermissionError)):
                self.agir(s, "incluir-lote", itens=invalidos)
        self.assertEqual(s, self.f.analise(*PAR))
        t = self.agir(s, "incluir-lote", itens=ids[99::-1])
        self.assertEqual(t["inclusoes"], 100)
        self.assertEqual([e["referencia"] for e in t["historico"][-100:]], [f"r{i:05}" for i in range(1, 101)])
        self.assertEqual([a["item"] for a in t["achados"]], ids[:100])
        with self.assertRaises(PermissionError):
            self.agir(t, "incluir-lote", itens=ids[-2:])
        with self.assertRaises(PermissionError):
            self.agir(s, "incluir-lote", itens=ids[-1:])
        self.assertEqual(self.ver(t)["resumo"]["disponiveis"], 1)

    def test_pedido_escopo_rodada_e_restauracao_sem_nova_consulta(self):
        self.fontes()
        with self.assertRaises(ValueError):
            self.f.cobertura(*PAR, 1)
        s = self.f.analise(*PAR, "criar")
        with self.assertRaises(PermissionError):
            self.ver(s)
        t = self.agir(s, "processar")
        for n in (True, "1", None, 0, 2**63):
            with self.assertRaises(ValueError):
                self.f.cobertura(*PAR, n)
        with self.assertRaises(ValueError):
            self.f.cobertura(*PAR, 1, pedido="")
        with self.assertRaises(PermissionError):
            self.ver(s)
        with self.assertRaises((PermissionError, ValueError)):
            self.abrir(projeto="beta").cobertura(*PAR, 1)
        with patch("packages.agents.analise.despachar", side_effect=AssertionError), \
                patch("wolf_engine.LocalConnector.call", side_effect=AssertionError):
            r = self.ver(t)
            salvar(self.f, self.raiz / "copia")
            restaurar(self.raiz / "copia", self.raiz / "restaurada", *self.f.escopo)
            outra = self.abrir(self.raiz / "restaurada")
            self.assertEqual(r, outra.cobertura(*PAR, 1))

    def test_auditoria_unica_com_rollback_e_reabertura(self):
        self.fontes()
        s = self.rodada()
        self.f.proteger("gestor", token_urlsafe(24))
        gestor = self.f
        senha = token_urlsafe(24)
        gestor.operador("criar", "super", "supervisor", senha)
        with self.assertRaises(PermissionError):
            self.agir(s, "incluir-lote", itens=["B"])
        for ponto in ("antes_commit", "apos_commit"):
            def parar(fase, etapa):
                if fase == ponto:
                    raise RuntimeError("Corte")
            self.f = self.abrir()
            self.f.entrar("super", senha)
            with self.assertRaises(RuntimeError):
                self.agir(s, "incluir-lote", itens=["B", "C"], corte=parar)
            atual = self.f.analise(*PAR)
            self.assertEqual(atual["inclusoes"], 2 if ponto == "apos_commit" else 0)
        atos = [e for e in reversed(gestor.auditoria()) if e["acao"] == "analise_incluir-lote"]
        self.assertEqual([e["resultado"] for e in atos], ["negada", "iniciada", "erro", "iniciada", "concluida"])
        self.assertTrue(all(e["alvo"] == "antes/depois" for e in atos))
        self.assertTrue(all(e["usuario"] == "super" for e in atual["historico"][-2:]))

    def test_consulta_e_escrita_revalidam_prazo_e_sessao(self):
        self.fontes()
        s = self.rodada()
        self.f.proteger("gestor", token_urlsafe(24))
        senha = token_urlsafe(24)
        self.f.operador("criar", "super", "supervisor", senha)
        self.f.entrar("super", senha)
        original = conferencia.referencias
        def demorar(*args):
            self.agora += 300
            return original(*args)
        with patch.object(conferencia, "referencias", side_effect=demorar):
            with self.assertRaises(PermissionError):
                self.agir(s, "incluir-lote", itens=["B"])
        self.assertEqual(self.ver(s)["resumo"]["disponiveis"], 0)
        s = self.agir(s, "renovar")
        projetar = cobertura.projetar
        def lento(*args):
            self.agora += 300
            return projetar(*args)
        with patch.object(cobertura, "projetar", side_effect=lento):
            r = self.ver(s)
            self.assertTrue(r["expirou"])
            self.assertEqual(r["resumo"]["disponiveis"], 0)
            self.assertFalse(any(l["incluivel"] for l in r["linhas"]))
            with self.assertRaises(PermissionError):
                self.ver(s)

    def test_confere_tambem_sufixo_do_historico(self):
        self.fontes()
        a = self.agir(self.rodada(), "aprovar")
        self.rodada(a)
        with closing(sqlite3.connect(self.f.indice)) as db, db:
            s = json.loads(db.execute("SELECT dados FROM analises WHERE rodada=2").fetchone()[0])
            s["contexto"] = "0" * 64
            db.execute("UPDATE analises SET dados=?,resumo=? WHERE rodada=2", (json.dumps(s), chave_registro(s)))
        with self.assertRaises(ValueError):
            self.ver(a)

    def test_terminal_consulta_inclui_lote_e_recusa_pedido_duplicado(self):
        self.fontes()
        s = self.rodada()
        def executar(*args, rc=0):
            out, err = StringIO(), StringIO()
            with patch.object(Fila, "atualizar_instante", return_value=100), redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(main(["--pasta", str(self.raiz), *args]), rc)
            if not rc:
                return json.loads(out.getvalue())
            self.assertFalse(out.getvalue())
            self.assertNotIn(s["pedido"], err.getvalue())
        consulta = ("cobertura", *PAR, "1", "--pedido", s["pedido"])
        self.assertEqual(executar(*consulta), self.ver(s))
        executar(*consulta, "--pedido", s["pedido"], rc=2)
        t = executar("analise", *PAR, "incluir-lote", "--pedido", s["pedido"], "--item", "A", "--item", "C")
        self.assertEqual(t["inclusoes"], 2)
        executar(*consulta, rc=3)
        self.assertEqual(executar("cobertura", *PAR, "1")["resumo"]["manuais"], 2)
