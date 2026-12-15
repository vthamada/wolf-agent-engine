"""Ensaio isolado do SQL de criação de tarefas. Sem importar o Hermes."""

import ast
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import sys


# NousResearch/hermes-agent @ 750c82d8c6ea29fe0d431cd71d4baef86692eb64
SOURCE_SHA256 = "77c7d73d4c791d6d1a6f787b183349e6cb164c0db4b1a5fa8eb335af40d2f56e"


def reviewed_sql(path):
    source = path.read_bytes()
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("SHA-256 divergente. Revise o arquivo antes de repetir o ensaio.")

    tree = ast.parse(source.decode("utf-8"))
    schema, = (node for node in tree.body if isinstance(node, ast.Assign)
               and any(isinstance(t, ast.Name) and t.id == "SCHEMA_SQL" for t in node.targets))
    create, = (node for node in tree.body if isinstance(node, ast.FunctionDef)
               and node.name == "create_task")
    call, = (node for node in ast.walk(create) if isinstance(node, ast.Call)
             and node.lineno == 1192 and isinstance(node.func, ast.Attribute)
             and node.func.attr == "execute")
    first, end, _ = ast.literal_eval(schema.value).partition("\n);")
    return first + end, ast.literal_eval(call.args[0])


def identities(data):
    if (set(data) != {"format_version", "synthetic", "project_a", "project_b"}
            or data["format_version"] != 1 or data["synthetic"] is not True):
        raise ValueError("use a projeção sintética do estudo 001")
    a, b = data["project_a"], data["project_b"]
    if (a["project_id"], b["project_id"]) != ("alpha", "beta"):
        raise ValueError("projetos incompatíveis")
    pair = (a["task_id"], a["snapshot_id"])
    if pair != (b["task_id"], b["snapshot_id"]):
        raise ValueError("tarefa e versão devem coincidir")
    return json.dumps(pair), json.dumps(("alpha", *pair)), json.dumps(("beta", *pair))


def probe(sql, rows, *keys):
    ddl, lookup = sql
    with closing(sqlite3.connect(":memory:")) as db:
        if hasattr(db, "enable_load_extension"):
            db.enable_load_extension(False)
        db.execute(ddl)
        # Preparação própria. A tabela recebe somente identificadores sintéticos.
        db.executemany(
            "INSERT INTO tasks (id, title, project_id, tenant, idempotency_key, "
            "created_at, status) VALUES (?, 'demo', ?, ?, ?, ?, ?)", rows
        )
        return [result[0] if (result := db.execute(lookup, (key,)).fetchone()) else None
                for key in keys]


def run(sql, keys):
    common, scoped_a, scoped_b = keys
    a = ("t-a", "alpha", "tenant-a", common, 1, "ready")
    b = ("t-b", "beta", "tenant-b", common, 2, "ready")
    a_scoped = ("t-a", "alpha", "tenant-a", scoped_a, 1, "ready")
    b_scoped = ("t-b", "beta", "tenant-b", scoped_b, 2, "ready")
    archived = ("t-old", "alpha", "tenant-a", common, 3, "archived")
    return {
        "shared_alpha_then_beta": probe(sql, [a], common, common),
        "scoped_before_beta": probe(sql, [a_scoped], scoped_b),
        "scoped_alpha_then_beta": probe(sql, [a_scoped, b_scoped], scoped_a, scoped_b),
        "separate_alpha": probe(sql, [a], common),
        "separate_beta_empty": probe(sql, [], common),
        "separate_beta": probe(sql, [b], common),
        "latest_active": probe(sql, [a, b, archived], common),
        "archived_only": probe(sql, [archived], common),
    }


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("informe o caminho local para kanban_db.py e a projeção JSON via stdin")
    try:
        sql = reviewed_sql(Path(sys.argv[1]))
        observed = run(sql, identities(json.load(sys.stdin)))
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as exc:
        raise SystemExit(str(exc) if isinstance(exc, ValueError) else "entrada ou SQL inválido") from None
    print(json.dumps(observed, sort_keys=True))
    if observed != {
        "shared_alpha_then_beta": ["t-a", "t-a"],
        "scoped_before_beta": [None],
        "scoped_alpha_then_beta": ["t-a", "t-b"],
        "separate_alpha": ["t-a"],
        "separate_beta_empty": [None],
        "separate_beta": ["t-b"],
        "latest_active": ["t-b"],
        "archived_only": [None],
    }:
        raise SystemExit("resultado divergente do ensaio SQL de referência")
