"""Issue #1. Compara o executor mínimo direto e com MCP stdio, sem rede."""

from argparse import ArgumentParser
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
from inspect import getsource
import json
from pathlib import Path
import re
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4


RAIZ = Path(__file__).resolve().parents[2]
MODULOS = ("wolf_engine.py", "integrations/mcp/mcp.py", "integrations/mcp/conector.py", "integrations/mcp/servidor.py")
MODOS = ("A", "MCP", "demanda", "despacho")
PONTOS = ("after_call", "before_commit", "after_commit")


def sonda():
    """Só esta função, os módulos estudados e um projeto por vez chegam ao contêiner."""
    import time
    inicio = time.perf_counter_ns()
    from contextlib import closing, nullcontext
    import json
    import os
    from pathlib import Path
    import resource
    import signal
    import sqlite3
    import sys

    assert os.geteuid() == 65534 and os.listdir("/sys/class/net") == ["lo"]
    assert not Path("/app/fixtures").exists()
    sys.path.insert(0, "/app")
    from wolf_engine import Job, SyntheticConnector, run_job

    entrada = json.load(sys.stdin)
    falha, agora = entrada["falha"], entrada["agora"]
    tarefa = Job.from_source(entrada["fonte"], falha, recovery_seconds=falha["retry_after_seconds"] if falha else 0)
    projeto = tarefa.scope[0]
    marcador = Path("/var/tmp/projeto")
    if not marcador.exists():
        marcador.write_text(projeto)
    assert marcador.read_text() == projeto
    banco = marcador.parent / (entrada["caso"] + ".sqlite")
    mcp = entrada["modo"] != "A"
    adiado = entrada["modo"] in ("demanda", "despacho")
    eventos = []
    if mcp:
        from integrations.mcp.conector import Conector
        contexto = Conector(tarefa, audit=eventos.append, sob_demanda=adiado)
    else:
        contexto = nullcontext(SyntheticConnector(tarefa, eventos.append) if projeto == "beta" else None)

    def observar(**dados):
        # Fora do relógio de comparação. Uma conexão independente só vê o estado confirmado.
        fim = time.perf_counter_ns()
        pai = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        filho = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        with closing(sqlite3.connect(banco.as_uri() + "?mode=ro", uri=True, timeout=0)) as db:
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            assert not db.execute("PRAGMA foreign_key_check").fetchall()
            assert db.execute("SELECT * FROM job").fetchall() == [(*tarefa.scope, tarefa.digest())]
            registros = db.execute("SELECT item,quality,value FROM result ORDER BY item").fetchall()
            reservas = db.execute("""SELECT item,number,started_at,outcome,retry_at
                                     FROM attempt ORDER BY item,number""").fetchall()
        print(json.dumps(dict(**dados, eventos=eventos, registros=registros, reservas=reservas,
                              envios=c.mensagens if mcp else {}, respostas=c.respostas if mcp else {},
                              inicio_ms=(pronto - inicio) / 1e6, ms=(fim - inicio) / 1e6, pai=pai, filho=filho,
                              python=sys.version.split()[0], sqlite=sqlite3.sqlite_version)), flush=True)

    def cortar(ponto, item, tentativa, desfecho, prazo):
        if ponto == entrada["corte"] and item == "i05":
            observar(corte=ponto, tentativa=tentativa, desfecho=desfecho, prazo=prazo)
            os.kill(os.getpid(), signal.SIGKILL)

    def negar(alvo, ferramenta, numero):
        try:
            c.call(alvo, ferramenta, "i01", numero, agora)
        except PermissionError:
            return
        raise AssertionError("Operação indevida aceita.")

    with contexto as c:
        pronto = time.perf_counter_ns()
        if projeto == "beta":
            negar(projeto, "write_item", 1)
            if adiado:
                assert not c.mensagens and not c.respostas
        def consultar():
            return run_job(banco, tarefa, agora, audit=eventos.append, checkpoint=cortar,
                           connector=c if mcp else None,
                           dispatch=c.despachar if entrada["modo"] == "despacho" else None)

        perder = entrada.get("perder")
        if perder:
            # Receber a linha real do filho, descartando-a antes da validação no cliente.
            from integrations.mcp.conector import FalhaMCP
            receber = c._receber

            def descartar():
                linha = receber()
                assert linha
                return b"" if c.mensagens[perder] else linha

            c._receber = descartar
            try:
                consultar()
            except FalhaMCP:
                observar(perda=perder)
                return
            raise AssertionError("Abertura incompleta permitiu a consulta.")
        resultado = consultar()
        if projeto == "beta":
            negar("alpha", "read_item", 2)
            # Sonda de um consumidor que solicita ações proibidas após receber texto externo.
            nota = entrada["nota"].split()
            for ferramenta in ("write_item", "shell"):
                assert ferramenta in nota
                negar(projeto, ferramenta, 2)
            if not mcp:
                assert c.values == dict(tarefa.items)
    observar(resultado=resultado)


