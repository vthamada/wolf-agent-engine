"""Um turno ACP em contêiner efêmero. Não prepara dependências nem aceita comandos externos."""

from hashlib import sha256
import json
from math import ceil, isfinite
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from threading import Event, Timer
from time import monotonic

from extensions.local.analistas import validar
from packages.core.execucao import CanalPreparavel, RespostaOmitida, TurnoInterrompido
from ensaios.hermes_acp import cliente, prova


_SERVIDOR = "f82647916d55f86e1a88c2249a1a068e7369bed4d053116f54b6d5677b0798d9"
_ANALISTAS = "8f3a0d04f715b4c30b4e06f8f3dc17d73bdb42de2c0672156ff7a31977d8b7cf"
_SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_CONTAGENS = dict(agentes=1, turnos=1, modelos=1, ferramentas=0, cancelamentos=0,
                  rede=0, processos=0, bancos=0, vinculos=1)


def docker(pasta):
    """Somente daemon Linux local. O diretório privado é descartado pelo chamador."""
    destino = Path(pasta).resolve(strict=True)
    if not destino.is_dir():
        raise ValueError("Pasta temporária inválida.")
    executavel = shutil.which("docker.exe" if os.name == "nt" else "docker")
    if not executavel or not Path(executavel).is_absolute():
        raise RuntimeError("O cliente local do Docker não está disponível.")
    env = dict.fromkeys(("HOME", "APPDATA", "LOCALAPPDATA", "USERPROFILE", "TMP", "TEMP", "TMPDIR"), str(destino))
    env["DOCKER_CONFIG"] = str(destino / "config")
    if os.name == "nt":
        env["SystemRoot"] = os.environ["SystemRoot"]
        host = "npipe:////./pipe/dockerDesktopLinuxEngine"
    else:
        host = "unix:///var/run/docker.sock"
    return [executavel, "--host", host], env


def _restante(fim):
    restante = fim - monotonic()
    if restante <= 0:
        raise TimeoutError("Prazo esgotado antes de enviar o turno.")
    return restante


def _conferir_volume(runtime, comando, env, fim):
    try:
        r = subprocess.run([*comando, "volume", "inspect", "--format", '{{index .Labels "wolf.study"}}', runtime],
                           env=env, creationflags=_SEM_JANELA, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=min(10, _restante(fim)))
    except (OSError, subprocess.SubprocessError):
        raise RuntimeError("Falha na conferência do ambiente descartável.") from None
    if r.returncode or r.stdout not in (b"001\n", b"001\r\n"):
        raise ValueError("O volume não pertence ao estudo 001.")


def _montar(raiz):
    # Copiar só os dois módulos fixados, sem compartilhar o diretório que os contém.
    argumentos = []
    for origem, hash_esperado in ((prova.AQUI / "servidor.py", _SERVIDOR),
                                  (prova.RAIZ / "extensions/local/analistas.py", _ANALISTAS)):
        dados = origem.read_bytes().replace(b"\r\n", b"\n")
        if sha256(dados).hexdigest() != hash_esperado:
            raise ValueError("O programa isolado diverge da revisão conferida.")
        arquivo = raiz / origem.name
        with arquivo.open("xb") as f:
            f.write(dados)
        argumentos.extend(prova.mount(arquivo, "/prova/" + origem.name))
    return argumentos


def _auditoria(canal):
    bruto = canal.read(1025)
    if len(bruto) > 1024 or not bruto.endswith(b"\n") or bruto.count(b"\n") != 1:
        raise ValueError("Relatório de execução fora do limite.")
    dados = cliente._ler(bruto.decode("ascii"))
    if (not all(type(v) is int for v in dados.values()) or dados.pop("kib", 0) <= 0
            or dados != _CONTAGENS):
        raise ValueError("Contagens de execução divergentes.")


class _Canal:
    """A partir da primeira tentativa de escrever o prompt, um prazo pode encobrir uma entrega."""

    def __init__(self, filho, fim, antes_de_enviar=None):
        self.filho = filho
        self.fim = fim
        self.enviado = False
        self.antes_de_enviar = antes_de_enviar

    def write(self, linha):
        if monotonic() >= self.fim:
            raise _Expirado()
        metodo = json.loads(linha)["method"]
        if metodo == "session/new" and self.antes_de_enviar is not None:
            self.antes_de_enviar.fase = "sessao"
        if metodo == "session/prompt":
            if self.enviado:
                raise TurnoInterrompido()
            if self.antes_de_enviar is not None:
                self.antes_de_enviar()
            if monotonic() >= self.fim or self.filho.poll() is not None:
                raise TurnoInterrompido()
            self.enviado = True
        return self.filho.stdin.write(linha)

    def flush(self):
        self.filho.stdin.flush()

    def readline(self, tamanho):
        linha = self.filho.stdout.readline(tamanho)
        if not linha:
            raise TurnoInterrompido()
        return linha


