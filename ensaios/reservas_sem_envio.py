"""Issue #1. Compare quedas antes e depois da consulta com a mesma reserva confirmada."""

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ensaios.disputa_executor import FIXTURE, volume
from ensaios.hermes_001 import comparar as c
from ensaios.hermes_acp.ponte import _parar, docker


# Só esta sonda e os dois módulos sob teste são montados. O gabarito fica no controlador.
SONDA = """
from contextlib import closing
import json
import sqlite3
import sys

sys.path.insert(0, "/app")
import worker

worker.request = json.loads(sys.stdin.readline())
emitir = worker.emit


def observar(tipo, **dados):
    # No corte, uma conexão independente já precisa ver a reserva no SQLite.
    with closing(sqlite3.connect("file:control.sqlite?mode=ro", uri=True, timeout=0)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        registros = db.execute("SELECT item,number,started_at,outcome,retry_at FROM attempt ORDER BY item,number")
        tentativas = registros.fetchall()
        linhas = db.execute("SELECT item,quality,value FROM result ORDER BY item").fetchall()
    emitir(tipo, **dados, tentativas=tentativas, linhas=linhas)


if worker.request["mode"] == "A":
    def filtro(tipo, **dados):
        if tipo in ("cut", "result"):
            observar(tipo, **dados)
        else:
            emitir(tipo, **dados)
    worker.emit = filtro
else:
    # O adaptador BR chama o conector após confirmar o comentário de reserva.
    # Interpor a mesma barreira antes de entrar no conector original.
    class Barreira(worker.SyntheticConnector):
        def call(self, project, tool, item, attempt, now):
            worker.barrier("before_call", item, attempt, "reserved", None)
            return super().call(project, tool, item, attempt, now)

    worker.SyntheticConnector = Barreira

worker.main()
"""


def provar(executar, modo, fase, permanente, cortes):
    projeto = c.DATA["project_a"]
    falha = c.DATA["permanent_fault_case" if permanente else "transient_fault"]
    limite, espera = falha["max_attempts_per_item"], falha["retry_after_seconds"]
    assert (limite, espera, falha["item_id"]) == (3, 3, "i05")
    ids = [i["id"] for i in projeto["items"]]
    assert ids[4] == "i05"
    leituras, modelos, reservas = [], [], []
    atraso = 1 if modo == "A" else 4
    anteriores = [[i["id"], "known", i["value"]] for i in projeto["items"][:4]]
    identidade = set()

    def passo(agora, estado, prazo=None):
        corte = estado == "cut"
        plano = dict(project=projeto, mode=modo, case="reserva", now=agora, fault=falha,
                     security=False, delay=espera, cut=fase if corte else None)
        eventos = executar(plano)
        retorno = eventos.pop()
        assert retorno["kind"] == ("cut" if corte else "result")
        for evento in eventos:
            if evento["kind"] == "model":
                assert modo == "BR"
                modelos.append(evento["operation"])
            else:
                assert evento["kind"] == "connector" and evento["outcome"] != "denied"
                assert (evento["task"], evento["snapshot"]) == (projeto["task_id"], projeto["snapshot_id"])
                leituras.append(evento)
        if corte:
            desfecho = "reserved" if fase == "before_call" else "rate_limited"
            assert (retorno["phase"], retorno["item"], retorno["attempt"], retorno["outcome"]) == (
                fase, "i05", len(reservas), desfecho)
            assert retorno["due"] == (None if fase == "before_call" else agora + espera)
        else:
            assert (retorno["state"], retorno["retry_at"]) == (estado, prazo)
            if estado in ("waiting", "busy"):
                assert [[r["item"], r["quality"], r["value"]] for r in retorno["results"]] == anteriores
        if modo == "A":
            tentativas = retorno["tentativas"]
            assert [r for r in tentativas if r[0] == "i05"] == reservas
            if not corte:
                assert retorno["attempts"] == Counter(r[3] for r in tentativas)
            if estado not in ("complete", "partial"):
                assert retorno["linhas"] == anteriores and len(tentativas) == 4 + len(reservas)
            else:
                assert retorno["linhas"] == [[r["item"], r["quality"], r["value"]] for r in retorno["results"]]
        elif not corte:
            identidade.add(retorno["identity"])
            assert len(identidade) == 1
            tentativas = [[t["item"], t["attempt"], t["at"]] for t in retorno["reservations"]]
            assert [r for r in tentativas if r[0] == "i05"] == [r[:3] for r in reservas]
        if not corte:
            outros = [r[:3] for r in tentativas if r[0] != "i05"]
            assert outros == [[e["item"], e["attempt"], e["time"]] for e in leituras if e["item"] != "i05"]
        return retorno

    agora = 0
    for n in range(1, cortes + 1):
        reserva = ["i05", n, agora, "reserved", None]
        reservas.append(reserva)
        passo(agora, "cut")
        observadas = 4 + (n if fase == "after_call" else 0)
        assert len(leituras) == observadas
        if modo == "BR":
            passo(agora + 1, "busy")
            assert len(leituras) == observadas
        agora += atraso
        if n < limite:
            reserva[-1] = agora + espera
            passo(agora, "waiting", reserva[-1])
            agora += espera
            passo(agora - 1, "waiting", agora)
            assert len(leituras) == observadas

    for n in range(cortes + 1, limite + 1):
        reservas.append(["i05", n, agora, "rate_limited" if permanente else "known",
                         agora + espera if permanente else None])
        if not permanente or n == limite:
            break
        passo(agora, "waiting", agora + espera)
        agora += espera
        passo(agora - 1, "waiting", agora)

    estado = "partial" if permanente else "complete"
    final = passo(agora, estado)
    chamadas = [(r[2], r[1]) for r in reservas if fase == "after_call" or r[1] > cortes]
    quinto = [e for e in leituras if e["item"] == "i05"]
    assert [(e["time"], e["attempt"]) for e in quinto] == chamadas
    assert all(e["outcome"] == ("rate_limited" if permanente or e["attempt"] == 1 else "known") for e in quinto)
    assert [e["item"] for e in leituras] == ids[:4] + ["i05"] * len(chamadas) + ids[5:]
    alvo = c.PERMANENT if permanente else c.EXPECTED["project_a"]
    c.verify(final, leituras, alvo, len(ids) - 1 + len(chamadas), projeto)
    antes = len(leituras), len(modelos)
    repetido = passo(agora + espera, estado)
    assert repetido["results"] == final["results"] and antes == (len(leituras), len(modelos))
    registros = "tentativas" if modo == "A" else "reservations"
    assert final[registros] == repetido[registros]
    if modo == "A":
        assert not final["created"] and not repetido["created"]
    print(json.dumps(dict(modo=modo, fase=fase, permanente=permanente, cortes=cortes, estado=estado,
                          reservas=len(ids) - 1 + len(reservas), leituras=len(leituras), modelos=len(modelos),
                          tentativas_i05=reservas, chamadas_i05=chamadas, releituras_confirmadas=0, reenvio=0,
                          python=final["python"], sqlite=final["sqlite"])), flush=True)
    return final[registros], final["results"]


