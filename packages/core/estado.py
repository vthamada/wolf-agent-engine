"""Conexão e exclusão entre processos que compartilham o estado do Desktop."""
from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3

from packages.core.caminhos import caminho_local


def exigir_copia_em_memoria(db):
    """Aceita a base principal e o schema temporário criado por quick_check."""
    bancos = [tuple(linha) for linha in db.execute("PRAGMA database_list")]
    if (db.execute("PRAGMA temp_store").fetchone()[0] != 2 or
            bancos not in ([(0, "main", "")], [(0, "main", ""), (1, "temp", "")])):
        raise ValueError("A transferência exige uma cópia em memória sem anexos.")


def conectar_estado(arquivo: Path) -> sqlite3.Connection:
    """O chamador fecha a conexão. Valida também os arquivos auxiliares."""
    for sufixo in ("-journal", "-shm", "-wal"):
        caminho_local(arquivo.with_name(arquivo.name + sufixo))
    db = sqlite3.connect(caminho_local(arquivo), isolation_level=None, timeout=3)
    db.execute("PRAGMA trusted_schema=OFF")
    return db


@contextmanager
def trava_rotinas(raiz: Path, *, espera: int = 0):
    """Indica a posse da trava até sair do bloco. Espera em milissegundos."""
    if type(espera) is not int or not 0 <= espera <= 2147483647:
        raise ValueError("Espera inválida para a trava de rotinas.")
    # A posse pertence ao processo, inclusive durante uma visita lenta. A queda a libera.
    with closing(conectar_estado(raiz / "WOLF-rotinas-lock.sqlite")) as db:
        db.execute(f"PRAGMA busy_timeout={espera}")
        try:
            db.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as erro:
            if erro.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                raise
            yield False
        else:
            yield True
