"""Execução local retomável de uma projeção imutável, com falhas opcionais de teste."""

from contextlib import closing, contextmanager
from dataclasses import dataclass
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import sqlite3


SCOPE = "project = ? AND task = ? AND snapshot = ?"
SCHEMA = """
CREATE TABLE job (
    project TEXT NOT NULL, task TEXT NOT NULL, snapshot TEXT NOT NULL, digest TEXT NOT NULL,
    PRIMARY KEY (project, task, snapshot)
);
CREATE TABLE result (
    project TEXT NOT NULL, task TEXT NOT NULL, snapshot TEXT NOT NULL, item TEXT NOT NULL,
    quality TEXT NOT NULL CHECK (quality IN ('known', 'missing', 'failed')), value,
    CHECK ((quality = 'known') = (value IS NOT NULL)),
    PRIMARY KEY (project, task, snapshot, item),
    FOREIGN KEY (project, task, snapshot) REFERENCES job (project, task, snapshot)
);
CREATE TABLE attempt (
    project TEXT NOT NULL, task TEXT NOT NULL, snapshot TEXT NOT NULL, item TEXT NOT NULL,
    number INTEGER NOT NULL CHECK (number > 0), started_at INTEGER NOT NULL,
    outcome TEXT NOT NULL CHECK (outcome IN ('reserved', 'rate_limited', 'known', 'missing')),
    retry_at INTEGER,
    PRIMARY KEY (project, task, snapshot, item, number),
    FOREIGN KEY (project, task, snapshot) REFERENCES job (project, task, snapshot)
);
PRAGMA user_version = 1;
"""


class WorkerBusy(RuntimeError):
    """Outro executor está usando o mesmo estado."""


@dataclass(frozen=True)
class Fault:
    item: str
    retry_seconds: int
    only_attempt: int | None = None


