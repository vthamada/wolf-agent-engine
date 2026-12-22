"""Análise estática de Python no Docker Desktop local, sem sessão ou dados compartilhados."""
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event, Lock
from time import monotonic
from uuid import UUID

from packages.core.caminhos import caminho_local


_CLI = "1aaf3dd59c24ff4c83d930bc51ecac8bf6f6f4e7a310573ee69d14ca3a7ef85c"
_IMAGEM = "sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604"
_PIPE = "npipe:////./pipe/dockerDesktopLinuxEngine"
# O interpretador recebe somente este programa fixo. O trecho nunca entra nos argumentos.
_ANALISE = """
import ast, json, os, signal, sys
signal.alarm(8)
if os.getuid() != 65534 or os.getgid() != 65534:
    sys.exit(1)
texto = sys.stdin.buffer.read(32769)
if not 0 < len(texto) <= 32768:
    sys.exit(1)
fonte = texto.decode("utf-8")
r = dict(valido=False, linhas=len(fonte.splitlines()), linha=0, coluna=0, funcoes=0, classes=0, imports=0)
try:
    arvore = ast.parse(fonte)
except SyntaxError as e:
    r.update(linha=max(0,e.lineno or 0), coluna=max(0,e.offset or 0))
else:
    r["valido"] = True
    for no in ast.walk(arvore):
        if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)):
            r["funcoes"] += 1
        elif isinstance(no, ast.ClassDef):
            r["classes"] += 1
        elif isinstance(no, (ast.Import, ast.ImportFrom)):
            r["imports"] += 1
print(json.dumps(r))
"""
_LIMITES = (
    "--pull=never", "--rm", "--interactive", "--network=none", "--read-only",
    "--user=65534:65534", "--cap-drop=ALL", "--security-opt=no-new-privileges=true",
    "--pids-limit=16", "--memory=128m", "--memory-swap=128m", "--cpus=0.5",
    "--ulimit=cpu=5:5", "--ulimit=nofile=64:64", "--ulimit=core=0:0", "--ipc=none",
    "--log-driver=none", "--entrypoint=/usr/local/bin/python3",
)


def _exigir(ok):
    if not ok:
        raise ValueError("Confira o agente, a autorização e o tamanho do trecho Python.")


def _linux():
    # A instalação nativa deve ser gerida pelo sistema. Nunca usar DOCKER_HOST,
    # PATH ou o contexto do usuário para escolher um daemon.
    _exigir(os.getuid() != 0 and os.geteuid() == os.getuid())
    _exigir(not Path("/.dockerenv").exists() and not Path("/run/.containerenv").exists())
    cli, canal = Path("/usr/bin/docker"), Path("/var/run/docker.sock")
    _exigir(cli.resolve(strict=True) == cli)
    destino = canal.resolve(strict=True)
    _exigir(destino in (canal, Path("/run/docker.sock")))
    for pasta in {*cli.parents, *destino.parents}:
        info = pasta.lstat()
        _exigir(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022)
    info = cli.lstat()
    _exigir(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o6022
            and os.access(cli, os.X_OK))
    info = canal.lstat()
    _exigir(stat.S_ISSOCK(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o007
            and os.access(canal, os.W_OK))
    return "/usr/bin/docker", "unix:///var/run/docker.sock"


def _cliente(pasta):
    if sys.platform == "linux":
        cli, host = _linux()
        env = dict(HOME=pasta, TMPDIR=pasta, DOCKER_CONFIG=pasta)
    else:
        _exigir(os.name == "nt")
        cli = caminho_local(Path(os.environ["ProgramFiles"]) / "Docker/Docker/resources/bin/docker.exe")
        _exigir(0 < cli.stat().st_size <= 256 * 1024 * 1024)
        with cli.open("rb") as arquivo:
            _exigir(file_digest(arquivo, "sha256").hexdigest() == _CLI)
        host = _PIPE
        env = dict.fromkeys(("HOME", "USERPROFILE", "TMP", "TEMP", "APPDATA", "LOCALAPPDATA"), pasta)
        env.update(SystemRoot=os.environ["SystemRoot"], DOCKER_CONFIG=pasta)
    return [str(cli), "--host", host], dict(cwd=pasta, env=env,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), stderr=subprocess.DEVNULL,
        stdout=subprocess.PIPE)


def _chamar(cli, opcoes, args, fim, *, codigo=None, parar=None):
    if parar is not None and parar.is_set():
        raise InterruptedError
    if monotonic() >= fim:
        raise TimeoutError
    with subprocess.Popen([*cli, *args], stdin=subprocess.PIPE if codigo else subprocess.DEVNULL,
                          **opcoes) as proc:
        try:
            while True:
                if parar is not None and parar.is_set():
                    raise InterruptedError
                restante = fim - monotonic()
                if restante <= 0:
                    raise TimeoutError
                try:
                    saida, _ = proc.communicate(codigo, timeout=min(.1, restante))
                    break
                except subprocess.TimeoutExpired:
                    codigo = None
            _exigir(not proc.returncode and len(saida) <= 2048)
            return saida.strip()
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()


def _resultado(saida):
    r = json.loads(saida)
    _exigir(type(r) is dict and r.keys() == {"valido", "linha", "coluna", "linhas", "funcoes", "classes", "imports"})
    _exigir(type(r["valido"]) is bool and all(type(n) is int and 0 <= n <= 32769
                                              for k, n in r.items() if k != "valido"))
    return r