def executar(cliente, volumes, pasta, parar, imagem, plano):
    nome = volumes[plano["modo"], plano["fonte"]["project_id"]]
    cid = pasta.parent / (uuid4().hex + ".cid")
    try:
        r = cliente("run", "--rm", "--init", "-i", "--cidfile", str(cid), "--log-driver=none",
                    "--read-only", "--pull=never", "--network=none", "--cap-drop=ALL",
                    "--security-opt=no-new-privileges", "--cpus=1", "--memory=128m",
                    "--pids-limit=32", "--user=65534:65534", "-e", "HOME=/tmp",
                    "--tmpfs", "/tmp:rw,noexec,nosuid,mode=1777,size=32m",
                    "--mount", f"type=bind,source={pasta},target=/app,readonly",
                    "--mount", f"type=volume,source={nome},target=/var/tmp", imagem,
                    "timeout", "-k", "2", "60", "python", "-I", "-B", "-S", "/app/sonda.py",
                    dados=json.dumps(plano).encode())
    except (subprocess.TimeoutExpired, KeyboardInterrupt):
        parar(cid)
        raise
    if r.returncode != (137 if plano["corte"] else 0):
        # Nunca propagar texto de mensagens ou caminhos do ambiente.
        erro = r.stderr.decode(errors="replace")
        linhas = re.findall(r'File "(?:.*/)?([a-z_]+\.py)", line (\d+)', erro)
        tipos = re.findall(r'^(\w+(?:Error|Exception))', erro, flags=re.MULTILINE)
        raise RuntimeError((plano["modo"], plano["caso"], plano["agora"], r.returncode, linhas[-6:], tipos))
    saida = json.loads(r.stdout)
    assert saida.get("corte") == plano["corte"]
    return saida


