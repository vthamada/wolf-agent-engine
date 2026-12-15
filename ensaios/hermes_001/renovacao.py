"""Renovação da posse no Kanban, com PID local real e sem executar o dispatcher."""

from argparse import ArgumentParser
from contextlib import nullcontext
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import time


REVISAO = "750c82d8c6ea29fe0d431cd71d4baef86692eb64"
FONTES = {
    "kanban_db.py": "77c7d73d4c791d6d1a6f787b183349e6cb164c0db4b1a5fa8eb335af40d2f56e",
    "kanban_db_dispatch.py": "31b86500462b5d11d266353cd029f0576be968b461c193ff04d8ca3b91aaf2d2",
}
CASOS = ("sem-pid", "encerrado", "vivo", "vivo-curto", "rotulo-br")
EPOCA = 1800000000


class Relogio:
    agora = 0

    def time(self):
        return EPOCA + self.agora

    def __getattr__(self, nome):
        return getattr(time, nome)


def sonda(caso):
    assert caso in CASOS and os.geteuid() == 65534 and os.listdir("/sys/class/net") == ["lo"]
    for nome, esperado in FONTES.items():
        assert sha256((Path("/runtime/hermes/hermes_cli") / nome).read_bytes()).hexdigest() == esperado
    home = Path("/tmp/local")
    home.mkdir()
    os.chdir(home)
    os.environ.update(HOME=str(home), HERMES_HOME=str(home), HERMES_KANBAN_HOME=str(home),
                      HERMES_KANBAN_DB=str(home / "kanban.db"), HERMES_KANBAN_WORKSPACES_ROOT=str(home / "work"),
                      HERMES_DISABLE_LAZY_INSTALLS="1", HERMES_SAFE_MODE="1")
    assert "HERMES_KANBAN_CLAIM_TTL_SECONDS" not in os.environ
    if caso == "vivo-curto":
        os.environ["HERMES_KANBAN_CLAIM_TTL_SECONDS"] = "5"

    sys.path[:0] = ["/runtime/hermes", "/runtime/deps"]
    from hermes_cli import kanban_db as kb, kanban_db_dispatch as despacho
    from hermes_cli.kanban_db_connect import connect_closing

    relogio = kb.time = Relogio()
    db = home / "kanban.db"
    rotulo = "synthetic" if caso == "rotulo-br" else None
    with connect_closing(db) as conn:
        tarefa = kb.create_task(conn, title="batch-01", tenant="alpha", workspace_kind="scratch",
                                idempotency_key="alpha-batch-01-v1")
        primeira = kb.claim_task(conn, tarefa, ttl_seconds=3, claimer=rotulo)
        rodada, posse = primeira.current_run_id, primeira.claim_lock
        assert bool(posse.startswith(kb._host_prefix())) == (rotulo is None)
        assert primeira.claim_expires == EPOCA + 3 and primeira.worker_pid is None
        sinais = []

        def sem_sinal(pid, numero):
            # A rotina pode tentar sinalizar um processo já encerrado. Nunca enviar sinais.
            assert filho is not None and filho.pid == pid and filho.poll() == 0
            assert not Path(f"/proc/{pid}").exists()
            sinais.append(numero)
            raise ProcessLookupError()

        def varrer(instante):
            relogio.agora = instante
            return kb.release_stale_claims(conn, failure_limit=3, signal_fn=sem_sinal)

        def conferir_prazo(prazo):
            # Reabrir o banco para conferir cartão, execução e exclusão do concorrente.
            with connect_closing(db) as outro:
                cartao = kb.get_task(outro, tarefa)
                assert (cartao.status, cartao.current_run_id, cartao.claim_lock) == ("running", rodada, posse)
                assert cartao.claim_expires == EPOCA + prazo
                linha = outro.execute("SELECT status, claim_expires, claim_lock FROM task_runs WHERE id=?",
                                      (rodada,)).fetchone()
                assert tuple(linha) == ("running", EPOCA + prazo, posse)
                assert kb.claim_task(outro, tarefa, ttl_seconds=3) is None
                assert outro.execute("SELECT count(*) FROM task_runs").fetchone()[0] == 1

        def encerrar():
            filho.stdin.close()
            assert filho.wait(timeout=5) == 0
            assert not despacho._worker_alive(filho.pid, marca)

        cmd = [sys.executable, "-I", "-B", "-S", "-c", "import sys; sys.stdin.buffer.read(1)"]
        with (nullcontext(None) if caso == "sem-pid" else subprocess.Popen(
                cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)) as filho:
            if filho is not None:
                despacho._set_worker_pid(conn, tarefa, filho.pid, run_id=rodada, claim_lock=posse)
                linha = conn.execute("SELECT worker_pid, worker_started_at FROM tasks WHERE id=?", (tarefa,)).fetchone()
                pid, marca = linha
                assert pid == filho.pid and marca and marca != despacho.UNVERIFIED_WORKER_FINGERPRINT
                assert despacho._worker_alive(pid, marca)
                if caso == "encerrado":
                    encerrar()
            for agora in (2, 3):
                assert varrer(agora) == 0
                conferir_prazo(3)

            instante = 4
            prazos = []
            if caso in ("vivo", "vivo-curto"):
                for novo in ([904] if caso == "vivo" else [9, 15]):
                    assert filho.poll() is None
                    assert varrer(instante) == varrer(instante) == 0
                    conferir_prazo(novo)
                    prazos.append(novo)
                    instante = novo + 1
                encerrar()
                assert varrer(relogio.agora + 1) == varrer(instante - 1) == 0
                conferir_prazo(instante - 1)

            assert varrer(instante) == 1 and varrer(instante) == 0
            assert len(sinais) == int(caso in ("vivo", "vivo-curto", "encerrado"))
            if caso == "rotulo-br":
                assert filho.poll() is None and despacho._worker_alive(filho.pid, marca)

            eventos = kb.list_events(conn, tarefa)
            extensoes = [e.payload for e in eventos if e.kind == "claim_extended"]
            assert [e["claim_expires_now"] - EPOCA for e in extensoes] == prazos
            assert all(e["reason"] == "pid_alive" for e in extensoes)
            assert sum(e.kind == "reclaimed" for e in eventos) == 1
            atual = kb.get_task(conn, tarefa)
            assert atual.status == "ready" and atual.current_run_id is None and atual.worker_pid is None
            assert conn.execute("SELECT consecutive_failures FROM tasks").fetchone()[0] == 1
            segunda = kb.claim_task(conn, tarefa, ttl_seconds=3)
            assert segunda is not None and segunda.current_run_id != rodada
            assert not kb.complete_task(conn, tarefa, result="tardio", expected_run_id=rodada)
            assert kb.get_task(conn, tarefa).current_run_id == segunda.current_run_id
            assert kb.complete_task(conn, tarefa, result="atual", expected_run_id=segunda.current_run_id)
            if caso == "rotulo-br":
                encerrar()

    with connect_closing(db) as outra:
        assert outra.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert not outra.execute("PRAGMA foreign_key_check").fetchall()
        assert [r[0] for r in outra.execute("SELECT outcome FROM task_runs ORDER BY id")] == ["reclaimed", "completed"]
        final = kb.get_task(outra, tarefa)
        assert final.status == "done" and final.result == "atual"
    print(json.dumps(dict(caso=caso, prazos=prazos, liberacao=instante, execucoes=2, conclusoes=1,
                          python=sys.version.split()[0], sqlite=sqlite3.sqlite_version)), flush=True)