def _descartar(cli, opcoes, marca, id_criado):
    # Mesmo quando o cliente perde o retorno de create, restringir a limpeza à etiqueta
    # aleatória desta chamada. O ID completo impede atingir um contêiner homônimo.
    fim = monotonic() + 5
    def listar():
        return _chamar(cli, opcoes, ["ps", "-aq", "--no-trunc", "--filter", "label=" + marca], fim)
    try:
        atual = listar()
        if atual:
            _exigir(re.fullmatch(rb"[a-f0-9]{64}", atual) and (not id_criado or atual == id_criado))
            try:
                _chamar(cli, opcoes, ["rm", "--force", atual.decode("ascii")], fim)
            except ValueError:
                pass  # --rm pode ter removido o ambiente neste intervalo
            return not listar()
        return bool(id_criado)
    except (ValueError, OSError, subprocess.SubprocessError):
        return False


def _analisar(codigo, parar):
    fim = monotonic() + 25
    marca = "wolf.analise=" + secrets.token_hex(24)
    with TemporaryDirectory(prefix="wolf-analise-", ignore_cleanup_errors=True) as pasta:
        cli, opcoes = _cliente(pasta)
        # A consulta local falha antes da criação se a imagem não estiver instalada.
        dados = _chamar(cli, opcoes, ["image", "inspect", _IMAGEM, "--format",
                        "{{.Os}} {{.Architecture}} {{json .Config.Volumes}}"], fim, parar=parar)
        _exigir(dados == b"linux amd64 null")
        if parar.is_set():
            raise InterruptedError
        identificador, resultado = b"", None
        try:
            criado = _chamar(cli, opcoes, ["create", *_LIMITES, "--label", marca, _IMAGEM,
                              "-I", "-B", "-S", "-c", _ANALISE], fim)
            _exigir(re.fullmatch(rb"[a-f0-9]{64}", criado))
            identificador = criado
            resposta = _chamar(cli, opcoes, ["start", "-ai", criado.decode("ascii")], fim,
                                codigo=codigo, parar=parar)
            resultado = _resultado(resposta)
        except (ValueError, OSError, subprocess.SubprocessError):
            pass
        if not _descartar(cli, opcoes, marca, identificador):
            return "incerto", None
        return ("concluido", resultado) if resultado else ("indisponivel", None)


def _painel(identificador=None, estado="ocioso", resultado=None):
    return dict(id=identificador, ativo=estado == "analisando", estado=estado,
                resultado=dict(resultado) if resultado else None)


class Ambientes:
    """Escopo de uma janela. O servidor revalida o agente antes de cada ação."""

    def __init__(self):
        self._trava = Lock()
        self._fechado = False
        self._pedidos = {}
        self._ultimos = {}
        self._ativos = {}

    def parar(self):
        with self._trava:
            for evento in self._ativos.values():
                evento.set()

    def fechar(self):
        with self._trava:
            self._fechado = True
            for evento in self._ativos.values():
                evento.set()
            self._pedidos.clear()
            self._ultimos.clear()

    def executar(self, dados, agente):
        if (type(agente) is not str or not re.fullmatch("[a-f0-9]{32}", agente)
                or type(dados) is not dict or dados.get("agente") != agente):
            raise PermissionError("Agente não autorizado.")
        acao = dados.get("acao")
        with self._trava:
            _exigir(not self._fechado)
            if acao == "estado":
                _exigir(dados.keys() == {"acao", "agente"})
                return _painel(*self._ultimos.get(agente, ()))
            chave = dados.get("id")
            _exigir(type(chave) is str and len(chave) == 36 and str(UUID(chave, version=4)) == chave)
            anterior = self._pedidos.get(chave)
            if anterior and anterior[0] != agente:
                raise PermissionError("Pedido de outro agente.")
            if acao == "cancelar":
                _exigir(dados.keys() == {"acao", "agente", "id"} and anterior)
                if chave in self._ativos:
                    self._ativos[chave].set()
                return _painel(chave, *anterior[2:])
            _exigir(acao == "analisar" and dados.keys() == {"acao", "agente", "id", "codigo", "confirmar"}
                    and dados["confirmar"] is True)
            fonte = dados["codigo"]
            _exigir(type(fonte) is str and 0 < len(fonte) <= 32768 and fonte.strip()
                    and "\x00" not in fonte and len(fonte.splitlines()) <= 4096)
            codigo = fonte.encode("utf-8")
            _exigir(len(codigo) <= 32768)
            soma = sha256(codigo).digest()
            if anterior:
                _exigir(anterior[1] == soma)
                return _painel(chave, *anterior[2:])
            _exigir(len(self._pedidos) < 128 and len(self._ativos) < 2
                    and self._ultimos.get(agente, (None, None))[1] not in ("analisando", "incerto"))
            self._ativos[chave] = parar = Event()
            self._ultimos[agente] = (chave, "analisando", None)
            self._pedidos[chave] = (agente, soma, "analisando", None)

        try:
            estado, resultado = _analisar(codigo, parar)
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            estado, resultado = "indisponivel", None

        with self._trava:
            self._ativos.pop(chave)
            if parar.is_set() and estado != "incerto":
                estado, resultado = "cancelado", None
            if not self._fechado:
                self._ultimos[agente] = (chave, estado, resultado)
                self._pedidos[chave] = (agente, soma, estado, resultado)
            return _painel(chave, estado, resultado)