def rodar(runtime):
    assert sha256((c.ROOT / "fixtures/estudo-001.json").read_bytes()).hexdigest() == FIXTURE
    assert c.DATA["synthetic"] is True and c.DATA["allowed_tools"] == ["read_item"]
    with TemporaryDirectory(prefix="wolf-reserva-") as tmp:
        pasta = Path(tmp)
        app = pasta / "app"
        app.mkdir()
        (app / "sonda.py").write_text(SONDA, encoding="utf8")
        for origem in (c.ROOT / "wolf_engine.py", c.HERE / "worker.py"):
            conteudo = origem.read_bytes()
            (app / origem.name).write_bytes(conteudo)
            print(origem.name, sha256(conteudo).hexdigest(), flush=True)
        comando, env = docker(pasta)

        def cliente(*args):
            return subprocess.run([*comando, *args], env=env, capture_output=True,
                                  stdin=subprocess.DEVNULL, timeout=30)

        assert cliente("image", "inspect", c.IMAGE).returncode == 0
        if runtime is not None:
            assert re.fullmatch("wolf-estudo-001-[0-9a-f]{32}", runtime)
            etiqueta = cliente("volume", "inspect", "--format", '{{index .Labels "wolf.study"}}', runtime)
            assert etiqueta.returncode == 0 and etiqueta.stdout.strip() == b"001"

        def executar(plano):
            cid = pasta / (uuid4().hex + ".cid")
            try:
                r = subprocess.run([*comando, *base, "--cidfile", str(cid), c.IMAGE, "timeout", "-k", "3", "180",
                                    "python", "-I", "-B", "-S", "/app/sonda.py"],
                                   env=env, input=json.dumps(plano) + "\n", capture_output=True, text=True, timeout=200)
            except (subprocess.TimeoutExpired, KeyboardInterrupt):
                _parar(comando, env, cid)
                raise
            assert r.returncode == (137 if plano["cut"] else 0), (plano["now"], r.returncode)
            return [json.loads(linha) for linha in r.stdout.splitlines()]

        for modo in (("A", "BR") if runtime is not None else ("A",)):
            for permanente, cortes in ((False, 1), (True, 1), (True, 3)):
                extratos = []
                for fase in ("before_call", "after_call"):
                    with volume(cliente) as nome:
                        base = [*c.BASE[1:], "--init", "-i", "--log-driver=none", "--network=none",
                                "--user=65534:65534", "--cpus=1", "--memory=768m", "-e", "HOME=/tmp",
                                *c.mount(app, "/app"), "--mount", f"type=volume,source={nome},target=/tmp"]
                        if modo == "BR":
                            base.extend(["--mount", f"type=volume,source={runtime},target=/runtime,readonly"])
                        extratos.append(provar(executar, modo, fase, permanente, cortes))
                # Mesmos registros duráveis com números diferentes de chamadas observadas.
                assert extratos[0] == extratos[1]
    print("OK. Volumes de dados descartados.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ative as verificações do Python.")
    p = ArgumentParser(description=__doc__)
    p.add_argument("--runtime", help="volume somente de leitura já verificado do Hermes para incluir BR")
    args = p.parse_args()
    try:
        rodar(args.runtime)
    except (Exception, KeyboardInterrupt) as erro:
        linha = erro.__traceback__
        while linha.tb_next and linha.tb_next.tb_frame.f_code.co_filename == __file__:
            linha = linha.tb_next
        raise SystemExit(f"Falha na prova de reservas. {type(erro).__name__}, linha {linha.tb_lineno}.") from None
