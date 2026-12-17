"""Interrupções durante uma seleção de missões autorizadas no mesmo volume Linux."""

from hashlib import sha256
from inspect import getsource
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZipFile


def filho():
    """Sonda montada no contêiner. A conferência independente fica no host."""
    from contextlib import closing, contextmanager
    from hashlib import sha256
    import json
    import os
    from pathlib import Path
    import signal
    import sqlite3
    import sys
    from unittest.mock import patch

    assert os.geteuid() == 65534 and set(os.listdir("/sys/class/net")) == {"lo"}
    sys.path.insert(0, "/app/WOLF.pyzw")
    from packages.missions import fluxo
    from wolf_engine import LocalConnector
    from packages.core import VERSAO
    from packages.orchestration import lote
    from packages.orchestration.fila import Fila

    def emitir(**dados):
        print(json.dumps(dados), flush=True)

    fonte, fase, inicio = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    permanente = fonte == "permanente"
    a, b, fora = "batch-01", "outra", "posterior"
    nomes = (a,) if permanente else (a, b)
    raiz = Path("/tmp") / fonte / ("controle" if fase < 0 else "cortes")

    class Relogio:
        agora = inicio

        def monotonic(self):
            return self.agora

        def sleep(self, segundos):
            assert 0 < segundos <= 1 and self.agora < 20
            self.agora += segundos
            if fase == 0 and self.agora == 1:
                registrar("espera")
            if permanente and fase == 2 and self.agora == 8:
                registrar("cota")

    tempo = Relogio()
    fila = Fila(raiz, "sintetico", "alpha", relogio=tempo.monotonic)

    @contextmanager
    def inspecionar(arquivo):
        uri = arquivo.resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True, timeout=0)) as db:
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            assert not db.execute("PRAGMA foreign_key_check").fetchall()
            yield db

    def registrar(ponto):
        # Outra conexão verifica o que já ficou visível até a barreira de interrupção.
        with inspecionar(fila.indice) as db:
            assert db.execute("SELECT codigo FROM fila ORDER BY prioridade").fetchall() == [
                (codigo,) for codigo in (fora, *nomes)]
            cota, = db.execute("SELECT cotas FROM projeto").fetchone()
        with inspecionar(fila.pasta / cota) as db:
            recibos = db.execute("SELECT inicio,fim,unidades,desfecho,retry_at FROM reserva ORDER BY rowid").fetchall()
        reservas, finais = [], []
        bancos = sorted(fila.pasta.rglob("missao.sqlite"))
        assert len(bancos) == len(nomes) + 1
        for arquivo in bancos:
            with inspecionar(arquivo) as db:
                reservas.extend(db.execute("SELECT task,item,number,started_at,outcome,retry_at FROM attempt"))
                finais.extend(db.execute("SELECT task,item,quality,value FROM result"))
        resumo = sha256(json.dumps(sorted(finais)).encode()).hexdigest()
        emitir(ponto=ponto, instante=tempo.agora, tentativas=sorted(reservas), confirmados=len(finais),
               resumo=resumo, cota=recibos, versao=VERSAO, python=sys.version.split()[0], sqlite=sqlite3.sqlite_version)
        if ponto in ("fim", "reabertura"):
            return
        os.kill(os.getpid(), signal.SIGKILL)

    def selecionar():
        plano = fila.planejar_lote()
        return {m["codigo"]: m["pedido"] for m in reversed(plano) if m["codigo"] in nomes and m["elegivel"]}

    def recusar(pedidos):
        try:
            fila.executar_lote(pedidos, espera=0)
        except PermissionError:
            return
        raise AssertionError("Uma seleção antiga foi aceita")

    def criar(codigo, falha, prioridade):
        nova = fila.nova(codigo, fonte=falha, prioridade=prioridade)
        fila.agir(codigo, "autorizar", nova["pedido"])
        return nova["pedido"]

    def observar(evento):
        assert evento["codigo"] in nomes
        if fase == 2 and evento["fase"] == "passo" and evento["codigo"] == b:
            registrar("troca")

    chamar, executar = LocalConnector.call, fluxo.run_job

    def consulta(self, projeto, ferramenta, item, numero, agora):
        _, codigo, _ = self.scope
        assert self.scope == ("alpha", codigo, "v1") and codigo in nomes
        assert projeto == "alpha" and ferramenta == "read_item" and agora == tempo.agora
        emitir(consulta=[codigo, item, numero, agora])
        return chamar(self, projeto, ferramenta, item, numero, agora)

    def com_barreira(banco, job, agora, *, checkpoint, **opcoes):
        def verificar(ponto, item, numero, desfecho, prazo):
            if fase == 1 and job.scope[1] == a and item == "i05" and numero == 2:
                if permanente and ponto == "after_call":
                    assert desfecho == "rate_limited" and prazo == 6
                    registrar("resposta")
                if not permanente and ponto == "after_commit":
                    assert desfecho == "known"
                    registrar("confirmacao")
            return checkpoint(ponto, item, numero, desfecho, prazo)

        return executar(banco, job, agora, checkpoint=verificar, **opcoes)

    with (patch.object(lote, "time", tempo), patch.object(LocalConnector, "call", consulta),
          patch.object(fluxo, "run_job", com_barreira)):
        if fase <= 0:
            antigo = criar(a, fonte, 2)
            if not permanente:
                criar(b, "nenhuma", 3)
            pedidos = selecionar()
            criar(fora, "nenhuma", 1)
            recusar({**pedidos, a: antigo})
        else:
            registrar("reabertura")
            if permanente and fase == 2:
                # A nova seleção exige resolver a leitura interrompida da segunda tentativa.
                c = fila.coleta(a)
                t = c["tentativas"][-1]
                assert t["cota"] == "429" and t["situacao"] == "incerta" and t["proximo"] is None
                assert not selecionar()
                recusar({a: c["pedido"]})
                s = fila.recuperar_leitura(a, c["pedido"], c["recuperavel"]["comprovante"])
                assert s["proximo"] == 6 and s["leituras"] == 6 and s["pedido"] != c["pedido"]
            pedidos = selecionar()
        assert set(pedidos) == set(nomes)
        assert fila.ver(fora)["estado"] == "pronta" and fila.ver(fora)["leituras"] == 0
        if fase == 1:
            # O prazo da primeira tentativa ainda está no futuro. Não autorizar uma espera.
            r = fila.executar_lote(pedidos, espera=0)
            assert r["motivo"] == "limite" and r["passos"] == r["espera_ms"] == 0
            assert pedidos == selecionar() and fila.coleta(a)["proximo"] == 3
        r = fila.executar_lote(pedidos, espera=15, informar=observar)
        assert fase in (-1, 3) and r["motivo"] == "concluida"
        assert r["espera_ms"] == (tempo.agora - inicio) * 1000
        assert [m["codigo"] for m in r["missoes"]] == list(nomes)
        for codigo in nomes:
            s = fila.ver(codigo)
            assert s["estado"] == "aprovacao" and s["consolidacoes"] == 1
            assert s["intervencoes"] == 1 + int(permanente and fase == 3)
            assert s["chamadas"] == 0 and fila.coleta(codigo)["confirmados"] == 10
        recusar(pedidos)
        assert not selecionar() and not fila.coleta(fora)["reservas"]
        assert fila.ver(fora)["estado"] == "pronta"
        assert not fila.cota()["pendentes"]
        registrar("fim")


