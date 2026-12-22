"""Sessões Linux do Desktop. O estado confirmado é independente da vida da VM."""
from contextlib import closing
import json
import os
from pathlib import Path
from queue import Queue, Empty
import re
from secrets import token_hex
from threading import Event, Lock, Thread
from time import monotonic
from uuid import UUID

from packages.computer import maquina053
from packages.evolution import pesquisa053
from packages.computer.convidado053 import APPS, _validar, _calcular
from packages.core.caminhos import caminho_local
from packages.security.protecao_local import abrir, selar
from packages.core.estado import conectar_estado, trava_rotinas

_CAMPOS = {"aplicativo": {"app"}, "anotar": {"nota"}, "calcular": {"conta"},
           "pesquisar": {"url", "termo"}, "conciliar": set()}
_TEMPO = 1200


def _exigir(ok):
    if not ok:
        raise ValueError("Confira a sessão Linux e a revisão do agente.")


def _verificar(d, atual):
    acao = d.get("acao")
    _exigir(type(acao) is str and acao in _CAMPOS and set(d) == {"acao", "sessao", "id", "versao", "confirmar"} | _CAMPOS[acao])
    _exigir(d["confirmar"] is True and type(d["id"]) is str and str(UUID(d["id"], version=4)) == d["id"])
    _exigir(type(d["versao"]) is int and d["versao"] == atual["versao"])
    _exigir((acao == "conciliar") == atual["pendente"])
    if acao == "aplicativo":
        _exigir(type(d["app"]) is str and d["app"] in APPS)
    elif acao == "anotar":
        _exigir(type(d["nota"]) is str and len(d["nota"]) <= 500
                and all(c.isprintable() or c == "\n" for c in d["nota"]))
    elif acao == "calcular":
        _calcular(d["conta"])
    elif acao == "pesquisar":
        pesquisa053.validar(d["url"], d["termo"])


def _inicial(agente):
    return dict(agente=agente, app="inicio", nota="", conta="", resultado="", titulo="", texto="",
                versao=0, pendente=False, paginas=0, encontrado=False)


def _tela(d):
    return {k: d[k] for k in ("agente", "app", "nota", "conta", "resultado", "titulo", "texto", "versao")}


class _Diario:
    """Um dono por instalação e agente. Nunca repetir leitura após perder o retorno."""
    def __init__(self, pasta, agente):
        self.agente = agente
        self.arquivo = caminho_local(pasta / "desktop.sqlite")
        self.novo = not self.arquivo.exists()
        _exigir(not self.novo or not (pasta / "disco").exists())

    def _db(self):
        db = conectar_estado(self.arquivo)
        db.execute("PRAGMA synchronous=FULL")
        return db

    def _gravar(self, db, dados):
        _validar(_tela(dados))
        bloco = selar(json.dumps(dados, ensure_ascii=True).encode(), ("linux053:" + self.agente).encode())
        db.execute("INSERT OR REPLACE INTO tela VALUES(1,?)", (bloco,))

    def ler(self):
        with closing(self._db()) as db:
            db.execute("BEGIN IMMEDIATE")
            if self.novo:
                db.execute("CREATE TABLE tela(n INTEGER PRIMARY KEY, dados BLOB NOT NULL)")
                db.execute("CREATE TABLE pedidos(id TEXT PRIMARY KEY)")
                self._gravar(db, _inicial(self.agente))
            bloco, = db.execute("SELECT dados FROM tela WHERE n=1").fetchone()
            dados = json.loads(abrir(bloco, ("linux053:" + self.agente).encode()))
            _exigir(dados["agente"] == self.agente)
            _validar(_tela(dados))
            db.commit()
            self.novo = False
            return dados

    def recebido(self, chave):
        with closing(self._db()) as db:
            return db.execute("SELECT 1 FROM pedidos WHERE id=?", (chave,)).fetchone() is not None

    def _salvar(self, dados, chave=None):
        with closing(self._db()) as db:
            db.execute("BEGIN IMMEDIATE")
            if chave is not None:
                db.execute("INSERT INTO pedidos VALUES(?)", (chave,))
            self._gravar(db, dados)
            db.commit()

    def aplicar(self, anterior, d, parar, vm):
        _verificar(d, anterior)
        acao = d["acao"]
        dados = dict(anterior, versao=anterior["versao"]+1)
        if acao == "aplicativo":
            dados.update(app=d["app"])
        elif acao == "anotar":
            dados.update(app="notas", nota=d["nota"])
        elif acao == "calcular":
            resultado = vm.calcular(d["conta"])
            _exigir(resultado == _calcular(d["conta"]))
            dados.update(app="calculadora", conta=d["conta"], resultado=resultado)
        elif acao == "conciliar":
            dados.update(pendente=False)
        elif acao == "pesquisar":
            # Reservar a missão antes da primeira visita. Nunca reenviar um plano incerto.
            reserva = dict(anterior, pendente=True)
            self._salvar(reserva, d["id"])

            def visitar(url):
                if parar.is_set():
                    raise InterruptedError()
            resposta = pesquisa053.pesquisar(d["url"], d["termo"], parar, visitar)
            dados.update(app="navegador", **resposta)
        if parar.is_set():
            raise InterruptedError()
        self._salvar(dados, None if acao == "pesquisar" else d["id"])
        return dados


