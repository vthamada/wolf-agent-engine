"""Missão MCP no Estúdio, com o lote e o perfil de falhas da Issue 1."""
from contextlib import closing
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from integrations.mcp import missao_mcp as m


class MissaoMCP(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.agora = self.enterContext(patch("integrations.mcp.missao_mcp.time.time", return_value=100))

    def acao(self, nome="estado", projeto="alpha", **dados):
        if nome != "estado":
            dados.setdefault("versao", self.acao(projeto=projeto)["versao"])
        return m.executar(self.raiz, dict(acao=nome, projeto=projeto, **dados))

    def test_perfis_e_revogacao_no_envio(self):
        agentes = [dict(id="a"*32, nome="Lia", permissoes=["ler"]),
                   dict(id="b"*32, nome="Caio", permissoes=[])]
        def agir(acao, **dados):
            return m.executar(self.raiz, dict(acao=acao, projeto="beta", **dados), perfis=lambda: agentes)
        def atribuir(id):
            return agir("atribuir", versao=0, agente=id, modo="leitura", ferramenta="read_item")
        with self.assertRaises(ValueError):
            atribuir(agentes[1]["id"])
        with self.assertRaises(ValueError):
            atribuir("desconhecido")
        self.assertEqual(agir("estado")["catalogo"][1]["modo"], "negar")
        self.assertEqual(atribuir(agentes[0]["id"])["responsavel"], "Lia")
        def revogar(*args):
            agentes[0]["permissoes"] = []
        original = m.run_job
        with patch.object(m, "run_job", side_effect=lambda *a, **k: original(*a, **k, checkpoint=revogar)), \
             patch.object(m.Conector, "call", side_effect=AssertionError), self.assertRaises(ValueError):
            agir("executar", versao=1)
        self.assertEqual(agir("estado")["consultas"], 0)
        self.assertEqual(agir("estado")["estado"], "negada")

    def test_politica_negada_e_contrato_fechado(self):
        with patch.object(subprocess, "Popen", side_effect=AssertionError):
            self.assertEqual(self.acao()["estado"], "negada")
            for d in (dict(acao="estado"), dict(acao="estado", projeto="../alpha"),
                      dict(acao="executar", projeto="alpha", versao=0),
                      dict(acao="politica", modo="leitura", projeto="alpha", versao=False),
                      dict(acao="politica", modo="leitura", projeto="alpha", versao=0, operacao="shell")):
                with self.assertRaises(ValueError):
                    m.executar(self.raiz, d)
            self.acao("politica", modo="leitura")
            job = m.carregar()
            base = m._solicitar(job, "i01", 1)
            for mudanca in (dict(projeto="beta"), dict(ferramenta="write_item"), dict(versao=2),
                            dict(agente="Conferente"), dict(versao=True), dict(organizacao="outra"),
                            dict(argumentos=dict(item="i01", tentativa=1, texto="shell"))):
                with patch.object(m, "_solicitar", return_value=base | mudanca), self.assertRaises(ValueError):
                    self.acao("executar")
            self.assertFalse(self.acao()["recibos"])

    def test_retirar_permissao_entre_despacho_e_envio(self):
        self.acao("politica", modo="leitura")
        def revogar(*args):
            self.acao("politica", modo="negar")
        original = m.run_job
        with patch.object(m, "run_job", side_effect=lambda *a, **k: original(*a, **k, checkpoint=revogar)), \
             patch.object(m.Conector, "call", side_effect=AssertionError), self.assertRaises(ValueError):
            self.acao("executar")
        r = self.acao()
        self.assertEqual((r["estado"], r["consultas"], r["incertas"]), ("negada", 0, 1))

    def test_revogar_e_expirar_aprovacao(self):
        self.acao("politica", modo="aprovacao")
        self.assertEqual(self.acao()["estado"], "aguarda_aprovacao")
        with self.assertRaises(ValueError):
            self.acao("executar")
        anterior = self.acao("autorizar")
        self.agora.return_value = anterior["aprovacao_ate"]
        with self.assertRaises(ValueError):
            self.acao("executar")
        self.acao("autorizar")
        self.acao("politica", modo="negar")
        with self.assertRaises(ValueError):
            self.acao("politica", versao=anterior["versao"], modo="leitura")
        self.assertEqual(self.acao()["consultas"], 0)

    def test_aprovar_ajustar_e_rever_sem_reenvio(self):
        self.acao("politica", modo="aprovacao")
        self.acao("autorizar")
        r = self.acao("executar")
        self.assertEqual((r["estado"], r["espera"], r["confirmados"], r["consultas"]), ("espera", 3, 4, 5))
        with patch.object(subprocess, "Popen", side_effect=AssertionError):
            self.agora.return_value = 102.9
            self.assertEqual(self.acao("executar")["espera"], 1)
            with self.assertRaises(ValueError):
                self.acao("decidir", decisao="aprovar")
        self.agora.return_value = 103
        r = self.acao("executar")
        self.assertEqual([r[k] for k in ("consultas", "confirmados", "conhecidos", "zeros", "ausentes", "falhas")],
                         [11, 10, 9, 2, 1, 0])
        self.assertEqual(r["divergencias"], ["i06"])
        self.assertEqual(r["evidencias"][1]["valor"], 0)
        self.assertIsNone(r["evidencias"][5]["valor"])
        with patch.object(subprocess, "Popen", side_effect=AssertionError):
            self.assertEqual(self.acao("decidir", decisao="ajustar")["estado"], "ajuste")
            self.assertIn("i06", self.acao("executar")["proposta"])
            fim = self.acao("decidir", decisao="aprovar")
            self.assertEqual(fim["estado"], "concluida")
            self.assertEqual(self.acao("executar"), fim)
            self.assertEqual(self.acao(), fim)
            self.assertEqual(fim["recibos"], r["recibos"])
            with self.assertRaises(ValueError):
                self.acao("decidir", decisao="rejeitar")

    def test_beta_nao_recebe_leitura_de_alpha(self):
        self.acao("politica", modo="leitura")
        self.assertEqual(self.acao("executar")["evidencias"][0]["valor"], 4)
        with self.assertRaises(ValueError):
            self.acao("executar", "beta")
        self.acao("politica", "beta", modo="leitura")
        self.assertEqual(self.acao("executar", "beta")["evidencias"][0]["valor"], 81)
        self.assertEqual(self.acao("decidir", "beta", decisao="rejeitar")["estado"], "concluida")
        self.assertEqual(self.acao()["evidencias"][0]["valor"], 4)
        with closing(m.open_state(m._caminho(self.raiz, "beta"))) as db:
            db.row_factory = m.sqlite3.Row
            with m._Leitura(db, m.carregar("beta"), 3) as c:
                for projeto, ferramenta in (("alpha", "read_item"), ("beta", "write_item")):
                    with self.assertRaises(PermissionError):
                        c.call(projeto, ferramenta, "i01", 1, 100)
                self.assertFalse(c.mensagens)

    def test_http_recusa_decisao_antiga_sem_alterar_recibos(self):
        from http.client import HTTPConnection
        from threading import Thread
        from estudio import Estudio, preparar
        with Estudio(preparar(self.raiz / "dados")) as srv:
            thread = Thread(target=srv.atender)
            thread.start()

            def enviar(acao, status=200, origem=None, **dados):
                pedido = dict(acao=acao, projeto="beta", **dados)
                cab = {"X-Wolf": srv.chave, "Origin": origem or srv.origem, "Content-Type": "application/json"}
                with closing(HTTPConnection(srv.host, timeout=20)) as cliente:
                    cliente.request("POST", "/laboratorio", json.dumps(dict(area="mcp", pedido=pedido)), cab)
                    resposta = cliente.getresponse()
                    corpo = resposta.read()
                    self.assertEqual(resposta.status, status)
                    if status == 200:
                        return json.loads(corpo)

            try:
                enviar("estado", 403, origem="null")
                enviar("politica", 409, modo="leitura", versao=0, agente="outro")
                enviar("politica", modo="leitura", versao=0)
                r = enviar("executar", versao=1)
                self.assertEqual(r["estado"], "revisao")
                with patch.object(subprocess, "Popen", side_effect=AssertionError):
                    fim = enviar("decidir", versao=2, decisao="aprovar")
                    enviar("decidir", 409, versao=2, decisao="aprovar")
                    enviar("decidir", 409, versao=2, decisao="rejeitar")
                    enviar("executar", 409, versao=1)
                    self.assertEqual(enviar("estado"), fim)
                    self.assertEqual(fim["recibos"], r["recibos"])
                    self.assertEqual(fim["decisao"], "aprovar")
            finally:
                srv.fim = True
                thread.join(5)

    def test_falha_permanente(self):
        with patch.object(m, "carregar", return_value=m.carregar("alpha", "permanente")):
            self.acao("politica", modo="leitura")
            for n in (100, 103, 106):
                self.agora.return_value = n
                r = self.acao("executar")
            self.assertEqual([r[k] for k in ("consultas", "confirmados", "conhecidos", "ausentes", "falhas")],
                             [12, 10, 8, 1, 1])
            self.assertTrue(r["parcial"])
            self.assertEqual(r["divergencias"], ["i05", "i06"])
            self.assertIsNone(r["evidencias"][4]["valor"])

    def test_corte_antes_e_depois_do_commit(self):
        for etapa in ("before_commit", "after_commit"):
            with self.subTest(etapa=etapa), TemporaryDirectory() as pasta:
                self.raiz = Path(pasta)
                self.agora.return_value = 100
                self.acao("politica", "beta", modo="leitura")
                env = dict.fromkeys(("HOME", "TEMP", "TMP", "TMPDIR", "USERPROFILE", "APPDATA", "LOCALAPPDATA"), pasta)
                if os.name == "nt":
                    env["SystemRoot"] = os.environ["SystemRoot"]
                filho = subprocess.run([sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()), etapa],
                                       cwd=pasta, env=env, capture_output=True, timeout=45)
                self.assertEqual(filho.returncode, 77)
                r = self.acao(projeto="beta")
                self.assertEqual(r["confirmados"], int(etapa == "after_commit"))
                r = self.acao("executar", "beta")
                self.assertEqual(r["confirmados"], 1)
                self.assertEqual(r["incertas"], int(etapa == "before_commit"))
                self.assertEqual(len(r["recibos"]), 2 if etapa == "before_commit" else 1)
                self.assertEqual(r["consultas"], 1)


