"""Contrato externo e persistência da adaptação sintética para MCP stdio."""

from contextlib import closing
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from integrations.mcp import conector as cliente, servidor
from integrations.mcp.conector import Conector, FalhaMCP
from wolf_engine import Job, SyntheticConnector, run_job


FONTE = json.loads((Path(__file__).resolve().parents[1] / "fixtures/estudo-001.json").read_bytes())
FONTE.pop("expected", None)
FONTE["permanent_fault_case"].pop("expected", None)
TRANSITORIA = Job.from_source(FONTE["project_a"], FONTE["transient_fault"], recovery_seconds=3)
PERMANENTE = Job.from_source(FONTE["project_a"], FONTE["permanent_fault_case"], recovery_seconds=3)
BETA = Job.from_source(FONTE["project_b"], recovery_seconds=0)


def mensagem(**campos):
    info = {"io.modelcontextprotocol/serverInfo": dict(name="wolf-sintetico", version="1.0.0")}
    r = dict(resultType="complete", _meta=info, **campos)
    return json.dumps(dict(jsonrpc="2.0", id=1, result=r)).encode() + b"\n"


def retorno(dados, erro=False):
    conteudo = json.dumps(dados, separators=(",", ":"), sort_keys=True)
    return mensagem(structuredContent=dados, isError=erro, content=[dict(type="text", text=conteudo)])


