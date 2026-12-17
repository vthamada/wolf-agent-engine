"""Integração com Edge real, Playwright e portal HTTPS restrito ao loopback."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import socket
import ssl
import sys
from tempfile import TemporaryDirectory
from threading import Thread, Event
from time import monotonic, sleep
from unittest.mock import patch
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from ensaios.desktop.provar_sessao import servidor
from estudio import navegador
from packages.browser import roteiro052 as r
from packages.browser import sessao051 as nav


def provar(tmp):
    tls, pin = servidor(tmp)
    visitas, falhas, lento = [], [], Event()

    class Portal(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            destino = self.path
            if destino == "/favicon.ico":
                return self.send_error(404)
            login = destino in ("/um", "/dois")
            perfil = self.headers.get("Cookie", "")
            if login and perfil or not login and perfil not in ("perfil=um", "perfil=dois"):
                falhas.append("perfil")
            visitas.append((destino, perfil))
            if destino == "/espera":
                lento.set()
                sleep(2)
            if destino == "/limitado":
                return self.send_error(429)
            self.send_response(302 if destino == "/desvio" else 200)
            if destino == "/desvio":
                self.send_header("Location", "https://outro.example/proibido")
            if login:
                self.send_header("Set-Cookie", f"perfil={destino[1:]}; Path=/; Secure; HttpOnly; SameSite=Strict")
            links = ["area", "fim", "duplicado", "duplicado", "desvio", "espera", "expirou", "limitado"]
            corpo = '<!doctype html><meta charset="utf-8">' + ''.join(
                f'<a href="/{a}">{a}</a> ' for a in links)
            if destino == "/fim":
                corpo += '<h1>Pronto</h1><script>fetch("/proibido")</script>'
            if destino == "/expirou":
                corpo += '<input type="password">'
            dados = corpo.encode()
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            try:
                self.wfile.write(dados)
            except OSError:
                pass

    original = r._config

    def config(*args):
        cfg, env = original(*args)
        cfg["flags"] += ["--ignore-certificate-errors-spki-list=" + pin,
                         "--window-position=-3000,-3000", "--disable-gpu"]
        env["NODE_EXTRA_CA_CERTS"] = str(tmp / "local.pem")
        return cfg, env

    def esperar(a, estados, tempo=30):
        fim = monotonic() + tempo
        while monotonic() < fim:
            valor = service.executar({"acao": "estado"}, a)
            if valor["estado"] in estados:
                return valor
            if valor["estado"] in r._FINAL:
                raise AssertionError((valor["estado"], valor["passos"], estados))
            sleep(.05)
        raise TimeoutError()

    def abrir(perfil):
        a = uuid4().hex
        j = service.executar(dict(acao="abrir", url="https://portal.example/" + perfil, confirmar=True), a)
        return a, j["sessao"]

    def iniciar(a, sessao, paths):
        esperar(a, ["manual"])
        d = dict(acao="consultar", sessao=sessao, confirmar=True, caminhos=paths, titulo="Pronto")
        service.executar(d, a)
        try:
            service.executar(d, a)
        except ValueError:
            return
        raise AssertionError("Repetição aceita")

    def encerrar(a, sessao):
        service.executar(dict(acao="encerrar", sessao=sessao), a)

    with ThreadingHTTPServer(("127.0.0.1", 0), Portal) as http:
        http.socket = tls.wrap_socket(http.socket, server_side=True)
        Thread(target=http.serve_forever, daemon=True).start()

        def resolver(host):
            assert host == "portal.example"
            return socket.getaddrinfo(*http.server_address, type=socket.SOCK_STREAM)

        service = r.Roteiros(navegador())
        with patch.object(r, "_config", config), patch.object(nav, "_enderecos", resolver), \
                patch.object(r, "TemporaryDirectory", lambda **kw: TemporaryDirectory(dir=tmp, **kw)):
            try:
                duplo = [abrir(p) for p in ("um", "dois")]
                for a, s in duplo:
                    iniciar(a, s, ["/area", "/fim"])
                for a, s in duplo:
                    assert esperar(a, ["encontrado"])["passos"] == 2
                    encerrar(a, s)
                for p in ("um", "dois"):
                    for dest in ("/area", "/fim"):
                        assert visitas.count((dest, "perfil=" + p)) == 1
                print("Dois perfis com duas etapas cada, um GET por etapa.", flush=True)
                for caminho, esperado in (("duplicado", "alvo"), ("desvio", "login"),
                                          ("expirou", "login"), ("limitado", "limite"),
                                          ("espera", "incerto")):
                    a, s = abrir("um")
                    iniciar(a, s, ["/" + caminho])
                    if caminho == "espera":
                        assert lento.wait(12)
                        t = monotonic()
                        service.parar()
                        print("Pausa interna em ms", round((monotonic()-t)*1000, 1))
                    esperar(a, [esperado])
                    encerrar(a, s)
                    print(caminho, esperado, flush=True)
                assert not falhas and all(d not in ("/duplicado", "/proibido") for d, _ in visitas)
                assert sum(d == "/limitado" for d, _ in visitas) == 1
            finally:
                service.fechar()
                http.shutdown()
        for _ in range(100):
            if not list(tmp.glob("wolf-leitura-*")):
                return
            sleep(.1)
        raise AssertionError("Perfil residual")


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT / ".private") as d:
        provar(Path(d))
