"""Rascunho descartável do Desktop. O processo filho só exibe texto no próprio controle."""
import ctypes as c
from ctypes import wintypes as w
from hashlib import sha256
import json
import os
from pathlib import Path
from queue import Empty, Queue
from secrets import token_hex
import subprocess
import sys
from threading import Event, Lock, Thread
from time import monotonic

_SESSAO = 600
_APROVACAO = 60
_TOTAL = 4000


def _exigir(ok):
    if not ok:
        raise ValueError("Confira a sessão, a versão e a autorização do rascunho.")


def _validar(texto, tamanho):
    _exigir(type(texto) is str and len(texto) <= tamanho
            and all(ch == "\n" or ch.isprintable() for ch in texto))


def _recibo(texto):
    return sha256(texto.encode("utf-8")).hexdigest().encode("ascii") + b"\n"


class _Visor:
    """Sem busca de janela por título, foco, teclado ou área de transferência."""
    def __init__(self, oculto):
        ui = self.ui = c.WinDLL("user32", winmode=0x800)
        ui.CreateWindowExW.argtypes = (w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD,
                                       c.c_int, c.c_int, c.c_int, c.c_int,
                                       w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID)
        ui.CreateWindowExW.restype = w.HWND
        ui.GetClientRect.argtypes = (w.HWND, c.POINTER(w.RECT))
        ui.ShowWindow.argtypes = (w.HWND, c.c_int)
        ui.IsWindow.argtypes = (w.HWND,)
        ui.SetWindowTextW.argtypes = (w.HWND, w.LPCWSTR)
        ui.GetWindowTextW.argtypes = (w.HWND, w.LPWSTR, c.c_int)
        ui.PeekMessageW.argtypes = (c.POINTER(w.MSG), w.HWND, w.UINT, w.UINT, w.UINT)
        ui.TranslateMessage.argtypes = (c.POINTER(w.MSG),)
        ui.DispatchMessageW.argtypes = (c.POINTER(w.MSG),)
        ui.DispatchMessageW.restype = w.LPARAM
        # Janela com título, minimizar e fechar. Edit multilinha de leitura.
        self.janela = ui.CreateWindowExW(
            0, "STATIC", "WOLF    •    Rascunho temporário    •    Fechar descarta o texto",
            0x02CA0000, 80, 80, 580, 385, None, None, None, None)
        area = w.RECT()
        _exigir(self.janela and ui.GetClientRect(self.janela, c.byref(area)))
        self.campo = ui.CreateWindowExW(
            0, "EDIT", "", 0x50200804, 0, 0, area.right, area.bottom,
            self.janela, None, None, None)
        _exigir(self.campo)
        gdi = c.WinDLL("gdi32", winmode=0x800)
        gdi.GetStockObject.restype = w.HANDLE
        ui.SendMessageW.argtypes = (w.HWND, w.UINT, w.WPARAM, w.LPARAM)
        ui.SendMessageW.restype = w.LPARAM
        ui.SendMessageW(self.campo, 0x30, gdi.GetStockObject(17), 1)  # WM_SETFONT
        ui.SendMessageW(self.campo, 0xD3, 3, 14 | (14 << 16))  # EM_SETMARGINS
        if not oculto:
            ui.ShowWindow(self.janela, 4)  # SW_SHOWNOACTIVATE

    def aberta(self):
        msg = w.MSG()
        for _ in range(64):
            if not self.ui.PeekMessageW(c.byref(msg), None, 0, 0, 1):
                break
            self.ui.TranslateMessage(c.byref(msg))
            self.ui.DispatchMessageW(c.byref(msg))
        return self.ui.IsWindow(self.janela) and self.ui.IsWindow(self.campo)

    def mostrar(self, texto):
        _exigir(self.ui.SetWindowTextW(self.campo, texto.replace("\n", "\r\n")))
        # Confirma o conteúdo do controle nativo, inclusive pares UTF-16 e CRLF.
        lido = c.create_unicode_buffer(2 * _TOTAL + 1)
        self.ui.GetWindowTextW(self.campo, lido, len(lido))
        _exigir(lido.value.replace("\r\n", "\n") == texto)
        return _recibo(lido.value.replace("\r\n", "\n"))


def _ler(fila):
    # Não bloquear a janela. O fechamento do pipe também termina o filho.
    dados = b""
    try:
        while len(dados) <= 50000:
            bloco = os.read(sys.stdin.fileno(), 8192)
            if not bloco:
                break
            dados += bloco
            while b"\n" in dados:
                linha, _, dados = dados.partition(b"\n")
                fila.put(linha)
    except OSError:
        pass
    finally:
        fila.put(None)


def filho():
    """Ponto de entrada privado. Sem caminho, comando de sistema ou alvo parametrizável."""
    if sys.platform != "win32" or not sys.stdin or not sys.stdout:
        return 1
    import msvcrt
    msvcrt.setmode(sys.stdin.fileno(), os.O_BINARY)
    msvcrt.setmode(sys.stdout.fileno(), os.O_BINARY)
    fim = monotonic() + _SESSAO
    fila = Queue(maxsize=2)
    Thread(target=_ler, args=(fila,), daemon=True).start()
    visor = None
    try:
        while monotonic() < fim and (not visor or visor.aberta()):
            try:
                linha = fila.get(timeout=.02)
            except Empty:
                continue
            if linha is None:
                return 0
            oculto, texto = json.loads(linha)
            _exigir(type(oculto) is bool)
            _validar(texto, _TOTAL)
            if not visor:
                visor = _Visor(oculto)
            sys.stdout.buffer.write(visor.mostrar(texto))
            sys.stdout.buffer.flush()
        return 0
    except (OSError, TypeError, ValueError):
        return 1


