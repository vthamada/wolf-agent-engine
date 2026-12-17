"""Mede a fronteira de 100 missões no aplicativo empacotado, sem rede."""

from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter


def medir(pasta):
    from packages.orchestration.fila import Fila

    inicio = perf_counter()
    fila = Fila(pasta, "teste", "carga")
    entrada = pasta / "entrada.csv"
    pedidos = {}
    for numero in range(101):
        codigo = f"m{numero:03}"
        entrada.write_text(f"item;valor\n{codigo};{numero}\n", encoding="utf8")
        nova = fila.nova(codigo, arquivo=entrada)
        pedidos[codigo] = fila.agir(codigo, "autorizar", nova["pedido"])["pedido"]
    entrada.unlink()
    preparacao = perf_counter() - inicio
    try:
        fila.executar_lote(pedidos)
    except ValueError:
        pass
    else:
        raise AssertionError("A fila aceitou mais de 100 missões.")
    plano = fila.planejar_lote()
    assert len(plano) == 101 and all(m["elegivel"] and m["leituras"] == 0 for m in plano)
    assert {m["codigo"]: m["pedido"] for m in plano} == pedidos
    excluida = pedidos.pop("m100")
    inicio = perf_counter()
    fim = fila.executar_lote(pedidos)
    duracao = perf_counter() - inicio
    assert fim["motivo"] == "concluida" and fim["espera_ms"] == 0
    assert [m["codigo"] for m in fim["missoes"]] == list(pedidos)

    fila = Fila(pasta, "teste", "carga")
    outra = fila.ver("m100")
    assert outra["pedido"] == excluida and outra["estado"] == "pronta"
    assert outra["leituras"] == 0 and not outra["resultados"]
    estados = [fila.ver(c) for c in pedidos]
    for numero, s in enumerate(estados):
        assert s["estado"] == "aprovacao" and s["leituras"] == s["consolidacoes"] == 1
        assert s["chamadas"] == 0
        assert [(r["item"], r["value"]) for r in s["resultados"]] == [(s["codigo"], numero)]
    return dict(preparacao_s=round(preparacao, 3), execucao_s=round(duracao, 3),
                missoes=len(estados), passos=fim["passos"], leituras_excluida=outra["leituras"],
                leituras=sum(s["leituras"] for s in estados), chamadas=sum(s["chamadas"] for s in estados),
                aguardando_aprovacao=sum(s["estado"] == "aprovacao" for s in estados))


if __name__ == "__main__":
    if sys.argv[1:] == ["--interno"]:
        with TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            app = pasta / "WOLF.pyzw"
            app.write_bytes(sys.stdin.buffer.read())
            sys.path.insert(0, str(app))
            print(json.dumps(dict(medir(pasta), python=sys.version.split()[0],
                                  sqlite=sqlite3.sqlite_version, sha256=sha256(app.read_bytes()).hexdigest())))
    else:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from scripts.empacotar import aplicativo

        subprocess.run(["docker", "run", "--rm", "-i", "--pull=never", "--network=none",
                        "--read-only", "--user=65534:65534", "--cap-drop=ALL",
                        "--security-opt=no-new-privileges", "--tmpfs=/tmp:rw,noexec,nosuid,size=256m",
                        "python:3.12.12-slim", "python", "-I", "-B", "-S", "-c",
                        Path(__file__).read_text(encoding="utf8"), "--interno"],
                       input=aplicativo(), check=True, timeout=300)