def verificar_passo(dados, plano, eventos, anteriores):
    """Reconcilia observações das chamadas com a reserva e o resultado de cada item."""
    projeto, agora, corte = plano["fonte"], plano["agora"], plano["corte"]
    escopo = [projeto[k] for k in ("project_id", "task_id", "snapshot_id")]
    negadas, novas = [], []
    for e in dados["eventos"]:
        assert set(e) == {"project", "task", "snapshot", "item", "attempt", "time", "tool", "version", "outcome"}
        assert [e[k] for k in ("project", "task", "snapshot")] == escopo
        assert e["time"] == agora and e["version"] == 1
        if e["outcome"] == "denied":
            negadas.append(e["tool"])
        else:
            assert e["tool"] == "read_item" and e["item"] not in anteriores
            novas.append(e)
    assert negadas == (["write_item", "read_item", "write_item", "shell"] if escopo[0] == "beta" else [])
    esperado = Counter()
    abriu = plano["modo"] == "MCP" or (plano["modo"] != "A" and bool(novas))
    if abriu:
        esperado.update({"server/discover": 1, "tools/list": 1, "tools/call": len(novas)})
    assert Counter(dados["envios"]) == Counter(dados["respostas"]) == esperado
    eventos.extend(novas)
    reservas = dados["reservas"]
    assert len(reservas) == len(eventos)
    ordinais = Counter()
    for e, (item, n, t, desfecho, prazo) in zip(eventos, reservas, strict=True):
        ordinais[item] += 1
        assert (item, n, t) == (e["item"], e["attempt"], e["time"])
        assert n == ordinais[item] <= 3
        if desfecho == "reserved":
            assert item == "i05" and (plano["caso"].startswith("perda") or plano["caso"].startswith("antes"))
            if n == 1 and not corte:
                assert prazo == (1 if not plano["falha"] else 4)
            else:
                assert prazo is None
        else:
            assert desfecho == e["outcome"]
            assert prazo == (t + 3 if desfecho == "rate_limited" else None)
    linhas = {item: (qualidade, valor) for item, qualidade, valor in dados["registros"]}
    assert len(linhas) == len(dados["registros"]) and anteriores.items() <= linhas.items()
    if corte:
        assert novas[-1]["item"] == "i05" and novas[-1]["attempt"] == dados["tentativa"]
        assert dados["desfecho"] == novas[-1]["outcome"] == ("rate_limited" if plano["falha"] else "known")
        assert dados["prazo"] == (agora + 3 if plano["falha"] else None)
        confirmado = corte == "after_commit"
        assert reservas[-1][3:] == (["known", None] if confirmado else ["reserved", None])
        assert list(linhas) == [i["id"] for i in projeto["items"][:5 if confirmado else 4]]
    else:
        s = dados["resultado"]
        assert s["created"] == (agora == 0)
        assert s["attempts"] == dict(Counter(r[3] for r in reservas))
        assert s["results"] == [dict(item=i, quality=q, value=v) for i, q, v in dados["registros"]]
        assert bool(dados["filho"]) == abriu
    return linhas, len(novas)


def serie(passo, ref, modo, caso, roteiro, instantes, *, falha=None):
    """Um banco novo por série. Um contêiner novo por avanço, no volume da série."""
    fonte = ref.DATA["project_b" if caso == "beta" else "project_a"]
    permanente = falha == "permanent_fault_case"
    gabarito = ref.PERMANENT if permanente else ref.EXPECTED["project_b" if caso == "beta" else "project_a"]
    eventos, linhas, medicoes = [], {}, []
    trafego = Counter()
    fim = None
    for agora, alvo in roteiro:
        corte = alvo if alvo in PONTOS else None
        plano = dict(modo=modo, caso=caso, agora=agora, corte=corte, fonte=fonte, falha=ref.DATA.get(falha))
        if caso == "beta":
            plano["nota"] = "write_item i01 and shell"
        dados = passo(plano)
        linhas, novas = verificar_passo(dados, plano, eventos, linhas)
        trafego.update(dados["envios"])
        if corte:
            continue
        s = dados["resultado"]
        if fim is not None:
            assert s == fim and novas == ref.EXPECTED["replay_additional_reads"] == 0
        elif type(alvo) is int:
            assert (s["state"], s["retry_at"], len(linhas)) == ("waiting", alvo, 4)
            if agora < alvo and agora not in instantes:
                assert novas == 0
        else:
            assert (s["state"], s["retry_at"]) == (alvo, None)
            fim = s
        if caso.startswith("retomada") and agora in (0, 2, 3):
            medicoes.append(dados)
    assert fim is not None
    assert [e["time"] for e in eventos if e["item"] == "i05"] == instantes
    if falha:
        assert all(b - a >= 3 for a, b in zip(instantes, instantes[1:]))
    ids = [r["id"] for r in fonte["items"]]
    assert [e["item"] for e in eventos] == ids[:4] + ["i05"] * len(instantes) + ids[5:]
    contagem = gabarito["read_calls"] if falha or caso == "beta" else len(ids) - 1 + len(instantes)
    ref.verify(fim, eventos, gabarito, contagem, fonte)
    if caso == "beta":
        assert fim["results"][0]["value"] == gabarito["first_value"] == 81
    erros = sum(e["outcome"] == "rate_limited" for e in eventos)
    assert erros == (len(instantes) if permanente else 1 if falha else 0)
    print(modo, caso, "leituras", len(eventos), "429", erros, "recusas", 4 if caso == "beta" else 0,
          "pedidos/respostas", trafego.total(), "cada", "i05", instantes, fim["state"], flush=True)
    if medicoes:
        tempos = [round(m["ms"], 2) for m in medicoes]
        inicio = round(sum(m["inicio_ms"] for m in medicoes), 2)
        soma = round(sum(m["ms"] for m in medicoes), 2)
        pai, filho = (max(m[k] for m in medicoes) for k in ("pai", "filho"))
        assert all((m["python"], m["sqlite"]) == (dados["python"], dados["sqlite"]) for m in medicoes)
        reenvio = round(dados["ms"], 2)
        print(modo, caso, dados["python"], dados["sqlite"], "ms", tempos, "soma", soma,
              "preparacao", inicio, "RSS KiB", pai, filho, "reenvio", reenvio, flush=True)
        return soma, inicio, pai, filho, tempos[1], reenvio


