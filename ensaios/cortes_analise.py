"""Oito cortes na revisão de dois CSV sintéticos. Executa somente o aplicativo empacotado."""

from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import signal
import sys


CSV = {
    "exemplo": "239d6cef917cf2e3180a817160372498d5d237dc650665ae763a267243ad4350",
    "revisao": "3170c196e25a80b43b4f5cd7673439150ca74361a2d90d732887803cfeb39894",
}
PAR = tuple(CSV)
ETAPAS = ("integridade", "variacao", "consolidacao", "supervisor")
CASOS = [(etapa, ponto) for etapa in ETAPAS for ponto in ("antes_commit", "apos_commit")]
HISTORICO = [("criar", "supervisor"), *(("confirmar", e) for e in ETAPAS[:3]), ("aprovar", "supervisor")]
ACHADOS = [
    ("SKU-005", "integridade", "ausente", 1, None, "known", "missing"),
    ("SKU-009", "integridade", "saiu", 6, None, "known", "fora"),
    ("SKU-003", "variacao", "ficou_zero", 5, 0, "known", "known"),
    ("SKU-007", "variacao", "queda", 7, 3, "known", "known"),
]


def negar(funcao, *args, **kwargs):
    try:
        funcao(*args, **kwargs)
    except PermissionError:
        return
    raise AssertionError("Ação indevida aceita")


def conferir(s, n):
    assert s["rodada"] == 1 and s["itens"] == 11 and s["pareceres"] == min(2, n)
    assert s["leituras"] == s["chamadas_externas"] == 0
    assert s["estado"] == ("pronta" if n < 3 else "revisao" if n == 3 else "concluida")
    assert [(e["acao"], e["etapa"]) for e in s["historico"]] == HISTORICO[:n + 1]
    assert [e for e in ETAPAS[:3] if s["etapas"][e] == "concluida"] == list(ETAPAS[:min(n, 3)])
    campos = ("item", "etapa", "motivo", "antes", "depois", "qualidade_antes", "qualidade_depois")
    assert [tuple(r[k] for k in campos) for r in s["achados"]] == ACHADOS[:2 * n]


def importar(fila):
    for nome in PAR:
        s = fila.nova(nome, arquivo=Path("/app") / f"catalogo-{nome}.csv")
        s = fila.agir(nome, "autorizar", s["pedido"])
        s = fila.processar(nome, s["pedido"])
        assert s["estado"] == "aprovacao" and s["leituras"] == 10
        if nome == PAR[1]:
            negar(fila.analise, *PAR, "criar")
        fila.agir(nome, "aprovar", s["pedido"])


