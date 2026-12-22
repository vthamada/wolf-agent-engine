"""Roteiro finito em navegador temporário. O usuário entra diretamente no site."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
from tempfile import TemporaryDirectory
from threading import RLock, Thread
from time import monotonic, sleep
from secrets import token_hex

from packages.platforms.windows import isolar_processo
from packages.browser.sessao051 import _Proxy, _comando, _exigir, _agente, validar_url

PACOTE = "playwright-core-1.66.0.tgz"
SOMA = "VjAtmvoI0E5oNYeas7l4sVNybr2Q0fW67YLQGdXQgYvG4YV2DivtSDRaKnVuJuRYhqE6lBs/Mbq7B0FELupSjA=="
_NODE = Path("C:/Program Files/nodejs/node.exe")
_FINAL = {"encontrado", "ausente", "alvo", "bloqueado", "login", "limite", "interrompido", "incerto"}


def _arquivo():
    if hasattr(__loader__, "archive"):
        return Path(__loader__.archive).parent / PACOTE
    return Path(__file__).resolve().parents[2] / ".private" / PACOTE


def pacote(arquivo):
    _exigir(arquivo.stat().st_size < 8_000_000)
    dados = arquivo.read_bytes()
    _exigir(base64.b64encode(hashlib.sha512(dados).digest()).decode() == SOMA)
    return dados


def _preparar(pasta):
    with tarfile.open(fileobj=io.BytesIO(pacote(_arquivo())), mode="r:gz") as t:
        for item in t:
            _exigir(item.isfile() and item.name.startswith("package/"))
            t.extract(item, pasta, filter="data")
    nome = "roteiro052.cjs"
    dados = (__loader__.get_data("packages/browser/" + nome) if hasattr(__loader__, "archive")
             else Path(__file__).with_name(nome).read_bytes())
    (pasta / nome).write_bytes(dados)


def _config(exe, pasta, porta, url):
    flags = [a for a in _comando(exe, pasta, porta, url)[1:]
             if not a.startswith(("--user-data-dir=", "--app=", "--proxy-server=", "--proxy-bypass-list="))]
    env = dict.fromkeys(("HOME", "TEMP", "TMP"), str(pasta))
    for nome in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData", "ProgramW6432",
                 "WINDIR", "SystemDrive", "ComSpec", "USERPROFILE", "LOCALAPPDATA", "APPDATA"):
        if nome in os.environ:
            env[nome] = os.environ[nome]
    return dict(exe=str(exe), flags=flags, proxy="http://127.0.0.1:" + str(porta), url=url), env


def _validar(d):
    _exigir(set(d) == {"acao", "confirmar", "sessao", "caminhos", "titulo"} and d["confirmar"] is True)
    passos = d["caminhos"]
    _exigir(type(passos) is list and 1 <= len(passos) <= 4)
    for p in passos:
        _exigir(type(p) is str and len(p) <= 180 and re.fullmatch(r"/[a-zA-Z0-9_-]+(?:/[a-zA-Z0-9_-]+)*/?", p))
        _exigir(not re.search(r"(?i)(?:logout|signout|sair|excluir|delete|comprar|checkout|confirmar|remover)", p))
    _exigir(len(set(passos)) == len(passos))
    t = d["titulo"]
    _exigir(type(t) is str and t.isprintable() and t.strip() == t and 1 <= len(t) <= 100)


class _Roteiro:
    def __init__(self, url):
        self.sessao = token_hex(16)
        self.origem = url.split("/", 3)[2]
        self.estado = "abrindo"
        self.passos = self.total = 0
        self.fim = monotonic() + 600
        self.proc = self.job = self.proxy = self.tmp = None

    def painel(self):
        return dict(estado=self.estado, sessao=self.sessao, origem=self.origem,
                    passos=self.passos, total=self.total)

    def enviar(self, d):
        self.proc.stdin.write(json.dumps(d).encode() + b"\n")
        self.proc.stdin.flush()

    def iniciar(self, exe, url):
        self.proxy = _Proxy(self.origem, self.fim)
        Thread(target=self.proxy.serve_forever, args=(.05,), daemon=True).start()
        self.tmp = TemporaryDirectory(prefix="wolf-leitura-", ignore_cleanup_errors=True)
        pasta = Path(self.tmp.name)
        _preparar(pasta)
        cfg, env = _config(exe, pasta, self.proxy.server_address[1], url)
        self.proc = subprocess.Popen([str(_NODE), "roteiro052.cjs"], cwd=pasta, env=env,
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        self.job = isolar_processo(self.proc)
        self.enviar(cfg)

    def cortar(self):
        if self.proxy:
            self.proxy.parada.set()
        if self.job:
            self.job()
            self.job = None
        elif self.proc and self.proc.poll() is None:
            self.proc.kill()

    def limpar(self):
        self.cortar()
        if self.proc:
            self.proc.wait(timeout=4)
            self.proc.stdin.close()
            self.proc.stdout.close()
        if self.proxy:
            self.proxy.shutdown()
            self.proxy.server_close()
        if self.tmp:
            for _ in range(60):
                try:
                    self.tmp.cleanup()
                except OSError:
                    pass
                if not Path(self.tmp.name).exists():
                    return
                sleep(.1)
            raise OSError()


class Roteiros:
    def __init__(self, exe):
        self.exe = exe
        self.trava = RLock()
        self.janelas = {}
        self.fechado = False

    def _vigiar(self, j):
        while True:
            with self.trava:
                if j.estado in _FINAL:
                    return
                if monotonic() >= j.fim:
                    self._parar(j)
                    return
            sleep(.1)

    def _ler(self, j):
        try:
            while linha := j.proc.stdout.readline(32):
                valor = linha.strip().decode("ascii")
                with self.trava:
                    if j.estado in _FINAL:
                        break
                    if valor == "manual" and j.estado == "abrindo":
                        j.estado = valor
                    elif valor == "passo" and j.estado == "executando" and j.passos < j.total:
                        j.passos += 1
                    elif valor in _FINAL:
                        _exigir(valor not in ("encontrado", "ausente") or j.total == j.passos > 0)
                        j.estado = valor
                        break
                    else:
                        break
        finally:
            with self.trava:
                if j.estado not in _FINAL:
                    j.estado = "incerto"
                j.cortar()
            try:
                j.limpar()
            except (OSError, subprocess.SubprocessError):
                with self.trava:
                    j.estado = "incerto"

    def executar(self, d, agente):
        chave = _agente(agente)
        with self.trava:
            _exigir(not self.fechado and type(d) is dict)
            j = self.janelas.get(chave)
            if d == {"acao": "estado"}:
                if j:
                    return j.painel()
                return {"estado": "fechado" if _NODE.is_file() and _arquivo().is_file() else "indisponivel"}
            if d.get("acao") == "abrir":
                _exigir(j is None and len(self.janelas) < 4 and d.get("confirmar") is True
                        and set(d) == {"acao", "confirmar", "url"})
                url = validar_url(d["url"])
                j = _Roteiro(url)
                try:
                    j.iniciar(self.exe, url)
                except Exception:
                    j.limpar()
                    raise ValueError() from None
                self.janelas[chave] = j
                j.leitor = Thread(target=self._ler, args=(j,), daemon=False)
                j.leitor.start()
                Thread(target=self._vigiar, args=(j,), daemon=True).start()
            elif j and d == dict(acao="encerrar", sessao=j.sessao):
                self._parar(j)
                del self.janelas[chave]
            else:
                _exigir(j and d.get("acao") == "consultar" and d.get("sessao") == j.sessao
                        and j.estado == "manual" and monotonic() < j.fim)
                _validar(d)
                j.total = len(d["caminhos"])
                j.estado = "executando"
                j.fim = min(j.fim, monotonic() + 55)
                try:
                    j.enviar(dict(caminhos=d["caminhos"], titulo=d["titulo"]))
                except OSError:
                    self._parar(j)
            return j.painel()

    def _parar(self, j):
        if j.estado not in _FINAL:
            j.estado = "incerto" if j.estado == "executando" else "interrompido"
            j.cortar()

    def parar(self):
        with self.trava:
            for j in self.janelas.values():
                self._parar(j)

    def fechar(self):
        with self.trava:
            self.fechado = True
            self.parar()
            ativos = list(self.janelas.values())
        for j in ativos:
            j.leitor.join(7)
