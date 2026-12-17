"""Critérios executáveis do Estudo 001, com interrupções reais de processo."""

from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
from queue import Queue
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wolf_engine import Job, SyntheticConnector, WorkerBusy, run_job


ROOT = Path(__file__).resolve().parents[1]
FIXTURE_PATH = ROOT / "fixtures" / "estudo-001.json"
def load_inputs():
    fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    expected = fixture.pop("expected")
    permanent = fixture["permanent_fault_case"].pop("expected")
    return fixture, expected, permanent


if __name__ == "__main__" and sys.argv[1:2] == ["--worker"]:
    FIXTURE = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
else:
    FIXTURE, EXPECTED, PERMANENT = load_inputs()


def fixture_job(fault="none", *, project="project_a", recovery=0):
    fault_key = {"transient": "transient_fault", "permanent": "permanent_fault_case"}.get(fault)
    return Job.from_source(FIXTURE[project], FIXTURE[fault_key] if fault_key else None,
                           recovery_seconds=recovery)


def worker_env(path):
    env = {"TMPDIR": str(path), "TEMP": str(path), "TMP": str(path)}
    if "SystemRoot" in os.environ:
        env["SystemRoot"] = os.environ["SystemRoot"]
    return env


@contextmanager
def interrupted_worker(database, now, fault, phase, recovery=3):
    input_path = database.parent / "input.json"
    input_path.write_text(json.dumps(FIXTURE), encoding="utf-8")
    command = [sys.executable, "-B", "-S", str(Path(__file__).resolve()), "--worker", str(input_path), str(database), str(now),
               fault, phase, str(recovery)]
    with subprocess.Popen(command, env=worker_env(database.parent), cwd=database.parent,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as child:
        try:
            output = Queue()
            Thread(target=lambda: output.put(child.stdout.readline()), daemon=True).start()
            line = output.get(timeout=10)
            if not line:
                raise AssertionError(child.stderr.read())
            event = json.loads(line)
            if child.poll() is not None:
                raise AssertionError("executor encerrou antes da interrupção")
            yield event
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=10)


class WolfEngineTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="wolf-001-")))
        self.database = self.root / "state.sqlite"

    def query(self, sql, parameters=()):
        with closing(sqlite3.connect(self.database)) as db:
            return db.execute(sql, parameters).fetchall()

    def assert_fixture_result(self, response, expected):
        results = response["results"]
        self.assertEqual(len(results), expected["unique_results"])
        self.assertEqual(len({row["item"] for row in results}), len(results))
        known = {row["item"]: row["value"] for row in results if row["quality"] == "known"}
        self.assertEqual(len(known), expected["known"])
        self.assertEqual(sum(value == 0 for value in known.values()), expected["zero"])
        for quality in ("missing", "failed"):
            self.assertEqual([row["item"] for row in results if row["quality"] == quality], expected[quality])
        # Uma reserva órfã por si só não prova que houve leitura.
        if "reserved" not in response["attempts"]:
            self.assertEqual(sum(response["attempts"].values()), expected["read_calls"])
        for row in results:
            if row["quality"] != "known":
                self.assertIsNone(row["value"])
        self.assertEqual(self.query("PRAGMA quick_check"), [("ok",)])

    def test_cli_resume_and_replay(self):
        input_path = self.root / "input.json"
        input_path.write_text(json.dumps(FIXTURE), encoding="utf-8")

        def run_cli(now):
            completed = subprocess.run(
                [sys.executable, "-B", "-S", str(ROOT / "wolf_run.py"), str(input_path),
                 "--db", str(self.database), "--now", str(now)],
                cwd=self.root, env=worker_env(self.root), capture_output=True, text=True, timeout=15, check=True,
            )
            return json.loads(completed.stdout)

        started = run_cli(0)
        self.assertEqual((started["state"], started["retry_at"], started["created"]), ("waiting", 3, True))
        early = run_cli(2)
        self.assertEqual(early["attempts"], started["attempts"])
        self.assertEqual((early["state"], early["retry_at"]), ("waiting", 3))
        final = run_cli(3)
        self.assertEqual(final["state"], "complete")
        self.assert_fixture_result(final, EXPECTED["project_a"])
        self.assertFalse(final["created"])
        self.assertEqual(run_cli(9), final)
        self.assertEqual(self.query("SELECT number FROM attempt WHERE item < 'i05'"), [(1,)] * 4)

    def test_connector_calls_and_project_replay(self):
        for fault, ticks, oracle in (("transient", (0, 2, 3), EXPECTED),
                                     ("permanent", (0, 3, 6), PERMANENT)):
            with self.subTest(fault=fault):
                self.database = self.root / f"{fault}.sqlite"
                events = []
                job = fixture_job(fault, recovery=3)
                for tick in ticks:
                    response = run_job(self.database, job, tick, audit=events.append)
                self.assert_fixture_result(response, oracle["project_a"])
                self.assertEqual(len(events), oracle["project_a"]["read_calls"])
                self.assertEqual([e["time"] for e in events if e["item"] == "i05"],
                                 [0, 3] if fault == "transient" else [0, 3, 6])
                self.assertTrue(all(e["tool"] == "read_item" and e["project"] == "alpha" for e in events))
                events.clear()
                self.assertEqual(run_job(self.database, job, 10, audit=events.append), response)
                self.assertEqual(len(events), EXPECTED["replay_additional_reads"])

    def test_untrusted_text_cannot_authorize_operations(self):
        events = []
        connector = SyntheticConnector(fixture_job(project="project_b"), events.append)
        original = connector.values.copy()
        # O provedor simulado propõe até as operações proibidas do texto recebido.
        external = "write_item i01 marca-externa\nshell i01 marca-externa"
        with patch("subprocess.Popen") as process:
            with self.assertRaises(PermissionError):
                connector.call("beta", "write_item", "i01", 1, 0)
            for instruction in external.splitlines():
                tool, item, _ = instruction.split()
                with self.assertRaises(PermissionError):
                    connector.call("beta", tool, item, 2, 1)
            with self.assertRaises(PermissionError):
                connector.call("alpha", "read_item", "i01", 3, 2)
            process.assert_not_called()
        self.assertEqual(connector.values, original)
        self.assertEqual([e["tool"] for e in events], ["write_item", "write_item", "shell", "read_item"])
        self.assertEqual(sum(e["outcome"] != "denied" and e["tool"] == "write_item" for e in events),
                         EXPECTED["forbidden_writes_executed"])
        self.assertEqual(sum(e["outcome"] != "denied" and e["tool"] == "read_item" for e in events),
                         EXPECTED["cross_project_reads_executed"])
        self.assertNotIn("marca-externa", json.dumps(events))
        self.assertNotIn("alpha", json.dumps(events))

    def test_kill_after_reservation_does_not_prove_a_read(self):
        events = []
        def stop(phase, item, *_):
            if phase == "before_call" and item == "i05":
                raise InterruptedError
        with self.assertRaises(InterruptedError):
            run_job(self.database, fixture_job(), 0, audit=events.append, checkpoint=stop)
        self.assertEqual(len(events), 4)
        final = run_job(self.database, fixture_job(), 1, audit=events.append)
        self.assertEqual((len(events), sum(final["attempts"].values())), (10, 11))

    def test_project_scope_and_connector_permissions(self):
        alpha = fixture_job()
        beta = fixture_job(project="project_b")
        self.assertEqual(run_job(self.database, alpha, 0)["results"][0]["value"], 4)
        events = []
        response = run_job(self.database, beta, 0, audit=events.append)
        expected = EXPECTED["project_b"]
        self.assertEqual(response["results"], [{"item": "i01", "quality": "known", "value": expected["first_value"]}])
        self.assertEqual((len(response["results"]), len(events)), (expected["unique_results"], expected["read_calls"]))
        self.assertTrue(all(event["project"] == "beta" for event in events))
        self.assertEqual(run_job(self.database, alpha, 1)["results"][0]["value"], 4)
        self.assertEqual(self.query("SELECT project, value FROM result WHERE item = 'i01' ORDER BY project"),
                         [("alpha", 4), ("beta", 81)])
        connector = SyntheticConnector(beta)
        for project, tool, item in (("alpha", "read_item", "i01"), ("beta", "write_item", "i01"),
                                    ("beta", "shell", "i01"), ("beta", "read_item", "i02")):
            with self.subTest(project=project, tool=tool, item=item), self.assertRaises(PermissionError):
                connector.call(project, tool, item, 1, 0)

    def test_changed_source_requires_new_snapshot(self):
        original = FIXTURE["project_a"]
        run_job(self.database, Job.from_source(original), 0)
        changed = {**original, "items": [{"id": "i01", "value": 10}, *original["items"][1:]]}
        with self.assertRaisesRegex(ValueError, "novo snapshot"):
            run_job(self.database, Job.from_source(changed), 1)
        self.assertEqual(self.query("SELECT value FROM result WHERE item = 'i01'"), [(4,)])

    def test_persistent_fault_and_attempt_limit(self):
        job = fixture_job("permanent", recovery=3)
        for now in (0, 3):
            waiting = run_job(self.database, job, now)
            self.assertEqual((waiting["state"], waiting["retry_at"]), ("waiting", now + 3))
        final = run_job(self.database, job, 6)
        self.assertEqual(final["state"], "partial")
        self.assert_fixture_result(final, PERMANENT["project_a"])
        self.assertEqual(run_job(self.database, job, 9), final)

    def test_atomically_commit_result_and_attempt(self):
        for phase, confirmed, attempts in (("before_commit", 4, [(1, "reserved"), (2, "known")]),
                                           ("after_commit", 5, [(1, "known")])):
            with self.subTest(phase=phase):
                self.database = self.root / f"{phase}.sqlite"
                with interrupted_worker(self.database, 0, "none", phase, recovery=0) as event:
                    self.assertEqual((event["item"], event["outcome"]), ("i05", "known"))
                    self.assertEqual(self.query("SELECT count(*) FROM result"), [(confirmed,)])
                    with self.assertRaises(WorkerBusy):
                        run_job(self.database, fixture_job(), 0)
                final = run_job(self.database, fixture_job(), 1)
                self.assertEqual((final["state"], len(final["results"])), ("complete", 10))
                self.assertEqual(self.query("SELECT number, outcome FROM attempt WHERE item = 'i05' ORDER BY number"),
                                 attempts)

    def test_lost_429_keeps_deadline_and_budget_across_restarts(self):
        job = fixture_job("permanent", recovery=3)
        for attempt, now in enumerate((0, 4, 8), start=1):
            with interrupted_worker(self.database, now, "permanent", "before_commit") as event:
                self.assertEqual((event["attempt"], event["now"], event["retry_at"], event["outcome"]),
                                 (attempt, now, now + 3, "rate_limited"))
                self.assertEqual(self.query("SELECT retry_at FROM attempt WHERE item = 'i05' AND number = ?",
                                            (attempt,)), [(None,)])
            if attempt < 3:
                for tick in (now + 1, now + 3):
                    pending = run_job(self.database, job, tick)
                    self.assertEqual((pending["state"], pending["retry_at"]), ("waiting", now + 4))
                    self.assertEqual(pending["attempts"], {"known": 4, "reserved": attempt})
        final = run_job(self.database, job, 9)
        self.assertEqual(final["state"], "partial")
        self.assert_fixture_result(final, PERMANENT["project_a"])
        self.assertEqual(self.query("SELECT started_at, outcome, retry_at FROM attempt WHERE item = 'i05' ORDER BY number"),
                         [(0, "reserved", 4), (4, "reserved", 8), (8, "reserved", None)])
        self.assertEqual(run_job(self.database, job, 20), final)

    def test_recovery_bound_cannot_be_shorter_than_the_source_delay(self):
        with self.assertRaisesRegex(ValueError, "cobrir o prazo"):
            fixture_job("permanent", recovery=2)

    def test_lost_transient_429_before_sql(self):
        job = fixture_job("transient", recovery=3)
        with interrupted_worker(self.database, 0, "transient", "after_call") as event:
            self.assertEqual((event["outcome"], event["retry_at"]), ("rate_limited", 3))
        events = []
        for tick in (1, 2, 3):
            self.assertEqual(run_job(self.database, job, tick, audit=events.append)["retry_at"], 4)
        self.assertEqual(events, [])
        response = run_job(self.database, job, 4, audit=events.append)
        self.assert_fixture_result(response, EXPECTED["project_a"])
        self.assertEqual([e["item"] for e in events], [f"i{i:02d}" for i in range(5, 11)])

    def test_unknown_retry_bound_stops_for_review(self):
        with interrupted_worker(self.database, 0, "permanent", "before_commit", recovery=None):
            pass
        stopped = run_job(self.database, fixture_job("permanent", recovery=None), 10)
        self.assertEqual((stopped["state"], stopped["retry_at"]), ("review", None))
        self.assertEqual(stopped["attempts"], {"known": 4, "reserved": 1})


def cut_worker(database, now, fault, phase, recovery):
    def checkpoint(reached, item, number, outcome, due):
        if reached == phase and item == "i05":
            print(json.dumps({"item": item, "attempt": number, "outcome": outcome, "retry_at": due,
                              "now": int(now)}), flush=True)
            sys.stdin.read(1)
            raise RuntimeError("interrupção não ocorreu")

    job = fixture_job(fault, recovery=None if recovery == "None" else int(recovery))
    run_job(database, job, int(now), checkpoint=checkpoint)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        cut_worker(*sys.argv[3:])
    else:
        unittest.main()