def executar(indice, cortar, protegida):
    import sqlite3
    from contextlib import closing
    from unittest.mock import patch

    if os.geteuid() == 0 or set(os.listdir("/sys/class/net")) != {"lo"}:
        raise RuntimeError("Condições de isolamento inválidas.")
    sys.path.insert(0, "/app/WOLF.pyzw")
    from wolf_engine import LocalConnector
    from packages.agents import analise
    from packages.orchestration.fila import Fila

    etapa, ponto = CASOS[indice]
    posicao = ETAPAS.index(etapa)
    pasta = Path("/tmp") / f"caso-{indice}"
    fila = Fila(pasta, "teste", "alpha", relogio=lambda: 0 if cortar else 1)
    entrada = json.load(sys.stdin)
    operador = supervisor = fila
    if cortar:
        importar(fila)
    if protegida:
        from secrets import token_urlsafe
        if cortar:
            fila.proteger("admin", token_urlsafe(24))
            for papel in ("operador", "supervisor"):
                fila.operador("criar", papel, papel, entrada[papel])
            fila.sair()
        negar(fila.listar)
        negar(fila.analise, *PAR)
        operador = Fila(pasta, "teste", "alpha", relogio=fila.relogio)
        supervisor = Fila(pasta, "teste", "alpha", relogio=fila.relogio)
        operador.entrar("operador", entrada["operador"])
        supervisor.entrar("supervisor", entrada["supervisor"])
        fila = operador
    with patch.object(LocalConnector, "call", side_effect=AssertionError("Releitura da fonte")), \
            patch("packages.orchestration.fila.importar", side_effect=AssertionError("Reabertura do CSV")), \
            patch.object(analise, "despachar", wraps=analise.despachar) as espiao:
        def chamadas():
            return [c.args[1] for c in espiao.call_args_list]

        if cortar:
            s = fila.analise(*PAR, "criar")
            negar(fila.analise, *PAR, "aprovar", pedido=s["pedido"])
            for _ in range(posicao):
                s = fila.analise(*PAR, "passo", pedido=s["pedido"])
            conferir(s, posicao)

            def interromper(fase, nome):
                if (fase, nome) == (ponto, etapa):
                    # O controlador repassa o pedido anterior em memória, sem gravá-lo no relatório.
                    print(json.dumps([fase, nome, chamadas(), s["pedido"]]), flush=True)
                    os.kill(os.getpid(), signal.SIGKILL)

            acao = "aprovar" if etapa == "supervisor" else "passo"
            agente = supervisor if acao == "aprovar" else operador
            agente.analise(*PAR, acao, pedido=s["pedido"], corte=interromper)
            raise AssertionError("Corte não atingido")

        anterior = entrada["pedido"]
        n = posicao + int(ponto == "apos_commit")
        s = fila.analise(*PAR)
        conferir(s, n)
        assert (s["pedido"] == anterior) == (ponto == "antes_commit")
        if ponto == "apos_commit":
            negar(supervisor.analise, *PAR, "cancelar", pedido=anterior)
        if n < 3:
            negar(supervisor.analise, *PAR, "aprovar", pedido=s["pedido"])
            s = fila.analise(*PAR, "processar", pedido=s["pedido"])
        if n < 4:
            conferir(s, 3)
            destino = pasta / "bloqueado.csv"
            negar(fila.exportar_analise, *PAR, destino, pedido=s["pedido"])
            assert not destino.exists()
            if protegida:
                negar(operador.analise, *PAR, "aprovar", pedido=s["pedido"])
            s = supervisor.analise(*PAR, "aprovar", pedido=s["pedido"])
        conferir(s, 4)
        if protegida:
            assert [e["usuario"] for e in s["historico"]] == ["operador"] * 4 + ["supervisor"]
        negar(supervisor.analise, *PAR, "aprovar", pedido=anterior)
        negar(supervisor.analise, *PAR, "aprovar", pedido=s["pedido"])
        assert fila.analise(*PAR, "criar") == fila.analise(*PAR, rodada=1) == s
        assert chamadas() == list(ETAPAS[min(2, n):2])
        for lote in PAR:
            origem = fila.ver(lote)
            assert (origem["estado"], origem["leituras"], origem["consolidacoes"]) == ("concluida", 10, 1)
        with closing(sqlite3.connect(fila.indice)) as db:
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            assert db.execute("SELECT count(*) FROM analises").fetchone() == (1,)
        print(json.dumps(dict(confirmadas=n, retomada=chamadas(), achados=len(s["achados"]),
                              python=sys.version.split()[0], sqlite=sqlite3.sqlite_version)))


