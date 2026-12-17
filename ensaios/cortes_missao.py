"""Cortes da prova integrada em contêineres distintos. Usa só a imagem local de validar.py."""

import json
import os
from pathlib import Path
import signal
import sys

CORTES_REVISAO = ("antes_recibo_revisao", "apos_revisao")


def worker():
    sys.path.insert(0, "/app")
    from packages.missions.fluxo import Missao, Plano
    from wolf_engine import Job

    entrada = json.load(sys.stdin)
    falha = entrada["falha"]
    job = Job.from_source(entrada["projeto"], falha, recovery_seconds=3 if falha else 0)
    m = Missao(Path("/tmp") / entrada["caso"], job, Plano(adaptador=entrada["adaptador"], modo="delegado"))
    fase = entrada["fase"]
    if Path("/app/fixtures").exists() or os.geteuid() == 0 or set(os.listdir("/sys/class/net")) != {"lo"}:
        raise RuntimeError("ambiente inválido")

    def cortar(ponto, item, numero, desfecho, prazo):
        if ponto == fase and item in ("i05", None):
            print(json.dumps([fase, numero, desfecho]), flush=True)
            os.kill(os.getpid(), signal.SIGKILL)

    def agir(acao, agora, corte=None):
        s = m.ver()
        return m.agir(acao, agora, s["dono"], s["pedido"], corte=corte)

    if entrada["cortar"]:
        agir("autorizar", 0)
        if fase in CORTES_REVISAO:
            agir("avancar", 0)
        agir("avancar", 0, cortar)
        raise RuntimeError("corte não atingido")

    antes = m.ver()
    s = antes
    if fase in CORTES_REVISAO:
        assert (s["estado"], s["chamadas"], s["unidades"], s["acoes"]) == (
            "incerta", None, None, ["reconciliar", "cancelar"])
        s = agir("reconciliar", 1)
        if fase == "apos_revisao":
            assert s["reconciliacao"] == "confirmado" and s["unidades"] == 2
            agir("avancar", 1)
            s = agir("aprovar", 1)
        else:
            assert s["reconciliacao"] == "ausente" and s["unidades"] is None
    else:
        for instante in (1, 3, 4, 6, 7) if falha else (1,):
            s = agir("avancar", instante)
        for acao in ("avancar", "avancar", "aprovar"):
            s = agir(acao, s["agora"])
    leituras = [e for e in s["trilha"] if "tool" in e]
    print(json.dumps(dict(estado=s["estado"], consolidacoes=s["consolidacoes"], coleta=s["coleta"],
                          resultados=s["resultados"], confirmados=[r["item"] for r in antes["resultados"]],
                          chamadas=s["chamadas"], acoes=s["acoes"], repetidos=s["repetidos"],
                          leituras=[[r["item"], r["attempt"], r["time"]] for r in leituras])))


def verificar():
    import shutil
    import subprocess
    from tempfile import TemporaryDirectory
    from uuid import uuid4

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from validar import ARQUIVOS, IMAGE, ROOT
    if not __debug__:
        raise RuntimeError("retire -O")
    fixture = json.loads((ROOT / "fixtures/estudo-001.json").read_text(encoding="utf-8"))
    assert fixture["synthetic"] is True and fixture["allowed_tools"] == ["read_item"]
    projeto = fixture["project_a"]
    permanente = fixture["permanent_fault_case"]
    esperado = permanente.pop("expected")["project_a"]
    fases = {"before_commit": [1, "known"], "after_commit": [1, "known"],
             "after_call": [1, "rate_limited"], **{fase: [None, None] for fase in CORTES_REVISAO}}
    with TemporaryDirectory(prefix="wolf-cortes-") as tmp:
        pasta = Path(tmp)
        for nome in (*ARQUIVOS, "ensaios/cortes_missao.py"):
            if nome != "wolf_engine.py" and not nome.startswith(("packages/missions/", "ensaios/cortes_")):
                continue
            destino = pasta / nome
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / nome, destino)
        volume = "wolf-prova-" + uuid4().hex
        criado = subprocess.check_output(["docker", "volume", "create", "--label", "wolf.study=local", volume],
                                         text=True, timeout=60).strip()
        if criado != volume:
            raise RuntimeError("volume de teste inesperado")
        try:
            cmd = ["docker", "run", "--rm", "-i", "--pull=never", "--init", "--read-only", "--network=none",
                   "--cap-drop=ALL", "--security-opt=no-new-privileges", "--cpus=1", "--memory=128m",
                   "--pids-limit=32", "--user=65534:65534", "-e", "HOME=/tmp",
                   "--mount", f"type=bind,source={pasta},target=/app,readonly",
                   "--mount", f"type=volume,source={volume},target=/tmp",
                   IMAGE, "python", "-I", "-B", "-S", "/app/ensaios/cortes_missao.py", "--worker"]
            for adaptador in ("direto", "eventos"):
                for fase, marco in fases.items():
                    falha = permanente if fase == "after_call" else None
                    for cortar in (True, False):
                        entrada = dict(projeto=projeto, falha=falha, caso=adaptador + fase,
                                       adaptador=adaptador, fase=fase, cortar=cortar)
                        r = subprocess.run(cmd, input=json.dumps(entrada), stdout=subprocess.PIPE,
                                           text=True, timeout=120)
                        assert r.returncode == (137 if cortar else 0), (fase, r.returncode)
                        s = json.loads(r.stdout)
                        if cortar:
                            assert s == [fase, *marco]
                    leituras = s["leituras"]
                    ids = [r["id"] for r in projeto["items"]]
                    n = 10 if fase in CORTES_REVISAO else (5 if fase == "after_commit" else 4)
                    assert s["confirmados"] == ids[:n]
                    assert not set(s["confirmados"]).intersection(r[0] for r in leituras[5 if n < 10 else 10:])
                    assert len(leituras) == (esperado["read_calls"] if falha else 10 + (fase == "before_commit"))
                    assert s["repetidos"] == (len(leituras) if adaptador == "eventos" else 0)
                    if falha:
                        assert [r[1:] for r in leituras if r[0] == "i05"] == [[1, 0], [2, 4], [3, 7]]
                    assert s["coleta"] == ("partial" if falha else "complete")
                    assert len(s["resultados"]) == len(ids)
                    for dado, resultado in zip(projeto["items"], s["resultados"]):
                        perdeu = falha and dado["id"] in esperado["failed"]
                        qualidade = "failed" if perdeu else "missing" if dado["value"] is None else "known"
                        assert resultado == dict(item=dado["id"], quality=qualidade,
                                                 value=None if perdeu else dado["value"])
                    if fase == "antes_recibo_revisao":
                        assert (s["estado"], s["chamadas"], s["acoes"], s["consolidacoes"]) == (
                            "incerta", None, ["reconciliar", "cancelar"], 0)
                    else:
                        assert (s["estado"], s["consolidacoes"], s["chamadas"]) == ("concluida", 1, 1)
                    print(adaptador, fase, 137, len(leituras), s["estado"], s["consolidacoes"], flush=True)
        finally:
            subprocess.run(["docker", "volume", "rm", volume], check=True, timeout=60, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        worker()
    else:
        verificar()
