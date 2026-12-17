"""Compara o custo de leitura de rodadas aprovadas no mesmo par de relatórios."""

from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch


PAR = ("exemplo", "revisao")
AMOSTRAS = (1, 10, 30)


def _medir(consultar, validar):
    validar(consultar())
    parede, cpu = [], []
    for _ in range(5):
        inicio = perf_counter_ns()
        processo = process_time_ns()
        resultado = consultar()
        cpu.append(process_time_ns() - processo)
        parede.append(perf_counter_ns() - inicio)
        validar(resultado)
    return dict(ms=round(median(parede) / 1e6, 2), cpu_ms=round(median(cpu) / 1e6, 2))


def executar():
    sys.path.insert(0, str(Path("WOLF.pyzw").resolve()))
    from packages.core import VERSAO
    from packages.orchestration.fila import Fila

    fila = Fila("dados", "local", "alpha", relogio=lambda: 100)
    for nome in ("base", *PAR):
        s = fila.nova(nome, arquivo=Path(nome + ".csv"))
        s = fila.agir(nome, "autorizar", s["pedido"])
        s = fila.processar(nome, s["pedido"])
        s = fila.agir(nome, "aprovar", s["pedido"])
        assert s["leituras"] == 10
    perfis = {etapa: dict(provedor="local", modelo=regra, alternativa=None, timeout=15)
              for etapa, regra in (("integridade", "cobertura"), ("variacao", "robusto"))}
    fila.configurar_time("dupla", perfis, 3)

    def revisar(rodada, resultado):
        assert resultado["rodada"] == rodada and resultado["estado"] == "concluida"
        assert len(resultado["achados"]) == 5 and resultado["saldo"] == 1
        assert resultado["leituras"] == 0 and resultado["pareceres"] == 2

    def evidencia(resultado):
        assert resultado["numero"] == 1 and resultado["desfecho"] == "confirmada"
        assert resultado["executor"] == "wolf-local" and resultado["tipo"] == "recibo"

    proxima = {}
    resultados = []
    with patch("wolf_engine.LocalConnector.call", side_effect=AssertionError("releitura")):
        for n in range(1, max(AMOSTRAS) + 1):
            acao = "criar" if n == 1 else "reiniciar"
            s = fila.analise(*PAR, acao, equipe="dupla", versao=1, base="base", **proxima)
            s = fila.analise(*PAR, "processar", pedido=s["pedido"])
            s = fila.analise(*PAR, "aprovar", pedido=s["pedido"])
            revisar(n, s)
            proxima = dict(pedido=s["pedido"])
            if n == 1:
                primeira = s
            if n not in AMOSTRAS:
                continue
            with closing(sqlite3.connect(fila.indice)) as db:
                total, linhas = db.execute("SELECT SUM(length(CAST(dados AS BLOB))),COUNT(*) FROM analises").fetchone()
                assert linhas == n and db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            with patch("packages.agents.analise.despachar", side_effect=AssertionError("reenvio")):
                leitura = _medir(lambda: fila.analise(*PAR, rodada=1), lambda r: revisar(1, r))
                assert fila.analise(*PAR, rodada=1) == primeira
                codigo = primeira["tentativas"][0].get("recibo")
                assert bool(codigo) == (VERSAO != "0.6.0")
                recibo = _medir(lambda: fila.conferir_tentativa(*PAR, 1, codigo), evidencia) if codigo else None
            resultados.append(dict(rodadas=n, bytes_json=total, consulta=leitura, recibo=recibo))
    print(json.dumps(dict(versao=VERSAO, resultados=resultados)))


def comparar(anterior):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import aplicativo, ROOT
    from migracao_execucao import ANTERIOR

    antigo = anterior.read_bytes()
    if sha256(antigo).hexdigest() != ANTERIOR:
        raise ValueError("Use o aplicativo 0.6.0 verificado na migração.")
    for app in (antigo, aplicativo()):
        with TemporaryDirectory(prefix="wolf-leitura-") as tmp:
            pasta = Path(tmp)
            (pasta / "WOLF.pyzw").write_bytes(app)
            (pasta / "ensaio.py").write_bytes(Path(__file__).read_bytes())
            for nome in ("base", *PAR):
                dados = (ROOT / "fixtures" / f"catalogo-{nome}.csv").read_bytes()
                (pasta / (nome + ".csv")).write_bytes(dados)
            ambiente = {k: tmp for k in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR")}
            if os.name == "nt":
                ambiente["SystemRoot"] = os.environ["SystemRoot"]
            r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c",
                                "import runpy; runpy.run_path('ensaio.py')['executar']()"],
                               cwd=pasta, env=ambiente, timeout=360, capture_output=True, stdin=subprocess.DEVNULL)
            if r.returncode:
                raise RuntimeError("Medição interrompida.")
            print(json.dumps(dict(sha256=sha256(app).hexdigest(), **json.loads(r.stdout))), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Habilite as verificações.")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("anterior", type=Path)
    comparar(parser.parse_args().anterior)