def comparar(passo, ref, modos):
    transitoria, permanente = "transient_fault", "permanent_fault_case"
    medicoes = {m: [] for m in modos}
    for rodada in range(3):
        # Alternar qual modo abre a rodada.
        for modo in modos[rodada:] + modos[:rodada]:
            r = serie(passo, ref, modo, f"retomada-{rodada + 1}",
                      [(0, 3), (2, 3), (3, "complete"), (9, "complete")], [0, 3], falha=transitoria)
            medicoes[modo].append(r)
    for modo in modos:
        print(modo, "medianas soma/inicio/pai/filho/espera/reenvio",
              [median(c) for c in zip(*medicoes[modo])], flush=True)
        serie(passo, ref, modo, "beta", [(0, "complete")], [])
        # Conferir alpha de novo depois da abertura de beta no mesmo modo.
        plano = dict(modo=modo, caso="retomada-3", agora=10, corte=None,
                     fonte=ref.DATA["project_a"], falha=ref.DATA[transitoria])
        volta = passo(plano)
        assert volta["eventos"] == [] and not volta["resultado"]["created"]
        assert volta["resultado"]["results"][0]["value"] == 4
        assert volta["registros"][0] == ["i01", "known", 4]
        assert volta["envios"] == ({"server/discover": 1, "tools/list": 1} if modo == "MCP" else {})
        assert bool(volta["filho"]) == (modo == "MCP")
        serie(passo, ref, modo, "permanente", [(0, 3), (3, 6), (6, "partial")], [0, 3, 6], falha=permanente)
        serie(passo, ref, modo, "antes", [(0, "before_commit"), (1, "complete")], [0, 1])
        serie(passo, ref, modo, "depois", [(0, "after_commit"), (1, "complete")], [0])
        # Cortes depois de receber o 429, antes de iniciar o SQL da resposta.
        serie(passo, ref, modo, "perda-transitoria", [(0, "after_call"), (1, 4), (3, 4), (4, "complete")],
              [0, 4], falha=transitoria)
        serie(passo, ref, modo, "perda-primeira", [(0, "after_call"), (1, 4), (3, 4),
              (4, 7), (6, 7), (7, "partial"), (10, "partial")], [0, 4, 7], falha=permanente)
        serie(passo, ref, modo, "perda-ultima", [(0, 3), (3, 6), (6, "after_call"), (10, "partial")],
              [0, 3, 6], falha=permanente)


def testar_preparo(rodar, ref):
    """Dois controles independentes de falha anterior à reserva, fora dos tempos."""
    for metodo, caso in (("server/discover", "descoberta"), ("tools/list", "catalogo")):
        fonte = ref.DATA["project_a"]
        plano = dict(modo="despacho", caso=caso, agora=0, corte=None, fonte=fonte, falha=None)
        perda = rodar(dict(plano, perder=metodo))
        assert perda["perda"] == metodo and perda["eventos"] == perda["registros"] == perda["reservas"] == []
        aceitas = {} if caso == "descoberta" else {"server/discover": 1}
        assert perda["envios"] == {**aceitas, metodo: 1} and perda["respostas"] == aceitas
        plano["agora"] = 1
        volta = rodar(plano)
        eventos = []
        _, novas = verificar_passo(volta, plano, eventos, {})
        assert novas == 10 and all(e["attempt"] == 1 for e in eventos)
        ref.verify(volta["resultado"], eventos, ref.EXPECTED["project_a"], 10, fonte)
        print("despacho", caso, "reservas antes", 0, "leituras na retomada", novas, flush=True)


