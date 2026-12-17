"""Leitor Win32 paginado. Só controla uma janela criada por esta instância."""

import ctypes as c
from ctypes import wintypes as w
import json
import os
from pathlib import Path
from queue import Empty, Queue
import re
from secrets import token_hex
import subprocess
import sys
from threading import Event, Lock, Thread
from time import monotonic

from packages.computer.aplicativo051 import _Visor, _ler, _recibo

_SESSAO = 600
_PAGINA = 900
_INICIO = ("import sys; sys.path.insert(0, sys.argv[1]); "
           "from packages.computer.controle052 import _filho; sys.exit(_filho())")


def _exigir(valor):
    if not valor:
        raise ValueError("Confira o agente, a janela, a página e a autorização do leitor.")


def _paginar(texto):
    _exigir(type(texto) is str and 0 < len(texto) <= 12000 and texto.strip()
            and all(letra.isprintable() or letra == "\n" for letra in texto))
    paginas = []
    while texto:
        corte = min(_PAGINA, len(texto))
        if corte < len(texto):
            limite = max(texto.rfind("\n", corte // 2, corte), texto.rfind(" ", corte // 2, corte))
            if limite >= 0:
                corte = limite + 1
        paginas.append(texto[:corte])
        texto = texto[corte:]
    return paginas


def _pertence(ui, hwnd, pid):
    ui.GetWindowThreadProcessId.argtypes = (w.HWND, c.POINTER(w.DWORD))
    dono = w.DWORD()
    return bool(ui.GetWindowThreadProcessId(hwnd, c.byref(dono)) and dono.value == pid)


class _Leitor(_Visor):
    """O documento é texto inerte. Não há interpretação de URLs, caminhos ou HTML."""

    def __init__(self, oculto):
        super().__init__(True)
        self.oculto = oculto
        self.ui.IsChild.argtypes = (w.HWND, w.HWND)
        self.gdi = c.WinDLL("gdi32", winmode=0x800)
        self.gdi.CreateFontW.argtypes = (c.c_int,) * 5 + (w.DWORD,) * 8 + (w.LPCWSTR,)
        self.gdi.CreateFontW.restype = w.HANDLE
        # Até três fontes, liberadas pelo Windows quando o processo fecha.
        self.fontes = {}

    def exibir(self, trecho, pagina, total, zoom):
        ui = self.ui
        _exigir(_pertence(ui, self.janela, os.getpid()) and _pertence(ui, self.campo, os.getpid())
                and ui.IsChild(self.janela, self.campo))
        titulo = f"WOLF    •    Leitor    •    Página {pagina} de {total}    •    {zoom}%"
        _exigir(ui.SetWindowTextW(self.janela, titulo))
        if zoom not in self.fontes:
            self.fontes[zoom] = self.gdi.CreateFontW(
                -(16 * zoom // 100), 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 5, 0, "Segoe UI")
        fonte = self.fontes[zoom]
        _exigir(fonte)
        ui.SendMessageW(self.campo, 0x0030, fonte, 1)  # WM_SETFONT
        # O controle EDIT pode devolver HFONT estendido com sinal em Win64.
        atual = ui.SendMessageW(self.campo, 0x0031, 0, 0)  # WM_GETFONT
        _exigir(w.DWORD(atual).value == w.DWORD(fonte).value)
        recibo = self.mostrar(trecho)
        if not self.oculto:
            ui.ShowWindow(self.janela, 4)
        return recibo.decode("ascii").strip()


def _filho():
    """Documento e recibos só passam pelos tubos privados do processo."""
    import msvcrt
    msvcrt.setmode(sys.stdin.fileno(), os.O_BINARY)
    msvcrt.setmode(sys.stdout.fileno(), os.O_BINARY)
    fila = Queue(maxsize=2)
    Thread(target=_ler, args=(fila,), daemon=True).start()
    leitor = None
    fim = monotonic() + _SESSAO
    try:
        while monotonic() < fim and (not leitor or leitor.aberta()):
            try:
                linha = fila.get(timeout=.02)
            except Empty:
                continue
            if linha is None:
                return 0
            dados = json.loads(linha)
            if not leitor:
                oculto, texto, pedido = dados
                _exigir(type(oculto) is bool)
                paginas = _paginar(texto)
                leitor = _Leitor(oculto)
                pagina, zoom = 1, 100
            else:
                pagina, zoom, pedido = dados
            _exigir(type(pagina) is int and 1 <= pagina <= len(paginas)
                    and type(zoom) is int and zoom in (100, 125, 150))
            recibo = leitor.exibir(paginas[pagina-1], pagina, len(paginas), zoom)
            resposta = [pedido, leitor.janela, pagina, zoom, recibo]
            sys.stdout.buffer.write(json.dumps(resposta).encode("ascii") + b"\n")
            sys.stdout.buffer.flush()
        return 0
    except (OSError, ValueError, TypeError):
        return 1


def _iniciar():
    _exigir(sys.platform == "win32")
    raiz = Path(__file__).resolve().parents[2]
    return subprocess.Popen(
        [sys.executable, "-I", "-B", "-S", "-c", _INICIO, str(raiz)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
        env={"SystemRoot": os.environ["SystemRoot"]}, cwd=raiz.parent if raiz.is_file() else raiz)


class Controle:
    """A única janela pertence ao agente que recebeu a sessão após abertura."""

    def __init__(self, *, _oculto=False):
        self._oculto = _oculto
        self._trava = Lock()
        self._parando = Event()
        self._fechado = False
        self._proc = None
        self._limpar()

    def _limpar(self):
        self._agente = self._janela = None
        self._sessao = ""
        self._versao = self._pagina = self._zoom = 0
        self._recibos = []
        self._estado = "encerrado"

    def _encerrar(self):
        proc, self._proc = self._proc, None
        self._limpar()
        if proc:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            proc.stdin.close()
            proc.stdout.close()

    def _painel(self, agente):
        if self._agente and self._agente != agente:
            return dict(estado="ocupado", sessao="", versao=0, pagina=0, paginas=0, zoom=0)
        return dict(estado=self._estado, sessao=self._sessao, versao=self._versao,
                    pagina=self._pagina, paginas=len(self._recibos), zoom=self._zoom)

    def _validar(self, janela):
        _exigir(type(janela) is int and janela > 0 and self._janela in (None, janela)
                and self._proc.poll() is None
                and _pertence(c.WinDLL("user32", winmode=0x800), janela, self._proc.pid))

    def _mostrar(self, pagina, zoom, texto=None):
        proc = self._proc
        pedido = token_hex(16)
        mensagem = [pagina, zoom, pedido] if texto is None else [self._oculto, texto, pedido]
        resultado = []

        def enviar():
            try:
                proc.stdin.write(json.dumps(mensagem, ensure_ascii=False).encode("utf-8") + b"\n")
                proc.stdin.flush()
                resultado.append(json.loads(proc.stdout.readline(256)))
            except (OSError, ValueError):
                pass

        try:
            if self._janela:
                self._validar(self._janela)
            _exigir(not self._parando.is_set())
            t = Thread(target=enviar, daemon=True)
            t.start()
            limite = min(self._fim, monotonic() + 5)
            while t.is_alive() and monotonic() < limite and not self._parando.is_set():
                t.join(.015)
            _exigir(not t.is_alive() and not self._parando.is_set()
                    and monotonic() < limite and resultado and type(resultado[0]) is list
                    and len(resultado[0]) == 5)
            janela = resultado[0][1]
            self._validar(janela)
            _exigir(resultado[0] == [pedido, janela, pagina, zoom, self._recibos[pagina-1]])
            self._janela, self._pagina, self._zoom = janela, pagina, zoom
        except Exception:
            self._encerrar()
            raise ValueError("Leitor encerrado sem confirmação. A ação não foi repetida.") from None

    def executar(self, pedido, agente):
        _exigir(type(agente) is str and re.fullmatch("[a-f0-9]{32}", agente) and type(pedido) is dict)
        with self._trava:
            if self._proc and (monotonic() >= self._fim or self._proc.poll() is not None):
                self._encerrar()
            if pedido == {"acao": "estado"}:
                return self._painel(agente)
            _exigir(not self._fechado and not self._parando.is_set() and pedido.get("confirmar") is True)
            acao = pedido.get("acao")
            if acao == "abrir":
                _exigir(not self._proc and set(pedido) == {"acao", "texto", "confirmar"})
                paginas = _paginar(pedido["texto"])
                self._proc = _iniciar()
                self._fim = monotonic() + _SESSAO
                self._recibos = [_recibo(p).decode("ascii").strip() for p in paginas]
                self._mostrar(1, 100, pedido["texto"])
                self._sessao, self._agente, self._estado = token_hex(16), agente, "ativo"
            else:
                _exigir(self._proc and self._agente == agente
                        and set(pedido) == {"acao", "sessao", "versao", "confirmar"}
                        and pedido["sessao"] == self._sessao and type(pedido["versao"]) is int
                        and pedido["versao"] == self._versao)
                if acao == "encerrar":
                    self._encerrar()
                    return self._painel(agente)
                if acao == "assumir" and self._estado == "ativo":
                    self._estado = "manual"
                elif acao == "retomar" and self._estado == "manual":
                    self._estado = "ativo"
                else:
                    _exigir(self._estado == "ativo" and acao in ("anterior", "proxima", "ampliar", "reduzir"))
                    pagina = self._pagina + (acao == "proxima") - (acao == "anterior")
                    zoom = self._zoom + 25 * ((acao == "ampliar") - (acao == "reduzir"))
                    _exigir(1 <= pagina <= len(self._recibos) and 100 <= zoom <= 150)
                    self._mostrar(pagina, zoom)
            self._versao += 1
            return self._painel(agente)

    def parar(self):
        self._parando.set()
        with self._trava:
            if self._proc:
                self._estado = "manual"
                self._versao += 1
            self._parando.clear()

    def fechar(self):
        self._parando.set()
        with self._trava:
            self._fechado = True
            self._encerrar()