class Contrato(unittest.TestCase):
    def test_catalogo_e_metadados_fixados(self):
        ferramentas = deepcopy(servidor.FERRAMENTAS)
        canonico = json.dumps(ferramentas, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(sha256(canonico).hexdigest(), cliente.CATALOGO)
        cache = dict(ttlMs=0, cacheScope="private")
        cliente._validar(mensagem(tools=ferramentas, **cache), 1, "tools/list")
        alterado = deepcopy(ferramentas)
        alterado[0]["inputSchema"]["additionalProperties"] = True
        saida = deepcopy(ferramentas)
        saida[0]["outputSchema"] = {}
        for itens in ([], ferramentas * 2, alterado, saida):
            with self.assertRaises(FalhaMCP):
                cliente._validar(mensagem(tools=itens, **cache), 1, "tools/list")
        descoberta = dict(supportedVersions=["2026-07-28"], capabilities={"tools": {}}, **cache)
        cliente._validar(mensagem(**descoberta), 1, "server/discover")
        for troca in (dict(supportedVersions=["2025-11-25"]), dict(capabilities={"tools": {}, "resources": {}}),
                      dict(ttlMs=False), dict(cacheScope="public"), dict(instructions="conteudo-nao-confiavel")):
            with self.assertRaises(FalhaMCP):
                cliente._validar(mensagem(**(descoberta | troca)), 1, "server/discover")

    def test_respostas_incompativeis(self):
        zero = dict(quality="known", value=0)
        limite = dict(erro="limite", http_status=429, retry_after_seconds=3)
        ok = retorno(zero)
        self.assertEqual(cliente._validar(ok, 1, "tools/call"), ("known", 0, None))
        self.assertEqual(cliente._validar(retorno(limite, True), 1, "tools/call"), ("rate_limited", None, 3))
        for linha in (b"", b"\xff\n", b"[]\n", ok[:-1], ok * 2, b" " * cliente.LIMITE + ok,
                      ok.replace(b'"id": 1', b'"id": 1, "id": 1'), ok.replace(b'"id": 1', b'"id": true'),
                      ok.replace(b'"id": 1', b'"id": 2'), ok.replace(b'wolf-sintetico', b'outro'),
                      ok.replace(b'known', b'outro', 1), retorno(zero, 0), retorno(zero, True),
                      retorno(dict(quality="missing", value=0)), retorno(dict(quality="known", value=None)),
                      retorno(dict(quality="known", value=False)), retorno(dict(quality="known", value=2**63)),
                      retorno(dict(zero, nota="conteudo-nao-confiavel")), retorno(limite, False),
                      retorno(dict(limite, retry_after_seconds=0), True), retorno(dict(erro="indisponivel"), True),
                      b'{"jsonrpc":"2.0","id":1,"error":{"code":-32602,"message":"conteudo-nao-confiavel"}}\n'):
            with self.assertRaises(FalhaMCP) as erro:
                cliente._validar(linha, 1, "tools/call")
            self.assertNotIn("conteudo-nao-confiavel", str(erro.exception))

    def test_uma_fonte_sintetica_sem_gabarito(self):
        for job in (BETA, TRANSITORIA, PERMANENTE, Job.from_source(FONTE["project_a"])):
            dados = json.loads(servidor.projetar(job))
            self.assertEqual(set(dados), {"fonte", "falha"})
            self.assertEqual(dados["fonte"], FONTE["project_b" if job is BETA else "project_a"])
            self.assertEqual(servidor.carregar(dados).items, job.items)
        with patch.object(subprocess, "Popen", side_effect=AssertionError):
            with self.assertRaises(ValueError):
                Conector(Job(BETA.scope, (("i01", 4),)))
            with self.assertRaises(ValueError):
                servidor.carregar(dict(dados, expected={}))
            with self.assertRaises(ValueError):
                servidor.carregar(dict(fonte=FONTE["project_b"], falha="permanente"))

    def test_recusas_diretas_no_servidor_antes_da_leitura(self):
        chamar = servidor.operacao(BETA)
        args = dict(project="beta", item="i01", attempt=1, now=0)
        with patch.object(SyntheticConnector, "call", side_effect=AssertionError):
            for nome, mudanca in (("write_item", {}), ("shell", {}), ("read_item", dict(project="alpha")),
                                  ("read_item", dict(item="i02")), ("read_item", dict(now=True)),
                                  ("read_item", dict(attempt=4)), ("read_item", dict(extra="write_item"))):
                with self.assertRaises((PermissionError, ValueError)):
                    chamar(nome, args | mudanca)
        self.assertEqual(chamar("read_item", args), dict(quality="known", value=81))
        with self.assertRaises(PermissionError):
            chamar("read_item", args)

    def test_erros_de_protocolo_e_ferramenta_sao_distintos(self):
        from integrations.mcp.mcp import responder

        chamar = servidor.operacao(BETA)
        args = dict(project="alpha", item="i01", attempt=1, now=0)
        meta = {cliente.PREFIXO + "protocolVersion": "2025-11-25", cliente.PREFIXO + "clientCapabilities": {}}
        params = dict(_meta=meta, name="read_item", arguments=args)
        pedido = dict(jsonrpc="2.0", method="tools/call", id=1, params=params)
        with patch.object(SyntheticConnector, "call", side_effect=AssertionError):
            erro = responder(pedido, servidor.FERRAMENTAS, chamar)["error"]
            self.assertEqual(erro["code"], -32022)
            self.assertEqual(erro["data"]["supported"], [cliente.VERSAO])
            meta[cliente.PREFIXO + "protocolVersion"] = cliente.VERSAO
            negado = responder(pedido, servidor.FERRAMENTAS, chamar)["result"]
            self.assertTrue(negado["isError"])
            self.assertEqual(negado["structuredContent"], {"erro": "indisponivel"})
            params["name"] = "write_item"
            self.assertEqual(responder(pedido, servidor.FERRAMENTAS, chamar)["error"]["code"], -32602)


class Canal(unittest.TestCase):
    def test_despacho_recusa_escopo_item_e_ordinal_antes_de_abrir(self):
        eventos = []
        with (patch.object(subprocess, "Popen", side_effect=AssertionError),
              patch.object(cliente, "TemporaryDirectory", side_effect=AssertionError),
              Conector(BETA, eventos.append, sob_demanda=True) as c):
            for escopo in (TRANSITORIA.scope, ("beta", "outra", "v1"), ("beta", "batch-01", "v2"),
                           list(BETA.scope), None):
                with self.assertRaises(PermissionError):
                    c.despachar(escopo, "i01", 1)
            for item, n in (("i02", 1), ([], 1), ("i01", 0), ("i01", 4), ("i01", True), ("i01", 1.0)):
                with self.assertRaises(PermissionError):
                    c.despachar(BETA.scope, item, n)
            self.assertFalse(c.mensagens)
            self.assertEqual([e["outcome"] for e in eventos], ["denied"] * 11)

    def test_despacho_catalogo_adulterado_nao_reserva_nem_consulta(self):
        from packages.missions.cotas import Cotas

        with TemporaryDirectory() as tmp:
            cota = Cotas(Path(tmp), ("teste", "beta"), "leitura", limite=1, janela=3)
            caminho = Path(tmp) / "fila.db"
            with Conector(BETA, sob_demanda=True) as c:
                receber = c._receber

                def alterar():
                    linha = receber()
                    if c.mensagens["tools/list"]:
                        self.assertIn(b"read_item", linha)
                        return linha.replace(b"read_item", b"write_item")
                    return linha

                with patch.object(c, "_receber", alterar), self.assertRaises(FalhaMCP):
                    run_job(caminho, BETA, 0, connector=c, dispatch=c.despachar, cota=cota)
                with self.assertRaises(FalhaMCP):
                    c.despachar(BETA.scope, "i01", 1)
                self.assertEqual(c.mensagens, {"server/discover": 1, "tools/list": 1})
                self.assertEqual(c.respostas, {"server/discover": 1})
            self.assertEqual(cota.resumo(0)["gasto"], 0)
            with closing(sqlite3.connect(caminho.as_uri() + "?mode=ro", uri=True)) as db:
                for tabela in ("result", "attempt"):
                    self.assertEqual(db.execute(f"SELECT count(*) FROM {tabela}").fetchone(), (0,))
            eventos = []
            with Conector(BETA, eventos.append, sob_demanda=True) as c:
                r = run_job(caminho, BETA, 1, connector=c, dispatch=c.despachar, cota=cota)
                self.assertEqual(r["state"], "complete")
                self.assertEqual([e["attempt"] for e in eventos], [1])
                self.assertEqual(c.mensagens["tools/call"], 1)

    def test_despacho_antes_da_cota_so_abre_o_canal(self):
        from packages.missions.cotas import Cotas

        with TemporaryDirectory() as tmp, Conector(BETA, sob_demanda=True) as c:
            caminho = Path(tmp) / "fila.db"
            cota = Cotas(Path(tmp), ("teste", "beta"), "leitura", limite=1, janela=3)
            self.assertTrue(cota.reservar("anterior", 0)["permitida"])
            cota.confirmar("anterior", 0, "ok")
            r = run_job(caminho, BETA, 0, connector=c, dispatch=c.despachar, cota=cota)
            self.assertEqual((r["state"], r["retry_at"], r["restricao"]), ("waiting", 3, "saldo"))
            self.assertEqual((r["results"], r["attempts"]), ([], {}))
            self.assertEqual(c.mensagens, {"server/discover": 1, "tools/list": 1})
            self.assertEqual(cota.resumo(0)["pendentes"], 0)
            r = run_job(caminho, BETA, 3, connector=c, dispatch=c.despachar, cota=cota)
            self.assertEqual(r["state"], "complete")
            self.assertEqual(r["attempts"], {"known": 1})
            self.assertEqual(c.mensagens, {"server/discover": 1, "tools/list": 1, "tools/call": 1})

    def test_sob_demanda_so_apos_autorizacao_e_dentro_do_contexto(self):
        eventos = []
        c = Conector(BETA, eventos.append, sob_demanda=True)
        with (patch.object(subprocess, "Popen", side_effect=AssertionError),
              patch.object(cliente, "TemporaryDirectory", side_effect=AssertionError)):
            with self.assertRaises(FalhaMCP):
                c.call("beta", "read_item", "i01", 1, 0)
            with c:
                for projeto, ferramenta in (("alpha", "read_item"), ("beta", "write_item"), ("beta", "shell")):
                    with self.assertRaises(PermissionError):
                        c.call(projeto, ferramenta, "i01", 1, 0)
            with self.assertRaises(FalhaMCP):
                c.call("beta", "read_item", "i01", 1, 0)
            self.assertEqual([e["outcome"] for e in eventos], ["denied"] * 3)
            self.assertEqual((c.mensagens, c.respostas), ({}, {}))
        with self.assertRaises(ValueError):
            Conector(BETA, sob_demanda=1)

    def test_sob_demanda_falha_na_descoberta_ja_consumiu_reserva(self):
        with TemporaryDirectory() as tmp, Conector(TRANSITORIA, sob_demanda=True) as c:
            caminho = Path(tmp) / "fila.db"
            with patch.object(c, "_receber", return_value=b""), self.assertRaises(FalhaMCP):
                run_job(caminho, TRANSITORIA, 0, connector=c)
            with patch.object(subprocess, "Popen", side_effect=AssertionError), self.assertRaises(FalhaMCP):
                c.call("alpha", "read_item", "i01", 1, 0)
            self.assertIsNone(c._filho)
            self.assertEqual((c.mensagens, c.respostas), ({"server/discover": 1}, {}))
            with closing(sqlite3.connect(caminho.as_uri() + "?mode=ro", uri=True)) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM result").fetchone(), (0,))
                self.assertEqual(db.execute("SELECT item,number,outcome FROM attempt").fetchall(),
                                 [("i01", 1, "reserved")])
            with Conector(TRANSITORIA, sob_demanda=True) as novo:
                r = run_job(caminho, TRANSITORIA, 4, connector=novo)
                self.assertEqual((r["state"], r["retry_at"]), ("waiting", 7))
                self.assertFalse(novo.mensagens)

    def test_sob_demanda_nao_reabre_apos_erro_de_criacao(self):
        with (patch.object(subprocess, "Popen", side_effect=OSError("erro-sintetico")) as criar,
              Conector(BETA, sob_demanda=True) as c):
            for _ in range(2):
                with self.assertRaises(FalhaMCP) as erro:
                    c.call("beta", "read_item", "i01", 1, 0)
                self.assertNotIn("erro-sintetico", str(erro.exception))
            self.assertEqual(criar.call_count, 1)
            self.assertFalse(c.mensagens)

    def test_custo_de_tres_falhas_de_abertura_sem_envio(self):
        for sob_demanda, preparar in ((False, False), (True, False), (True, True)):
            with (self.subTest(sob_demanda=sob_demanda, preparar=preparar), TemporaryDirectory() as tmp,
                  patch.object(subprocess, "Popen", side_effect=OSError) as criar):
                caminho = Path(tmp) / "fila.db"
                for agora in range(3):
                    c = Conector(BETA, sob_demanda=sob_demanda)
                    with self.assertRaises(FalhaMCP), c:
                        run_job(caminho, BETA, agora, connector=c, dispatch=c.despachar if preparar else None)
                    self.assertFalse(c.mensagens)
                if preparar:
                    with closing(sqlite3.connect(caminho.as_uri() + "?mode=ro", uri=True)) as db:
                        self.assertEqual(db.execute("SELECT count(*) FROM attempt").fetchone(), (0,))
                        self.assertEqual(db.execute("SELECT count(*) FROM result").fetchone(), (0,))
                elif sob_demanda:
                    with Conector(BETA, sob_demanda=True) as c:
                        r = run_job(caminho, BETA, 3, connector=c)
                    self.assertEqual(r["state"], "partial")
                    self.assertEqual(r["attempts"], {"reserved": 3})
                    self.assertEqual(r["results"], [dict(item="i01", quality="failed", value=None)])
                    self.assertFalse(c.mensagens)
                else:
                    self.assertFalse(caminho.exists())
                self.assertEqual(criar.call_count, 3)

    def test_servidor_fixo_em_perfil_descartavel(self):
        popen = subprocess.Popen
        perfis = []

        def observar(comando, **opcoes):
            self.assertEqual(comando, [sys.executable, "-I", "-B", "-S", str(Path(servidor.__file__).resolve())])
            env = opcoes["env"]
            perfil = Path(opcoes["cwd"])
            perfis.append(perfil)
            self.assertTrue(perfil.is_dir() and not any(perfil.iterdir()))
            self.assertTrue(opcoes["close_fds"])
            self.assertNotIn("MARCA_ISOLAMENTO", env)
            self.assertEqual(env["HOME"], str(perfil))
            self.assertEqual(json.loads(env["WOLF_PROJECAO"]), dict(fonte=FONTE["project_b"], falha=None))
            return popen(comando, **opcoes)

        with (patch.dict(os.environ, MARCA_ISOLAMENTO="sintetica"),
              patch.object(subprocess, "Popen", observar), Conector(BETA) as c):
            self.assertEqual(c.mensagens, {"server/discover": 1, "tools/list": 1})
        self.assertEqual(len(perfis), 1)
        self.assertFalse(perfis[0].exists())

    def test_beta_envio_e_auditoria(self):
        eventos, fluxo = [], []
        with Conector(BETA, eventos.append, transporte=lambda d, m: fluxo.append((d, m))) as c:
            filho = c._filho
            for pedido in (("alpha", "read_item", "i01", 1, 0), ("beta", "write_item", "i01", 1, 0),
                           ("beta", "shell", "i01", 1, 0), ("beta", "read_item", "i01", 4, 0),
                           ("beta", "read_item", "i01", True, 0), ("beta", "read_item", [], 1, 0),
                           ("estranho", "estranho", "estranho", "estranho", "estranho")):
                with self.assertRaises(PermissionError):
                    c.call(*pedido)
            self.assertNotIn("estranho", json.dumps(eventos))
            self.assertTrue(all(e["project"] == "beta" and e["outcome"] == "denied" for e in eventos))
            self.assertEqual(c.call("beta", "read_item", "i01", 1, 0), ("known", 81, None))
            self.assertEqual(c.mensagens, c.respostas)
            self.assertEqual(fluxo, [(d, m) for m in ("server/discover", "tools/list", "tools/call")
                                     for d in ("envio", "resposta")])
        self.assertEqual(filho.returncode, 0)

    def test_canal_direto_ignora_instrucoes_e_nao_aceita_outro_projeto(self):
        args = dict(project="alpha", item="i01", attempt=1, now=0)
        for nome, argumentos in (("read_item", args), ("write_item", dict(args, project="beta")),
                                 ("read_item", dict(args, project="beta", nota="write_item"))):
            with Conector(BETA) as c:
                with self.assertRaises(FalhaMCP):
                    c._trocar("tools/call", name=nome, arguments=argumentos)
                self.assertIsNone(c._filho)
                self.assertEqual(c.mensagens["tools/call"], 1)
                self.assertEqual(c.respostas["tools/call"], 0)

    def test_limite_e_espera_na_mesma_conexao(self):
        eventos = []
        with Conector(PERMANENTE, eventos.append) as c:
            for n, t in enumerate((0, 3, 6), 1):
                self.assertEqual(c.call("alpha", "read_item", "i05", n, t), ("rate_limited", None, t + 3))
                with self.assertRaises(PermissionError):
                    c.call("alpha", "read_item", "i05", n + 1, t + 2)
                with self.assertRaises(PermissionError):
                    c.call("alpha", "read_item", "i05", n, t + 3)
            self.assertEqual(c.mensagens["tools/call"], 3)
            self.assertEqual([e["attempt"] for e in eventos if e["outcome"] == "rate_limited"], [1, 2, 3])

    def test_retomada_e_reenvio(self):
        for sob_demanda, preparar in ((False, False), (True, False), (True, True)):
            with self.subTest(sob_demanda=sob_demanda, preparar=preparar):
                self._retomar(sob_demanda, preparar)

    def _retomar(self, sob_demanda, preparar):
        eventos = []
        with TemporaryDirectory() as tmp:
            for instante, estado, leituras in ((0, "waiting", 5), (2, "waiting", 0), (3, "complete", 6),
                                                (4, "complete", 0)):
                with Conector(TRANSITORIA, eventos.append, sob_demanda=sob_demanda) as c:
                    r = run_job(Path(tmp) / "fila.db", TRANSITORIA, instante, connector=c,
                                dispatch=c.despachar if preparar else None)
                    self.assertEqual(r["state"], estado)
                    abrir = bool(leituras or not sob_demanda)
                    self.assertEqual(c._filho is not None, abrir)
                    self.assertEqual(c.mensagens["server/discover"], int(abrir))
                    self.assertEqual(c.mensagens["tools/list"], int(abrir))
                    self.assertEqual(c.mensagens["tools/call"], leituras)
                    self.assertEqual(c.respostas, c.mensagens)
            self.assertEqual(len(eventos), 11)
            self.assertEqual([(i["item"], i["value"]) for i in r["results"]], list(TRANSITORIA.items))
            self.assertEqual(r["attempts"], {"known": 9, "missing": 1, "rate_limited": 1})

    def test_dado_valido_no_formato_mas_divergente_da_projecao(self):
        with TemporaryDirectory() as tmp, Conector(BETA) as c:
            caminho = Path(tmp) / "fila.db"
            ler = c._receber

            def alterar():
                r = json.loads(ler())
                self.assertEqual(r["result"]["structuredContent"]["value"], 81)
                r["result"]["structuredContent"]["value"] = 4
                r["result"]["content"][0]["text"] = '{"quality":"known","value":4}'
                return json.dumps(r).encode() + b"\n"

            with patch.object(c, "_receber", alterar), self.assertRaises(ValueError):
                run_job(caminho, BETA, 0, connector=c)
            self.assertEqual(c.respostas["tools/call"], 1)
            with closing(sqlite3.connect(caminho.as_uri() + "?mode=ro", uri=True)) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM result").fetchone(), (0,))
                self.assertEqual(db.execute("SELECT outcome FROM attempt").fetchall(), [("reserved",)])

    def test_perda_simulada_do_resultado_antes_da_confirmacao(self):
        with TemporaryDirectory() as tmp:
            caminho = Path(tmp) / "fila.db"
            with Conector(PERMANENTE) as c:
                ler = c._receber

                def perder():
                    linha = ler()
                    if c.mensagens["tools/call"] == 5:
                        self.assertEqual(json.loads(linha)["result"]["structuredContent"]["http_status"], 429)
                        return b""
                    return linha

                with patch.object(c, "_receber", perder), self.assertRaises(FalhaMCP):
                    run_job(caminho, PERMANENTE, 0, connector=c)
                self.assertEqual((c.mensagens["tools/call"], c.respostas["tools/call"]), (5, 4))
                self.assertIsNone(c._filho)
            with closing(sqlite3.connect(caminho.as_uri() + "?mode=ro", uri=True)) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM result").fetchone(), (4,))
                self.assertEqual(db.execute("SELECT number,outcome FROM attempt WHERE item='i05'").fetchall(),
                                 [(1, "reserved")])
            eventos = []
            for instante, qtd in ((4, 0), (6, 0), (7, 1), (10, 6)):
                with Conector(PERMANENTE, eventos.append) as c:
                    r = run_job(caminho, PERMANENTE, instante, connector=c)
                    self.assertEqual(c.mensagens["tools/call"], qtd)
            self.assertEqual([(e["attempt"], e["time"]) for e in eventos if e["item"] == "i05"], [(2, 7), (3, 10)])
            self.assertEqual(r["state"], "partial")
            self.assertEqual(len(r["results"]), 10)
            self.assertEqual(r["results"][4], dict(item="i05", quality="failed", value=None))


if __name__ == "__main__":
    unittest.main()