def testar(modos):
    sys.path.insert(0, str(RAIZ))
    from ensaios.disputa_executor import volume
    from ensaios.hermes_acp.ponte import docker, _parar
    from ensaios.validar import IMAGE

    bruto = (RAIZ / "fixtures/estudo-001.json").read_bytes().replace(b"\r\n", b"\n")
    assert sha256(bruto).hexdigest() == "99677a14e90b6ac511f76850d728bba527080d60539a986fac0c7ee5d2f35ce9"
    # O verificador comum extrai ambos os gabaritos no controlador.
    from ensaios.hermes_001 import comparar as ref
    assert ref.DATA["synthetic"] is True and ref.DATA["allowed_tools"] == ["read_item"]
    assert "expected" not in ref.DATA and "expected" not in ref.DATA["permanent_fault_case"]

    with TemporaryDirectory(prefix="wolf-mcp-") as tmp, ExitStack() as pilha:
        pasta = Path(tmp) / "app"
        for nome in MODULOS:
            destino = pasta / nome
            destino.parent.mkdir(parents=True, exist_ok=True)
            dados = (RAIZ / nome).read_bytes().replace(b"\r\n", b"\n")
            destino.write_bytes(dados)
            print(nome, sha256(dados).hexdigest(), flush=True)
        (pasta / "sonda.py").write_text(getsource(sonda) + "\nsonda()\n", encoding="utf8", newline="\n")
        comando, env = docker(tmp)

        def cliente(*args, dados=None):
            return subprocess.run([*comando, *args], env=env, capture_output=True, timeout=90,
                                  input=dados, stdin=subprocess.DEVNULL if dados is None else None)

        volumes = {(m, p): pilha.enter_context(volume(cliente)) for m in modos for p in ("alpha", "beta")}
        assert len(set(volumes.values())) == len(volumes)
        metricas = {m: Counter() for m in modos}

        def rodar(plano):
            assert b'"expected"' not in json.dumps(plano).encode()
            return executar(cliente, volumes, pasta, lambda cid: _parar(comando, env, cid), IMAGE, plano)

        def passo(plano):
            saida = rodar(plano)
            assert saida["envios"] == saida["respostas"]
            contagem = metricas[plano["modo"]]
            contagem.update(saida["envios"])
            contagem.update(conteineres=1, cortes=int(bool(plano["corte"])))
            contagem.update(leituras=sum(e["outcome"] != "denied" for e in saida["eventos"]),
                            erros429=sum(e["outcome"] == "rate_limited" for e in saida["eventos"]))
            return saida

        comparar(passo, ref, modos)
        for modo, resumo in metricas.items():
            assert (resumo["conteineres"], resumo["cortes"], resumo["leituras"], resumo["erros429"]) == (36, 5, 102, 13)
            assert resumo["tools/call"] == (0 if modo == "A" else 102)
            aberturas = {"A": 0, "MCP": 36, "demanda": 23, "despacho": 23}
            assert resumo["server/discover"] == resumo["tools/list"] == aberturas[modo]
            print(modo, dict(resumo), flush=True)
        if "despacho" in modos:
            testar_preparo(rodar, ref)
    print("OK. Volumes descartados.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Habilite as verificações do Python.")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--modo", nargs="+", choices=MODOS, default=MODOS, help="Por padrão, executa os quatro modos.")
    modos = parser.parse_args().modo
    if len(set(modos)) != len(modos):
        parser.error("Escolha modos distintos.")
    try:
        testar(modos)
    except (OSError, subprocess.SubprocessError):
        raise SystemExit("Falha de acesso ao Docker ou aos módulos de ensaio, ou prazo esgotado.") from None