def testar(arquivo):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from ensaios.hermes_acp import central, ponte
    from ensaios.hermes_001.ambiente import BASE, IMAGE

    with TemporaryDirectory(prefix="wolf-posse-") as tmp:
        pasta = Path(tmp)
        comando, env = ponte.docker(pasta)
        imagem = central._cliente(comando, env, "image", "inspect", IMAGE, "--format", "{{.Id}}")
        assert imagem.stdout.strip() == IMAGE.encode()
        with central.ambiente(pasta, arquivo) as volume:
            with tarfile.open(pasta / "hermes.tar.gz") as origem:
                assert origem.pax_headers["comment"] == REVISAO
            assert re.fullmatch(r"wolf-estudo-001-[a-f0-9]{32}", volume)
            for caso in CASOS:
                cid = pasta / (caso + ".cid")
                try:
                    r = subprocess.run([*comando, *BASE[1:], "--cidfile", str(cid), "--network=none", "--init",
                                        "--log-driver=none", "--memory=768m", "--cpus=1", "--user=65534:65534",
                                        "--tmpfs", "/tmp:rw,noexec,nosuid,mode=1777,size=96m", "-e", "HOME=/tmp",
                                        "--mount", f"type=volume,source={volume},target=/runtime,readonly",
                                        "-i", IMAGE, "timeout", "-k", "2", "90", "python", "-I", "-B", "-S",
                                        "-", "--sonda", caso], input=Path(__file__).read_bytes(), env=env,
                                       capture_output=True, timeout=120)
                except (subprocess.TimeoutExpired, KeyboardInterrupt):
                    ponte._parar(comando, env, cid)
                    raise
                if r.returncode:
                    erro = r.stderr.decode(errors="replace")
                    linhas = re.findall(r'File "(?:.*/)?([a-z_]+\.py|<stdin>)", line (\d+)', erro)
                    tipos = re.findall(r'^(\w+(?:Error|Exception))', erro, flags=re.MULTILINE)
                    raise RuntimeError((caso, r.returncode, linhas[-5:], tipos))
                resultado = json.loads(r.stdout)
                assert resultado["caso"] == caso
                print(resultado, flush=True)
        volumes = central._cliente(comando, env, "volume", "ls", "--format", "{{.Name}}")
        assert volume.encode() not in volumes.stdout.splitlines()
    print("OK. Volume descartado.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ative as verificações.")
    if sys.argv[0] == "-" and sys.argv[1:2] == ["--sonda"]:
        sonda(sys.argv[2])
    else:
        parser = ArgumentParser(description=__doc__)
        fonte = parser.add_mutually_exclusive_group(required=True)
        fonte.add_argument("--arquivo", type=Path, help="Arquivo oficial verificado do Hermes v1.0.2.")
        fonte.add_argument("--obter", action="store_true", help="Obter também a distribuição pública fixada.")
        try:
            testar(parser.parse_args().arquivo)
        except (OSError, subprocess.SubprocessError):
            parser.error("Falha de acesso, de preparação ou de prazo no ensaio de renovação.")
