"""Issue #1. Matar o servidor MCP entre a leitura de i05 e a resposta ao cliente."""

from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
from inspect import getsource
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


RAIZ = Path(__file__).resolve().parents[2]
SERVIDOR = "integrations/mcp/servidor.py"
REVISAO = "824f6e99be3f05d0ccc981f1bad2d80badf64d980f9ba32051d96e69d44819e2"
CHAMADA = "        qualidade, valor, ate = fonte.call(projeto, nome, item, tentativa, agora)\n"
OBSERVAR = """
        import signal
        # A leitura acabou. Ainda não foi construída a resposta MCP.
        with open("/tmp/observado.jsonl", "a", encoding="ascii") as log:
            log.write(json.dumps(dict(project=projeto, task=job.scope[1], snapshot=job.scope[2], item=item,
                                      attempt=tentativa, time=agora, tool=nome, version=1, outcome=qualidade)) + "\\n")
            log.flush()
            os.fsync(log.fileno())
        if item == "i05" and tentativa == 1:
            os.kill(os.getpid(), signal.SIGKILL)
"""


def sonda():
    """Processo pai. O arquivo do observador só é lido depois de sair do executor."""
    from contextlib import closing
    import json
    import os
    from pathlib import Path
    import sqlite3
    import sys

    assert os.geteuid() == 65534 and os.listdir("/sys/class/net") == ["lo"]
    assert not Path("/app/fixtures").exists()
    sys.path.insert(0, "/app")
    from wolf_engine import Job, run_job
    from integrations.mcp.conector import Conector, FalhaMCP

    plano = json.load(sys.stdin)
    tarefa = Job.from_source(plano["fonte"], plano["falha"], recovery_seconds=3)
    banco = Path("/var/tmp") / (plano["caso"] + ".sqlite")
    log = Path("/tmp/observado.jsonl")
    assert not log.exists()
    recibos, filhos = [], []

    def transporte(direcao, metodo):
        if (direcao, metodo) == ("envio", "server/discover"):
            filhos.append(canal._filho)

    resultado = None
    try:
        with Conector(tarefa, audit=recibos.append, transporte=transporte, sob_demanda=True) as canal:
            resultado = run_job(banco, tarefa, plano["agora"], connector=canal,
                                dispatch=canal.despachar, audit=recibos.append)
    except FalhaMCP:
        assert plano["agora"] == 0 and len(filhos) == 1 and filhos[0].returncode == -9
    fisicas = [json.loads(l) for l in log.read_text("ascii").splitlines()] if log.exists() else []
    with closing(sqlite3.connect(banco.as_uri() + "?mode=ro", uri=True, timeout=0)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert db.execute("SELECT * FROM job").fetchall() == [(*tarefa.scope, tarefa.digest())]
        reservas = db.execute("SELECT item,number,started_at,outcome,retry_at FROM attempt ORDER BY item,number")
        linhas = db.execute("SELECT item,quality,value FROM result ORDER BY item")
        print(json.dumps(dict(fisicas=fisicas, recibos=recibos, envios=canal.mensagens, respostas=canal.respostas,
                              filhos=[f.returncode for f in filhos], resultado=resultado, linhas=linhas.fetchall(),
                              reservas=reservas.fetchall(), python=sys.version.split()[0], sqlite=sqlite3.sqlite_version)))


def conferir(rodar, ref, permanente):
    caso = "permanente" if permanente else "normal"
    fonte = ref.DATA["project_a"]
    falha = ref.DATA["permanent_fault_case"] if permanente else None
    esperado = ref.PERMANENT if permanente else ref.EXPECTED["project_a"]
    instantes = [0, 1, 3, 4, 6, 7, 9] if permanente else [0, 1, 3, 4, 9]
    ordem = [r["id"] for r in fonte["items"]]
    fisicas, validas, anteriores = [], [], {}
    encerrada = None
    for t in instantes:
        plano = dict(modo="despacho", fonte=fonte, falha=falha, caso=caso, agora=t, corte=None)
        d = rodar(plano)
        consultas = d["fisicas"]
        aceitas = d["recibos"]
        assert all(e["time"] == t and e["item"] not in anteriores for e in consultas)
        assert aceitas == (consultas[:-1] if t == 0 else consultas)
        assert d["filhos"] == ([-9] if t == 0 else [0] if consultas else [])
        for nome, eventos in (("envios", consultas), ("respostas", aceitas)):
            assert d[nome] == ({"server/discover": 1, "tools/list": 1, "tools/call": len(eventos)} if consultas else {})
        fisicas.extend(consultas)
        validas.extend(aceitas)
        reservas = d["reservas"]
        assert len(reservas) == len(fisicas)
        for e, (item, n, hora, desfecho, prazo) in zip(fisicas, reservas, strict=True):
            assert (item, n, hora) == (e["item"], e["attempt"], e["time"])
            if (item, n) == ("i05", 1):
                assert e["outcome"] == ("rate_limited" if permanente else "known")
                assert (desfecho, prazo) == ("reserved", None if t == 0 else 4)
            else:
                assert desfecho == e["outcome"]
                assert prazo == (hora + 3 if desfecho == "rate_limited" else None)
        linhas = {item: (q, v) for item, q, v in d["linhas"]}
        assert len(linhas) == len(d["linhas"]) and anteriores.items() <= linhas.items()
        anteriores = linhas
        s = d["resultado"]
        if t == 0:
            assert s is None and [e["item"] for e in consultas] == ordem[:5] and list(linhas) == ordem[:4]
        else:
            assert not s["created"] and s["attempts"] == dict(Counter(r[3] for r in reservas))
            assert s["results"] == [dict(item=i, quality=q, value=v) for i, q, v in d["linhas"]]
            if t in (1, 3, 6, 9):
                assert not consultas
            if t in (1, 3) or permanente and t in (4, 6):
                assert (s["state"], s["retry_at"], list(linhas)) == ("waiting", 4 if t < 4 else 7, ordem[:4])
            elif t == 9:
                assert s == encerrada
            else:
                encerrada = s
        print(caso, t, "filho", d["filhos"], "fisicas", len(consultas), "validadas", len(aceitas),
              "resultados", len(linhas), "prazo", s and s["retry_at"], flush=True)
    ref.verify(encerrada, fisicas, esperado, 12 if permanente else 11, fonte)
    instantes_alvo = [0, 4, 7] if permanente else [0, 4]
    assert [e["item"] for e in fisicas] == ordem[:4] + ["i05"] * len(instantes_alvo) + ordem[5:]
    assert [(e["attempt"], e["time"]) for e in fisicas if e["item"] == "i05"] == list(enumerate(instantes_alvo, 1))
    assert all(e["attempt"] == 1 for e in fisicas if e["item"] != "i05")
    assert len(validas) == len(fisicas) - 1
    print(caso, d["python"], d["sqlite"], encerrada["state"], "total", len(fisicas), len(validas), flush=True)


def testar():
    sys.path.insert(0, str(RAIZ))
    from ensaios.mcp_001 import comparar
    from ensaios.disputa_executor import volume
    from ensaios.hermes_acp.ponte import docker, _parar
    from ensaios.validar import IMAGE

    bruto = (RAIZ / "fixtures/estudo-001.json").read_bytes().replace(b"\r\n", b"\n")
    assert sha256(bruto).hexdigest() == "99677a14e90b6ac511f76850d728bba527080d60539a986fac0c7ee5d2f35ce9"
    from ensaios.hermes_001 import comparar as ref

    with TemporaryDirectory(prefix="wolf-canal-") as tmp, ExitStack() as pilha:
        pasta = Path(tmp) / "app"
        assert SERVIDOR in comparar.MODULOS
        for nome in comparar.MODULOS:
            destino = pasta / nome
            destino.parent.mkdir(parents=True, exist_ok=True)
            dados = (RAIZ / nome).read_bytes().replace(b"\r\n", b"\n")
            if nome == SERVIDOR:
                assert sha256(dados).hexdigest() == REVISAO and dados.count(CHAMADA.encode()) == 1
                dados = dados.replace(CHAMADA.encode(), (CHAMADA + OBSERVAR).encode())
            destino.write_bytes(dados)
            print(nome, sha256(dados).hexdigest(), flush=True)
        (pasta / "sonda.py").write_text(getsource(sonda) + "\nsonda()\n", encoding="utf8", newline="\n")
        comando, env = docker(tmp)

        def cliente(*args, dados=None):
            return subprocess.run([*comando, *args], env=env, capture_output=True, timeout=90,
                                  input=dados, stdin=subprocess.DEVNULL if dados is None else None)

        volumes = {("despacho", "alpha"): pilha.enter_context(volume(cliente))}

        def rodar(plano):
            assert "expected" not in json.dumps(plano)
            return comparar.executar(cliente, volumes, pasta, lambda cid: _parar(comando, env, cid), IMAGE, plano)

        conferir(rodar, ref, False)
        conferir(rodar, ref, True)
    print("OK. Volume descartado.")


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:]:
        raise SystemExit("Use python -I -B -S ensaios/mcp_001/perda_canal.py")
    try:
        testar()
    except (OSError, subprocess.SubprocessError):
        raise SystemExit("Falha de acesso ao ambiente local ou prazo esgotado.") from None
