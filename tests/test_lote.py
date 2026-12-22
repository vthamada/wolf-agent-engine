"""Uma seleção optativa não dá autoridade para adicionar, aprovar ou repetir tarefas."""

from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from apps.cli import cli
from packages.orchestration.fila import Fila


class Relogio:
    def __init__(self):
        self.agora = 100
        self.tempo = 0
        self.pausas = []

    def sleep(self, n):
        self.tempo += n
        self.agora += n
        self.pausas.append(n)

    def monotonic(self):
        return self.tempo


class Lotes(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.relogio = Relogio()
        self.enterContext(patch("packages.orchestration.lote.time", self.relogio))
        self.fila = self.abrir()

    def abrir(self, projeto="alpha"):
        return Fila(self.raiz, "teste", projeto, relogio=lambda: self.relogio.agora)

    def autorizar(self, codigo="a", fonte="nenhuma", **opcoes):
        s = self.fila.nova(codigo, fonte=fonte, **opcoes)
        return self.fila.agir(codigo, "autorizar", s["pedido"])["pedido"]

    def plano(self):
        return {m["codigo"]: m["pedido"] for m in self.abrir().planejar_lote() if m["elegivel"]}

    def test_espera_total_e_retomada_apos_tres_429(self):
        p = self.autorizar(fonte="permanente")
        s = self.fila.executar_lote({"a": p}, espera=4)
        self.assertEqual((s["motivo"], s["espera_ms"], s["passos"]), ("limite", 4000, 2))
        a, = s["missoes"]
        self.assertEqual((a["leituras"], a["confirmados"], a["proximo"]), (6, 4, 106))
        with self.assertRaises(PermissionError):
            self.abrir().executar_lote({"a": p})
        r = self.abrir().executar_lote(self.plano(), espera=5)
        self.assertEqual((r["motivo"], r["espera_ms"]), ("concluida", 5000))
        a, = r["missoes"]
        self.assertEqual((a["estado"], a["leituras"], a["confirmados"]), ("aprovacao", 12, 10))
        linhas = self.fila.coleta("a")["tentativas"]
        self.assertEqual([l["inicio"] for l in linhas if l["item"] == "i05"], [100, 103, 106])
        self.assertEqual([l["inicio"] for l in linhas if l["item"] == "i06"], [109])
        self.assertEqual([l["resultado"] for l in linhas if l["item"] == "i05"], [None, None, "failed"])
        self.assertEqual(self.plano(), {})

    def test_missao_nova_fica_fora_e_entrada_csv_nao_vaza(self):
        arq = self.raiz / "entrada-sintetica.csv"
        arq.write_text("item;valor\nexterno-xyz;872911\nzero;0\nsem;\n", encoding="utf8")
        self.autorizar("csv", arquivo=arq, prioridade=3)
        arq.unlink()
        self.autorizar("t", "transitoria", prioridade=1)
        self.fila.nova("negada")
        plano = self.plano()
        eventos = []

        def ver(e):
            eventos.append(e)
            if e["fase"] == "espera" and not self.relogio.pausas:
                self.assertEqual(self.abrir().ver("csv")["estado"], "aprovacao")
                self.autorizar("nova", prioridade=1)
                plano["nova"] = self.fila.ver("nova")["pedido"]

        r = self.fila.executar_lote(plano, espera=3, informar=ver)
        self.assertEqual(([m["codigo"] for m in r["missoes"]], r["motivo"]), (["t", "csv"], "concluida"))
        self.assertEqual([(m["leituras"], m["confirmados"]) for m in r["missoes"]], [(11, 10), (3, 3)])
        self.assertEqual([e["codigo"] for e in eventos if e["fase"] == "passo"][:2], ["t", "csv"])
        for nome in ("negada", "nova"):
            self.assertEqual(self.fila.ver(nome)["leituras"], 0)
        for dado in ("externo-xyz", "872911", "entrada-sintetica", "resultados", "trilha"):
            self.assertNotIn(dado, repr((eventos, r, self.fila.planejar_lote())))

    def test_uma_missao_sem_permissao_impede_o_inicio_do_conjunto(self):
        a = self.autorizar()
        b = self.fila.nova("b", depende="a")
        with self.assertRaises(PermissionError):
            self.fila.executar_lote({"a": a, "b": b["pedido"]})
        self.assertEqual(self.fila.ver("a")["leituras"], 0)
        plano = self.fila.planejar_lote()
        self.assertEqual([m["elegivel"] for m in plano], [True, False])
        beta = self.abrir("beta")
        p = beta.nova("a")
        beta.agir("a", "autorizar", p["pedido"])
        with self.assertRaises(PermissionError):
            beta.executar_lote({"a": a})
        self.assertEqual(beta.ver("a")["leituras"], 0)

    def test_acao_concorrente_entre_passos(self):
        p = self.autorizar()
        def pausar(e):
            if e["fase"] == "passo":
                self.abrir().agir("a", "pausar", p)
        r = self.fila.executar_lote({"a": p}, informar=pausar)
        self.assertEqual((r["motivo"], r["passos"]), ("alterada", 0))
        self.assertEqual(self.fila.ver("a")["estado"], "pausada")
        self.assertEqual(self.fila.ver("a")["leituras"], 0)

    def test_cancelamento_em_outra_janela_durante_espera(self):
        self.autorizar(fonte="transitoria")
        def cancelar(e):
            if e["fase"] == "espera":
                f = self.abrir()
                f.agir("a", "cancelar", f.ver("a")["pedido"])
        r = self.fila.executar_lote(self.plano(), espera=15, informar=cancelar)
        self.assertEqual((r["motivo"], r["passos"]), ("alterada", 1))
        a, = r["missoes"]
        self.assertEqual((a["estado"], a["leituras"]), ("cancelada", 5))

    def test_parar_durante_espera_ou_coleta(self):
        p = self.autorizar(fonte="transitoria")
        fila = []
        r = self.fila.executar_lote({"a": p}, espera=15, informar=fila.append,
                                    parar=lambda: any(e["fase"] == "espera" for e in fila))
        self.assertEqual((r["motivo"], r["espera_ms"]), ("interrompida", 0))
        self.assertEqual(r["missoes"][0]["estado"], "espera")
        self.assertEqual(self.abrir().executar_lote(self.plano(), espera=3)["missoes"][0]["leituras"], 11)
        fila.clear()
        p = self.autorizar("b")
        r = self.fila.executar_lote({"b": p}, informar=fila.append,
                                    parar=lambda: any(e["fase"] == "progresso" for e in fila))
        b, = r["missoes"]
        self.assertEqual((r["motivo"], b["estado"], b["leituras"]), ("interrompida", "pausada", 1))
        self.fila.agir("b", "retomar", b["pedido"])
        self.assertEqual(self.abrir().executar_lote(self.plano())["missoes"][0]["leituras"], 10)

    def test_prazo_do_item_vence_enquanto_outro_relatorio_avanca(self):
        self.autorizar("a", "transitoria")
        arq = self.raiz / "fonte.csv"
        arq.write_text("item;valor\nx;2\n", encoding="utf8")
        self.autorizar("b", arquivo=arq)
        def simular(e):
            if e["codigo"] == "b" and e["fase"] == "passo" and e["confirmados"] == 1:
                self.relogio.agora = 103
        r = self.fila.executar_lote(self.plano(), informar=simular)
        self.assertEqual((r["motivo"], self.relogio.pausas), ("concluida", []))
        self.assertEqual(r["missoes"][0]["leituras"], 11)

    def test_selecao_nao_espera_por_cota_que_exige_intervencao(self):
        p = self.autorizar(fonte="transitoria")
        self.fila.executar_lote({"a": p})
        s = self.fila.ver("a")
        self.assertIn("pausar", s["acoes"])
        s["restricao"] = "concorrencia"
        with patch.object(self.fila, "_ver", return_value=s):
            self.assertFalse(self.fila.planejar_lote()[0]["elegivel"])
            with self.assertRaises(PermissionError):
                self.fila.executar_lote({"a": s["pedido"]}, espera=300)
        self.assertEqual(self.relogio.pausas, [])

    def test_sessao_revogada_na_espera_impede_continuacao(self):
        p = self.autorizar(fonte="transitoria")
        senha = token_urlsafe(24)
        self.fila.proteger("gestor", token_urlsafe(24))
        self.fila.operador("criar", "op", papel="operador", senha=senha)
        with self.assertRaises(PermissionError):
            self.fila.planejar_lote()
        with self.assertRaises(PermissionError):
            self.fila.executar_lote({"a": p})
        op = self.abrir()
        op.entrar("op", senha)
        def revogar(e):
            if e["fase"] == "espera":
                self.fila.operador("suspender", "op")
        with self.assertRaises(PermissionError):
            op.executar_lote({"a": p}, espera=5, informar=revogar)
        self.assertEqual(self.fila.ver("a")["leituras"], 5)

    def test_sem_espera_ou_com_prazo_insuficiente(self):
        p = self.autorizar(fonte="transitoria")
        r = self.fila.executar_lote({"a": p})
        self.assertEqual((r["motivo"], r["passos"], r["espera_ms"]), ("limite", 1, 0))
        self.assertEqual(self.fila.executar_lote(self.plano())["passos"], 0)
        self.relogio.agora += 3
        self.assertEqual(self.fila.executar_lote(self.plano())["motivo"], "concluida")
        p = self.autorizar("b", "transitoria", duracao=3)
        r = self.fila.executar_lote({"b": p}, espera=300)
        self.assertEqual((r["motivo"], r["passos"], r["espera_ms"]), ("bloqueada", 1, 0))
        self.assertFalse(r["missoes"][0]["elegivel"])

    def test_valida_limites_e_formato_antes_de_agir(self):
        p = self.autorizar()
        for segundos in (-1, 301, None, True, "1", 1.5):
            with self.assertRaises(ValueError):
                self.fila.executar_lote({"a": p}, espera=segundos)
        for selecao in ({}, {str(i): p for i in range(101)}, [p], {"..": p}, {"a": False}, {"a": p[:8]}):
            with self.assertRaises(ValueError):
                self.fila.executar_lote(selecao)
        self.assertEqual(self.fila.ver("a")["leituras"], 0)

    def test_terminal_selecao_sem_duplicatas_e_sem_repeticao(self):
        p = self.autorizar()
        def terminal(*args, esperado=0):
            with redirect_stdout(StringIO()) as saida, redirect_stderr(StringIO()) as erro:
                status = cli.main(["--pasta", str(self.raiz), "--organizacao", "teste", *args])
            self.assertEqual(status, esperado, erro.getvalue())
            if not esperado:
                return json.loads(saida.getvalue())
            self.assertFalse(saida.getvalue())
            self.assertNotIn(p, erro.getvalue())
        with patch.object(Fila, "atualizar_instante", return_value=100):
            a, = terminal("planejar-lote")
            self.assertEqual(a["pedido"], p)
            cmd = ["executar-lote", "--missao", "a", p]
            terminal(*cmd, "--missao", "a", p, esperado=2)
            terminal(*cmd, "--espera", "0", "--espera", "1", esperado=2)
            terminal(*cmd, "--espera", "-1", esperado=2)
            r = terminal(*cmd)
            self.assertEqual(r["motivo"], "concluida")
            terminal(*cmd, esperado=3)
            self.assertEqual(self.fila.ver("a")["leituras"], 10)
