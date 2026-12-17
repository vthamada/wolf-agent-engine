"""Invariantes da consulta MCP e da fronteira entre o núcleo e o transporte."""

from contextlib import closing
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from secrets import token_urlsafe
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from packages.missions.cenarios import carregar
from wolf_engine import run_job
from integrations.mcp import consulta_mcp as consulta, mcp
from packages.orchestration.fila import Fila


def chamada(nome=consulta.STATUS, **campos):
    meta = {mcp.PREFIXO + "protocolVersion": mcp.PROTOCOLO, mcp.PREFIXO + "clientCapabilities": {}}
    return dict(jsonrpc="2.0", id=1, method="tools/call", params=dict(_meta=meta, name=nome, arguments=campos))


def fluxo(*pedidos):
    return BytesIO(b"".join(mcp.codificar(p) + b"\n" for p in pedidos))


class TestTransporte(unittest.TestCase):
    def test_json_estrito(self):
        for linha in (b'{"id":1,"id":2}', b'{"a":{"x":1,"x":2}}', b'{"x":"\\udfff"}',
                      b"\xff", b"1e400", b"NaN", b"Infinity", b"-Infinity", b"["*40 + b"]"*40):
            with self.subTest(linha=linha), self.assertRaises(ValueError):
                mcp.ler(linha)

    def test_nunca_chama_por_notificacao_lote_ou_metodo_alheio(self):
        f = Mock()
        valida = chamada()
        del valida["id"]
        self.assertIsNone(mcp.responder(valida, consulta.FERRAMENTAS, f))
        for pedido, codigo in ((dict(valida, id=True), -32600), ([chamada()], -32600),
                               (dict(chamada(), method="resources/read"), -32601),
                               (dict(chamada(), params=None), -32602), (chamada("aprovar"), -32602)):
            self.assertEqual(mcp.responder(pedido, consulta.FERRAMENTAS, f)["error"]["code"], codigo)
        f.assert_not_called()

    def test_retorno_inesperado_encerra_sem_vazar(self):
        f = Mock(side_effect=RuntimeError("interno"))
        saida = BytesIO()
        mcp.servir(consulta.FERRAMENTAS, f, entrada=fluxo(chamada(), chamada()), saida=saida)
        f.assert_called_once()
        self.assertNotIn(b"interno", saida.getvalue())
        self.assertEqual(json.loads(saida.getvalue())["error"]["code"], -32603)

    def test_linha_incompleta_ou_excedente(self):
        for dado in (mcp.codificar(chamada()), b" " * mcp.MAX_LINHA + b"\n" + fluxo(chamada()).read()):
            f = Mock()
            saida = BytesIO()
            mcp.servir(consulta.FERRAMENTAS, f, entrada=BytesIO(dado), saida=saida)
            self.assertEqual(mcp.ler(saida.getvalue())["error"]["code"], -32700)
            f.assert_not_called()


