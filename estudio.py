"""Estúdio local. Simulação por padrão e rota separada de assinatura individual."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Lock
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from packages.orchestration.fila import Fila
from apps.studio.empresa_ui import Central, Encerrada
from packages.providers.ia import Homologacao
from apps.studio.mesa_ui import ErroMesa, Mesa

ARQUIVOS = {"/computador051.js": ("computador051.js", "text/javascript"),
            "/computador051.css": ("computador051.css", "text/css"),
            "/navegacao050.js": ("navegacao050.js", "text/javascript"),
            "/navegacao050.css": ("navegacao050.css", "text/css"),
            "/rotinas.js": ("rotinas.js", "text/javascript"), "/rotinas.css": ("rotinas.css", "text/css"),
            "/": ("index.html", "text/html"), "/estilo.css": ("estilo.css", "text/css"),
            "/aprovacoes.js": ("aprovacoes.js", "text/javascript"),
            "/operacao.js": ("operacao.js", "text/javascript"),
            "/empresa.js": ("empresa.js", "text/javascript"), "/empresa.css": ("empresa.css", "text/css"),
            "/contas.js": ("contas.js", "text/javascript"), "/homologacao.js": ("homologacao.js", "text/javascript"),
            "/recuperacao.js": ("recuperacao.js", "text/javascript"),
            "/laboratorio.js": ("laboratorio.js", "text/javascript"), "/laboratorio.css": ("laboratorio.css", "text/css"),
            "/grupos.js": ("grupos.js", "text/javascript"), "/grupos.css": ("grupos.css", "text/css"),
            "/conversas.js": ("conversas.js", "text/javascript"), "/conversas.css": ("conversas.css", "text/css"),
            "/livre.js": ("livre.js", "text/javascript"), "/livre.css": ("livre.css", "text/css"),
            "/app.js": ("app.js", "text/javascript"), "/serra.svg": ("serra.svg", "image/svg+xml"),
            "/wolf.png": ("wolf.png", "image/png"),
            "/wolf-minimalista-horizontal.png": ("wolf-minimalista-horizontal.png", "image/png")}


def _recusar_constante(_):
    raise ValueError("Número não finito.")


def recurso(nome):
    if hasattr(__loader__, "archive"):
        return __loader__.get_data("apps/studio/web/" + nome)
    return (ROOT / "apps/studio/web" / nome).read_bytes()


def preparar(pasta, *, desktop=False):
    """A demonstração só preenche uma pasta nova. Reabrir não executa uma etapa."""
    pasta = Path(pasta)
    novo = not pasta.exists()
    if novo:
        pasta.mkdir(exist_ok=False)
    fila = Fila(pasta, "local", "piloto", existente=not novo)
    if novo and not desktop:
        perfis = {a: dict(provedor="local", modelo=m, alternativa=None, timeout=15)
                  for a, m in (("integridade", "cobertura"), ("variacao", "robusto"))}
        fila.configurar_time("piloto", perfis, 2)
        h = Homologacao(fila)
        h.salvar("piloto", 1, 0, 0, dict(integridade=dict(provedor="claude-code", teto=3),
                                        variacao=dict(provedor="antigravity", teto=3)), topo=0)
        fila.nova("revisao-de-cadastro", fonte="nenhuma")
        fila.nova("falha-persistente", fonte="permanente", prioridade=3)
        h.cooperar("piloto", 1, 1, "integridade")
    mesa = Mesa(fila)
    mesa.livre.desktop = desktop
    return mesa


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(8)

    def enviar(self, codigo, valor=None, mime="application/json"):
        raw = valor if isinstance(valor, bytes) else json.dumps(valor, allow_nan=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", mime if mime == "image/png" else mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; "
                         "img-src 'self' data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.headers.get("Host") != self.server.host or self.path not in ARQUIVOS:
            return self.enviar(404)
        nome, tipo = ARQUIVOS[self.path]
        corpo = recurso(nome)
        if self.server.desktop and nome == "index.html":
            corpo = corpo.replace(b'<html lang="pt-BR">', b'<html lang="pt-BR" data-desktop>', 1)
        self.enviar(200, corpo, tipo)

    def _recusar(self, codigo):
        # No Windows, fechar com dados de entrada pendentes pode abortar a
        # conexão antes de o navegador ler o erro. Não interpretar o corpo.
        self.enviar(codigo)
        tamanho = self.headers.get("Content-Length", "")
        if (self.headers.get("Transfer-Encoding") is None and tamanho.isascii()
                and tamanho.isdecimal() and len(tamanho) <= 5 and 0 < int(tamanho) <= 24576):
            self.connection.settimeout(0.25)
            try:
                self.rfile.read(int(tamanho))
            except OSError:
                pass

    def do_POST(self):
        app = self.server
        livre = self.path == "/assinatura"
        limites = {"/empresa/acesso": 4096, "/empresa/conversas": 4096, "/empresa/operacao": 65536, "/empresa/piloto": 4096, "/empresa/contas": 98304,
                   "/empresa/diario": 10 << 20, "/empresa/recuperacao": 10 << 20}
        empresa = self.path in limites
        rotinas = app.desktop and self.path == "/rotinas"
        navegacao = app.desktop and self.path == "/navegacao"
        computador = app.desktop and self.path == "/computador"
        if ((not empresa and not rotinas and not navegacao and not computador and self.path not in ("/mesa", "/assinatura", "/laboratorio"))
                or self.headers.get("Host") != app.host
                or any(len(self.headers.get_all(k, [])) > 1 for k in
                       ("Host", "Origin", "X-Wolf", "Content-Length", "Content-Type", "X-Projeto"))
                or self.headers.get("Origin") != app.origem
                or not secrets.compare_digest(self.headers.get("X-Wolf", "").encode(), app.chave.encode())
                or self.headers.get("Content-Type") != "application/json"
                or self.headers.get("Transfer-Encoding") is not None):
            return self._recusar(403)
        tamanho = self.headers.get("Content-Length", "")
        token = self.headers.get("X-Projeto", "")
        if app.desktop and (empresa or self.path == "/laboratorio"):
            return self._recusar(403)
        if empresa and self.path != "/empresa/acesso" and not app.central.habilitada(token):
            return self._recusar(401)
        teto = limites.get(self.path, 200000 if computador else 65536 if self.path == "/laboratorio" else 24576 if livre or rotinas or navegacao else 4096)
        if not tamanho.isascii() or not tamanho.isdecimal() or len(tamanho) > 8 or not 1 <= int(tamanho) <= teto:
            return self._recusar(400)
        try:
            from packages.providers.assinaturas import _unicos
            dados = json.loads(self.rfile.read(int(tamanho)), object_pairs_hook=_unicos,
                               parse_constant=_recusar_constante)
        except (ValueError, RecursionError):
            return self.enviar(400)
        if computador:
            if app.fim:
                return self.enviar(410)
            app.ultimo = time.monotonic()
            try:
                resposta = app.computador.executar(dados)
            except Exception:
                return self.enviar(409, {"erro": "Confira o agente, o aplicativo e a autorização antes de repetir."})
            return self.enviar(200, resposta)
        if navegacao:
            if app.fim:
                return self.enviar(410)
            app.ultimo = time.monotonic()
            try:
                resposta = app.navegacao.executar(dados)
            except Exception:
                return self.enviar(409, {"erro": "Não foi possível navegar. Confira a página e a autorização."})
            return self.enviar(200, resposta)
        if rotinas:
            if app.fim:
                return self.enviar(410)
            from packages.orchestration.rotinas import Recusa, Rotinas
            app.ultimo = time.monotonic()
            try:
                if dados == {"acao": "parar"}:
                    app.navegacao.parar()
                    app.computador.parar()
                resposta = Rotinas().executar(dados)
            except Recusa as erro:
                return self.enviar(409, {"erro": str(erro)})
            except Exception:
                return self.enviar(409, {"erro": "Confira o painel antes de repetir a operação."})
            return self.enviar(200, resposta)
        if app.desktop:
            # A edição individual não tem acesso às rotas do laboratório ou da empresa.
            permitidas = ("presenca", "encerrar", "agente", "grupo", "catalogo")
            if not (livre or (self.path == "/mesa" and type(dados) is dict and dados.get("acao") in permitidas)):
                return self.enviar(403)
        if empresa:
            if app.fim:
                return self.enviar(410)
            app.ultimo = time.monotonic()
            try:
                resposta = app.central.executar(self.path.split("/")[-1], dados, token)
            except Encerrada:
                return self.enviar(401)
            except PermissionError:
                return self.enviar(403, {"erro": "Acesso recusado. Confira o projeto, o usuário e o papel."})
            except Exception:
                return self.enviar(409, {"erro": "Não foi possível confirmar a operação. Confira os dados e consulte o estado antes de repetir."})
            app.ultimo = time.monotonic()
            return self.enviar(200, resposta)
        if livre and dados in ({"acao": "parar"}, {"acao": "andamento"}, {"acao": "sair"}):
            app.ultimo = time.monotonic()
            return self.enviar(200, app.mesa.livre.sinal(dados["acao"] == "parar", dados["acao"] == "sair"))
        if self.path == "/laboratorio":
            from packages.evolution.laboratorio import executar
            with app.trava:
                if app.fim:
                    return self.enviar(410)
                app.ultimo = time.monotonic()
                try:
                    resposta = executar(app.mesa, dados)
                except ErroMesa as erro:
                    return self.enviar(409, {"erro": str(erro)})
                except Exception:
                    return self.enviar(500, {"erro": "Laboratório indisponível. Confira a pasta e atualize."})
            return self.enviar(200, resposta)
        if dados == {"acao": "encerrar"}:
            app.mesa.livre.sinal(sair=True)
        with app.trava:
            if app.fim:
                return self.enviar(410)
            app.ultimo = time.monotonic()
            if dados == {"acao": "encerrar"}:
                app.fim = True
                return self.enviar(200, {})
            if dados == {"acao": "presenca"}:
                return self.enviar(200, {})
            try:
                resposta = app.mesa.livre.executar(dados, janela=True) if livre else app.mesa.executar(dados)
            except ErroMesa as erro:
                return self.enviar(409, {"erro": str(erro)})
            except Exception:
                return self.enviar(500, {"erro": "Não foi possível atualizar o projeto. Confira o estado antes de continuar."})
        self.enviar(200, resposta)


class Estudio(ThreadingHTTPServer):
    daemon_threads = False
    allow_reuse_address = False

    def __init__(self, mesa, projetos=None, *, desktop=False):
        self.desktop = desktop
        if desktop:
            from packages.browser.navegacao050 import Navegacao
            self.navegacao = Navegacao()
            from packages.computer.computador051 import Computador
            self.computador = Computador(mesa.livre.catalogo, navegador)
        super().__init__(("127.0.0.1", 0), Handler)
        self.host = "127.0.0.1:" + str(self.server_port)
        self.origem = "http://" + self.host
        self.chave = secrets.token_urlsafe(32)
        self.mesa = mesa
        self.central = None if desktop else Central(projetos if projetos is not None else mesa._fila.pasta.parent.parent / "projetos")
        self.trava = Lock()
        self.fim = False
        self.timeout = 1
        self.ultimo = time.monotonic()

    def server_close(self):
        try:
            if self.desktop:
                self.navegacao.fechar()
                self.computador.fechar()
        finally:
            super().server_close()

    def handle_error(self, *args):
        pass

    def atender(self):
        while not self.fim and time.monotonic() - self.ultimo < 180:
            self.handle_request()


def navegador():
    if sys.platform == "linux":
        from packages.platforms.linux051 import navegador as obter
        return obter()
    for base in ("ProgramFiles(x86)", "ProgramFiles"):
        pasta = Path(os.environ.get(base, ""))
        if not pasta.is_absolute():
            continue
        for nome in ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe"):
            if (pasta / nome).is_file():
                return str(pasta / nome)
    raise OSError("Navegador indisponível.")


def iniciar(pasta, *, projetos=None):
    from apps.desktop.atualizacao import sessao
    with sessao(pasta):
        return _iniciar(pasta, projetos)


def _entrada(servidor, perfil):
    url = servidor.origem + "/#" + servidor.chave
    if sys.platform != "linux":
        return url
    # No Linux, não colocar a chave do servidor no argv visível a outros usuários.
    inicio = Path(perfil) / "iniciar.html"
    with inicio.open("x", encoding="ascii") as f:
        f.write('<!doctype html><meta name="referrer" content="no-referrer">'
                '<meta http-equiv="refresh" content="0;url=' + url + '">')
    return inicio.as_uri()


def _iniciar(pasta, projetos=None, *, desktop=False):
    exe = navegador()
    from packages.orchestration.servico import iniciar_automatico
    mesa = preparar(pasta, desktop=desktop)
    if desktop:
        from packages.orchestration.rotinas import Rotinas
        try:
            Rotinas().iniciar()
        except (OSError, ValueError, RuntimeError, sqlite3.Error):
            pass  # o painel permite diagnosticar e reiniciar sem bloquear o Desktop
    else:
        iniciar_automatico(mesa.livre.catalogo.arquivo.parent)
    if projetos is None:
        projetos = Path(os.environ["LOCALAPPDATA"]) / "WOLF" / "Projetos"
    with Estudio(mesa, projetos, desktop=desktop) as servidor, TemporaryDirectory(prefix="wolf-ui-", ignore_cleanup_errors=True) as perfil:
        proc = subprocess.Popen([exe, "--user-data-dir=" + perfil, "--no-first-run", "--no-default-browser-check",
                                 "--disable-extensions", "--disable-background-networking", "--disable-sync",
                                 "--disable-background-mode", "--window-size=1440,940",
                                 "--app=" + _entrada(servidor, perfil)],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        servidor.atender()
        try:
            proc.wait(timeout=4)
        except subprocess.TimeoutExpired:
            pass


def main():
    if sys.platform == "linux" and (sys.argv[1:] == ["--desktop"] or sys.argv[1:2] == ["rotinas"]):
        from packages.platforms.linux051 import preparar as perfil_linux
        try:
            perfil_linux()
        except (ImportError, ValueError, RuntimeError, OSError):
            sys.exit("Confira o ambiente virtual, a pasta privada e o guia do Linux. Não execute como root.")
    if sys.argv[1:] == ["rascunho051"]:
        from packages.computer.aplicativo051 import filho
        sys.exit(filho())
    if sys.argv[1:2] == ["rotinas"]:
        from packages.orchestration.rotinas import main as rotinas
        sys.exit(rotinas(sys.argv[2:]))
    if sys.argv[1:2] == ["despacho"]:
        from packages.orchestration.despacho import main as despacho
        sys.exit(despacho(sys.argv[2:]))
    if sys.argv[1:2] == ["recuperacao"]:
        from packages.memory.recuperacao import main as recuperacao
        sys.exit(recuperacao(sys.argv[2:]))
    if sys.argv[1:2] == ["homologacao"]:
        from packages.enterprise.homologacao import main as homologacao
        sys.exit(homologacao(sys.argv[2:]))
    if sys.argv[1:2] == ["contas"]:
        from packages.providers.contas import main as contas
        sys.argv.pop(1)
        sys.exit(contas())
    if sys.argv[1:2] == ["custodia"]:
        from packages.security.custodia import main as custodia
        sys.exit(custodia(sys.argv[2:]))
    if sys.argv[1:2] == ["--atualizacao"]:
        from apps.desktop.atualizacao import main as atualizar
        sys.exit(atualizar(sys.argv[2:]))
    if sys.argv[1:2] == ["empresa"]:
        from packages.enterprise.empresa import main as empresa
        sys.argv.pop(1)
        sys.exit(empresa())
    if sys.argv[1:2] == ["servico"]:
        from packages.orchestration.servico import main as servico
        sys.argv.pop(1)
        sys.exit(servico())
    try:
        pasta = Path(sys.argv[0]).resolve().parent / "dados-estudio-18"
        if sys.argv[1:] == ["--desktop"]:
            from apps.desktop.atualizacao import sessao
            raiz = Path(os.environ["LOCALAPPDATA"]) / "WOLF" / "Desktop"
            raiz.mkdir(parents=True, exist_ok=True)
            pasta = raiz / "dados-estudio-18"
            with sessao(pasta):
                _iniciar(pasta, desktop=True)
        elif sys.argv[1:2] == ["--projetos"]:
            from packages.core.caminhos import caminho_local
            if len(sys.argv) != 3 or not Path(sys.argv[2]).is_absolute():
                raise ValueError()
            projetos = caminho_local(Path(sys.argv[2]))
            if projetos.is_relative_to(pasta) or pasta.is_relative_to(projetos):
                raise ValueError()
            iniciar(pasta, projetos=projetos)
        else:
            iniciar(pasta)
    except Exception:
        print("Não foi possível abrir o Estúdio. Confira a pasta local, o Python e o Edge ou Chrome.")
        sys.exit(1)


if __name__ == "__main__":
    main()
