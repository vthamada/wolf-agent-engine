"""Registro do provedor sintético, com commit independente do banco da missão."""

from contextlib import closing
from hashlib import sha256
import json
import sqlite3


def serializar(escopo, reserva, retorno):
    return json.dumps([1, escopo, reserva, retorno], sort_keys=True, separators=(",", ":"))


def resumo(dados):
    return sha256(dados.encode("utf-8")).hexdigest()


class Recibos:
    def __init__(self, caminho, escopo):
        self.caminho = caminho
        self.escopo = escopo

    def entregar(self, reserva, emitir, ancorar):
        """A chave é exclusiva. Nem uma entrega repetida pode disparar o modelo outra vez."""
        with closing(sqlite3.connect(self.caminho)) as db, db:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("CREATE TABLE IF NOT EXISTS recibos (id TEXT PRIMARY KEY, dados TEXT NOT NULL)")
            db.execute("BEGIN IMMEDIATE")
            chave = reserva["id"]
            if db.execute("SELECT 1 FROM recibos WHERE id=?", (chave,)).fetchone():
                raise PermissionError("reserva já entregue")
            retorno = emitir()
            dados = serializar(self.escopo, reserva, retorno)
            # O fluxo guarda apenas a impressão do recibo. Ela não confirma a entrega.
            ancorar(resumo(dados))
            db.execute("INSERT INTO recibos VALUES (?, ?)", (chave, dados))
        return retorno

    def consultar(self, escopo, reserva, esperado, papel):
        """Só lê o recibo da missão já autorizada. A ausência não comprova consumo zero."""
        if papel != "supervisor" or escopo != self.escopo:
            raise PermissionError("consulta de recibo fora do escopo")
        if not self.caminho.exists() or not reserva:
            return "ausente", None
        try:
            uri = self.caminho.resolve().as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True)) as db:
                linhas = db.execute("SELECT dados FROM recibos WHERE id=?", (reserva["id"],)).fetchmany(2)
            if not linhas:
                return "ausente", None
            if len(linhas) != 1:
                return "invalido", None
            dados = linhas[0][0]
            if type(dados) is not str or resumo(dados) != esperado:
                return "invalido", None
            retorno = json.loads(dados)[3]
            if serializar(escopo, reserva, retorno) != dados:
                return "invalido", None
        except (sqlite3.DatabaseError, ValueError, TypeError, IndexError, KeyError):
            return "invalido", None
        return "confirmado", retorno
