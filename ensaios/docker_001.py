"""Prova descartável da Issue #1. Requer Docker Linux e imagem Python já presente."""

import time
START = time.perf_counter()

import json
import os
from pathlib import Path
import signal
import sys


def worker():
    import resource
    import sqlite3
    sys.path.insert(0, "/app")
    from wolf_engine import Job, run_job

    request = json.loads(sys.stdin.readline())
    job = Job.from_source(request["project"], request["fault"], recovery_seconds=request["delay"])
    path = Path("/tmp") / (request["case"] + ".sqlite")
    now = request["now"]

    def audit(event):
        print(json.dumps({"call": event}), flush=True)

    def checkpoint(phase, item, number, outcome, due):
        if item == "i05" and request["cut"] == phase:
            print(json.dumps({"cut": phase, "attempt": number, "outcome": outcome}), flush=True)
            os.kill(os.getpid(), signal.SIGKILL)

    ready = time.perf_counter()
    result = run_job(path, job, now, checkpoint=checkpoint, audit=audit)
    end = time.perf_counter()
    print(json.dumps({"result": result, "python": sys.version.split()[0], "sqlite": sqlite3.sqlite_version,
                      "init_ms": round(1000 * (ready - START), 2), "job_ms": round(1000 * (end - ready), 2),
                      "peak_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}))


def prove():
    import shutil
    import subprocess
    from tempfile import TemporaryDirectory
    import uuid

    if not __debug__:
        raise RuntimeError("Execute sem -O para validar os resultados")
    root = Path(__file__).resolve().parents[1]
    fixture = json.loads((root / "fixtures/estudo-001.json").read_text(encoding="utf-8"))
    assert fixture["synthetic"] is True and fixture["allowed_tools"] == ["read_item"]
    expected = fixture.pop("expected")
    permanent = fixture["permanent_fault_case"].pop("expected")
    docker = ["docker"]
    image = "python:3.12.12-slim"
    volume = "wolf-001-" + uuid.uuid4().hex

    def control(*args):
        return subprocess.check_output([*docker, *args], text=True, timeout=60).strip()

    image_id = control("image", "inspect", "--format", "{{.Id}}", image)
    print("Imagem local", image_id, flush=True)
    with TemporaryDirectory(prefix="wolf-001-") as folder:
        stage = Path(folder)
        for src in [Path(__file__), root / "wolf_engine.py", root / "wolf_run.py"]:
            shutil.copyfile(src, stage / src.name)
        (stage / "tests").mkdir()
        for nome in ("tests/__init__.py", "tests/test_wolf_engine.py"):
            shutil.copyfile(root / nome, stage / nome)
        (stage / "fixtures").mkdir()
        shutil.copyfile(root / "fixtures/estudo-001.json", stage / "fixtures/estudo-001.json")
        base = [*docker, "run", "--rm", "--pull=never", "--network=none", "--read-only", "--init",
                "--cap-drop=ALL", "--security-opt=no-new-privileges", "--user=65534:65534",
                "--cpus=1", "--memory=128m", "--pids-limit=32", "-e", "HOME=/tmp", "-w", "/app",
                "--mount", f"type=bind,source={stage},target=/app,readonly"]
        subprocess.run([*base, "--tmpfs", "/tmp:rw,noexec,nosuid,mode=1777", image_id, "python",
                        "-E", "-s", "-B", "-S", "-m", "unittest", "-v"], check=True, timeout=120)
        # Só o verificador da suíte acessa a fixture com os campos esperados.
        (stage / "fixtures/estudo-001.json").unlink()
        (stage / "tests/test_wolf_engine.py").unlink()
        (stage / "tests/__init__.py").unlink()
        cmd = [*base, "-i", "--mount", f"type=volume,source={volume},target=/tmp", image_id,
               "python", "-I", "-B", "-S", "/app/docker_001.py", "--worker"]

        def step(case, now, fault=None, cut=None):
            request = {"case": case, "now": now, "fault": fault, "project": fixture["project_a"],
                       "delay": fault["retry_after_seconds"] if fault else 0, "cut": cut}
            run = subprocess.run(cmd, input=json.dumps(request) + "\n", text=True,
                                 stdout=subprocess.PIPE, timeout=60)
            assert run.returncode == (137 if cut else 0), (case, now, run.returncode)
            events = [json.loads(line) for line in run.stdout.splitlines()]
            last = events.pop()
            calls = [e["call"] for e in events]
            assert all(c["project"] == "alpha" and c["tool"] == "read_item" for c in calls)
            if cut:
                assert last["cut"] == cut and last["outcome"] == ("rate_limited" if fault else "known")
            else:
                assert last["result"]["created"] == (now == 0)
            return last, calls

        def check(last, calls, oracle, count=None):
            result = last["result"]
            rows = result["results"]
            assert result["state"] == ("partial" if oracle["failed"] else "complete")
            assert len(rows) == len({r["item"] for r in rows}) == oracle["unique_results"]
            assert len(calls) == (oracle["read_calls"] if count is None else count)
            assert sum(r["quality"] == "known" for r in rows) == oracle["known"]
            assert sum(r["value"] == 0 for r in rows) == oracle["zero"]
            for q in ("missing", "failed"):
                assert [r["item"] for r in rows if r["quality"] == q] == oracle[q]
            for item in fixture["project_a"]["items"]:
                assert sum(c["item"] == item["id"] for c in calls) == (1 if item["id"] != "i05" else len(calls) - 9)
                row = next(r for r in rows if r["item"] == item["id"])
                assert row["value"] == (None if item["id"] in oracle["failed"] else item["value"])

        assert control("volume", "create", "--label", "wolf.study=001", volume) == volume
        try:
            for index in range(3):
                case = f"normal-{index}"
                calls, metrics = [], []
                for tick in (0, 2, 3, 9):
                    last, batch = step(case, tick, fixture["transient_fault"])
                    calls.extend(batch)
                    if tick < 3:
                        assert (last["result"]["state"], last["result"]["retry_at"]) == ("waiting", 3)
                    if tick in (2, 9):
                        assert not batch
                    if tick == 3:
                        final = last["result"]
                    if tick == 9:
                        assert last["result"] == final
                    else:
                        metrics.append((last["init_ms"], last["job_ms"], last["peak_kib"]))
                assert [c["time"] for c in calls if c["item"] == "i05"] == [0, 3]
                check(last, calls, expected["project_a"])
                print(case, last["python"], last["sqlite"], len(calls), metrics, flush=True)
            for phase, count in (("before_commit", 11), ("after_commit", 10)):
                _, first = step(phase, 0, cut=phase)
                last, rest = step(phase, 1)
                assert len(first) == 5 and len(first + rest) == count
                confirmed = first if phase == "after_commit" else first[:4]
                assert not ({c["item"] for c in rest} & {c["item"] for c in confirmed})
                check(last, first + rest, expected["project_a"], count)
                print(phase, count, [c["item"] for c in rest], flush=True)
            transient = fixture["transient_fault"]
            _, first = step("before-sql", 0, transient, "after_call")
            for tick in (1, 3):
                pending, new = step("before-sql", tick, transient)
                assert not new and pending["result"]["retry_at"] == 4
            last, rest = step("before-sql", 4, transient)
            check(last, first + rest, expected["project_a"])
            assert [c["time"] for c in first + rest if c["item"] == "i05"] == [0, 4]
            print("before-sql-429", len(first + rest), last["result"]["state"], flush=True)
            calls = []
            fault = fixture["permanent_fault_case"]
            for tick in (0, 4, 8):
                last, batch = step("lost", tick, fault, "before_commit")
                calls.extend(batch)
                assert last["attempt"] == tick // 4 + 1
                if tick < 8:
                    for early in (tick + 1, tick + 3):
                        pending, new = step("lost", early, fault)
                        assert not new and pending["result"]["retry_at"] == tick + 4
            last, batch = step("lost", 9, fault)
            calls.extend(batch)
            check(last, calls, permanent["project_a"])
            ticks = [c["time"] for c in calls if c["item"] == "i05"]
            assert ticks == [0, 4, 8]
            print("lost-429", ticks, len(calls), last["result"]["state"], flush=True)
        finally:
            # Volume nomeado e criado exclusivamente por esta invocação.
            control("volume", "rm", volume)


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        worker()
    else:
        prove()