@dataclass(frozen=True)
class Job:
    scope: tuple[str, str, str]
    items: tuple[tuple[str, int | float | None], ...]
    limit: int = 3
    recovery_seconds: int | None = None
    fault: Fault | None = None

    @classmethod
    def from_source(cls, source, fault=None, *, recovery_seconds=None):
        scope = tuple(source[field] for field in ("project_id", "task_id", "snapshot_id"))
        items = tuple((row["id"], row["value"]) for row in source["items"])
        if any(not isinstance(value, str) or not value.strip() for value in scope):
            raise ValueError("identidade de tarefa inválida")
        if not items or any(not isinstance(item, str) or not item.strip() for item, _ in items):
            raise ValueError("identificadores de item inválidos")
        if len({item for item, _ in items}) != len(items):
            raise ValueError("identificador de item repetido")
        for _, value in items:
            integer = type(value) is int and -(1 << 63) <= value < (1 << 63)
            decimal = type(value) is float and isfinite(value)
            if value is not None and not (integer or decimal):
                raise ValueError("o valor precisa caber em um número SQLite ou ser nulo")
        if recovery_seconds is not None and (type(recovery_seconds) is not int or recovery_seconds < 0):
            raise ValueError("espera de recuperação inválida")
        if fault is None:
            return cls(scope, items, recovery_seconds=recovery_seconds)
        limit = fault["max_attempts_per_item"]
        delay = fault["retry_after_seconds"]
        only_attempt = fault.get("attempt")
        if (fault["http_status"] != 429 or fault["project_id"] != scope[0] or fault["item_id"] not in dict(items)
                or type(limit) is not int or limit < 1 or type(delay) is not int or delay < 1
                or (only_attempt is not None and (type(only_attempt) is not int or not 1 <= only_attempt <= limit))):
            raise ValueError("falha sintética inválida")
        if recovery_seconds is not None and recovery_seconds < delay:
            raise ValueError("a espera de recuperação precisa cobrir o prazo da fonte sintética")
        return cls(scope, items, limit, recovery_seconds, Fault(fault["item_id"], delay, only_attempt))

    def digest(self):
        fault = None if self.fault is None else [self.fault.item, self.fault.retry_seconds, self.fault.only_attempt]
        data = [self.items, self.limit, self.recovery_seconds, fault]
        return sha256(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


class LocalConnector:
    """Lê somente o conjunto autorizado na importação. Não reabre o arquivo de origem."""

    def __init__(self, job, audit=None):
        self.scope = job.scope
        self.audit = audit
        self.project = job.scope[0]
        self.values = dict(job.items)

    def record(self, item, attempt, now, operation, outcome):
        if self.audit is not None:
            project, task, snapshot_id = self.scope
            self.audit({"project": project, "task": task, "snapshot": snapshot_id,
                        "item": item if item in self.values else None, "attempt": attempt,
                        "time": now, "tool": operation, "version": 1, "outcome": outcome})

    def call(self, project, tool, item, attempt, now):
        if project != self.project or tool != "read_item" or item not in self.values:
            # Nunca persistir o texto da solicitação nem o projeto alheio.
            operation = tool if tool in ("read_item", "write_item", "shell") else "other"
            self.record(item, attempt, now, operation, "denied")
            raise PermissionError("consulta fora da autorização")
        due = self._retry_at(item, attempt, now)
        if due is not None:
            self.record(item, attempt, now, tool, "rate_limited")
            return "rate_limited", None, due
        value = self.values[item]
        quality = "missing" if value is None else "known"
        self.record(item, attempt, now, "read_item", quality)
        return quality, value, None

    def _retry_at(self, item, attempt, now):
        return None


class SyntheticConnector(LocalConnector):
    def __init__(self, job, audit=None):
        super().__init__(job, audit)
        self.fault = job.fault

    def _retry_at(self, item, attempt, now):
        fault = self.fault
        if fault and item == fault.item and (fault.only_attempt is None or attempt == fault.only_attempt):
            return now + fault.retry_seconds
        return None


@contextmanager
def exclusive_worker(path):
    lock_path = path.with_name(path.name + ".runner.sqlite")
    with closing(sqlite3.connect(lock_path, timeout=0)) as lock:
        try:
            lock.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as error:
            if error.sqlite_errorcode in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                raise WorkerBusy("executor ocupado") from None
            raise
        yield lock


def open_state(path):
    db = sqlite3.connect(path)
    try:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            if db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
                raise ValueError("o arquivo contém um banco de outro formato")
            db.executescript("BEGIN;\n" + SCHEMA + "\nCOMMIT;")
        elif version != 1:
            raise ValueError(f"versão de estado incompatível: {version}")
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA synchronous = FULL")
        return db
    except BaseException:
        db.close()
        raise


def snapshot(db, scope, created, state, retry_at=None):
    rows = db.execute(f"SELECT item, quality, value FROM result WHERE {SCOPE} ORDER BY item", scope)
    counts = dict(db.execute(f"SELECT outcome, count(*) FROM attempt WHERE {SCOPE} GROUP BY outcome", scope))
    return {
        "created": created, "state": state, "retry_at": retry_at,
        "results": [{"item": item, "quality": quality, "value": value} for item, quality, value in rows],
        "attempts": counts,
    }


def chave_cota(scope, item, number):
    return sha256(json.dumps([*scope, item, number]).encode()).hexdigest()


def _check_response(job, item, expected, number, now, response):
    """Um transporte alternativo só pode representar a mesma projeção imutável."""
    if type(response) is not tuple or len(response) != 3:
        raise ValueError("resposta de consulta inválida")
    outcome, value, due = response
    fault = job.fault
    if fault and item == fault.item and fault.only_attempt in (None, number):
        valid = (outcome == "rate_limited" and value is None and type(due) is int
                 and due == now + fault.retry_seconds and due < 2**63)
    else:
        valid = (outcome == ("missing" if expected is None else "known")
                 and type(value) is type(expected) and value == expected and due is None)
    if not valid:
        raise ValueError("resposta divergente da projeção autorizada")
    return response


def run_job(path, job, now, *, checkpoint=None, audit=None, dispatch=None, cota=None, connector=None,
            validated=None):
    """Executa itens pendentes de um snapshot; o relógio é fornecido pelo chamador."""
    if type(now) is not int or not 0 <= now < 2**62:
        raise ValueError("instante inválido")
    path = Path(path).resolve()
    scope = job.scope
    digest = job.digest()
    if connector is None:
        connector = (SyntheticConnector if job.fault else LocalConnector)(job, audit)
    elif connector.scope != scope:
        raise PermissionError("conector fora do escopo")
    with exclusive_worker(path), closing(open_state(path)) as db:
        with db:
            created = db.execute("INSERT OR IGNORE INTO job VALUES (?, ?, ?, ?)", (*scope, digest)).rowcount == 1
            stored = db.execute(f"SELECT digest FROM job WHERE {SCOPE}", scope).fetchone()[0]
            if stored != digest:
                raise ValueError("o conteúdo mudou para esta identidade; use um novo snapshot")
            previous, = db.execute(f"SELECT MAX(started_at) FROM attempt WHERE {SCOPE}", scope).fetchone()
            if previous is not None and now < previous:
                raise ValueError("relógio anterior à última reserva")
        for item, expected in job.items:
            key = (*scope, item)
            if db.execute(f"SELECT 1 FROM result WHERE {SCOPE} AND item = ?", key).fetchone():
                continue

            last = db.execute(
                f"SELECT number, outcome, retry_at FROM attempt WHERE {SCOPE} AND item = ? ORDER BY number DESC LIMIT 1",
                key,
            ).fetchone()
            number, outcome, due = last or (0, None, None)
            if number >= job.limit:
                with db:
                    db.execute("INSERT INTO result VALUES (?, ?, ?, ?, 'failed', NULL)", key)
                continue
            if outcome == "reserved" and due is None:
                if job.recovery_seconds is None:
                    return snapshot(db, scope, created, "review")
                due = now + job.recovery_seconds
                with db:
                    db.execute(f"UPDATE attempt SET retry_at = ? WHERE {SCOPE} AND item = ? AND number = ?",
                               (due, *key, number))
            if due is not None and now < due:
                return snapshot(db, scope, created, "waiting", due)

            number += 1
            if dispatch is not None:
                # O adaptador vê apenas referências. Só o núcleo pode reservar e consultar.
                request = dispatch(scope, item, number)
                if request != (scope[0], "read_item", item):
                    raise PermissionError("pedido diferente do passo autorizado")
            # A cota comum pode suspender o passo sem consumir a tentativa do item.
            # O escopo da autoridade é fixado pelo supervisor, nunca pelo adaptador.
            if cota is not None:
                admission = chave_cota(scope, item, number)
                grant = cota.reservar(admission, now)
                if not grant["permitida"]:
                    retry = grant["proximo"]
                    status = "waiting" if retry is not None else "review"
                    return dict(snapshot(db, scope, created, status, retry), restricao=grant["motivo"])
                if checkpoint is not None:
                    checkpoint("after_admission", item, number, "reserved", None)
            with db:
                db.execute("INSERT INTO attempt VALUES (?, ?, ?, ?, ?, ?, 'reserved', NULL)", (*key, number, now))
            if checkpoint is not None:
                checkpoint("before_call", item, number, "reserved", None)
            response = connector.call(scope[0], "read_item", item, number, now)
            outcome, value, due = _check_response(job, item, expected, number, now, response)
            if validated is not None:
                # Somente a resposta validada pode gerar um recibo. Não repassar o valor.
                validated(item, number, outcome, due)
            if cota is not None:
                if outcome == "rate_limited":
                    cota.confirmar(admission, now, "429", retry_at=due)
                else:
                    cota.confirmar(admission, now, "ok")
            if checkpoint is not None:
                checkpoint("after_call", item, number, outcome, due)
            with db:
                db.execute(f"UPDATE attempt SET outcome = ?, retry_at = ? WHERE {SCOPE} AND item = ? AND number = ?",
                           (outcome, due, *key, number))
                if outcome != "rate_limited" or number == job.limit:
                    quality = "failed" if outcome == "rate_limited" else outcome
                    db.execute("INSERT INTO result VALUES (?, ?, ?, ?, ?, ?)", (*key, quality, value))
                if checkpoint is not None:
                    checkpoint("before_commit", item, number, outcome, due)
            if checkpoint is not None:
                if checkpoint("after_commit", item, number, outcome, due) == "pause":
                    return snapshot(db, scope, created, "paused", due)
            if outcome == "rate_limited" and number < job.limit:
                return snapshot(db, scope, created, "waiting", due)

        failed = db.execute(f"SELECT 1 FROM result WHERE {SCOPE} AND quality = 'failed' LIMIT 1", scope).fetchone()
        return snapshot(db, scope, created, "partial" if failed else "complete")
