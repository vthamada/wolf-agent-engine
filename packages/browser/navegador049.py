"""Leitor de páginas públicas estáticas. O executor verifica o escopo em continuar()."""
from html import escape
from html.parser import HTMLParser
from http.client import HTTPException, HTTPSConnection
from ipaddress import ip_address, ip_network
import os
from pathlib import Path
import re
import secrets
import socket
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic
from urllib.parse import unquote, urlsplit

_BYTES = 512 * 1024
_TEXTO = 65536
_PRAZO = 25
_ERRO = "Não foi possível ler uma página pública estática."
_DOMINIO = re.compile(
    r"https://((?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63})"
    r"(?::443)?(/[a-z0-9._~/-]*)?", re.ASCII | re.I)
_PRIVADOS = (".localhost", ".local", ".internal", ".home.arpa", ".onion", ".lan",
             ".corp", ".intranet", ".home", ".arpa")


def validar_url(url):
    """A escolha do alvo não consulta o DNS nem aceita parâmetros ou credenciais."""
    partes = _DOMINIO.fullmatch(url) if type(url) is str and len(url) <= 1024 else None
    if partes:
        nome, caminho = partes[1].lower(), partes[2] or "/"
        if (len(nome) <= 253 and not nome.endswith(_PRIVADOS)
                and not {"..", "."}.intersection(caminho.split("/")) and "//" not in caminho):
            return "https://" + nome + caminho
    raise ValueError("Use HTTPS com domínio público e caminho simples, sem consulta ou fragmento.")


def _enderecos(nome):
    # Nome absoluto, sem sufixos DNS locais. Validar todo o conjunto antes de conectar.
    lista = socket.getaddrinfo(nome + ".", 443, type=socket.SOCK_STREAM)
    for *_, destino in lista:
        ip = ip_address(destino[0])
        if (not ip.is_global or ip.is_multicast or ip.is_reserved
                or (ip.version == 6 and (ip not in ip_network("2000::/3")
                                         or ip.sixtofour or ip.teredo or ip.is_site_local))):
            raise PermissionError("O destino precisa ser público.")
    if not lista:
        raise OSError(_ERRO)
    return lista


class _Publica(HTTPSConnection):
    def conectar(self, parar):
        # Não resolver de novo entre a validação e a conexão. TLS e Host usam o nome.
        for familia, tipo, protocolo, _, destino in _enderecos(self.host):
            if parar.is_set():
                raise InterruptedError
            with socket.socket(familia, tipo, protocolo) as bruto:
                bruto.settimeout(self.timeout)
                try:
                    bruto.connect(destino)
                except OSError:
                    continue
                self.sock = self._context.wrap_socket(bruto, server_hostname=self.host)
                return
        raise OSError(_ERRO)

    def connect(self):
        # Proibir reconexão automática de HTTPConnection.
        raise OSError(_ERRO)


def _corpo(resposta):
    tipo = resposta.headers.get_content_type()
    duplicado = any(len(resposta.headers.get_all(chave, [])) > 1
                    for chave in ("Content-Type", "Content-Length", "Transfer-Encoding"))
    if (duplicado or resposta.status != 200 or resposta.getheader("Content-Encoding")
            or resposta.getheader("Refresh") or resposta.getheader("Content-Disposition")
            or not resposta.getheader("Content-Type") or tipo not in ("text/html", "text/plain")
            or resposta.headers.get_content_charset("utf-8") not in ("utf-8", "us-ascii")
            or resposta.getheader("Transfer-Encoding", "chunked").lower() != "chunked"
            or (resposta.getheader("Content-Length") is not None and
                (resposta.length is None or not 0 < resposta.length <= _BYTES))):
        raise OSError(_ERRO)
    bruto = resposta.read(_BYTES + 1)
    if not 0 < len(bruto) <= _BYTES or resposta.length not in (0, None):
        raise OSError(_ERRO)
    return tipo, bruto.decode("utf-8-sig")


def _baixar(url, conferir):
    base = urlsplit(url)
    conexao = _Publica(base.hostname, 443, timeout=6, context=ssl.create_default_context())
    pronto, autorizado, parar, fim = Event(), Event(), Event(), Event()
    resultado = []

    def receber():
        try:
            conexao.conectar(parar)
            pronto.set()
            if not autorizado.wait(_PRAZO) or parar.is_set():
                return
            conexao.request("GET", base.path, headers={
                "Accept": "text/html, text/plain", "Accept-Encoding": "identity",
                "Connection": "close", "User-Agent": "WOLF-Reader/1.0"})
            with conexao.getresponse() as resposta:
                resultado.append(_corpo(resposta))
        except PermissionError:
            resultado.append(None)
        except (OSError, HTTPException, ValueError, OverflowError):
            pass
        finally:
            conexao.close()
            fim.set()

    # O callback roda no chamador, inclusive com SQLite vinculado à thread.
    conferir()
    Thread(target=receber, daemon=True).start()
    try:
        while not fim.is_set():
            conferir()
            if pronto.is_set() and not autorizado.is_set():
                conferir()
                autorizado.set()
            fim.wait(.1)
        conferir()
    finally:
        parar.set()
        autorizado.set()
        try:
            if conexao.sock is not None:
                conexao.sock.shutdown(socket.SHUT_RDWR)
        except (AttributeError, OSError):
            pass
    if not resultado:
        raise OSError(_ERRO)
    if resultado[0] is None:
        raise PermissionError("Destino indisponível para leitura pública.")
    return resultado[0]