def _iniciar():
    _exigir(sys.platform == "win32")
    entrada = Path(__file__).resolve().parents[2]
    if not entrada.is_file():
        entrada /= "estudio.py"
    return subprocess.Popen(
        [sys.executable, "-I", "-B", "-S", str(entrada), "rascunho051"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
        env={"SystemRoot": os.environ["SystemRoot"]}, cwd=entrada.parent)


class Aplicativo:
    """Uma instância por Desktop. O chamador verifica o vínculo ao agente autorizado."""
    def __init__(self, *, _oculto=False):
        self._oculto = _oculto
        self._trava = Lock()
        self._interromper = Event()
        self._filho = None
        self._fechado = False
        self._limpar()

    def _limpar(self):
        self._estado = "encerrado"
        self._sessao = self._texto = self._pendente = self._trecho = ""
        self._versao = 0
        self._historico = []

    def _encerrar(self):
        proc, self._filho = self._filho, None
        self._limpar()
        if proc is not None:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            proc.stdin.close()
            proc.stdout.close()

    def _mostrar(self, texto):
        proc = self._filho
        retorno = []

        def enviar():
            try:
                dados = json.dumps([self._oculto, texto]).encode("ascii") + b"\n"
                proc.stdin.write(dados)
                proc.stdin.flush()
                retorno.append(proc.stdout.readline(66))
            except (ValueError, OSError):
                pass

        # Sem reenvio se a janela travar ou a confirmação se perder.
        t = Thread(target=enviar, daemon=True)
        t.start()
        for _ in range(200):
            t.join(.02)
            if not t.is_alive() or self._interromper.is_set():
                break
        if self._interromper.is_set() or retorno != [_recibo(texto)]:
            self._encerrar()
            raise ValueError("Sem confirmação da janela. Rascunho encerrado, sem repetir a ação.")

    def _mudar(self, estado):
        self._pendente = self._trecho = ""
        self._estado = estado
        self._versao += 1

    def _atualizar(self):
        if not self._filho:
            return
        if monotonic() >= self._fim or self._filho.poll() is not None:
            self._encerrar()
        elif self._pendente and monotonic() >= self._prazo:
            self._mudar("ativo")

    def _painel(self):
        return dict(sessao=self._sessao, versao=self._versao, estado=self._estado,
                    texto=self._texto, acao_pendente=self._pendente,
                    trecho=self._trecho, desfazer=bool(self._historico))

    def _preparar(self, d):
        op = d.get("operacao")
        _exigir(self._estado == "ativo" and op in ("escrever", "limpar", "desfazer"))
        campos = {"acao", "sessao", "versao", "operacao"}
        if op == "escrever":
            campos.add("trecho")
            _validar(d.get("trecho"), 500)
            _exigir(d["trecho"] and len(self._texto) + len(d["trecho"]) <= _TOTAL)
        elif op == "desfazer":
            _exigir(self._historico)
        else:
            _exigir(self._texto)
        _exigir(set(d) == campos)
        self._mudar("confirmar")
        self._pendente, self._trecho = op, d.get("trecho", "")
        self._prazo = monotonic() + _APROVACAO

    def _confirmar(self):
        _exigir(self._pendente and monotonic() < self._prazo)
        if self._pendente == "desfazer":
            texto = self._historico.pop()
        else:
            texto = self._texto + self._trecho if self._pendente == "escrever" else ""
            self._historico = self._historico[-19:] + [self._texto]
        self._mudar("ativo")
        self._mostrar(texto)
        self._texto = texto

    def executar(self, d):
        with self._trava:
            self._atualizar()
            _exigir(type(d) is dict)
            acao = d.get("acao")
            if acao == "estado" and set(d) == {"acao"}:
                return self._painel()
            _exigir(not self._fechado and not self._interromper.is_set())
            if acao == "abrir":
                _exigir(not self._filho and set(d) == {"acao", "confirmar"}
                        and d["confirmar"] is True)
                self._filho = _iniciar()
                self._fim = monotonic() + _SESSAO
                self._mostrar("")
                self._sessao = token_hex(16)
                self._mudar("ativo")
                return self._painel()
            _exigir(self._sessao and d.get("sessao") == self._sessao)
            campos = {"acao", "sessao", "versao"}
            if acao in ("estado", "assumir", "encerrar"):
                _exigir(set(d) in (campos, campos - {"versao"}))
                if acao == "assumir":
                    self._mudar("manual")
                elif acao == "encerrar":
                    self._encerrar()
                return self._painel()
            _exigir(type(d.get("versao")) is int and d["versao"] == self._versao)
            if acao == "preparar":
                self._preparar(d)
            elif acao == "confirmar":
                _exigir(set(d) == campos | {"confirmar"} and d["confirmar"] is True)
                self._confirmar()
            else:
                _exigir(set(d) == campos and ((acao == "cancelar" and self._pendente)
                                              or (acao == "retomar" and self._estado == "manual")))
                self._mudar("ativo")
            return self._painel()

    def parar(self):
        # A confirmação pode estar esperando um recibo enquanto detém a trava.
        self._interromper.set()
        with self._trava:
            try:
                self._atualizar()
                if self._filho:
                    self._mudar("manual")
                return self._painel()
            finally:
                self._interromper.clear()

    def fechar(self):
        self._interromper.set()
        with self._trava:
            self._fechado = True
            self._encerrar()