def cortar(etapa):
    enviar = m.run_job

    def parar(fase, *_):
        if fase == etapa:
            os._exit(77)

    with patch.object(m, "run_job", side_effect=lambda *a, **k: enviar(*a, **k, checkpoint=parar)), \
         patch.object(m.time, "time", return_value=100):
        m.executar(Path.cwd(), dict(acao="executar", projeto="beta", versao=1))


def comparar():
    # O verificador é o único componente que lê o gabarito.
    referencia = json.loads((Path(__file__).resolve().parents[1] / "fixtures/estudo-001.json").read_bytes())
    itens = {i["id"]: i["value"] for i in referencia["project_a"]["items"]}
    for equipe in (False, True):
        tempos = []
        for _ in range(3):
            with TemporaryDirectory() as raiz, patch.object(m.time, "time", return_value=100) as relogio:
                inicio = time.perf_counter()
                if equipe:
                    def agir(acao, **args):
                        return m.executar(raiz, dict(acao=acao, projeto="alpha", **args))
                    agir("politica", versao=0, modo="leitura")
                    agir("executar", versao=1)
                    relogio.return_value = 103
                    r = agir("executar", versao=2)
                    r = agir("decidir", versao=r["versao"], decisao="aprovar")
                    assert r["estado"] == "concluida" and r["decisao"] == "aprovar"
                    assert agir("estado")["recibos"] == r["recibos"]
                    valores = {e["item"]: e["valor"] for e in r["evidencias"]}
                    faltam = r["divergencias"]
                    chamadas = r["consultas"]
                else:
                    job = m.carregar()
                    for agora in (100, 103):
                        with m.Conector(job, sob_demanda=True) as c:
                            r = m.run_job(Path(raiz) / "base.sqlite", job, agora, connector=c, dispatch=c.despachar)
                    valores = {e["item"]: e["value"] for e in r["results"]}
                    faltam = [e["item"] for e in r["results"] if e["quality"] != "known"]
                    chamadas = sum(r["attempts"].values())
                    assert r["results"] and chamadas == 11
                tempos.append(round((time.perf_counter()-inicio)*1000))
                assert valores == itens and chamadas == 11 and faltam == referencia["expected"]["project_a"]["missing"]
        print("equipe" if equipe else "simples", "ms", tempos, "mediana", median(tempos), "itens", len(itens),
              "consultas", chamadas, "erros", 0, "tokens", 0, "intervencoes_simuladas", 2 if equipe else 0)


if __name__ == "__main__":
    if sys.argv[1:] == ["comparar"]:
        comparar()
    elif sys.argv[1:] in (["before_commit"], ["after_commit"]):
        cortar(sys.argv[1])
    else:
        unittest.main()
