"""Disputa de uma mesma tarefa em dois contêineres Linux. Apenas a fixture da Issue #1."""

from collections import Counter
from contextlib import closing, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Timer
from time import sleep
from uuid import uuid4


FIXTURE = "ef96400361338d08e84801d7c2b63c34f5a11a37e99acca7bab8f936f9677aba"
# Barreira, falha permanente, número da tentativa de i05 a interromper.
CASOS = (("durante", False, 1), ("before_commit", False, 1), ("after_commit", False, 1),
         ("after_call", True, 1), ("after_commit", True, 1), ("after_call", True, 3))


def emitir(**dados):
    print(json.dumps(dados), flush=True)


def processo():
    """Só o controlador tem o gabarito. Cada mensagem solicita um avanço do relógio."""
    assert os.geteuid() == 65534 and set(os.listdir("/sys/class/net")) == {"lo"}
    sys.path.insert(0, "/app")
    from wolf_engine import Job, WorkerBusy, run_job

    plano = json.loads(sys.stdin.readline())
    falha = plano["falha"]
    tarefa = Job.from_source(plano["projeto"], falha, recovery_seconds=falha["retry_after_seconds"] if falha else 0)
    banco = Path("/tmp/estado.sqlite")
    emitir(python=sys.version.split()[0], sqlite=sqlite3.sqlite_version)

    def barreira(fase, item, numero, desfecho, prazo):
        if item == "i05" and [fase, numero] == plano["corte"]:
            emitir(corte=fase, chamadas=chamadas)
            # Só o controlador da prova libera o corte, depois das recusas do outro processo.
            if sys.stdin.readline() != "interromper\n":
                raise RuntimeError("Controle interrompido.")
            os.kill(os.getpid(), signal.SIGKILL)

    def observar(evento):
        chamadas.append(evento)
        # A auditoria ocorre dentro de LocalConnector.call, antes de devolver a resposta.
        barreira("durante", evento["item"], evento["attempt"], evento["outcome"], None)

    while linha := sys.stdin.readline():
        chamadas = []
        try:
            resultado = run_job(banco, tarefa, int(linha), audit=observar, checkpoint=barreira)
        except WorkerBusy:
            resultado = {"state": "WorkerBusy"}
        # Conferir as confirmações e reservas visíveis em outra conexão, inclusive durante o corte.
        with closing(sqlite3.connect("file:/tmp/estado.sqlite?mode=ro", uri=True, timeout=0)) as db:
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            assert not db.execute("PRAGMA foreign_key_check").fetchall()
            itens = db.execute("SELECT item FROM result ORDER BY item").fetchall()
            reservas = db.execute("SELECT item, number, started_at, outcome, retry_at FROM attempt "
                                  "ORDER BY item, number").fetchall()
        emitir(resultado=resultado, chamadas=chamadas, itens=[r[0] for r in itens], reservas=reservas)


def enviar(filho, linha):
    filho.stdin.write((str(linha) + "\n").encode("ascii"))
    filho.stdin.flush()


def ler(filho):
    linha = filho.stdout.readline(16385)
    assert linha.endswith(b"\n") and len(linha) <= 16384
    return json.loads(linha)


@contextmanager
def volume(cliente):
    nome = "wolf-disputa-" + uuid4().hex
    r = cliente("volume", "create", "--label", "wolf.study=001", nome)
    assert r.returncode == 0 and r.stdout.strip() == nome.encode()
    try:
        yield nome
    finally:
        for tentativa in range(10):
            remocao = cliente("volume", "rm", nome)
            if remocao.returncode == 0:
                break
            if b"volume is in use" not in remocao.stderr.lower() or tentativa == 9:
                raise RuntimeError("Falha ao descartar o volume de teste.")
            sleep(0.5)
        resto = cliente("volume", "ls", "--format", "{{.Name}}")
        assert resto.returncode == 0 and nome.encode() not in resto.stdout.splitlines()