class TestConsulta(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.agora = 100
        self.fila = self.abrir()
        s = self.fila.nova("a")
        s = self.fila.agir("a", "autorizar", s["pedido"])
        self.s = self.fila.agir("a", "avancar", s["pedido"])

    def abrir(self, **opcoes):
        return Fila(self.raiz, "local", "alpha", relogio=lambda: self.agora, **opcoes)

    def consultar(self, *pedidos, entrada=None):
        saida = BytesIO()
        consulta.executar(self.abrir(existente=True), "a", self.s["pedido"],
                          entrada=entrada or fluxo(*pedidos), saida=saida)
        return [mcp.ler(l)["result"] for l in saida.getvalue().splitlines()]

    def bancos(self):
        return {p: sha256(p.read_bytes()).digest() for p in self.raiz.rglob("*") if p.is_file()}

    def test_estado_sem_mudar_um_byte_ou_invocar_fonte(self):
        self.agora += 1
        antes = self.bancos()
        with patch("wolf_engine.LocalConnector.call", side_effect=AssertionError):
            s, zero, espera, ausente = self.consultar(
                chamada(), chamada(consulta.ITEM, item="i02"), chamada(consulta.ITEM, item="i05"),
                chamada(consulta.ITEM, item="i06"))
        self.assertEqual(self.bancos(), antes)
        self.assertEqual(s["structuredContent"],
                         dict(total=10, estado="espera", reservas=5, leituras=5, confirmados=4, limite=3,
                              pendentes=0, incertas=0, known=4, failed=0, missing=0, proximo=103))
        self.assertEqual(zero["structuredContent"], dict(item="i02", quality="known", value=0))
        for r in (espera, ausente):
            self.assertTrue(r["isError"])
            self.assertEqual(r["structuredContent"], {"erro": "indisponivel"})

    def test_sem_inicializacao_automatica_ou_acesso_cruzado(self):
        with self.assertRaises(PermissionError):
            Fila(self.raiz, "local", "beta", existente=True)
        self.assertEqual(len(list(self.raiz.iterdir())), 1)
        for p in (chamada(projeto="beta"), chamada(consulta.ITEM, item="i01", acao="aprovar"),
                  chamada(consulta.ITEM, item=["i01"]), chamada(consulta.ITEM, item="file:///i01")):
            self.assertEqual(self.consultar(p)[0]["structuredContent"], {"erro": "argumentos"})

    def test_protecao_ativada_com_canal_aberto(self):
        dados = fluxo(chamada(), chamada())

        def ler(limite):
            if dados.tell() and dados.tell() < len(dados.getvalue()):
                self.fila.proteger("gestor", token_urlsafe(24))
            return dados.readline(limite)

        a, b = self.consultar(entrada=Mock(readline=ler))
        self.assertFalse(a["isError"])
        self.assertTrue(b["isError"])
        self.assertEqual(b["structuredContent"], {"erro": "indisponivel"})
        with self.assertRaises(PermissionError):
            self.consultar(chamada())

    def test_expiracao_e_relogio_regressivo(self):
        with patch("integrations.mcp.consulta_mcp.time.monotonic", side_effect=[1, 301]):
            self.assertTrue(self.consultar(chamada())[0]["isError"])
        for self.agora in (99, self.s["prazo"]):
            with self.assertRaises(PermissionError):
                self.consultar(chamada())

    def test_pedido_antigo_perde_acesso_apos_novo_avanco(self):
        self.agora += 3
        self.fila.agir("a", "avancar", self.s["pedido"])
        with self.assertRaises(PermissionError):
            self.consultar(chamada())

    def test_escrita_negada_ate_nos_objetos_internos_da_consulta(self):
        with self.fila._banco() as db:
            missao, _ = self.fila._abrir(db, "a", consulta_exemplo=True)
            with missao._abrir() as (banco, _), self.assertRaises(sqlite3.OperationalError):
                banco.execute("UPDATE fluxo SET dados=dados")
            with self.assertRaises(PermissionError):
                missao.cota.reservar("teste", self.agora)

    def test_resultado_inconsistente_nao_e_repassado(self):
        arquivo, = self.raiz.rglob("missao.sqlite")
        with closing(sqlite3.connect(arquivo)) as db, db:
            db.execute("UPDATE result SET value='texto' WHERE item='i01'")
        # Mesmo se o cliente dispuser do pedido correspondente ao banco corrompido.
        self.s = self.fila.ver("a")
        with self.assertRaises(PermissionError):
            self.consultar(chamada(consulta.ITEM, item="i01"))


class TestContrato(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory()))
        self.job = carregar()

    def test_conector_divergente_antes_da_abertura(self):
        conector = Mock(scope=carregar("beta").scope)
        with self.assertRaises(PermissionError):
            run_job(self.pasta / "t.sqlite", self.job, 100, connector=conector)
        conector.call.assert_not_called()
        self.assertFalse(list(self.pasta.iterdir()))

    def test_recusa_resposta_e_preserva_reserva(self):
        for i, resposta in enumerate((("known", True, None), ("known", 4.0, None), ("known", 3, None),
                                     ("missing", None, None), ("rate_limited", None, 103),
                                     ("known", 4, 103), ("failed", None, None), (), ["known", 4, None])):
            caminho = self.pasta / f"t{i}.sqlite"
            conector = Mock(scope=self.job.scope)
            conector.call.return_value = resposta
            with self.subTest(resposta=resposta), self.assertRaises(ValueError):
                run_job(caminho, self.job, 100, connector=conector)
            s = run_job(caminho, self.job, 101)
            self.assertEqual((s["retry_at"], s["results"], s["attempts"]), (104, [], {"reserved": 1}))

    def test_429_antecipado_nao_libera_leitura(self):
        conector = Mock(scope=self.job.scope)
        conector.call.side_effect = [("known", v, None) for _, v in self.job.items[:4]] + [
            ("rate_limited", None, 102)]
        caminho = self.pasta / "t.sqlite"
        with self.assertRaises(ValueError):
            run_job(caminho, self.job, 100, connector=conector)
        s = run_job(caminho, self.job, 102)
        self.assertEqual((s["retry_at"], len(s["results"])), (105, 4))
        trilha = []
        s = run_job(caminho, self.job, 105, audit=trilha.append)
        self.assertEqual([r["item"] for r in trilha], [k for k, _ in self.job.items[4:]])
        self.assertEqual((s["state"], len(s["results"])), ("complete", 10))
