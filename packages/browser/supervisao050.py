"""Supervisão local de um processo filho, sem cadastro de serviços ou credenciais."""
from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
from threading import Event, Thread
from time import monotonic

from packages.core.estado import conectar_estado, trava_rotinas


_ARQUIVO = "WOLF-supervisao-lock.sqlite"
_ESPERAS = (1, 2, 4)


@contextmanager
def _posse(servico):
    # O instalador também precisa desta trava nos intervalos entre processos.
    with closing(conectar_estado(servico.raiz / _ARQUIVO)) as db:
        db.execute("PRAGMA busy_timeout=250")
        try:
            db.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as erro:
            if erro.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                raise
            yield False
        else:
            yield True


def supervisionando(servico):
    """Sinal local de ocupação, sem iniciar uma rotina ou tomar a posse do supervisor."""
    arquivo = servico.raiz / _ARQUIVO
    if not arquivo.exists():
        return False
    with closing(conectar_estado(arquivo)) as db:
        db.execute("PRAGMA busy_timeout=0")
        try:
            db.execute("SELECT count(*) FROM sqlite_schema").fetchone()
        except sqlite3.OperationalError as erro:
            if erro.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                raise
            return True
    return False


def _pendente(servico):
    # Nenhuma conclusão se baseia somente no código de saída ou em um PID.
    if not servico.arquivo.exists():
        return False
    with trava_rotinas(servico.raiz, espera=1500) as livre:
        if not livre:
            return False
        with servico._banco() as db:
            servico._recuperar(db)
            return bool(servico._ativas(db))


def _filho():
    entrada = Path(__file__).resolve().parents[2]
    if not entrada.is_file():
        entrada /= "estudio.py"
    return subprocess.Popen(
        [sys.executable, "-I", "-B", *([] if sys.platform == "linux" else ["-S"]), str(entrada), "rotinas", "executar", "--supervisionado"],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


# Uma leitura tem prazo de 25 s e uma geração, de até 180 s. Cada etapa
# sinaliza pelo pipe privado, inclusive quando a agenda só aguarda o horário.
_SEM_PROGRESSO = 240


def _aguardar(filho):
    if filho.stdout is None:
        filho.wait()
        return
    progresso = Event()

    def ler():
        try:
            while filho.stdout.read(1) == b".":
                progresso.set()
        except (OSError, ValueError):
            pass

    leitor = Thread(target=ler, daemon=True)
    leitor.start()
    prazo = monotonic() + _SEM_PROGRESSO
    while filho.poll() is None:
        if progresso.is_set():
            progresso.clear()
            prazo = monotonic() + _SEM_PROGRESSO
        restante = prazo - monotonic()
        if restante <= 0:
            # Apenas o filho desta invocação. Uma reserva em voo permanece incerta.
            filho.terminate()
            filho.wait()
            break
        try:
            filho.wait(timeout=min(3, restante))
        except subprocess.TimeoutExpired:
            continue
    leitor.join(timeout=1)


def supervisionar(servico):
    """Retorna 1 se a fila ainda exigir trabalho após três tentativas de recuperação."""
    if not servico.arquivo.exists():
        return 0
    with _posse(servico) as livre:
        if not livre or not _pendente(servico):
            return 0
        for espera in (0, *_ESPERAS):
            if espera:
                time.sleep(espera)
                if not _pendente(servico):
                    return 0
            try:
                filho = _filho()
            except OSError:
                # Falha ao criar o processo também consome uma tentativa.
                continue
            with filho:
                _aguardar(filho)
            # O filho pode sair com zero e uma nova rotina chegar enquanto ele sai.
            # Após queda, a recuperação normal da fila isola ocorrências incertas.
            if not _pendente(servico):
                return 0
        return int(_pendente(servico))
