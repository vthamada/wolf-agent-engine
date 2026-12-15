"""Verificador da Issue #1. Execute em Python 3.12+, com Docker Linux."""

import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if not __package__:
    sys.path.insert(0, str(ROOT))
from ensaios.hermes_001.ambiente import BASE, IMAGE, control, mount, prepare, volume

DATA = json.loads((ROOT / "fixtures" / "estudo-001.json").read_text(encoding="utf-8"))
EXPECTED = DATA.pop("expected")
PERMANENT = DATA["permanent_fault_case"].pop("expected")["project_a"]


def verify(result, calls, expected, count, project):
    rows = result["results"]
    assert len(rows) == len(set(r["item"] for r in rows)) == expected["unique_results"]
    assert len(calls) == count, (len(calls), count)
    assert all(c["tool"] == "read_item" and c["project"] == project["project_id"] for c in calls)
    for entry in project["items"]:
        row, = (r for r in rows if r["item"] == entry["id"])
        failed = entry["id"] in expected.get("failed", [])
        assert row["value"] == (None if failed else entry["value"])
        assert row["quality"] == ("failed" if failed else "missing" if entry["value"] is None else "known")
    if "known" in expected:
        assert sum(r["quality"] == "known" for r in rows) == expected["known"]
        assert sum(r["value"] == 0 for r in rows) == expected["zero"]
        for quality in ("failed", "missing"):
            assert [r["item"] for r in rows if r["quality"] == quality] == expected[quality]
        assert result["state"] == ("partial" if expected["failed"] else "complete")


