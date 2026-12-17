"""Posse local de um par de relatórios durante o turno de uma equipe publicada."""

from contextlib import contextmanager
from hashlib import sha256
import re
import sqlite3

from wolf_engine import WorkerBusy, exclusive_worker


_PADRAO = re.compile(r"turno-[0-9a-f]{64}\.runner\.sqlite")


def _arquivo(pasta, anterior, atual):
    # Os códigos não contêm separadores. A pasta já identifica organização e projeto.
    chave = sha256((anterior + "/" + atual).encode("ascii")).hexdigest()
    arquivo = pasta / ("turno-" + chave + ".runner.sqlite")
    if arquivo.is_symlink() or (arquivo.exists() and (not arquivo.is_file() or arquivo.stat().st_nlink != 1)):
        raise ValueError("Arquivo de controle da revisão inválido.")
    return arquivo


def _trava(arquivo):
    return exclusive_worker(arquivo.with_name(arquivo.name.removesuffix(".runner.sqlite")))


def ocupado(pasta, anterior, atual):
    """Consultar sob controle do projeto. A existência do arquivo não determina a posse."""
    arquivo = _arquivo(pasta, anterior, atual)
    if not arquivo.exists():
        return False
    try:
        with _trava(arquivo):
            return False
    except WorkerBusy:
        return True


def projetar(pasta, s):
    if not s or s["estado"] not in ("incerta", "pronta") or "equipe" not in s:
        return s
    try:
        ativo = ocupado(pasta, s["anterior"], s["atual"])
    except ValueError:
        # A leitura de uma rodada sem reserva continua disponível. Toda mutação
        # verifica a trava separadamente e recusa um arquivo inválido.
        if s["estado"] == "pronta":
            return s
        raise
    if not ativo:
        return s
    if s["estado"] == "pronta":
        s["estado"] = "preparando"
        if "etapas" in s:
            etapa = next(k for k, v in s["etapas"].items() if v == "pronta")
            s["etapas"][etapa] = "preparando"
            s["alternativa_disponivel"] = None
    else:
        # A reserva é durável. A informação de que o responsável está vivo é transitória.
        s["estado"] = "executando"
        if "etapas" in s:
            s["etapas"][s["tentativas"][-1]["etapa"]] = "executando"
    return s


def controles_inativos(arquivos):
    """Sondar antes de listar os dados. Um turno vivo pode ter um journal temporário."""
    controles = set()
    for arquivo in arquivos:
        if _PADRAO.fullmatch(arquivo.name):
            if not arquivo.is_file():
                raise ValueError("Arquivo de controle da revisão inválido.")
            with _trava(arquivo):
                controles.add(arquivo)
    return controles


def conferir_historico(db, versao):
    # O formato 17/18 só nasce no mesmo commit da primeira reserva de uma equipe.
    if versao >= 17 and (
        not db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='analises'").fetchone()
        or not db.execute("SELECT 1 FROM analises LIMIT 1").fetchone()
    ):
        raise ValueError("Histórico de revisões ausente. Restaure uma cópia íntegra.")


class Indice(sqlite3.Connection):
    """A conexão de controle é independente da conexão que guarda os dados."""

    controle: sqlite3.Connection
    # Configurados apenas no índice protegido, durante o comando correspondente.
    auditar_decisao = None
    auditar_revisao = None

    def _retomar_controle(self):
        # Quem possui o par pode esperar o controle geral. A ordem inversa nunca espera.
        self.controle.execute("PRAGMA busy_timeout=10000")
        try:
            self.controle.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as erro:
            if erro.sqlite_errorcode in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                raise WorkerBusy("Projeto ocupado. Confira a rodada antes de continuar.") from None
            raise

    @contextmanager
    def _intervir(self):
        """Retoma a trava geral só para conferir os acessos e confirmar a reserva."""
        self._retomar_controle()
        try:
            yield
        finally:
            self.controle.rollback()

    @contextmanager
    def turno(self, pasta, anterior, atual):
        if self.in_transaction or not self.controle.in_transaction:
            raise RuntimeError("O turno exige o controle do projeto e o índice livre.")
        with _trava(_arquivo(pasta, anterior, atual)):
            self.controle.rollback()
            try:
                yield self._intervir
            finally:
                self._retomar_controle()
