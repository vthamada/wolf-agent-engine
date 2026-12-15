"""Memória de trabalho e manifesto sintético de skills. A transação cabe ao chamador."""

from collections import Counter
from hashlib import sha256
import re
import sqlite3


QUALIDADES = ("known", "missing", "failed")
ESCOPO = "org = ? AND projeto = ?"
SKILL = ESCOPO + " AND nome = ? AND versao = ?"


def _id(valor):
    if type(valor) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,191}", valor):
        raise ValueError("identificador sintético inválido")
    return valor


def _numero(valor, minimo=0):
    if type(valor) is not int or not minimo <= valor < 2**63:
        raise ValueError("instante, prazo ou versão inválidos")
    return valor


def _hash(*partes):
    # O separador não faz parte dos identificadores admitidos.
    return sha256("\0".join(map(str, partes)).encode("ascii")).hexdigest()


class Politicas:
    def __init__(self, conn: sqlite3.Connection, scope: tuple[str, str]):
        if not isinstance(scope, tuple) or len(scope) != 2:
            raise ValueError("escopo inválido")
        self._scope = tuple(map(_id, scope))
        self._db = conn
        conn.execute("""CREATE TABLE IF NOT EXISTS memoria_trabalho (
            org TEXT NOT NULL, projeto TEXT NOT NULL, chave TEXT NOT NULL,
            evidencia TEXT, qualidade TEXT, registrada_em INTEGER, expira_em INTEGER,
            PRIMARY KEY (org, projeto, chave))""")
        conn.execute("""CREATE TABLE IF NOT EXISTS skill_proposta (
            org TEXT NOT NULL, projeto TEXT NOT NULL, nome TEXT NOT NULL, versao INTEGER NOT NULL,
            ferramenta TEXT NOT NULL CHECK (ferramenta IN ('', 'read_item')), resumo TEXT NOT NULL,
            PRIMARY KEY (org, projeto, nome, versao))""")
        conn.execute("""CREATE TABLE IF NOT EXISTS skill_decisao (
            sequencia INTEGER PRIMARY KEY, org TEXT NOT NULL, projeto TEXT NOT NULL,
            nome TEXT NOT NULL, versao INTEGER NOT NULL, resumo TEXT NOT NULL, acao TEXT NOT NULL)""")

    def lembrar(self, evidencia: str, qualidade: str, agora: int, ttl: int):
        if qualidade not in QUALIDADES:
            raise ValueError("qualidade inválida")
        expira = _numero(_numero(agora) + _numero(ttl, 1))
        chave = (*self._scope, _hash(*self._scope, _id(evidencia)))
        self._db.execute("""INSERT INTO memoria_trabalho VALUES (?, ?, ?, ?, ?, ?, ?)
                         ON CONFLICT(org, projeto, chave) DO NOTHING""",
                         (*chave, evidencia, qualidade, agora, expira))
        anterior, = self._db.execute(
            f"SELECT qualidade FROM memoria_trabalho WHERE {ESCOPO} AND chave = ?", chave
        ).fetchone()
        if anterior is not None and anterior != qualidade:
            raise ValueError("qualidade divergente para a mesma evidência")

    def memoria(self, agora: int) -> list[dict]:
        params = (*self._scope, _numero(agora))
        # A chave sem conteúdo impede que uma entrega repetida recrie memória expirada.
        self._db.execute(f"""UPDATE memoria_trabalho SET evidencia = NULL, qualidade = NULL,
                         registrada_em = NULL, expira_em = NULL WHERE {ESCOPO} AND expira_em <= ?""", params)
        rows = self._db.execute(f"""SELECT evidencia, qualidade, registrada_em, expira_em
                                FROM memoria_trabalho WHERE {ESCOPO} AND registrada_em <= ?
                                ORDER BY evidencia""", params)
        return [dict(evidencia=e, qualidade=q, registrada_em=r, expira_em=t) for e, q, r, t in rows]

    def resumo(self, agora: int) -> dict[str, int]:
        contagem = Counter(item["qualidade"] for item in self.memoria(agora))
        return {q: contagem[q] for q in QUALIDADES}

    def _chave(self, nome, versao):
        return (*self._scope, _id(nome), _numero(versao, 1))

    def _validar(self, chave):
        row = self._db.execute(f"SELECT ferramenta, resumo FROM skill_proposta WHERE {SKILL}", chave).fetchone()
        if row is None:
            raise ValueError("versão inexistente neste escopo")
        ferramenta, resumo = row
        if ferramenta not in ("", "read_item") or resumo != _hash("v1", *chave, ferramenta):
            raise PermissionError("manifesto alterado")
        return resumo

    def propor(self, nome: str, versao: int, ferramentas: tuple[str, ...]):
        chave = self._chave(nome, versao)
        if ferramentas not in ((), ("read_item",)):
            raise PermissionError("ferramentas fora da política")
        ferramenta = ferramentas[0] if ferramentas else ""
        resumo = _hash("v1", *chave, ferramenta)
        self._db.execute("""INSERT INTO skill_proposta VALUES (?, ?, ?, ?, ?, ?)
                         ON CONFLICT(org, projeto, nome, versao) DO NOTHING""", (*chave, ferramenta, resumo))
        if self._validar(chave) != resumo:
            raise ValueError("versão imutável")

    def aprovar(self, nome: str, versao: int, papel: str):
        self._decidir(nome, versao, papel, "aprovar")

    def reverter(self, nome: str, versao: int, papel: str):
        self._decidir(nome, versao, papel, "reverter")

    def _decidir(self, nome, versao, papel, acao):
        if papel != "supervisor":
            raise PermissionError("requer supervisor")
        chave = self._chave(nome, versao)
        resumo = self._validar(chave)
        anterior = self._db.execute(
            f"SELECT resumo FROM skill_decisao WHERE {SKILL} AND acao = 'aprovar'", chave
        ).fetchone()
        if anterior and anterior[0] != resumo:
            raise PermissionError("versão diverge da aprovação")
        if acao == "aprovar" and anterior:
            return  # Repetir uma aprovação antiga não desfaz uma reversão posterior.
        if acao == "reverter":
            if not anterior:
                raise PermissionError("versão sem aprovação anterior")
            if self._ultima(nome)[0] == versao:
                return
        self._db.execute("""INSERT INTO skill_decisao (org, projeto, nome, versao, resumo, acao)
                         VALUES (?, ?, ?, ?, ?, ?)""", (*chave, resumo, acao))

    def _ultima(self, nome):
        return self._db.execute(f"""SELECT versao, resumo FROM skill_decisao WHERE {ESCOPO} AND nome = ?
                                ORDER BY sequencia DESC LIMIT 1""", (*self._scope, _id(nome))).fetchone()

    def ativa(self, nome: str) -> int | None:
        row = self._ultima(nome)
        if row is None:
            return None
        versao, resumo = row
        if self._validar(self._chave(nome, versao)) != resumo:
            raise PermissionError("versão diverge da aprovação")
        return versao