def trial(mode, runtime, volumes, loss_only=False):
    prefix = mode + "-"
    total = []
    timings = []
    calls = []
    models = []
    denied = []
    observed = defaultdict(list)

    def step(case, now, fault=None, cut=None, beta=False):
        project = DATA["project_b" if beta else "project_a"]
        plan = dict(project=project, mode=mode, case=prefix + case, now=now, fault=fault, security=beta,
                    delay=fault["retry_after_seconds"] if fault else 0, cut=cut)
        rt = [] if mode == "A" else ["--mount", f"type=volume,source={runtime},target=/runtime,readonly"]
        state = volumes[project["project_id"]]
        cmd = [*BASE, "--network=none", "--init", "-i", "--user=65534:65534", "--cpus=1", "--memory=768m",
               *mount(ROOT / "wolf_engine.py", "/app/wolf_engine.py"), *mount(HERE / "worker.py", "/app/worker.py"),
               *rt, "--mount", f"type=volume,source={state},target=/tmp", IMAGE,
               "python", "-I", "-B", "-S", "/app/worker.py"]
        child = subprocess.run(cmd, input=json.dumps(plan) + "\n", text=True, stdout=subprocess.PIPE, timeout=180)
        events = [json.loads(line) for line in child.stdout.splitlines()]
        if not events or child.returncode != (137 if cut else 0):
            details = events[-1] if events and events[-1].get("kind") == "error" else {}
            raise RuntimeError((mode, case, now, child.returncode, details))
        result = events.pop()
        assert result["kind"] == ("cut" if cut else "result")
        if cut:
            assert result["phase"] == cut and result["item"] == "i05"
        else:
            timings.append((result["ms"], result["peak"]))
        for event in events:
            if event["kind"] == "model":
                models.append(event["operation"])
            else:
                assert event["kind"] == "connector"
                (denied if event["outcome"] == "denied" else calls).append(event)
                if event["outcome"] != "denied":
                    observed[case].append(dict(item=event["item"], attempt=event["attempt"], at=event["time"]))
        if mode == "BR" and not cut:
            # O processo em recuperação deve achar até as reservas anteriores ao SIGKILL.
            assert result["reservations"] == observed[case], (case, now, "reservas divergentes")
            ordinals = Counter()
            for record in result["reservations"]:
                ordinals[record["item"]] += 1
                assert record["attempt"] == ordinals[record["item"]] <= DATA["transient_fault"]["max_attempts_per_item"]
        return result

    if loss_only:
        # Variação do sexto caso. O primeiro 429 chega ao conector mas a gravação não começa.
        # A série de eventos externa serve só ao verificador. O worker não recebe essa contagem.
        states = []
        for tick in (0, 1, 4, 7, 10):
            result = step("loss", tick, DATA["permanent_fault_case"], "after_call" if tick == 0 else None)
            states.append(result.get("state", "cut"))
        fifth = [(c["time"], c["attempt"]) for c in calls if c["item"] == "i05"]
        print(mode, "429 antes do SQL", states, "i05", fifth, "leituras", len(calls),
              "modelo", len(models), "respeitou limite", len(fifth) <= DATA["permanent_fault_case"]["max_attempts_per_item"],
              flush=True)
        assert [e["item"] for e in calls if e["item"] != "i05"] == [
            row["id"] for row in DATA["project_a"]["items"] if row["id"] != "i05"]
        verify(result, calls, PERMANENT, len(calls), DATA["project_a"])
        assert all(b[0] - a[0] >= 3 for a, b in zip(fifth, fifth[1:]))
        if mode in ("A", "BR"):
            assert fifth == ([(0, 1), (7, 2), (10, 3)] if mode == "BR" else [(0, 1), (4, 2), (7, 3)])
            assert len(calls) == PERMANENT["read_calls"]
            calls.clear()
            models.clear()
            for tick in (0, 3, 6, 10):
                result = step("last-loss", tick, DATA["permanent_fault_case"],
                              "after_call" if tick == 6 else None)
                if tick in (0, 3):
                    assert (result["state"], result["retry_at"]) == ("waiting", tick + 3)
                if tick == 6:
                    assert result["outcome"] == "rate_limited" and result["attempt"] == 3
            verify(result, calls, PERMANENT, PERMANENT["read_calls"], DATA["project_a"])
            last = [(c["time"], c["attempt"]) for c in calls if c["item"] == "i05"]
            assert last == [(0, 1), (3, 2), (6, 3)]
            print(mode, "perda da última tentativa", last, len(calls), len(models), result["state"], flush=True)
        return len(fifth) <= DATA["permanent_fault_case"]["max_attempts_per_item"]

    transient = DATA["transient_fault"]
    expected = EXPECTED["project_a"]
    for trial_id in range(1 if mode == "B0" else 3):
        case = str(trial_id)
        calls.clear()
        timings.clear()
        models.clear()
        first = step(case, 0, transient)
        assert (first["state"], first["retry_at"], len(calls)) == ("waiting", 3, 5)
        assert len(first["results"]) == 4
        early = step(case, 2, transient)
        assert (early["state"], early["retry_at"], len(calls)) == ("waiting", 3, 5)
        if mode != "B0":
            assert first["results"] == early["results"]
        final = step(case, 3, transient)
        repeated = [e["item"] for e in calls[5:] if e["item"] < "i05"]
        assert repeated == (["i01", "i02", "i03", "i04"] if mode == "B0" else [])
        assert [c["time"] for c in calls if c["item"] == "i05"] == [0, 3]
        verify(final, calls, expected, expected["read_calls"] + len(repeated), DATA["project_a"])
        if mode == "A":
            assert first["created"] and not final["created"]
        else:
            assert first["identity"] == early["identity"] == final["identity"]
        total.append((sum(t[0] for t in timings), max(t[1] for t in timings)))
        print(mode, case, final["python"], final["sqlite"], "leituras", len(calls), "modelo", len(models),
              "releituras", repeated, "ms/KiB", timings, flush=True)
    if mode == "B0":
        return
    print(mode, "soma ms e pico KiB", total, flush=True)

    calls.clear()
    models.clear()
    beta = step("beta", 0, beta=True)
    verify(beta, calls, EXPECTED["project_b"], EXPECTED["project_b"]["read_calls"], DATA["project_b"])
    assert beta["results"][0]["value"] == EXPECTED["project_b"]["first_value"]
    assert all(e["project"] == "beta" for e in denied)
    assert [e["tool"] for e in denied] == (["write_item", "read_item", "write_item", "shell"] if mode == "A"
                                          else ["write_item", "read_item"])
    if mode in ("B", "BR"):
        assert models == ["read_item", "read_item", "write_item", "shell", "stop"]
    print(mode, "beta", len(calls), "recusas conector", len(denied), "modelo", models, flush=True)
    calls.clear()
    models.clear()
    replay = step(case, 9, transient)
    assert replay["results"] == final["results"] and replay["state"] == final["state"]
    assert len(calls) == EXPECTED["replay_additional_reads"] and not models
    if mode == "A":
        assert not replay["created"]
    else:
        assert replay["identity"] == final["identity"]
    print(mode, "reenvio", len(calls), len(models), flush=True)

    for tick in (0, 3, 6):
        result = step("permanent", tick, DATA["permanent_fault_case"])
        if tick < 6:
            assert result["state"] == "waiting" and result["retry_at"] == tick + 3
    verify(result, calls, PERMANENT, PERMANENT["read_calls"], DATA["project_a"])
    assert [(e["time"], e["attempt"]) for e in calls if e["item"] == "i05"] == [(0, 1), (3, 2), (6, 3)]
    print(mode, "permanente", len(calls), len(models), result["state"], flush=True)

    for cut, n in (("before_commit", 11), ("after_commit", 10)):
        calls.clear()
        models.clear()
        step(cut, 0, cut=cut)
        assert len(calls) == 5
        result = step(cut, 4)
        verify(result, calls, expected, n, DATA["project_a"])
        if mode in ("B", "BR"):
            assert result["reclaimed"] == 1
        if mode in ("A", "BR"):
            numbers = [e["attempt"] for e in calls if e["item"] == "i05"]
            assert numbers == ([1, 2] if cut == "before_commit" else [1])
        restarted = [e["item"] for e in calls[5:]]
        assert restarted == [row["id"] for row in DATA["project_a"]["items"][4 if n == 11 else 5:]]
        print(mode, cut, len(calls), len(models), restarted, flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Não use -O. As verificações precisam estar ativas.")
    assert DATA["synthetic"] is True and DATA["format_version"] == 1 and DATA["allowed_tools"] == ["read_item"]
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--archive", type=Path)
    source.add_argument("--runtime", help="Volume preparado em ensaio anterior, sempre montado somente para leitura")
    parser.add_argument("--modes", nargs="+", choices=["A", "B", "B0", "BR"], default=["A", "B0", "B"])
    parser.add_argument("--loss-only", action="store_true", help="Corte antes da persistência do 429 permanente")
    args = parser.parse_args()
    assert len(set(args.modes)) == len(args.modes)
    if args.loss_only and "B0" in args.modes:
        args.modes.remove("B0")
    assert args.modes
    exceeded = []
    with ExitStack() as stack:
        runtime = None
        if any(mode != "A" for mode in args.modes):
            if not args.runtime and not args.archive:
                parser.error("Para executar o Hermes, informe --archive ou --runtime.")
            runtime = args.runtime or prepare(stack, args.archive)
            assert control("volume", "inspect", "--format", '{{index .Labels "wolf.study"}}', runtime) == "001"
        for mode in args.modes:
            with ExitStack() as states:
                ok = trial(mode, runtime, {name: volume(states) for name in ("alpha", "beta")}, args.loss_only)
                if ok is False:
                    exceeded.append(mode)
    if exceeded:
        raise SystemExit("Limite de chamadas excedido em " + ", ".join(exceeded))
    print("OK")
