"""Dois relatórios sintéticos disjuntos no aplicativo congelado, em um único tmpfs."""

from argparse import ArgumentParser
from hashlib import sha256
from inspect import getsource
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory


PACOTE = "6516f7fb2d1476630ed8eb60ebb3fb7a287a409a26f658f901c760221802b240"


def medir(n, esperado):
    """Dentro do contêiner. A entrada padrão contém somente o aplicativo."""
    from contextlib import ExitStack
    from hashlib import sha256
    import json
    import os
    from pathlib import Path
    import resource
    import sqlite3
    import subprocess
    import sys
    from time import perf_counter_ns
    from unittest.mock import patch

    assert os.geteuid() != 0 and set(os.listdir("/sys/class/net")) == {"lo"}
    app = Path("/tmp/WOLF.pyzw")
    programa = sys.stdin.buffer.read()
    assert sha256(programa).hexdigest() == esperado
    with app.open("xb") as arquivo:
        arquivo.write(programa)
    sys.path.insert(0, str(app))
    from wolf_engine import LocalConnector
    from packages.core import VERSAO
    from packages.agents import analise
    from packages.orchestration.fila import Fila

    assert Path(analise.__file__).is_relative_to(app)
    raiz = Path("/tmp/dados")
    par = ("anterior", "atual")
    inicio = perf_counter_ns()
    tempos = {}

    def marcar(nome, comeco):
        tempos.setdefault(nome, []).append(round((perf_counter_ns() - comeco) / 1e6, 3))

    def abrir():
        return Fila(raiz, "teste", "carga")

    def avanco(qtd, total):
        assert total == n
        if qtd % 1000 == 0:
            print("coleta", codigo, qtd, flush=True)

    fila = abrir()
    for codigo, prefixo in zip(par, ("a", "b"), strict=True):
        comeco = perf_counter_ns()
        csv = Path("/tmp") / (codigo + ".csv")
        with csv.open("x", encoding="ascii") as arquivo:
            arquivo.write("item;valor\n")
            for i in range(n):
                arquivo.write(f"{prefixo}{i:04};{i}\n")
        m = fila.nova(codigo, arquivo=csv)
        m = fila.agir(codigo, "autorizar", m["pedido"])
        m = fila.processar(codigo, m["pedido"], progresso=avanco)
        m = fila.agir(codigo, "aprovar", m["pedido"])
        marcar("missao", comeco)
        assert m["estado"] == "concluida" and m["consolidacoes"] == 1 and m["chamadas"] == 0
        assert m["leituras"] == len(m["resultados"]) == n
        for i, linha in enumerate(m["resultados"]):
            assert linha == dict(item=f"{prefixo}{i:04}", value=i, quality="known")

    def conferir(estado, lote):
        comeco = perf_counter_ns()
        vista = fila.cobertura(*par, 1, pedido=estado["pedido"])
        marcar("reaberta" if lote else "inicial", comeco)
        assert vista["rodadas"] == [1] and vista["estado"] == "revisao" and not vista["expirou"]
        assert vista["resumo"] == dict(itens=2*n, mudancas=2*n, estaveis=0, automaticas=n,
                                       manuais=len(lote), anteriores=0, sem_alerta=n-len(lote), disponiveis=n-len(lote))
        linhas = vista["linhas"]
        assert len(linhas) == len({r["item"] for r in linhas}) == 2*n
        for r in linhas:
            item = r["item"]
            saiu = item.startswith("a")
            assert item[0] in "ab" and len(item) == 5 and 0 <= int(item[1:]) < n
            valor = int(item[1:])
            assert (r["antes"], r["depois"]) == ((valor, None) if saiu else (None, valor))
            assert (r["qualidade_antes"], r["qualidade_depois"]) == (("known", "fora") if saiu else ("fora", "known"))
            assert r["variacao"] is None and r["motivo"] == ("saiu" if saiu else "entrou")
            situacao = "automatica" if saiu else "manual" if item in lote else "sem_alerta"
            assert r["situacao"] == situacao and r["incluivel"] == (situacao == "sem_alerta")
            assert len(r["historico"]) == int(not r["incluivel"])
        return [r["item"] for r in linhas if r["incluivel"]]

    with ExitStack() as bloqueios:
        def negar(objeto, nome):
            bloqueios.enter_context(patch.object(objeto, nome, side_effect=AssertionError(nome)))

        negar(LocalConnector, "call")
        negar(subprocess, "Popen")
        fontes = fila.listar()
        comeco = perf_counter_ns()
        perfis = {etapa: dict(provedor="local", modelo=modelo, alternativa=None, timeout=30)
                  for etapa, modelo in (("integridade", "cobertura"), ("variacao", "limiar"))}
        fila.configurar_time("dupla", perfis, 2)
        s = fila.analise(*par, "criar", equipe="dupla", versao=1)
        s = fila.analise(*par, "processar", pedido=s["pedido"])
        marcar("rodada", comeco)
        assert s["estado"] == "revisao" and s["pareceres"] == 2 and s["saldo"] == 0
        assert len(s["tentativas"]) == 2 and len(s["achados"]) == n
        assert all(t["estado"] == "confirmada" and t["provedor"] == "local" and t["recibo"] for t in s["tentativas"])
        negar(analise.Revisao, "_parecer")
        negar(analise, "despachar")
        for _ in range(3):
            livres = conferir(s, set())
            assert livres == [f"b{i:04}" for i in range(n)]
        # Distribuir a inclusão desde a primeira até a última entrada.
        lote = [livres[i * (n - 1) // 99] for i in range(100)]
        comeco = perf_counter_ns()
        d = fila.analise(*par, "incluir-lote", pedido=s["pedido"], itens=lote)
        marcar("incluir_100", comeco)
        assert d["inclusoes"] == 100 and d["pedido"] != s["pedido"] and d["tentativas"] == s["tentativas"]
        assert {r["item"] for r in d["achados"] if r["etapa"] == "supervisor"} == set(lote)
        fila = abrir()
        assert fila.analise(*par) == d
        restantes = conferir(d, set(lote))
        recusa = restantes[:101]
        assert len(set(recusa)) == 101 and set(recusa).isdisjoint(lote)
        comeco = perf_counter_ns()
        try:
            fila.analise(*par, "incluir-lote", pedido=d["pedido"], itens=recusa)
        except ValueError:
            marcar("recusar_101", comeco)
        else:
            raise AssertionError("Acima do limite")
        for _ in range(2):
            fila = abrir()
            assert fila.analise(*par) == d and conferir(d, set(lote)) == restantes
        assert fila.listar() == fontes
    marcar("total", inicio)
    tamanho = sum(f.stat().st_size for f in raiz.rglob("*") if f.is_file())
    uso = resource.getrusage(resource.RUSAGE_SELF)
    print(json.dumps(dict(wolf=VERSAO, python=sys.version.split()[0], sqlite=sqlite3.sqlite_version,
                          linhas_por_csv=n, leituras=2*n, pareceres=2, mudancas=2*n, automaticas=n,
                          manuais=100, disponiveis=len(restantes), ms=tempos, projeto_bytes=tamanho,
                          rss_kib=uso.ru_maxrss, cpu_s=round(uso.ru_utime + uso.ru_stime, 3))))


def executar(n):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import aplicativo
    from ensaios.hermes_acp.ponte import docker, _parar
    from ensaios.validar import IMAGE

    programa = aplicativo()
    if sha256(programa).hexdigest() != PACOTE:
        raise SystemExit("O programa gerado difere do WOLF 0.22.0 esperado.")
    with TemporaryDirectory(prefix="wolf-carga-") as tmp:
        comando, env = docker(tmp)
        cid = Path(tmp) / "carga.cid"
        fonte = getsource(medir) + f"\nmedir({n}, {PACOTE!r})\n"
        args = [*comando, "run", "--rm", "--init", "-i", "--pull=never", "--network=none", "--read-only",
                "--cidfile", str(cid), "--log-driver=none", "--user=65534:65534", "--cap-drop=ALL",
                "--security-opt=no-new-privileges", "--cpus=1", "--memory=384m", "--memory-swap=384m",
                "--pids-limit=32", "--tmpfs=/tmp:rw,noexec,nosuid,mode=1777,size=128m", "-e", "HOME=/tmp",
                IMAGE, "timeout", "-k", "2", "335", "python", "-I", "-B", "-S", "-c", fonte]
        try:
            r = subprocess.run(args, env=env, input=programa, capture_output=True, timeout=350)
        except (KeyboardInterrupt, subprocess.TimeoutExpired):
            _parar(comando, env, cid)
            raise
        if r.returncode:
            progresso = re.findall(rb"^coleta (anterior|atual) (\d+)$", r.stdout, flags=re.MULTILINE)
            linhas = re.findall(rb'File "<string>", line (\d+)', r.stderr)
            raise SystemExit(f"Carga interrompida. Código {r.returncode}, coleta {progresso[-1:]}, linhas {linhas}.")
        resumo = json.loads(r.stdout.splitlines()[-1])
        print(json.dumps(dict(sha256=PACOTE, imagem=IMAGE, **resumo)))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Habilite as verificações do Python.")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--linhas", type=int, choices=(1000, 2500, 5000), default=5000)
    try:
        executar(parser.parse_args().linhas)
    except (OSError, subprocess.SubprocessError, ValueError):
        raise SystemExit("Carga incompleta. Confira o Docker local, a imagem e o prazo.") from None
