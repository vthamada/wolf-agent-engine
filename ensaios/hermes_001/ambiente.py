"""Ambiente local dos ensaios do Hermes, independente do gabarito da Issue #1."""

from pathlib import Path
import subprocess
import time
import uuid

HERE = Path(__file__).resolve().parent
IMAGE = "sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604"
BASE = ["docker", "run", "--rm", "--pull=never", "--read-only", "--cap-drop=ALL",
        "--security-opt=no-new-privileges", "--pids-limit=64"]


def control(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=90).strip()


def _release(name):
    # Após uma falha de protocolo, o cliente pode sair enquanto o Docker
    # ainda desmonta o contêiner --rm. Nunca forçar a remoção.
    for attempt in range(8):
        result = subprocess.run(["docker", "volume", "rm", name], capture_output=True, timeout=30)
        if result.returncode == 0:
            return
        if b"volume is in use" not in result.stderr.lower() or attempt == 7:
            raise RuntimeError("O Docker não liberou o volume criado pelo ensaio.")
        time.sleep(0.5)


def volume(stack):
    name = "wolf-estudo-001-" + uuid.uuid4().hex
    assert control("volume", "create", "--label", "wolf.study=001", name) == name
    stack.callback(_release, name)
    return name


def mount(source, target):
    return ["--mount", f"type=bind,source={source},target={target},readonly"]


def prepare(stack, archive, *, acp=False):
    runtime = volume(stack)
    for phase in ("verificar", "baixar", "instalar"):
        print("preparação", phase, flush=True)
        net = [] if phase == "baixar" else ["--network=none"]
        subprocess.run([*BASE, *net, "--memory=1g", "--cpus=2", "--tmpfs", "/tmp:rw,noexec,nosuid,size=512m",
                        *mount(archive.resolve(strict=True), "/source.tar.gz"), *mount(HERE / "preparar.py", "/prep.py"),
                        "--mount", f"type=volume,source={runtime},target=/runtime", IMAGE,
                        "python", "-I", "-B", "/prep.py", phase, *(["--acp"] if acp else [])],
                       check=True, timeout=900)
    return runtime