@contextmanager
def ambiente(*, equipes=False, consultas=False, encadeados=False, conferencia=False):
    import shutil
    import subprocess
    from tempfile import TemporaryDirectory
    from uuid import uuid4

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import aplicativo, ROOT
    from validar import IMAGE

    with TemporaryDirectory(prefix="wolf-analise-") as tmp:
        pasta = Path(tmp)
        app = aplicativo()
        print("WOLF.pyzw", sha256(app).hexdigest(), flush=True)
        (pasta / "WOLF.pyzw").write_bytes(app)
        if encadeados:
            shutil.copyfile(ROOT / "ensaios/cortes_encadeados.py", pasta / "cortar.py")
        elif equipes or conferencia:
            shutil.copyfile(__file__, pasta / "cortes_analise.py")
            roteiro = "cortes_conferencia.py" if conferencia else "cortes_equipes.py"
            shutil.copyfile(ROOT / "ensaios" / roteiro, pasta / "cortar.py")
        else:
            shutil.copyfile(__file__, pasta / "cortar.py")
        arquivos = dict(CSV)
        if consultas:
            arquivos["base"] = "d8877f4b093dc2ffed248413535cab22c6c1cb961a9c3eb2c180d06bcf8eb8a2"
        for nome, digest in arquivos.items():
            arquivo = ROOT / "fixtures" / f"catalogo-{nome}.csv"
            dados = arquivo.read_bytes().replace(b"\r\n", b"\n")
            if sha256(dados).hexdigest() != digest:
                raise ValueError("CSV diferente da revisão sintética")
            (pasta / arquivo.name).write_bytes(dados)
        volume = "wolf-analise-" + uuid4().hex
        criado = subprocess.check_output(["docker", "volume", "create", "--label", "wolf.study=local", volume],
                                         text=True, timeout=60).strip()
        if criado != volume:
            raise RuntimeError("Volume de teste inesperado")
        try:
            base = ["docker", "run", "--rm", "-i", "--pull=never", "--init", "--read-only", "--network=none",
                    "--cap-drop=ALL", "--security-opt=no-new-privileges", "--cpus=1", "--memory=128m",
                    "--pids-limit=32", "--user=65534:65534", "-e", "HOME=/tmp",
                    "--mount", f"type=bind,source={pasta},target=/app,readonly",
                    "--mount", f"type=volume,source={volume},target=/tmp",
                    IMAGE, "python", "-I", "-B", "-S", "/app/cortar.py"]
            yield base
        finally:
            subprocess.run(["docker", "volume", "rm", volume], check=True, timeout=60, stdout=subprocess.DEVNULL)
            listar = ["docker", "volume", "ls", "--filter", "name=" + volume, "--format", "{{.Name}}"]
            assert volume not in subprocess.check_output(listar, text=True, timeout=60).splitlines()
        print("OK. Volume descartado.")


def testar(protegida=False):
    from secrets import token_urlsafe
    import subprocess

    with ambiente() as base:
        for i, (etapa, ponto) in enumerate(CASOS):
            cmd = [*base, str(i), str(int(protegida))]
            # Contas sintéticas efêmeras só pelo canal de entrada. Não vão na linha de comando.
            dados = {p: token_urlsafe(24) for p in ("operador", "supervisor")} if protegida else {}
            corte = subprocess.run([*cmd, "1"], input=json.dumps(dados), stdout=subprocess.PIPE,
                                   text=True, timeout=90)
            assert corte.returncode == 137, (etapa, ponto, corte.returncode)
            fase, nome, executados, pedido = json.loads(corte.stdout)
            assert (fase, nome) == (ponto, etapa)
            assert executados == list(ETAPAS[:min(2, ETAPAS.index(etapa) + 1)])
            volta = subprocess.run([*cmd, "0"], input=json.dumps(dict(dados, pedido=pedido)), stdout=subprocess.PIPE,
                                   text=True, timeout=90)
            assert volta.returncode == 0, (etapa, ponto, volta.returncode)
            print(etapa, ponto, 137, executados, json.loads(volta.stdout), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Execute com verificações habilitadas.")
    if len(sys.argv) == 4:
        executar(int(sys.argv[1]), bool(int(sys.argv[3])), bool(int(sys.argv[2])))
    elif sys.argv[1:] in ([], ["--protegida"]):
        testar(bool(sys.argv[1:]))
    else:
        raise SystemExit("Use cortes_analise.py [--protegida]")
