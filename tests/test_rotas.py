"""Contratos de roteamento vinculados à edição publicada e ao pedido da rodada."""

from contextlib import closing, redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from secrets import token_urlsafe
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from tests.test_hermes_nativo import PAR, PERFIS, transporte
from tests import test_treinos
from tests.test_treinos import modelos, TESTE
from packages.core import execucao
from apps.cli.cli import main
from packages.memory.copia import restaurar, salvar
from packages.orchestration.fila import Fila
from packages.core.identidade import chave_registro
from packages.agents.roteamento import consumo


class TestRotas(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.canal = Mock(side_effect=transporte)
        self.f = self.abrir(self.canal)
        self.perfis = deepcopy(PERFIS)
        self.perfis["variacao"]["alternativa"] = "local"
        for nome in ("base", *PAR):
            s = self.f.nova(nome, arquivo=Path(__file__).parents[1] / "fixtures" / f"catalogo-{nome}.csv")
            s = self.f.agir(nome, "autorizar", s["pedido"])
            s = self.f.processar(nome, s["pedido"])
            self.f.agir(nome, "aprovar", s["pedido"])

    def abrir(self, canal=None, pasta=None):
        return Fila(pasta or self.pasta, "local", "alpha", relogio=lambda: 100, hermes=canal)

    def criar(self, teto=2):
        self.f.configurar_time("dupla", self.perfis, teto)
        return self.f.analise(*PAR, "criar", equipe="dupla", versao=1, base="base")

    def trocar(self, s, etapa="integridade", **kwargs):
        return self.f.analise(*PAR, "redirecionar", item=etapa, pedido=s["pedido"], rodada=s["rodada"], **kwargs)

    def formato(self):
        with closing(sqlite3.connect(self.f.indice)) as db:
            return db.execute("SELECT versao FROM projeto").fetchone()[0]

    def test_duas_decisoes_preservam_modelo_trecho_confirmado_e_consulta(self):
        s = self.criar()
        self.assertEqual(s["alternativa_disponivel"],
                         dict(etapa="integridade", de="hermes", para="local", modelo="cobertura", timeout=30))
        self.f = self.abrir()
        with patch("wolf_engine.LocalConnector.call", side_effect=AssertionError("fonte")):
            r = self.trocar(s)
            self.assertEqual((self.formato(), r["tentativas"], r["saldo"]), (29, [], 2))
            self.assertNotEqual(r["pedido"], s["pedido"])
            self.assertIsNone(r["alternativa_disponivel"])
            with self.assertRaises(PermissionError):
                self.f.analise(*PAR, "processar", pedido=r["pedido"])
            self.assertEqual(self.abrir().analise(*PAR), r)
            a = self.f.analise(*PAR, "passo", pedido=r["pedido"])
            self.assertEqual(len(a["consultas"]), 1)
            self.assertEqual(a["alternativa_disponivel"]["etapa"], "variacao")
            b = self.trocar(a, "variacao")
            self.assertEqual(b["tentativas"], a["tentativas"])
            self.assertEqual(b["consultas"], a["consultas"])
            c = self.abrir().analise(*PAR, "processar", pedido=b["pedido"])
            self.assertEqual((c["estado"], c["saldo"], c["pareceres"]), ("revisao", 0, 2))
            self.assertEqual([t["provedor"] for t in c["tentativas"]], ["local", "local"])
            self.assertEqual([t["modelo_ia"] for t in c["tentativas"]], ["bayes:padrao", "vizinhos:k3"])
            self.assertEqual([t["estado_triagem"] for t in c["tentativas"]], ["confirmada"] * 2)
            self.assertEqual(sum(g["reservas"] for g in consumo([c])), 2)
            self.assertEqual(c["perfis"], self.perfis)
            self.assertEqual(c["consultas"][0]["estado"], "respondida")
            self.assertEqual([d["etapa"] for d in c["redirecionamentos"]], list(PERFIS))
        self.canal.assert_not_called()

    def test_apenas_rodada_e_etapa_correntes_sem_reenvio(self):
        s = self.criar()
        args = dict(rodada=1, item="integridade", pedido=s["pedido"])
        for alteracao in (dict(rodada=True), dict(rodada=None), dict(item=None), dict(item=["integridade"]),
                          dict(itens=["variacao"]), dict(item="local"), dict(versao=1), dict(base="base")):
            with self.subTest(alteracao=alteracao), self.assertRaises(ValueError):
                self.f.analise(*PAR, "redirecionar", **dict(args, **alteracao))
        for alteracao in (dict(rodada=2), dict(item="variacao"), dict(pedido=None)):
            with self.assertRaises(PermissionError):
                self.f.analise(*PAR, "redirecionar", **dict(args, **alteracao))
        self.assertEqual(self.formato(), 15)
        r = self.trocar(s)
        for obsoleto in (s, r):
            with self.assertRaises(PermissionError):
                self.trocar(obsoleto)
        cancelada = self.f.analise(*PAR, "cancelar", pedido=r["pedido"])
        with self.assertRaises(PermissionError):
            self.trocar(cancelada)
        nova = self.f.analise(*PAR, "reiniciar", pedido=cancelada["pedido"],
                              equipe="dupla", versao=1, base="base")
        self.assertEqual((nova["rodada"], nova["proximo_provedor"], nova["redirecionamentos"]), (2, "hermes", []))
        with self.assertRaises(PermissionError):
            self.trocar(dict(nova, rodada=1))
        self.assertEqual(self.f.analise(*PAR, rodada=1), cancelada)

    def test_canal_de_destino_desligado(self):
        self.perfis["integridade"].update(provedor="local", alternativa="hermes")
        s = self.criar()
        self.f = self.abrir()
        with self.assertRaises(PermissionError):
            self.trocar(s)
        self.assertEqual(self.f.analise(*PAR), s)
        self.f = self.abrir(self.canal)
        r = self.trocar(s)
        self.canal.assert_not_called()
        novo = self.f.analise(*PAR, "passo", pedido=r["pedido"])
        self.assertEqual(novo["tentativas"][0]["executor"], "hermes-acp")
        self.canal.assert_called_once()

    def test_decisao_apos_reserva_e_apos_timeout_negadas(self):
        s = self.criar(4)
        with patch("packages.providers.acp.despachar", side_effect=TimeoutError):
            s = self.f.analise(*PAR, "passo", pedido=s["pedido"])
        self.assertIsNone(s["alternativa_disponivel"])
        with self.assertRaises(PermissionError):
            self.trocar(s)
        s = self.f.analise(*PAR, "passo", pedido=s["pedido"])
        r = self.trocar(s, "variacao")
        with patch("packages.agents.analise.despachar", side_effect=TimeoutError) as chamar:
            fim = self.f.analise(*PAR, "processar", pedido=r["pedido"])
        chamar.assert_called_once()
        self.assertEqual((fim["estado"], fim["impedimento"], fim["saldo"]), ("bloqueada", "sem_alternativa", 1))
        self.canal.assert_not_called()

    def test_incerta_exige_resolucao_e_mantem_rota(self):
        def cair(fase, etapa):
            if fase == "apos_retorno":
                raise InterruptedError

        r = self.trocar(self.criar(3))
        with self.assertRaises(InterruptedError):
            self.f.analise(*PAR, "passo", pedido=r["pedido"], corte=cair)
        s = self.abrir().analise(*PAR)
        self.assertEqual(s["estado"], "incerta")
        with self.assertRaises(PermissionError):
            self.trocar(s)
        r = self.f.analise(*PAR, "resolver", pedido=s["pedido"])
        self.assertEqual((r["proximo_provedor"], r["saldo"]), ("local", 2))
        self.assertIsNone(r["alternativa_disponivel"])
        s = self.f.analise(*PAR, "passo", pedido=r["pedido"])
        self.assertEqual([t["provedor"] for t in s["tentativas"]], ["local", "local"])
        self.canal.assert_not_called()

    def test_somente_supervisor_e_conclusao_no_commit(self):
        self.f.proteger("admin", token_urlsafe(24))
        contas = {}
        for papel in ("operador", "supervisor", "auditor"):
            senha = token_urlsafe(24)
            self.f.operador("criar", papel, papel, senha)
            conta = self.abrir(self.canal)
            conta.entrar(papel, senha)
            contas[papel] = conta
        gestor = self.f
        gestor.configurar_time("dupla", self.perfis, 2)
        s = contas["operador"].analise(*PAR, "criar", equipe="dupla", versao=1, base="base")
        for self.f in (gestor, contas["operador"], contas["auditor"]):
            with self.assertRaises(PermissionError):
                self.trocar(s)
        self.f = contas["supervisor"]

        def cortar(fase, etapa):
            if fase == ponto:
                raise InterruptedError

        for ponto, formato in (("antes_commit", 16), ("apos_commit", 30)):
            with self.assertRaises(InterruptedError):
                self.trocar(s, corte=cortar)
            self.assertEqual(self.formato(), formato)
        atual = gestor.analise(*PAR)
        self.assertEqual(atual["redirecionamentos"][0]["usuario"], "supervisor")
        with closing(sqlite3.connect(gestor.indice)) as db:
            fim = db.execute("SELECT resultado FROM auditoria WHERE acao='analise_redirecionar'").fetchall()
        self.assertEqual(fim.count(("concluida",)), 1)
        self.assertEqual(fim.count(("negada",)), 3)

    def test_decisao_e_recibos_na_copia(self):
        s = self.trocar(self.criar())
        salvar(self.f, self.pasta / "copia")
        restaurar(self.pasta / "copia", self.pasta / "restauro", *self.f.escopo)
        outra = self.abrir(pasta=self.pasta / "restauro")
        self.assertEqual(outra.analise(*PAR), s)
        self.assertEqual(outra.analise(*PAR, "passo", pedido=s["pedido"])["saldo"], 1)

    def test_adulteracao_mesmo_com_resumo_e_selo_recalculados(self):
        self.trocar(self.criar())
        with closing(sqlite3.connect(self.f.indice)) as db:
            original = json.loads(db.execute("SELECT dados FROM analises").fetchone()[0])
            for mudanca in ({}, dict(para="acp"), dict(de="local"), dict(etapa="variacao"),
                            dict(credencial="extra"), dict(usuario=17), dict(usuario={}),
                            dict(usuario="invalido/"), dict(usuario=None), dict(rodada=True), dict(rodada=1.0)):
                with self.subTest(mudanca=mudanca):
                    registro = deepcopy(original)
                    self.assertEqual(registro.pop("inicio_execucao"), 1)
                    e = registro["eventos"].pop()
                    if "rodada" in mudanca:
                        registro.update(mudanca)
                    else:
                        e.update(mudanca)
                    execucao.vincular(self.f.escopo, registro, e)
                    registro["eventos"].append(e)
                    if not mudanca:
                        self.assertEqual(registro, original)
                        continue
                    with db:
                        db.execute("UPDATE analises SET dados=?,resumo=?", (json.dumps(registro), chave_registro(registro)))
                    with self.assertRaises(ValueError):
                        self.f.analise(*PAR)

    def test_terminal_nao_aceita_destino_livre(self):
        s = self.criar()
        args = ["--pasta", str(self.pasta), "analise", *PAR, "redirecionar",
                "--pedido", s["pedido"], "--rodada", "1"]
        with redirect_stderr(StringIO()), patch("packages.orchestration.fila.Fila.atualizar_instante", return_value=100):
            for extras in ([], ["--item", "integridade"], ["--etapa", "acp"],
                           ["--etapa", "integridade", "--rodada", "1"],
                           ["--etapa", "integridade"] * 2):
                self.assertEqual(main([*args, *extras]), 2)
            saida = StringIO()
            with redirect_stdout(saida):
                self.assertEqual(main([*args, "--etapa", "integridade"]), 0)
        self.assertEqual(json.loads(saida.getvalue())["proximo_provedor"], "local")


class TestTreinosRotas(unittest.TestCase):
    def test_redirecionamento_antes_e_depois_do_treino(self):
        for antes in (True, False):
            with self.subTest(antes=antes):
                t = test_treinos.TreinosTest()
                self.addCleanup(t.doCleanups)
                t.setUp()
                if antes:
                    t.preparar()
                    perfis = modelos(1)
                    perfis["integridade"].update(provedor="acp", alternativa="local")
                    t.f.configurar_time("minha", perfis, 2, 1)
                    s = t.f.analise(*TESTE, "criar", equipe="minha", versao=2)
                    s = t.f.analise(*TESTE, "redirecionar", pedido=s["pedido"], rodada=1, item="integridade")
                    s = t.f.analise(*TESTE, "processar", pedido=s["pedido"])
                    self.assertEqual([r["treino"] for r in s["tentativas"]], [1, 1])
                else:
                    from tests.test_treinos import PAR as origem, PERFIS as regras
                    perfis = deepcopy(regras)
                    perfis["integridade"].update(provedor="acp", alternativa="local")
                    t.f.configurar_time("minha", perfis, 2)
                    s = t.f.analise(*origem, "criar", equipe="minha", versao=1)
                    s = t.f.analise(*origem, "redirecionar", pedido=s["pedido"], rodada=1, item="integridade")
                    self.assertEqual(t.formato(), 29)
                    s = t.validar(opcoes={"equipe": "minha", "versao": 1}, manual=True)
                    t.treinar(s)
                self.assertEqual(t.formato(), 31)
                t.f.proteger("admin", token_urlsafe(24))
                self.assertEqual(t.formato(), 32)
                self.assertEqual(len(t.f.treinos()), 1)
