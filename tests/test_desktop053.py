"""Regressão descartável do controlador Linux, sem Docker, contas nem HTTP."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from packages.computer import desktop053 as d
from packages.computer import convidado053 as g, maquina053 as m

A, B = "a"*32, "b"*32


def pedido(acao, versao=0, **kw):
    return dict(acao=acao, versao=versao, sessao="sessao", confirmar=True, id=str(uuid4()), **kw)


class Contrato(unittest.TestCase):
    def test_sessao_e_versao(self):
        s = d._Sessao(A)
        s.estado = "pronta"
        p = dict(pedido("aplicativo", app="inicio"), sessao=s.sessao)
        for extras in [dict(sessao="antiga"), dict(versao=False), dict(versao=1), dict(confirmar=1),
                       dict(agente=B), dict(app=[]), dict(acao=[]), dict(app="terminal"), dict(id="x"),
                       dict(acao="conciliar")]:
            self.assertRaises(ValueError, s.executar, dict(p, **extras))
        self.assertEqual(s.executar(p)["estado"], "processando")
        self.assertRaises(ValueError, s.executar, p)
        self.assertEqual(s.fila.qsize(), 1)

    def test_calculadora_e_vinculo(self):
        canal = g.Canal(Mock())
        canal.agente = A
        for expr, resultado in [("0,1+0.2", "0,3"), (" 1 - -2 ", "3"), ("0 / 3", "0"), ("-4 * 2", "-8")]:
            linha = json.dumps(dict(agente=A, calcular=expr)).encode()
            self.assertEqual(canal.processar(linha), dict(resultado=resultado))
        self.assertRaises(ValueError, canal.processar, json.dumps(dict(agente=B, calcular="1+1")).encode())
        for invalido in ("1/0", "eval()", "1+1+1", "1e9*8", "1 ** 2", False):
            self.assertRaises(ValueError, g._calcular, invalido)

    def test_perfil_e_limites(self):
        servico = d.Maquinas()
        with patch.object(m, "disponivel", return_value=False):
            self.assertRaises(ValueError, servico.executar, {"acao":"estado"}, "../")
            self.assertRaises(ValueError, servico.executar, {"acao":"abrir", "confirmar":True}, A)
        with patch.object(m, "disponivel", return_value=True), patch.object(d, "Thread") as t:
            t.return_value.is_alive.return_value = True
            for agente in (A, B):
                servico.executar(dict(acao="abrir", confirmar=True), agente)
            self.assertNotEqual(servico.sessoes[A].sessao, servico.sessoes[B].sessao)
            for id_ in (A, "c"*32):
                self.assertRaises(ValueError, servico.executar, dict(acao="abrir", confirmar=True), id_)
            servico.fechar()
            self.assertEqual(t.return_value.join.call_count, 2)
            self.assertTrue(all(s.fim.is_set() for s in servico.sessoes.values()))
            self.assertRaises(ValueError, servico.executar, dict(acao="estado"), A)

    def test_mau_volume(self):
        nome = b"wolf-vm053-m"
        for info in [b"", nome+b" local local null {}", nome+b' local local {} {"wolf.disco053":"m"}']:
            chamar = Mock(side_effect=[nome, info])
            self.assertRaises(ValueError, m._volume, chamar, "m", False)
        chamada = Mock(return_value=b"")
        self.assertRaises(ValueError, m._volume, chamada, "m", False)
        self.assertEqual(chamada.call_count, 1)

    def test_integridade(self):
        self.assertIn(b"guest.py", m._cpio())
        self.assertRaises(ValueError, m.conferir, b"alterado", m._LINUX["vmlinuz"])
        self.assertRaises(ValueError, m.conferir, bytes(10240), m._QEMU)


class Retomar(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ, HOME=str(self.pasta), LOCALAPPDATA=str(self.pasta)))
        self.fim, self.vm = Event(), Mock()
        self.j = d._Diario(self.pasta, A)
        self.inicio = self.j.ler()

    def aplicar(self, p):
        return self.j.aplicar(self.j.ler(), p, self.fim, self.vm)

    def test_confirmada_sem_tela(self):
        p = pedido("anotar", nota="apenas no primeiro perfil")
        self.aplicar(p)
        self.assertNotIn(p["nota"].encode(), self.j.arquivo.read_bytes())
        novo = d._Diario(self.pasta, A)
        self.assertTrue(novo.recebido(p["id"]))
        self.assertEqual(novo.ler()["nota"], p["nota"])
        self.assertRaises(ValueError, self.aplicar, p)
        self.assertRaises(ValueError, d._Diario(self.pasta, B).ler)
        self.assertEqual(self.aplicar(pedido("anotar", 1, nota=""))["nota"], "")

    def test_interrupcao(self):
        p = pedido("pesquisar", url="https://portal.example/", termo="texto")
        with patch.object(d.pesquisa053, "pesquisar", side_effect=InterruptedError) as ler:
            self.assertRaises(InterruptedError, self.aplicar, p)
            self.j = d._Diario(self.pasta, A)
            self.assertTrue(self.j.recebido(p["id"]))
            self.assertTrue(self.j.ler()["pendente"])
            self.assertRaises(ValueError, self.aplicar, p)
            self.assertRaises(ValueError, self.aplicar, pedido("anotar", nota="x"))
            self.assertFalse(self.aplicar(pedido("conciliar"))["pendente"])
            self.assertRaises(sqlite3.IntegrityError, self.aplicar, dict(p, versao=1))
            ler.assert_called_once()

    def test_divergencia_calculo(self):
        self.vm.calcular.return_value = "9"
        self.assertRaises(ValueError, self.aplicar, pedido("calcular", conta="1+1"))
        self.assertEqual(self.j.ler(), self.inicio)

    def test_perda_e_corrupcao(self):
        with closing(self.j._db()) as db:
            db.execute("UPDATE tela SET dados=x'00'")
        self.assertRaises(ValueError, self.j.ler)
        (self.pasta / "disco").touch()
        self.j.arquivo.unlink()
        self.assertRaises(ValueError, d._Diario, self.pasta, A)

    def test_prazo(self):
        with patch.object(m, "Linux") as linux, patch.object(d, "_TEMPO", 0):
            vm = linux.return_value
            vm.exibir.return_value = ("png", None)
            s = d._Sessao(A)
            s._operar(self.pasta)
            vm.fechar.assert_called_once()
