"""Conferir o histórico BR no SQLite do Hermes após um SIGKILL. Só a fixture da Issue #1."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
from inspect import getsource
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ensaios.hermes_001 import comparar as c
from ensaios.hermes_001.integridade import verificar
from ensaios.hermes_acp import central, ponte
from wolf_engine import Job


def ler():
    """Executar sem Hermes, com o volume original somente para leitura."""
    from contextlib import closing
    import json
    from pathlib import Path
    from shutil import copyfile
    import sqlite3

    # O escritor já saiu. Recuperar WAL ou journal só no tmpfs do leitor.
    for nome in ("kanban.db", "kanban.db-wal", "kanban.db-journal"):
        origem = Path("/estado/historico/alpha") / nome
        if origem.is_file():
            copyfile(origem, Path("/tmp") / nome)
    with closing(sqlite3.connect("file:/tmp/kanban.db?mode=rw", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        (tid, status, prazo, resultado), = db.execute("SELECT id,status,scheduled_until,result FROM tasks")
        comentarios = db.execute("SELECT author,body FROM task_comments WHERE task_id=? ORDER BY id", (tid,)).fetchall()
        assert all(a in ("study", "reserve") for a, _ in comentarios)
        reservas = [json.loads(b) for a, b in comentarios if a == "reserve"]
        recibos = [json.loads(b) for a, b in comentarios if a == "study"]
        eventos = db.execute("SELECT * FROM task_events WHERE task_id=? AND kind='scheduled' ORDER BY id", (tid,))
        nomes = [x[0] for x in eventos.description]
        coluna, = (nomes.index(k) for k in ("payload", "payload_json") if k in nomes)
        agenda = [json.loads(json.loads(e[coluna])["reason"]) for e in eventos]
        if status == "done":
            assert json.loads(resultado) == recibos
        print(json.dumps(dict(reservations=reservas, history=recibos, scheduled=agenda, status=status,
                              retry_at=prazo - 1800000000 if status == "scheduled" else None)))


def recusar(job, amostra, codigo, alterar):
    copia = deepcopy(amostra)
    alterar(copia)
    try:
        verificar(job, **copia)
    except ValueError as erro:
        assert erro.args == (codigo,)
        return
    raise AssertionError("Desvio aceito")


def provar(runtime, volume):
    projeto, falha = c.DATA["project_a"], c.DATA["permanent_fault_case"]
    espera = falha["retry_after_seconds"]
    job = Job.from_source(projeto, falha, recovery_seconds=espera)
    base = [*c.BASE, "--network=none", "--init", "-i", "--user=65534:65534", "--cpus=1",
            "--memory=768m", "--log-driver=none"]
    escritor = [*base, *c.mount(c.ROOT / "wolf_engine.py", "/app/wolf_engine.py"),
                *c.mount(c.HERE / "worker.py", "/app/worker.py"),
                "--mount", f"type=volume,source={runtime},target=/runtime,readonly",
                "--mount", f"type=volume,source={volume},target=/tmp", c.IMAGE,
                "timeout", "-k", "3", "180", "python", "-I", "-B", "-S", "/app/worker.py"]
    leitor = [*base, "--mount", f"type=volume,source={volume},target=/estado,readonly",
              "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m,mode=1777", c.IMAGE,
              "python", "-I", "-B", "-S", "-"]
    fonte = (getsource(ler) + "\nler()\n").encode()
    chamadas, modelos = [], []
    for agora, estado, total, prazo in ((0, "running", 5, None), (4, "scheduled", 5, 7),
                                        (6, "scheduled", 5, 7), (7, "scheduled", 6, 10),
                                        (10, "done", 12, None), (11, "done", 12, None)):
        corte = "after_call" if agora == 0 else None
        plano = dict(mode="BR", case="historico", project=projeto, now=agora, fault=falha,
                     delay=espera, security=False, cut=corte)
        filho = subprocess.run(escritor, input=json.dumps(plano).encode() + b"\n", capture_output=True, timeout=205)
        assert filho.returncode == (137 if corte else 0)
        eventos = [json.loads(linha) for linha in filho.stdout.splitlines()]
        saida = eventos.pop()
        for evento in eventos:
            assert evento["kind"] in ("connector", "model")
            (chamadas if evento["kind"] == "connector" else modelos).append(evento)
        assert len(chamadas) == total
        leitura = subprocess.run(leitor, input=fonte, capture_output=True, timeout=60, check=True)
        dados = json.loads(leitura.stdout)
        assert (dados["status"], dados["retry_at"]) == (estado, prazo)
        if corte:
            assert saida == dict(kind="cut", item="i05", attempt=1, phase=corte, outcome="rate_limited", due=3)
        else:
            assert saida["kind"] == "result" and dados["history"] == saida["results"]
            assert all(dados[k] == saida[k] for k in ("reservations", "status", "retry_at"))
        assert dados["reservations"] == [dict(item=e["item"], attempt=e["attempt"], at=e["time"]) for e in chamadas]
        assert dados["scheduled"] == [dict(item="i05", attempt=n, due=ate, recovered=n == 1)
                                      for n, ate in ((1, 7), (2, 10)) if agora >= ate - espera]
        amostra = dict(dados, now=agora, calls=chamadas)
        resumo = verificar(job, **amostra)
        fim = estado == "done"
        assert resumo == dict(confirmados=10 if fim else 4, reservas=total, agendamentos=len(dados["scheduled"]),
                              pendente=None if fim else "i05", incerta=bool(corte), prazo=prazo)
        if fim:
            c.verify(saida, chamadas, c.PERMANENT, c.PERMANENT["read_calls"], projeto)
        if corte:
            recusar(job, amostra, "chamadas", lambda d: d["reservations"].pop())
            recusar(job, amostra, "tentativa", lambda d: d["reservations"][-1].update(attempt=2))
            recusar(job, amostra, "incompleta", lambda d: d.update(status="done"))
        if agora == 4:
            recusar(job, amostra, "prazo", lambda d: d.update(retry_at=6))
        if agora == 7:
            recusar(job, amostra, "espera", lambda d: d["scheduled"][-1].update(due=9))
        if agora == 10:
            recusar(job, amostra, "antecipada", lambda d: d["reservations"][5].update(at=6))
            recusar(job, amostra, "resultado", lambda d: d["history"][1].update(value=False))
            recusar(job, amostra, "resultado", lambda d: d["history"][4].update(quality="missing"))
            recusar(job, amostra, "resultado", lambda d: d["history"][5].update(value=0))
            recusar(job, amostra, "chamada", lambda d: d["calls"][-1].update(project="beta"))
        assert verificar(job, **amostra) == resumo
        print(agora, estado, "chamadas", total, "modelo", len(modelos), resumo, flush=True)
    assert [(e["time"], e["attempt"]) for e in chamadas if e["item"] == "i05"] == [(0, 1), (7, 2), (10, 3)]
    print("Python", saida["python"], "SQLite", saida["sqlite"])


def main():
    if not __debug__:
        raise RuntimeError("Execute sem otimização.")
    parser = argparse.ArgumentParser(description=__doc__)
    fonte = parser.add_mutually_exclusive_group(required=True)
    fonte.add_argument("--obter", action="store_true")
    fonte.add_argument("--arquivo", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="wolf-historico-") as tmp, central.ambiente(Path(tmp), args.arquivo) as runtime:
        comando, env = ponte.docker(tmp)
        env.update(PATH=str(Path(comando[0]).parent), DOCKER_HOST=comando[-1])
        if os.name == "nt":
            env["PATH"] += os.pathsep + str(Path(env["SystemRoot"]) / "System32")
        with patch.dict(os.environ, env, clear=True), ExitStack() as stack:
            provar(runtime, c.volume(stack))
    print("Históricos conferidos e volumes do ensaio removidos.")


if __name__ == "__main__":
    try:
        main()
    except Exception as erro:
        local = erro.__traceback__
        while local.tb_next and local.tb_next.tb_frame.f_code.co_filename == __file__:
            local = local.tb_next
        sys.exit(f"Ensaio interrompido ({type(erro).__name__}, linha {local.tb_lineno}).")