class _Estatico(HTMLParser):
    """Reconstruir apenas elementos de texto, sem URLs, estilos, IDs ou eventos."""
    _omitir = frozenset("head script style title noscript iframe template object svg canvas textarea select".split())
    _permitir = frozenset("main div p pre section article h1 h2 h3 h4 h5 h6 blockquote li ul ol br hr".split())
    _vazios = frozenset("area base br col embed hr img input link meta param source track wbr".split())

    def __init__(self):
        super().__init__()
        self.oculto = []
        self.partes = []

    def handle_starttag(self, tag, attrs):
        if self.oculto or tag in self._omitir or "hidden" in dict(attrs):
            if tag not in self._vazios:
                self.oculto.append(tag)
        elif tag in self._permitir:
            self.partes.append("<" + tag + ">")
        elif tag in ("td", "th", "tr"):
            self.partes.append(" ")

    def handle_endtag(self, tag):
        if self.oculto:
            if self.oculto[-1] == tag:
                self.oculto.pop()
        elif tag in self._permitir and tag not in self._vazios:
            self.partes.append("</" + tag + ">")

    def handle_data(self, data):
        if not self.oculto:
            self.partes.append(escape(data, quote=False))


def _documento(tipo, fonte, conferir):
    if tipo == "text/plain":
        texto = "<pre>" + escape(fonte, quote=False) + "</pre>"
    else:
        leitor = _Estatico()
        for inicio in range(0, len(fonte), 16384):
            conferir()
            leitor.feed(fonte[inicio:inicio + 16384])
            # Uma única marca maior que o limite não deve prender o analisador.
            if len(leitor.rawdata) > 65536 or len(leitor.partes) > 50000:
                raise OSError(_ERRO)
        leitor.close()
        texto = "".join(leitor.partes)
    # Só o código fixo do leitor pode rodar. O marcador evita aceitar HTML ou tela de erro.
    chave = secrets.token_hex(16)
    return (f'<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" '
            f'content="default-src \'none\'; script-src \'nonce-{chave}\'; base-uri \'none\'; '
            f'form-action \'none\'"><body>{texto}<script nonce="{chave}">'
            'document.body.textContent="WOLF:"+encodeURIComponent(document.body.innerText)'
            '</script></body>')


def _navegador():
    if os.name == "posix":
        from packages.platforms.linux051 import navegador
        return navegador()
    for base in ("ProgramFiles(x86)", "ProgramFiles"):
        pasta = Path(os.environ.get(base, ""))
        for nome in ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe"):
            if pasta.is_absolute() and (pasta / nome).is_file():
                return str(pasta / nome)
    raise OSError("Instale o Edge ou Chrome para usar o leitor de páginas.")


def _renderizar(exe, documento, conferir):
    with TemporaryDirectory(prefix="wolf-leitor-", ignore_cleanup_errors=True) as pasta:
        arquivo = Path(pasta) / "pagina.html"
        arquivo.write_text(documento, encoding="utf-8")
        comando = [exe, "--headless", "--dump-dom", "--user-data-dir=" + str(Path(pasta) / "perfil"),
                   "--no-first-run", "--no-default-browser-check", "--disable-background-mode",
                   "--disable-extensions", "--disable-sync", "--disable-background-networking",
                   "--host-resolver-rules=MAP * ~NOTFOUND", "--proxy-server=http://127.0.0.1:0",
                   arquivo.as_uri()]
        conferir()
        with subprocess.Popen(comando, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as proc:
            try:
                while True:
                    conferir()
                    try:
                        saida, _ = proc.communicate(timeout=.15)
                        break
                    except subprocess.TimeoutExpired:
                        continue
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
        conferir()
        dados = re.search(rb"<body>WOLF:([^<]+)</body>", saida)
        if proc.returncode or not dados:
            raise OSError(_ERRO)
        texto = " ".join(unquote(dados[1], errors="strict").split())
        if not texto or len(texto) > _TEXTO:
            raise OSError(_ERRO)
        conferir()
        return texto


def observar(url, continuar):
    """Uma visita sem login. O chamador revalida a autorização antes e durante a visita."""
    alvo = validar_url(url)
    prazo = monotonic() + _PRAZO

    def conferir():
        if continuar() is not True:
            raise InterruptedError("Leitura interrompida.")
        if monotonic() >= prazo:
            raise TimeoutError("Prazo de leitura esgotado.")

    conferir()
    exe = _navegador()
    tipo, fonte = _baixar(alvo, conferir)
    try:
        return _renderizar(exe, _documento(tipo, fonte, conferir), conferir)
    except (ValueError, OSError, AssertionError, subprocess.SubprocessError) as exc:
        if isinstance(exc, (TimeoutError, InterruptedError)):
            raise
        raise OSError(_ERRO) from None