@contextmanager
def executor(docker, env, base, pasta, plano):
    from ensaios.hermes_acp.ponte import _parar
    from ensaios.hermes_001.comparar import IMAGE

    cid = pasta / (uuid4().hex + ".cid")
    comando = [*docker, *base, "--cidfile", str(cid), IMAGE, "timeout", "-k", "2", "100",
               "python", "-I", "-B", "-S", "/app/disputa_executor.py", "--processo"]
    with subprocess.Popen(comando, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as filho:
        vigia = Timer(120, filho.kill)
        vigia.start()
        try:
            enviar(filho, json.dumps(plano))
            yield filho
        finally:
            vigia.cancel()
            vigia.join()
            if filho.poll() is None or filho.returncode not in (0, 137):
                try:
                    _parar(docker, env, cid)
                finally:
                    if filho.poll() is None:
                        filho.kill()


def disputar(iniciar, fase, permanente, numero):
    from ensaios.hermes_001.comparar import DATA, EXPECTED, PERMANENT, verify

    projeto = DATA["project_a"]
    falha = DATA["permanent_fault_case"] if permanente else None
    plano = dict(projeto=projeto, falha=falha)
    chamadas = []
    ids = [r["id"] for r in projeto["items"]]
    agora = (numero - 1) * 3
    confirmado = fase == "after_commit"
    anteriores = ids[:5 if confirmado and not permanente else 4]

    with iniciar(dict(plano, corte=[fase, numero])) as dono, iniciar(dict(plano, corte=None)) as outro:
        versoes = ler(dono)
        assert ler(outro) == versoes
        for instante in range(0, agora, 3):
            enviar(dono, instante)
            dados = ler(dono)
            assert (dados["resultado"]["state"], dados["resultado"]["retry_at"]) == ("waiting", instante + 3)
            chamadas.extend(dados["chamadas"])
        enviar(dono, agora)
        corte = ler(dono)
        assert corte["corte"] == fase
        chamadas.extend(corte["chamadas"])
        assert [e["item"] for e in chamadas] == ids[:4] + ["i05"] * numero
        assert chamadas[-1]["outcome"] == ("rate_limited" if permanente else "known")
        for instante in (agora, agora + 86400):
            enviar(outro, instante)
            disputa = ler(outro)
            assert disputa["resultado"] == {"state": "WorkerBusy"} and not disputa["chamadas"]
            assert disputa["itens"] == anteriores and len(disputa["reservas"]) == len(chamadas)
            desfecho = chamadas[-1]["outcome"] if confirmado else "reserved"
            prazo = agora + 3 if permanente and confirmado else None
            assert disputa["reservas"][-1] == ["i05", numero, agora, desfecho, prazo]
            if instante == agora:
                inicial = disputa
            else:
                assert disputa == inicial
            assert dono.poll() is None
        enviar(dono, "interromper")
        assert dono.wait(12) == 137 and not dono.stdout.read(1)

        def retomar(instante, estado, prazo=None):
            enviar(outro, instante)
            dados = ler(outro)
            resultado = dados["resultado"]
            assert not resultado["created"] and (resultado["state"], resultado["retry_at"]) == (estado, prazo)
            assert not set(anteriores).intersection(e["item"] for e in dados["chamadas"])
            chamadas.extend(dados["chamadas"])
            return dados

        if permanente and numero == 1:
            prazo = 3 if confirmado else 4
            for instante in (1, prazo - 1):
                espera = retomar(instante, "waiting", prazo)
                assert espera["itens"] == anteriores and not espera["chamadas"]
            assert len(retomar(prazo, "waiting", prazo + 3)["chamadas"]) == 1
            assert not retomar(prazo + 2, "waiting", prazo + 3)["chamadas"]
            fim = prazo + 3
            instantes = [0, prazo, fim]
        else:
            fim = agora + 1
            instantes = [0, 3, 6] if permanente else ([0] if confirmado else [0, fim])
        estado = "partial" if permanente else "complete"
        final = retomar(fim, estado)
        assert final["itens"] == ids
        assert retomar(fim + 86400, estado) == dict(final, chamadas=[])
        outro.stdin.close()
        assert outro.wait(12) == 0 and not outro.stdout.read(1)

    alvo = PERMANENT if permanente else EXPECTED["project_a"]
    verify(final["resultado"], chamadas, alvo, 9 + len(instantes), projeto)
    assert [e["item"] for e in chamadas] == ids[:4] + ["i05"] * len(instantes) + ids[5:]
    assert [(e["attempt"], e["time"]) for e in chamadas if e["item"] == "i05"] == list(enumerate(instantes, 1))
    assert len(instantes) <= DATA["permanent_fault_case"]["max_attempts_per_item"]
    assert final["resultado"]["attempts"] == Counter(r[3] for r in final["reservas"])
    for evento, registro in zip(chamadas, final["reservas"], strict=True):
        assert evento["task"] == projeto["task_id"] and evento["snapshot"] == projeto["snapshot_id"]
        assert registro[:3] == [evento["item"], evento["attempt"], evento["time"]]
        perdido = registro[:2] == ["i05", numero] and not confirmado
        if perdido:
            # A última reserva sem saldo dispensa agendamento. Nas demais, a recuperação
            # parte de 1, com espera 0 para valor conhecido e 3 para possível 429.
            assert registro[3:] == ["reserved", None if numero == 3 else (4 if permanente else 1)]
        else:
            proximo = evento["time"] + 3 if evento["outcome"] == "rate_limited" else None
            assert registro[3:] == [evento["outcome"], proximo]
    emitir(**versoes, fase=fase, permanente=permanente, tentativa=numero, ocupados=2, leituras=len(chamadas),
           confirmados_antes=len(anteriores), releituras_confirmadas=0, i05=instantes, estado=estado)


def provar():
    raiz = Path(__file__).resolve().parents[1]
    assert sha256((raiz / "fixtures/estudo-001.json").read_bytes()).hexdigest() == FIXTURE
    sys.path.insert(0, str(raiz))
    from ensaios.hermes_acp.ponte import docker
    from ensaios.hermes_001.comparar import BASE, DATA, IMAGE, mount

    assert DATA["synthetic"] is True and DATA["allowed_tools"] == ["read_item"]
    with TemporaryDirectory(prefix="wolf-disputa-") as tmp:
        pasta = Path(tmp)
        app = pasta / "app"
        app.mkdir()
        for origem in (Path(__file__), raiz / "wolf_engine.py"):
            (app / origem.name).write_bytes(origem.read_bytes())
        comando, env = docker(pasta)

        def cliente(*args):
            return subprocess.run([*comando, *args], env=env, capture_output=True,
                                  stdin=subprocess.DEVNULL, timeout=30)

        assert cliente("image", "inspect", IMAGE).returncode == 0
        emitir(imagem=IMAGE, executor=sha256((app / "wolf_engine.py").read_bytes()).hexdigest())
        for caso in CASOS:
            with volume(cliente) as nome:
                base = [*BASE[1:], "--init", "-i", "--log-driver=none", "--network=none",
                        "--user=65534:65534", "--cpus=1", "--memory=128m", "-e", "HOME=/tmp",
                        *mount(app, "/app"), "--mount", f"type=volume,source={nome},target=/tmp"]
                disputar(lambda plano: executor(comando, env, base, pasta, plano), *caso)
    print("OK. Volumes descartados.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Execute sem -O para habilitar as verificações.")
    if sys.argv[1:] == ["--processo"]:
        processo()
    elif not sys.argv[1:]:
        try:
            provar()
        except (Exception, KeyboardInterrupt) as erro:
            linha = erro.__traceback__
            while linha.tb_next and linha.tb_next.tb_frame.f_code.co_filename == __file__:
                linha = linha.tb_next
            raise SystemExit(f"Falha na prova de disputa. {type(erro).__name__}, linha {linha.tb_lineno}.") from None
    else:
        raise SystemExit("Execute o ensaio sem argumentos.")
