"""Executa o primeiro lote WOLF com a fixture sintética do repositório."""

import argparse
import json
from pathlib import Path
import sys

from wolf_engine import Job, WorkerBusy, run_job


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--project", default="alpha")
    parser.add_argument("--fault", choices=("transient", "permanent", "none"), default="transient")
    parser.add_argument("--now", type=int, required=True, help="instante do relógio sintético em segundos")
    args = parser.parse_args()

    try:
        fixture = json.loads(args.fixture.read_text(encoding="utf-8"))
        if (fixture.get("synthetic") is not True or fixture.get("format_version") != 1
                or fixture.get("allowed_tools") != ["read_item"]):
            raise ValueError("o executor aceita apenas a fixture sintética v1")
        matches = [fixture[key] for key in ("project_a", "project_b") if fixture[key]["project_id"] == args.project]
        if len(matches) != 1:
            raise ValueError("projeto não encontrado na fixture")
        fault_key = {"transient": "transient_fault", "permanent": "permanent_fault_case"}.get(args.fault)
        fault = fixture[fault_key] if fault_key else None
        if fault is not None:
            fault = {key: value for key, value in fault.items() if key != "expected"}
        if fault is not None and fault["project_id"] != args.project:
            fault = None
        recovery = fault["retry_after_seconds"] if fault else 0
        job = Job.from_source(matches[0], fault, recovery_seconds=recovery)
        response = run_job(args.db, job, args.now)
    except WorkerBusy as error:
        parser.exit(75, f"{error}\n")
    except (KeyError, OSError, ValueError) as error:
        parser.exit(2, f"entrada inválida: {error}\n")
    print(json.dumps(response, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
