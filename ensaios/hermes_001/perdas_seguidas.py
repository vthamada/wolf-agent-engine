"""Interrompe as três respostas 429 do mesmo item, sempre no mesmo volume local."""

from argparse import ArgumentParser
from contextlib import ExitStack
import json
from pathlib import Path
import re
import subprocess
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ensaios.hermes_001 import comparar as c


def prova(modo, runtime):
    projeto = c.DATA["project_a"]
    falha = c.DATA["permanent_fault_case"]
    limite = falha["max_attempts_per_item"]
    espera = falha["retry_after_seconds"]
    assert (limite, espera) == (3, 3)
    atraso = 4 if modo == "BR" else 1
    leituras, modelos = [], []
    with ExitStack() as pilha:
        estado = c.volume(pilha)
        comando = [*c.BASE, "--log-driver=none", "--network=none", "--init", "-i", "--user=65534:65534",
                   "--cpus=1", "--memory=768m", *c.mount(c.ROOT / "wolf_engine.py", "/app/wolf_engine.py"),
                   *c.mount(c.HERE / "worker.py", "/app/worker.py"),
                   "--mount", f"type=volume,source={estado},target=/tmp"]
        if modo == "BR":
            comando.extend(["--mount", f"type=volume,source={runtime},target=/runtime,readonly"])
        comando.extend([c.IMAGE, "python", "-I", "-B", "-S", "/app/worker.py"])

        def passo(agora, interromper=False):
            plano = dict(project=projeto, mode=modo, case="perdas", now=agora, fault=falha,
                         security=False, delay=espera, cut="after_call" if interromper else None)
            r = subprocess.run(comando, input=json.dumps(plano) + "\n", text=True, capture_output=True, timeout=180)
            assert r.returncode == (137 if interromper else 0), (modo, agora, r.returncode)
            eventos = [json.loads(linha) for linha in r.stdout.splitlines()]
            resultado = eventos.pop()
            assert resultado["kind"] == ("cut" if interromper else "result")
            for e in eventos:
                if e["kind"] == "model":
                    modelos.append(e["operation"])
                else:
                    assert e["kind"] == "connector" and e["outcome"] != "denied"
                    leituras.append(e)
            if modo == "BR" and not interromper:
                assert resultado["reservations"] == [
                    dict(item=e["item"], attempt=e["attempt"], at=e["time"]) for e in leituras]
            print(modo, agora, resultado.get("state", "corte"), resultado.get("retry_at"),
                  len(leituras), len(modelos), flush=True)
            return resultado

        agora = 0
        for numero in range(1, limite + 1):
            corte = passo(agora, True)
            assert (corte["phase"], corte["item"], corte["attempt"], corte["outcome"]) == (
                "after_call", "i05", numero, "rate_limited")
            assert len(leituras) == 4 + numero
            if modo == "BR":
                assert passo(agora + 1)["state"] == "busy"
                assert len(leituras) == 4 + numero
            agora += atraso
            retorno = passo(agora)
            if numero < limite:
                agora += espera
                for r in (retorno, passo(agora - 1)):
                    assert (r["state"], r["retry_at"]) == ("waiting", agora)
                    assert [e["item"] for e in r["results"]] == ["i01", "i02", "i03", "i04"]
                assert len(leituras) == 4 + numero
        c.verify(retorno, leituras, c.PERMANENT, c.PERMANENT["read_calls"], projeto)
        assert [e["item"] for e in leituras] == [
            item["id"] for item in projeto["items"] for _ in range(limite if item["id"] == "i05" else 1)]
        quinto = [(e["time"], e["attempt"]) for e in leituras if e["item"] == "i05"]
        assert quinto == [(i * (atraso + espera), i + 1) for i in range(limite)]
        antes = len(leituras), len(modelos)
        repetido = passo(agora + espera)
        assert (len(leituras), len(modelos)) == antes
        assert repetido["state"] == "partial" and repetido["results"] == retorno["results"]
        print(modo, "i05", quinto, "leituras e chamadas de modelo", antes, "reenvio sem chamadas", flush=True)
    print("OK. Volume descartado.", flush=True)


def main():
    if not __debug__:
        raise RuntimeError("Ative as verificações do Python.")
    p = ArgumentParser(description=__doc__)
    origem = p.add_mutually_exclusive_group()
    origem.add_argument("--archive", type=Path)
    origem.add_argument("--runtime")
    args = p.parse_args()
    prova("A", None)
    if args.archive or args.runtime:
        with ExitStack() as pilha:
            runtime = args.runtime or c.prepare(pilha, args.archive, acp=True)
            assert re.fullmatch("wolf-estudo-001-[0-9a-f]{32}", runtime)
            assert c.control("volume", "inspect", "--format", '{{index .Labels "wolf.study"}}', runtime) == "001"
            prova("BR", runtime)


if __name__ == "__main__":
    main()
