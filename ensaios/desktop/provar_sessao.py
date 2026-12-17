"""Duas janelas em portal HTTPS descartável. Não usa contas ou perfis pessoais."""
from base64 import b64encode
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import socket
import ssl
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic, sleep
from unittest.mock import patch
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from estudio import navegador
from packages.browser import sessao051 as nav


def conferir(ok):
    if not ok:
        raise RuntimeError("Falha na prova de isolamento de sessão")


def servidor(tmp):
    openssl = Path("C:/Program Files/Git/usr/bin/openssl.exe")

    def executar(*args, entrada=None):
        r = subprocess.run([str(openssl), *args], capture_output=True, input=entrada, cwd=tmp,
                           timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)
        conferir(r.returncode == 0)
        return r.stdout

    executar("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
             "-keyout", "chave.pem", "-out", "local.pem", "-subj", "//CN=portal.example",
             "-addext", "subjectAltName=DNS:portal.example")
    pub = executar("x509", "-in", "local.pem", "-noout", "-pubkey")
    der = executar("pkey", "-pubin", "-outform", "der", entrada=pub)
    pin = b64encode(sha256(der).digest()).decode("ascii")
    contexto = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    contexto.load_cert_chain(tmp / "local.pem", tmp / "chave.pem")
    return contexto, pin


def provar(tmp):
    contexto, pin = servidor(tmp)
    pronto = {i: Event() for i in ("um", "dois")}
    vazou = Event()

    class Portal(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            _, acao, conta = self.path.split("/", 2) if self.path.count("/") == 2 else ("", "", "")
            if conta not in pronto or acao not in ("perfil", "conferir"):
                self.send_error(404)
                return
            corpo = b""
            self.send_response(200)
            if acao == "perfil":
                if self.headers.get("Cookie"):
                    vazou.set()
                # O portal emite um marcador de teste sem senha ou ação do WOLF.
                self.send_header("Set-Cookie", f"perfil={conta}; Path=/; Secure; HttpOnly; SameSite=Strict")
                corpo = (f'<!doctype html><html><body style="height:6000px">Portal de teste {conta}'
                         f'<script>fetch("/conferir/{conta}");</script></body></html>').encode()
            elif self.headers.get("Cookie") != f"perfil={conta}":
                vazou.set()
            elif acao == "conferir":
                pronto[conta].set()
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)

    with ThreadingHTTPServer(("127.0.0.1", 0), Portal) as http:
        http.socket = contexto.wrap_socket(http.socket, server_side=True)
        Thread(target=http.serve_forever, daemon=True).start()
        perfis = []
        original = nav._comando

        def comando(exe, perfil, porta, url):
            perfis.append(perfil)
            # Somente a chave HTTPS efêmera deste ensaio. Nenhuma alteração na confiança do Windows.
            return original(exe, perfil, porta, url) + [
                "--ignore-certificate-errors-spki-list=" + pin, "--window-position=-3000,-3000",
                "--window-size=800,600", "--disable-gpu"]

        def resolver(host):
            conferir(host == "portal.example")
            return socket.getaddrinfo(*http.server_address, type=socket.SOCK_STREAM)

        with patch.object(nav, "_comando", comando), patch.object(nav, "_enderecos", resolver), \
                patch.object(nav, "TemporaryDirectory", lambda **kw: TemporaryDirectory(dir=tmp, **kw)):
            sessoes = nav.Sessoes(navegador())
            try:
                for nome in pronto:
                    p = sessoes.executar(dict(acao="abrir", agente=uuid4().hex,
                        url="https://portal.example/perfil/" + nome, confirmar=True))
                    conferir(pronto[nome].wait(25))
                    print("Perfil descartável", nome, "reconhecido.", flush=True)
                conferir(not vazou.is_set() and len(p["sessoes"]) == 2 and len(set(perfis)) == 2)
                a = p["sessoes"][0]
                autorizacao = dict(agente=a["agente"], sessao=a["sessao"], confirmar=True)
                p = sessoes.executar(dict(acao="assistir", versao=a["versao"], **autorizacao))
                sleep(.6)
                sessoes.executar(dict(acao="ampliar", versao=p["sessoes"][0]["versao"], **autorizacao))
                conferir(not vazou.is_set())
                print("Maximização confirmada pelo Windows no processo escolhido.", flush=True)
                inicio = monotonic()
                sessoes.parar()
                manual = sessoes.executar(dict(acao="estado"))["sessoes"]
                conferir(all(j["estado"] == "manual" for j in manual))
                print("Retomada manual em ms", round(1000 * (monotonic()-inicio), 2), flush=True)
            finally:
                sessoes.fechar()
                http.shutdown()
            conferir(not any(p.exists() for p in perfis))
            print("Perfis encerrados e descartados.")


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT / ".private") as d:
        provar(Path(d))