def comparar(rodar, fonte, dados, cortes):
    """As leituras externas acumulam inclusive as dos processos encerrados por SIGKILL."""
    permanente = fonte == "permanente"
    itens = dados["project_a"]["items"]
    alvo = (dados["permanent_fault_case"] if permanente else dados)["expected"]["project_a"]
    a, b = dados["project_a"]["task_id"], "outra"
    # Cada linha contém início do processo, barreira, instante e quantidade de resultados.
    if permanente:
        roteiro = ([(0, "espera", 1, 4), (2, "resposta", 3, 4), (4, "cota", 8, 5), (9, "fim", 9, 10)]
                   if cortes else [(0, "fim", 9, 10)])
        instantes = [0, 3, 6]
        restante = roteiro[-1][2]
    else:
        roteiro = ([(0, "espera", 1, 4), (2, "confirmacao", 3, 5), (4, "troca", 4, 10), (5, "fim", 5, 20)]
                   if cortes else [(0, "fim", 3, 20)])
        instantes = [0, 3]
        restante = 4 if cortes else 3
    leituras, finais = [], []
    for codigo in ([a] if permanente else [a, b]):
        for linha in itens:
            item, valor = linha["id"], linha["value"]
            falha = codigo == a and item in alvo["failed"]
            qualidade = "failed" if falha else "missing" if valor is None else "known"
            finais.append((codigo, item, qualidade, None if falha else valor))
            if codigo == b:
                tempos = [roteiro[-1][2]]
            elif item == "i05":
                tempos = instantes
            elif item < "i05":
                tempos = [0]
            else:
                tempos = [restante]
            for numero, instante in enumerate(tempos, 1):
                leituras.append([codigo, item, numero, instante])
    assert len(leituras) == alvo["read_calls"] + (0 if permanente else len(itens))
    chamadas = []
    anterior = None
    for fase, (inicio, ponto, instante, n) in enumerate(roteiro):
        respostas = rodar(fonte, fase if cortes else -1, inicio, ponto != "fim")
        marco = respostas.pop()
        if anterior is not None:
            assert respostas.pop(0) == dict(anterior, ponto="reabertura", instante=inicio)
        anterior = marco
        if not fase and not cortes:
            print("WOLF", marco["versao"], "Python", marco["python"], "SQLite", marco["sqlite"])
        assert (marco["ponto"], marco["instante"], marco["confirmados"]) == (ponto, instante, n)
        assert marco["resumo"] == sha256(json.dumps(finais[:n]).encode()).hexdigest()
        chamadas.extend(e["consulta"] for e in respostas)
        assert chamadas == [r for r in leituras if r[3] <= instante]
        assert [r[:4] for r in marco["tentativas"]] == chamadas
        recibos = []
        for codigo, item, numero, t in chamadas:
            falhou = codigo == a and item == "i05" and (permanente or numero == 1)
            recibos.append([t, t, 1, "429", t + 3] if falhou else [t, t, 1, "ok", None])
        assert marco["cota"] == recibos
        if ponto == "espera":
            assert marco["tentativas"][-1][-2:] == ["rate_limited", 3]
        elif ponto == "resposta":
            assert marco["tentativas"][-1][-2:] == ["reserved", None]
        elif ponto == "cota":
            assert [r[-2:] for r in marco["tentativas"][-2:]] == [["rate_limited", 6], ["rate_limited", 9]]
        print(fonte, ponto, instante, "confirmados", n, "leituras", len(chamadas), flush=True)
    return marco["resumo"]


