"""Cortes na fila do aplicativo empacotado, sem montar o repositório ou o perfil."""

import json
import os
from pathlib import Path
import signal
import sys

CASOS = (
    ("before_call", "nenhuma", 4, 10, [4]),
    ("before_commit", "nenhuma", 4, 11, [0, 1]),
    ("after_commit", "nenhuma", 5, 10, [0]),
    ("after_call", "transitoria", 4, 11, [0, 4]),
    ("after_call", "permanente", 4, 12, [0, 4, 7]),
    ("after_commit", "permanente", 4, 12, [0, 3, 6]),
)


def executar(indice, cortar):
    if os.geteuid() == 0 or set(os.listdir("/sys/class/net")) != {"lo"}:
        raise RuntimeError("Condições de isolamento inválidas.")
    sys.path.insert(0, "/app/WOLF.pyzw")
    from packages.orchestration.fila import Fila
    from packages.missions.cenarios import carregar

    fase, fonte, confirmados, total, esperado = CASOS[indice]
    t = 0 if cortar else 1
    f = Fila(Path("/tmp") / f"cenario-{indice}", "teste", "alpha", relogio=lambda: t)
    codigo = "batch-01"
    if cortar:
        def interromper(ponto, item, numero, desfecho, prazo):
            if ponto == fase and item == "i05" and numero == 1:
                print(json.dumps([ponto, item, numero]), flush=True)
                os.kill(os.getpid(), signal.SIGKILL)

        for nome, erro in ((codigo, fonte), ("outra", "nenhuma")):
            s = f.nova(nome, fonte=erro)
            f.agir(nome, "autorizar", s["pedido"])
        f.agir(codigo, "avancar", f.ver(codigo)["pedido"], corte=interromper)
        raise RuntimeError("Corte não atingido")

    s = f.ver(codigo)
    anteriores = s["resultados"]
    assert len(anteriores) == confirmados and f.cota()["gasto"] == 5
    if fase == "after_commit" and fonte == "permanente":
        assert s["estado"] == "espera" and s["proximo"] == 3 and "avancar" not in s["acoes"]
        posicao = f.coleta(codigo)
        assert posicao["leituras"] == 5 and posicao["proximo"] == posicao["tentativas"][-1]["proximo"] == 3
    if fase == "before_call":
        assert s["acoes"] == ["reconciliar_cota"] and f.cota()["pendentes"] == 1
        assert "avancar" not in f.ver("outra")["acoes"]
        s = f.agir(codigo, "reconciliar_cota", s["pedido"])
        assert s["proximo"] == 4
    if fonte != "nenhuma" or fase == "before_call":
        b = f.processar("outra", f.ver("outra")["pedido"])
        assert b["leituras"] == 0 and b["proximo"] == (4 if fase == "before_call" else 3)
    for t in range(1, 12):
        s = f.ver(codigo)
        if "avancar" in s["acoes"]:
            s = f.processar(codigo, s["pedido"])
        if s["estado"] == "aprovacao":
            break
        assert s["estado"] == "espera" and s["proximo"] > t
    assert s["estado"] == "aprovacao" and s["consolidacoes"] == 1
    s = f.agir(codigo, "aprovar", s["pedido"])
    assert s["estado"] == "concluida" and s["chamadas"] == 0
    assert s["resultados"][:confirmados] == anteriores
    assert s["leituras"] == total and not f.cota()["pendentes"]
    leituras = [r for r in s["trilha"] if "tool" in r]
    instantes = [r["time"] for r in leituras if r["item"] == "i05"]
    tentativas = [r["attempt"] for r in leituras if r["item"] == "i05"]
    assert instantes == esperado
    assert tentativas == ([2] if fase == "before_call" else list(range(1, len(esperado) + 1)))
    assert all(sum(e["item"] == r["item"] for e in leituras) == 1 for r in anteriores)
    dados = carregar("alpha", fonte).items
    assert len(s["resultados"]) == len(dados) == 10
    for r, (item, valor) in zip(s["resultados"], dados):
        falha = fonte == "permanente" and item == "i05"
        assert r == dict(item=item, quality="failed" if falha else "missing" if valor is None else "known",
                         value=None if falha else valor)
    print(json.dumps(dict(confirmados=confirmados, leituras=total, tentativas=tentativas, instantes=instantes,
                          retomada=t, coleta=s["coleta"], consolidacoes=s["consolidacoes"])))


def testar():
    import shutil
    import subprocess
    from tempfile import TemporaryDirectory
    from uuid import uuid4
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import aplicativo
    from validar import IMAGE

    with TemporaryDirectory(prefix="wolf-kit-") as tmp:
        pasta = Path(tmp)
        (pasta / "WOLF.pyzw").write_bytes(aplicativo())
        shutil.copyfile(__file__, pasta / "cortar.py")
        volume = "wolf-central-" + uuid4().hex
        criado = subprocess.check_output(["docker", "volume", "create", "--label", "wolf.study=local", volume],
                                         text=True, timeout=60).strip()
        if criado != volume:
            raise RuntimeError("Volume de teste inesperado")
        try:
            cmd = ["docker", "run", "--rm", "--pull=never", "--init", "--read-only", "--network=none",
                   "--cap-drop=ALL", "--security-opt=no-new-privileges", "--cpus=1", "--memory=128m",
                   "--pids-limit=32", "--user=65534:65534", "-e", "HOME=/tmp",
                   "--mount", f"type=bind,source={pasta},target=/app,readonly",
                   "--mount", f"type=volume,source={volume},target=/tmp",
                   IMAGE, "python", "-I", "-B", "-S", "/app/cortar.py"]
            for i, (fase, fonte, *_) in enumerate(CASOS):
                for cortar in (1, 0):
                    r = subprocess.run([*cmd, str(i), str(cortar)], stdout=subprocess.PIPE, text=True, timeout=90)
                    assert r.returncode == (137 if cortar else 0), (fase, fonte, r.returncode)
                    info = json.loads(r.stdout)
                    if cortar:
                        assert info == [fase, "i05", 1]
                print(fase, fonte, 137, json.dumps(info), flush=True)
        finally:
            subprocess.run(["docker", "volume", "rm", volume], check=True, timeout=60, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Execute com verificações habilitadas.")
    if len(sys.argv) == 3:
        executar(int(sys.argv[1]), bool(int(sys.argv[2])))
    else:
        testar()