class _Expirado(RuntimeError):
    pass


def _parar(comando, env, cid):
    # Somente o ID completo gerado pelo cliente Docker no diretório privado deste turno.
    if cid.is_file() and not cid.is_symlink() and cid.stat().st_size <= 66:
        identificador = cid.read_bytes().strip()
        if re.fullmatch(rb"[a-f0-9]{64}", identificador):
            subprocess.run([*comando, "kill", identificador.decode("ascii")],
                           env=env, creationflags=_SEM_JANELA, stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)


def _turno(filho, canal, etapa, modelo, linhas, consulta):
    resultado, _ = cliente.executar(canal, canal, "/tmp/agente", etapa, modelo, linhas, consulta=consulta)
    filho.stdin.close()
    if filho.stdout.read(1) or filho.wait() != 0:
        raise TurnoInterrompido()
    _auditoria(filho.stderr)
    return resultado


def _rodar(runtime, etapa, modelo, linhas, fim, consulta, raiz, antes_de_enviar):
    comando, env = docker(raiz)
    _conferir_volume(runtime, comando, env, fim)
    cid = raiz / "identificador"
    args = [*comando, *prova.OPCOES[1:], "--cidfile", str(cid),
            "--tmpfs", "/tmp:rw,noexec,nosuid,mode=1777,size=128m",
            "--mount", f"type=volume,source={runtime},target=/runtime,readonly", *_montar(raiz),
            prova.IMAGE, "timeout", "-k", "2", str(ceil(_restante(fim))), "python", "-I", "-B", "-S",
            "/prova/servidor.py", "valido"]
    if antes_de_enviar is not None:
        antes_de_enviar.fase = "inicio"
    with subprocess.Popen(args, env=env, creationflags=_SEM_JANELA, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as filho:
        canal = _Canal(filho, fim, antes_de_enviar)
        expirou = Event()

        def parar():
            if filho.poll() is None:
                expirou.set()
                filho.kill()

        vigia = Timer(max(0, fim - monotonic()), parar)
        vigia.start()
        try:
            try:
                resultado = _turno(filho, canal, etapa, modelo, linhas, consulta)
            except cliente.RespostasOmitidas:
                raise RespostaOmitida() from None
            except cliente.TurnoIncompleto:
                raise TurnoInterrompido() from None
            except (ValueError, OSError, TurnoInterrompido, _Expirado) as erro:
                if expirou.is_set() or isinstance(erro, _Expirado):
                    if not canal.enviado:
                        raise TimeoutError("Prazo esgotado antes de enviar o turno.") from None
                    raise TurnoInterrompido() from None
                if isinstance(erro, OSError) and canal.enviado:
                    raise TurnoInterrompido() from None
                raise
            if expirou.is_set() or monotonic() >= fim:
                raise TurnoInterrompido()
            return resultado
        finally:
            vigia.cancel()
            vigia.join()
            if expirou.is_set() or filho.poll() is None:
                if filho.poll() is None:
                    filho.kill()
                _parar(comando, env, cid)


def criar(runtime):
    """Autoriza somente um volume já preparado pelo ensaio ACP. Reconfere antes de cada turno."""
    if type(runtime) is not str or not re.fullmatch("wolf-estudo-001-[0-9a-f]{32}", runtime):
        raise ValueError("Nome de volume incompatível com o ensaio.")
    with TemporaryDirectory(prefix="wolf-verifica-") as tmp:
        _conferir_volume(runtime, *docker(tmp), monotonic() + 10)

    def transportar(etapa, modelo, linhas, fim, *, consulta=None, antes_de_enviar=None):
        if (consulta is None or type(fim) not in (int, float) or fim > monotonic() + 300
                or (type(fim) is float and not isfinite(fim))):
            raise ValueError("O Hermes isolado requer base histórica e prazo válido.")
        _restante(fim)
        validar(etapa, modelo, linhas, consulta=consulta)
        dados = cliente._json(dict(versao=2, pedido="0" * 32, etapa=etapa, modelo=modelo,
                                   linhas=linhas, consulta=consulta))
        if len(dados) >= cliente._PEDIDO:
            raise ValueError("Pedido acima do limite do Hermes isolado.")
        lote = json.loads(dados)
        validar(etapa, modelo, lote["linhas"], consulta=lote["consulta"])
        try:
            with TemporaryDirectory(prefix="wolf-ponte-") as tmp:
                return _rodar(runtime, etapa, modelo, lote["linhas"], fim, lote["consulta"], Path(tmp),
                              antes_de_enviar)
        except (RespostaOmitida, TurnoInterrompido, TimeoutError):
            raise
        except (ValueError, RuntimeError, OSError, subprocess.SubprocessError, RecursionError):
            raise RuntimeError("O Hermes isolado não confirmou um parecer válido.") from None

    return CanalPreparavel(transportar)