def carregar_fixture(bruto):
    from ensaios.disputa_executor import FIXTURE

    # A revisão de referência foi medida com CRLF. O Git também entrega o arquivo em LF.
    referencia = bruto.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    assert sha256(referencia).hexdigest() == FIXTURE
    dados = json.loads(bruto)
    assert dados["synthetic"] and dados["allowed_tools"] == ["read_item"]
    return dados


def testar():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from ensaios.disputa_executor import volume
    from scripts.empacotar import ROOT, aplicativo
    from ensaios.hermes_acp.ponte import docker, _parar
    from ensaios.validar import IMAGE

    dados = carregar_fixture((ROOT / "fixtures/estudo-001.json").read_bytes())
    app = aplicativo()
    with ZipFile(BytesIO(app)) as z:
        assert b'"expected"' not in z.read("fixtures/estudo-001.json")
    print("WOLF.pyzw", sha256(app).hexdigest(), flush=True)
    with TemporaryDirectory(prefix="wolf-lote-") as tmp:
        pasta = Path(tmp) / "app"
        pasta.mkdir()
        (pasta / "WOLF.pyzw").write_bytes(app)
        (pasta / "sonda.py").write_text(getsource(filho) + "\nfilho()\n", encoding="utf8")
        comando, env = docker(tmp)

        def cliente(*args):
            return subprocess.run([*comando, *args], env=env, capture_output=True,
                                  stdin=subprocess.DEVNULL, timeout=60)

        with volume(cliente) as nome:
            def rodar(fonte, fase, inicio, cortar):
                cid = Path(tmp) / (uuid4().hex + ".cid")
                try:
                    r = cliente("run", "--rm", "--pull=never", "--init", "--read-only", "--network=none",
                                "--cidfile", str(cid), "--log-driver=none", "--cap-drop=ALL",
                                "--security-opt=no-new-privileges", "--cpus=1", "--memory=128m",
                                "--pids-limit=32", "--user=65534:65534", "-e", "HOME=/tmp",
                                "--mount", f"type=bind,source={pasta},target=/app,readonly",
                                "--mount", f"type=volume,source={nome},target=/tmp",
                                IMAGE, "timeout", "-k", "2", "45", "python", "-I", "-B", "-S",
                                "/app/sonda.py", fonte, str(fase), str(inicio))
                except (subprocess.TimeoutExpired, KeyboardInterrupt):
                    _parar(comando, env, cid)
                    raise
                if r.returncode != (137 if cortar else 0):
                    erro = r.stderr.decode(errors="replace")
                    linhas = re.findall(r'File "(?:.*/)?([a-z_]+\.py)", line (\d+)', erro)
                    tipos = re.findall(r'^(\w+(?:Error|Exception))', erro, flags=re.MULTILINE)
                    raise RuntimeError((fonte, fase, r.returncode, linhas, tipos))
                return [json.loads(linha) for linha in r.stdout.splitlines()]

            for fonte in ("transitoria", "permanente"):
                controle = comparar(rodar, fonte, dados, False)
                assert comparar(rodar, fonte, dados, True) == controle
    print("OK. Volume descartado.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Habilite as verificações do Python.")
    testar()