class _Sessao:
    def __init__(self, agente):
        self.agente = agente
        self.sessao = token_hex(16)
        self.fim = Event()
        self.fila = Queue(1)
        self.trava = Lock()
        self.estado = "iniciando"
        self.dados = _inicial(agente)
        self.png = ""
        self.anterior = None
        self.thread = Thread(target=self._rodar, name="wolf-vm", daemon=True)

    def _painel(self):
        return dict(self.dados, estado=self.estado, sessao=self.sessao, png=self.png, anterior=self.anterior)

    def executar(self, d):
        with self.trava:
            if d == {"acao": "estado"}:
                return self._painel()
            _exigir(d.get("sessao") == self.sessao)
            if d == {"acao": "parar", "sessao": self.sessao}:
                self.parar()
                return self._painel()
            _exigir(self.estado == "pronta" and not self.fim.is_set())
            _verificar(d, self.dados)
            self.estado = "processando"
            self.fila.put_nowait(d.copy())
            return self._painel()

    def parar(self):
        self.fim.set()
        if not self.thread.is_alive():
            self.estado = "desligada"
        elif self.estado != "desligada":
            self.estado = "parando"

    def _exibir(self, vm, dados):
        png, anterior = vm.exibir(_tela(dados))
        with self.trava:
            if self.fim.is_set():
                return
            self.dados, self.png, self.anterior = dados, png, anterior
            self.estado = "pronta"

    def _operar(self, pasta):
        diario = _Diario(pasta, self.agente)
        dados = diario.ler()
        vm = maquina053.Linux(self.agente, self.fim)
        try:
            vm.iniciar(not caminho_local(pasta / "disco").exists())
            self._exibir(vm, dados)
            caminho_local(pasta / "disco").touch(exist_ok=True)
            limite = monotonic() + _TEMPO
            while not self.fim.is_set() and monotonic() < limite:
                try:
                    pedido = self.fila.get(timeout=.2)
                except Empty:
                    _exigir(vm.processo.poll() is None)
                    continue
                try:
                    if not diario.recebido(pedido["id"]):
                        dados = diario.aplicar(dados, pedido, self.fim, vm)
                except Exception:
                    dados = diario.ler()
                    if not dados["pendente"]:
                        raise
                if not self.fim.is_set():
                    self._exibir(vm, dados)
        finally:
            vm.fechar()

    def _rodar(self):
        desfecho = "desligada"
        try:
            pasta = caminho_local(Path(os.environ["LOCALAPPDATA"]) / "WOLF" / "Desktop" / "linux053" / self.agente)
            pasta.mkdir(mode=0o700, parents=True, exist_ok=True)
            with trava_rotinas(pasta) as dono:
                _exigir(dono)
                self._operar(pasta)
        except Exception:
            if not self.fim.is_set():
                desfecho = "erro"
        finally:
            with self.trava:
                self.estado, self.png, self.dados = desfecho, "", _inicial(self.agente)


class Maquinas:
    def __init__(self):
        self.trava = Lock()
        self.sessoes = {}
        self.fechado = False

    def executar(self, d, agente):
        _exigir(type(agente) is str and re.fullmatch("[0-9a-f]{32}", agente) and type(d) is dict)
        with self.trava:
            _exigir(not self.fechado)
            s = self.sessoes.get(agente)
            if d == {"acao": "abrir", "confirmar": True} and d["confirmar"] is True:
                _exigir(maquina053.disponivel() and (not s or not s.thread.is_alive()))
                _exigir(sum(s.thread.is_alive() for s in self.sessoes.values()) < 2)
                s = self.sessoes[agente] = _Sessao(agente)
                s.thread.start()
                return s.executar({"acao": "estado"})
            if not s:
                _exigir(d == {"acao": "estado"})
                return {"estado": "desligada" if maquina053.disponivel() else "indisponivel"}
            return s.executar(d)

    def parar(self):
        with self.trava:
            for s in self.sessoes.values():
                if s.thread.is_alive():
                    with s.trava:
                        s.parar()

    def fechar(self):
        with self.trava:
            self.fechado = True
        self.parar()
        for s in self.sessoes.values():
            s.thread.join(12)
