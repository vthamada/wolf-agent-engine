"""Janelas descartáveis do Desktop. Acesso ao site exclusivamente na janela do usuário."""
import ctypes as c
from ctypes import wintypes as w
import json
from pathlib import Path
from secrets import token_hex
from select import select
import socket
from socketserver import BaseRequestHandler, ThreadingTCPServer
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore, Event, RLock, Thread
from time import monotonic, sleep
from urllib.parse import urlsplit
from uuid import UUID

from packages.platforms.windows import isolar_processo
from packages.browser.navegador049 import _enderecos, validar_url


_VALIDADE = 600
_MAXIMO = 4


def _exigir(ok):
    if not ok:
        raise ValueError("Confira o agente, a janela e a autorização.")


def _agente(valor):
    _exigir(type(valor) is str and len(valor) in (32, 36))
    identificador = UUID(valor)
    _exigir(valor in (str(identificador), identificador.hex))
    return identificador.hex


class _Tunel(BaseRequestHandler):
    """Encaminha somente CONNECT para o host escolhido. TLS termina no navegador."""
    def handle(self):
        proxy = self.server
        if not proxy.limite.acquire(False):
            return
        try:
            self._conectar(proxy)
        except (OSError, ValueError):
            pass
        finally:
            proxy.limite.release()

    def _conectar(self, proxy):
        cliente = self.request
        cliente.settimeout(3)
        dados = b""
        while b"\r\n\r\n" not in dados:
            parte = cliente.recv(8192 - len(dados))
            if not parte:
                return
            dados += parte
        if (dados.partition(b"\r\n")[0] != proxy.pedido or not dados.endswith(b"\r\n\r\n")
                or not proxy.ativo()):
            cliente.sendall(b"HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n")
            return
        for familia, tipo, protocolo, _, ip in proxy.destinos:
            if not proxy.ativo():
                return
            with socket.socket(familia, tipo, protocolo) as site:
                site.settimeout(4)
                try:
                    site.connect(ip)
                except OSError:
                    continue
                if not proxy.ativo():
                    return
                cliente.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                destinos = {site: cliente, cliente: site}
                while proxy.ativo():
                    for origem in select(list(destinos), [], [], .25)[0]:
                        bloco = origem.recv(65536)
                        if not bloco or not proxy.ativo():
                            return
                        destinos[origem].sendall(bloco)
                return


class _Proxy(ThreadingTCPServer):
    daemon_threads = True
    request_queue_size = 16

    def __init__(self, host, fim):
        self.destinos = _enderecos(host)
        self.pedido = ("CONNECT " + host + ":443 HTTP/1.1").encode("ascii")
        self.limite = BoundedSemaphore(16)
        self.parada = Event()
        self.fim = fim
        super().__init__(("127.0.0.1", 0), _Tunel)

    def ativo(self):
        return not self.parada.is_set() and monotonic() < self.fim

    def handle_error(self, request, client_address):
        pass


def _comando(exe, perfil, porta, url):
    return [exe, "--user-data-dir=" + str(perfil), "--app=" + url,
            "--no-first-run", "--no-default-browser-check", "--disable-sync",
            "--disable-extensions", "--disable-background-mode", "--disable-external-intent-requests", "--disable-background-networking",
            "--disable-quic", "--disable-component-update", "--disable-default-apps",
            "--disable-features=msEdgeSidebarV2,msEdgeShoppingAssistant",
            "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
            "--host-resolver-rules=MAP * ~NOTFOUND,EXCLUDE 127.0.0.1",
            "--proxy-server=http://127.0.0.1:" + str(porta), "--proxy-bypass-list=<-loopback>"]


def _ampliar(proc):
    """Maximiza a única janela Edge/Chrome do processo e confirma o estado."""
    ui = c.WinDLL("user32", winmode=0x800)
    lista = []
    enum = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    ui.IsWindowVisible.argtypes = (w.HWND,)
    ui.IsIconic.argtypes = (w.HWND,)
    ui.GetWindowThreadProcessId.argtypes = (w.HWND, c.POINTER(w.DWORD))
    ui.GetClassNameW.argtypes = (w.HWND, w.LPWSTR, c.c_int)
    ui.IsZoomed.argtypes = (w.HWND,)
    ui.SendMessageTimeoutW.argtypes = (w.HWND, w.UINT, w.WPARAM, w.LPARAM,
                                       w.UINT, w.UINT, c.POINTER(c.c_size_t))

    def confere(janela):
        pid = w.DWORD()
        ui.GetWindowThreadProcessId(janela, c.byref(pid))
        nome = c.create_unicode_buffer(80)
        return (pid.value == proc.pid and ui.IsWindowVisible(janela) and not ui.IsIconic(janela)
                and ui.GetClassNameW(janela, nome, len(nome)) and nome.value == "Chrome_WidgetWin_1")

    @enum
    def coletar(janela, _):
        if confere(janela):
            lista.append(janela)
        return True

    _exigir(ui.EnumWindows(coletar, 0) and len(lista) == 1)
    janela = lista[0]
    _exigir(proc.poll() is None and confere(janela))
    if not ui.IsZoomed(janela):
        _exigir(ui.SendMessageTimeoutW(janela, 0x0112, 0xF030, 0, 0x22, 350, c.byref(c.c_size_t())))
    _exigir(proc.poll() is None and confere(janela) and ui.IsZoomed(janela))


class _Janela:
    def __init__(self, agente, url):
        self.agente = agente
        self.host = urlsplit(url).hostname
        self.sessao = token_hex(16)
        self.fim = monotonic() + _VALIDADE
        self.versao = 1
        self.estado = "manual"
        self.proc = self.job = self.perfil = self.proxy = None

    def painel(self):
        return dict(agente=self.agente, origem="https://" + self.host, sessao=self.sessao,
                    versao=self.versao, estado=self.estado, restantes_s=max(0, int(self.fim - monotonic())))

    def iniciar(self, exe, url, proxy):
        self.proxy = proxy
        Thread(target=self.proxy.serve_forever, args=(.05,), daemon=True).start()
        self.perfil = TemporaryDirectory(prefix="wolf-sessao-", ignore_cleanup_errors=True)
        pasta = Path(self.perfil.name)
        cfg = pasta / "Default" / "Preferences"
        cfg.parent.mkdir()
        cfg.write_text(json.dumps(dict(credentials_enable_service=False, credentials_enable_autosignin=False,
             profile=dict(password_manager_enabled=False, default_content_setting_values=dict(
                 notifications=2, geolocation=2, media_stream_mic=2, media_stream_camera=2,
                 popups=2, automatic_downloads=2, payment_handler=2)), autofill=dict(profile_enabled=False,
                 credit_card_enabled=False), download=dict(prompt_for_download=True,
                 default_directory=str(pasta / "Downloads")))), encoding="utf8")
        self.proc = subprocess.Popen(_comando(exe, pasta, self.proxy.server_address[1], url),
                                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        self.job = isolar_processo(self.proc)

    def terminar(self):
        if self.proxy:
            self.proxy.parada.set()
        if self.job:
            self.job()
        if self.proc and self.proc.poll() is None:
            if not self.job:
                self.proc.terminate()
            try:
                self.proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        if self.proxy:
            self.proxy.shutdown()
            self.proxy.server_close()
        if self.perfil:
            # O Windows libera alguns arquivos depois do encerramento do processo principal.
            for tentativa in range(20):
                self.perfil.cleanup()
                if not Path(self.perfil.name).exists():
                    return
                sleep(.1)
            raise ValueError("A limpeza do perfil temporário ficou pendente.")


class Sessoes:
    """O usuário autentica e opera. A única ajuda é ampliar a janela após confirmação."""
    def __init__(self, executavel):
        self.exe = executavel
        self.trava = RLock()
        self.abertas = {}
        self.iniciando = set()
        self.fechado = False
        self.geracao = 0

    def _painel(self):
        return dict(sessoes=[j.painel() for j in self.abertas.values()])

    def _vigiar(self, chave, j):
        while monotonic() < j.fim and j.proc.poll() is None:
            sleep(.2)
            with self.trava:
                if self.abertas.get(chave) is not j:
                    return
        with self.trava:
            if self.abertas.get(chave) is j:
                self.abertas.pop(chave)
            else:
                return
        j.terminar()

    def _abrir(self, d):
        _exigir(sys.platform == "win32")
        _exigir(set(d) == {"acao", "agente", "url", "confirmar"} and d["confirmar"] is True)
        url = validar_url(d["url"])
        chave = _agente(d["agente"])
        with self.trava:
            _exigir(not self.fechado and chave not in self.abertas and chave not in self.iniciando
                    and len(self.abertas) + len(self.iniciando) < _MAXIMO)
            self.iniciando.add(chave)
            geracao = self.geracao
        j = _Janela(d["agente"], url)
        try:
            proxy = _Proxy(j.host, j.fim)
            with self.trava:
                if self.fechado or geracao != self.geracao or monotonic() >= j.fim:
                    proxy.server_close()
                    raise ValueError()
                j.iniciar(self.exe, url, proxy)
                _exigir(j.proc.poll() is None)
                self.abertas[chave] = j
                Thread(target=self._vigiar, args=(chave, j), daemon=True).start()
                return self._painel()
        except Exception:
            j.terminar()
            raise ValueError("Não foi possível abrir o navegador descartável.") from None
        finally:
            with self.trava:
                self.iniciando.discard(chave)

    def executar(self, d):
        _exigir(type(d) is dict and type(d.get("acao")) is str)
        if d["acao"] == "abrir":
            return self._abrir(d)
        with self.trava:
            _exigir(not self.fechado)
            if d == {"acao": "estado"}:
                return self._painel()
            chave = _agente(d.get("agente"))
            j = self.abertas.get(chave)
            _exigir(j and j.sessao == d.get("sessao"))
            acao = d["acao"]
            campos = {"acao", "agente", "sessao"}
            if acao in ("fechar", "assumir"):
                _exigir(set(d) == campos)
            else:
                _exigir(acao in ("assistir", "ampliar") and set(d) == campos | {"confirmar", "versao"}
                        and d["confirmar"] is True and type(d["versao"]) is int
                        and d["versao"] == j.versao)
            if acao == "fechar":
                self.abertas.pop(chave)
            else:
                _exigir(monotonic() < j.fim and j.proc.poll() is None)
                if acao == "ampliar":
                    _exigir(j.estado == "assistida")
                    j.versao += 1
                    _ampliar(j.proc)
                else:
                    j.estado = "manual" if acao == "assumir" else "assistida"
                    j.versao += 1
                return self._painel()
        j.terminar()
        with self.trava:
            return self._painel()

    def parar(self):
        with self.trava:
            self.geracao += 1
            for j in self.abertas.values():
                j.estado = "manual"
                j.versao += 1

    def fechar(self):
        with self.trava:
            self.fechado = True
            self.geracao += 1
            janelas = list(self.abertas.values())
            self.abertas.clear()
        pendente = False
        for j in janelas:
            try:
                j.terminar()
            except (OSError, ValueError):
                pendente = True
        if pendente:
            raise ValueError("A limpeza de um perfil temporário ficou pendente.")
