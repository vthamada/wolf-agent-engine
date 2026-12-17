"""Cortes entre a reserva de cota e a decisão da supervisão, em um só volume."""

from argparse import ArgumentParser
from contextlib import closing, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
from secrets import token_urlsafe
import signal
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4


CONTROLE = "6494ddbc74030f949a04935229eb6545b484f6937fb16ebc5f4ba9c412796945"
CASOS = (("after_admission", 13), ("before_call", 14), ("after_admission", 16))
A, B = "batch-01", "outra"
ITENS = [f"i{n:02}" for n in range(1, 11)]
ALVO = ("alpha", A, "v1")
ACAO = "reconciliar_cota"


def negar(funcao, *args, erro=PermissionError):
    try:
        funcao(*args)
    except erro:
        return
    raise AssertionError("Ação indevida aceita")


@contextmanager
def inspecionar(arquivo):
    with closing(sqlite3.connect(arquivo.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        yield db


def conferir_sql(fila, fase, corte, prazo, decisoes, fim):
    with inspecionar(fila.indice) as db:
        cota, = db.execute("SELECT cotas FROM projeto").fetchone()
    with inspecionar(fila.pasta / cota) as db:
        # A vaga só pode ser liberada no último corte.
        pendente = fase < 4
        assert db.execute("SELECT inicio,fim,desfecho,retry_at FROM reserva WHERE desfecho IS NOT 'ok'").fetchall() == [
            (10, None, None, None) if pendente else (10, fim, "incerta", prazo)]
        assert db.execute("SELECT count(*),sum(unidades) FROM reserva").fetchone() == (5, 5)
    bancos = sorted(fila.pasta.rglob("missao.sqlite"))
    assert len(bancos) == 2
    registros, marcas = [], []
    for banco in bancos:
        with inspecionar(banco) as db:
            registros.extend(db.execute("SELECT task,item,number,started_at,outcome,retry_at FROM attempt ORDER BY item"))
            marcas.extend(r[0] for r in db.execute(
                "SELECT count(*) FROM trilha WHERE json_extract(evento, '$.acao')=?", (ACAO,)))
    esperados = [(A, i, 1, 10, "known", None) for i in ITENS[:4]]
    if fase > 1 or corte == "before_call":
        esperados.append((A, "i05", 1, 10, "reserved", prazo if fase > 1 else None))
    assert registros == esperados and sum(marcas) == decisoes


def executar(caso, fase, antigo):
    assert os.geteuid() == 65534 and set(os.listdir("/sys/class/net")) == {"lo"}
    sys.path.insert(0, "/app/WOLF.pyzw")
    from packages.missions.cotas import Cotas
    from wolf_engine import LocalConnector, chave_cota
    from packages.core import VERSAO
    from packages.orchestration.fila import Fila

    assert VERSAO == ("0.12.0" if antigo else "0.22.0")
    corte, fechamento = CASOS[caso]
    ponto = (corte, "apos_registro_cota", "apos_registro_cota", "apos_confirmar_cota", None)[fase]
    agora = (10, 11, 12, fechamento, fechamento)[fase]
    senhas = json.load(sys.stdin)

    def abrir():
        return Fila(Path("/tmp") / f"caso-{caso}", "sintetico", "alpha", relogio=lambda: agora)

    op, sup = abrir(), abrir()
    if caso:
        if fase == 0:
            gestor = abrir()
            gestor.proteger("gestor", token_urlsafe(24))
            for papel in senhas:
                gestor.operador("criar", papel, papel, senhas[papel])
            gestor.sair()
        negar(op.listar)
        op.entrar("operador", senhas["operador"])
        sup.entrar("supervisor", senhas["supervisor"])

    chamadas = []
    original = LocalConnector.call

    def observar(self, projeto, ferramenta, item, numero, instante):
        assert projeto == "alpha" and ferramenta == "read_item" and instante == agora
        chamadas.append((self.scope[1], item, numero, instante))
        return original(self, projeto, ferramenta, item, numero, instante)

    def parar(evento, item, numero, *_):
        if evento == ponto and item == "i05" and numero == 1:
            assert chamadas == ([(A, i, 1, 10) for i in ITENS[:4]] if not fase else [])
            print(json.dumps(dict(corte=evento, instante=agora, leituras=len(chamadas))), flush=True)
            os.kill(os.getpid(), signal.SIGKILL)

    # A versão anterior não expunha os cortes entre bancos. Observar as bordas
    # de seus métodos sem intervir nas respostas do conector ou da cota.
    chave = chave_cota(ALVO, "i05", 1)
    reservar, confirmar = Cotas.reservar, Cotas.confirmar

    def admitir(self, ref, *args, **kwargs):
        r = reservar(self, ref, *args, **kwargs)
        if antigo and ref == chave and r["permitida"]:
            parar("after_admission", "i05", 1)
        return r

    def fechar(self, ref, *args, **kwargs):
        if antigo and ref == chave:
            parar("apos_registro_cota", "i05", 1)
        r = confirmar(self, ref, *args, **kwargs)
        if antigo and ref == chave:
            parar("apos_confirmar_cota", "i05", 1)
        return r

    with (patch.object(LocalConnector, "call", observar), patch.object(Cotas, "reservar", admitir),
          patch.object(Cotas, "confirmar", fechar)):
        if fase == 0:
            for codigo in (A, B):
                nova = op.nova(codigo, fonte="nenhuma")
                sup.agir(codigo, "autorizar", nova["pedido"])
            op.agir(A, "avancar", op.ver(A)["pedido"], corte=parar)
            raise AssertionError("Admissão sem corte")

        a, b = sup.ver(A), op.ver(B)
        assert len(a["resultados"]) == a["leituras"] == 4 and b["leituras"] == 0
        c = op.cota()
        assert (c["gasto"], c["pendentes"], c["saldo"]) == (5, int(fase < 4), 25)
        decisoes = fase - 1 if antigo else int(fase > 1)
        fim = (11, 11, 11, 12, fechamento)[fase] if antigo else 11
        prazo = fim + 3
        assert a["intervencoes"] == 1 + decisoes
        assert a["proximo"] == (prazo if decisoes else None)
        conferir_sql(op, fase, corte, prazo, decisoes, fim)
        if not antigo:
            resumo = op.coleta(A)
            assert (resumo["reservas"], resumo["leituras"], resumo["confirmados"]) == (5, 4, 4)
            ultimo = resumo["tentativas"][-1]
            assert ultimo["item"] == "i05" and ultimo["leitura"] is None and ultimo["resultado"] is None
            assert ultimo["reserva"] == (fase > 1 or corte == "before_call")
            assert ultimo["cota"] == ("pendente" if fase < 4 else "incerta")

        if fase < 4:
            assert a["acoes"] == [ACAO] and b["restricao"] == "concorrencia"
            for s in (a, b):
                negar(op.processar, s["codigo"], s["pedido"])
            if caso:
                negar(op.agir, A, ACAO, a["pedido"])
            sup.agir(A, ACAO, a["pedido"], corte=parar)
            raise AssertionError("Reconciliação sem corte")

        negar(sup.agir, A, ACAO, a["pedido"])
        if agora < prazo:
            negar(op.processar, A, a["pedido"])
            b = op.processar(B, b["pedido"])
            assert b["proximo"] == prazo and b["estado"] == "espera" and b["leituras"] == 0
            agora = prazo - 1
            assert op.rodada() == []
        assert not chamadas and op.cota()["gasto"] == 5
        agora = max(fechamento, prazo)
        liberar = agora
        for codigo in (B, A):
            s = op.ver(codigo)
            assert "avancar" in s["acoes"]
            s = op.processar(codigo, s["pedido"])
            assert s["estado"] == "aprovacao" and s["leituras"] == len(s["resultados"]) == 10
            assert [r["item"] for r in s["resultados"]] == ITENS
            assert [r["value"] for r in s["resultados"]] == [4, 0, 5, 2, 1, None, 7, 0, 6, 9]
            assert [r["item"] for r in s["resultados"] if r["quality"] == "missing"] == ["i06"]
            if caso:
                negar(op.agir, codigo, "aprovar", s["pedido"])
            final = sup.agir(codigo, "aprovar", s["pedido"])
            assert op.nova(codigo, fonte="nenhuma") == op.ver(codigo)
            assert final["estado"] == "concluida"
            assert sum(e.get("acao") == "aprovar" for e in final["trilha"]) == 1
        esperadas = [(B, i, 1, liberar) for i in ITENS]
        esperadas.extend((A, i, 2 if i == "i05" else 1, liberar) for i in ITENS[4:])
        assert chamadas == esperadas
        if not antigo:
            resumo = op.coleta(A)
            assert (resumo["reservas"], resumo["leituras"], resumo["confirmados"]) == (11, 10, 10)
            t1, t2 = [t for t in resumo["tentativas"] if t["item"] == "i05"]
            assert t1["numero"] == 1 and t1["leitura"] is None and t1["cota"] == "incerta"
            assert t2["numero"] == 2 and t2["resultado"] == "known"
        c = op.cota()
        assert (c["gasto"], c["pendentes"], c["saldo"], c["circuito"]) == (21, 0, 9, "fechado")
        agora -= 1
        negar(op.ver, A, erro=ValueError)
        agora += 1
        assert op.cota() == c
        with inspecionar(op.indice) as db:
            cota, = db.execute("SELECT cotas FROM projeto").fetchone()
        with inspecionar(op.pasta / cota) as db:
            assert db.execute("SELECT desfecho,count(*) FROM reserva GROUP BY desfecho ORDER BY 1").fetchall() == [
                ("incerta", 1), ("ok", 20)]
        for banco in op.pasta.rglob("missao.sqlite"):
            with inspecionar(banco) as db:
                assert db.execute("SELECT count(*) FROM result").fetchone() == (10,)
                assert db.execute("SELECT count(*) FROM attempt WHERE number > 2").fetchone() == (0,)
        print(json.dumps(dict(versao=VERSAO, python=sys.version.split()[0], sqlite=sqlite3.sqlite_version,
                              decisoes=decisoes, prazo=prazo, retomada=liberar, reservas=c["gasto"],
                              saldo=c["saldo"], confirmados=20, releituras=0)))


def testar(controle):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import aplicativo
    from ensaios.hermes_acp.ponte import docker
    from ensaios.validar import IMAGE

    app = controle.read_bytes() if controle else aplicativo()
    resumo = sha256(app).hexdigest()
    if controle and resumo != CONTROLE:
        raise ValueError("Use o aplicativo da distribuição 0.12.0.")
    print("WOLF.pyzw", resumo, flush=True)
    with TemporaryDirectory(prefix="wolf-cota-") as tmp:
        pasta = Path(tmp) / "app"
        pasta.mkdir()
        (pasta / "WOLF.pyzw").write_bytes(app)
        (pasta / "corte.py").write_bytes(Path(__file__).read_bytes())
        comando, env = docker(tmp)

        def cliente(*args, dados=""):
            return subprocess.run([*comando, *args], input=dados, capture_output=True, text=True,
                                  env=env, timeout=120)

        volume = "wolf-cota-" + uuid4().hex
        r = cliente("volume", "create", "--label", "wolf.study=local", volume)
        assert r.returncode == 0 and r.stdout.strip() == volume
        try:
            base = ["run", "--rm", "-i", "--pull=never", "--init", "--read-only", "--network=none",
                    "--log-driver=none", "--cap-drop=ALL", "--security-opt=no-new-privileges", "--cpus=1",
                    "--memory=128m", "--pids-limit=32", "--user=65534:65534", "-e", "HOME=/tmp",
                    "--mount", f"type=bind,source={pasta},target=/app,readonly",
                    "--mount", f"type=volume,source={volume},target=/tmp",
                    IMAGE, "python", "-I", "-B", "-S", "/app/corte.py", "--filho", str(int(bool(controle)))]
            for caso, (corte, t) in enumerate(CASOS):
                dados = json.dumps({p: token_urlsafe(24) for p in ("operador", "supervisor")})
                for fase in range(5):
                    r = cliente(*base, str(caso), str(fase), dados=dados)
                    if r.returncode != (137 if fase < 4 else 0):
                        raise RuntimeError((caso, fase, r.returncode, "Falha na prova de cota", r.stdout.strip()))
                    saida = json.loads(r.stdout)
                    if fase < 4:
                        assert saida["corte"] == (corte, "apos_registro_cota", "apos_registro_cota",
                                                  "apos_confirmar_cota")[fase]
                        assert saida["leituras"] == (4 if not fase else 0)
                    print(caso, fase, r.returncode, saida, flush=True)
        finally:
            if cliente("volume", "rm", volume).returncode:
                raise RuntimeError("Falha ao descartar volume.")
            r = cliente("volume", "ls", "--filter", "name=" + volume, "--format", "{{.Name}}")
            assert not r.returncode and volume not in r.stdout.splitlines()
        print("OK. Volume descartado.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Ative as verificações do Python.")
    if len(sys.argv) == 5 and sys.argv[1] == "--filho":
        try:
            executar(int(sys.argv[3]), int(sys.argv[4]), bool(int(sys.argv[2])))
        except Exception as erro:
            trace = erro.__traceback__
            linhas = []
            while trace:
                if trace.tb_frame.f_code.co_filename == __file__:
                    linhas.append(trace.tb_lineno)
                trace = trace.tb_next
            print(type(erro).__name__, linhas)
            raise SystemExit(1) from None
    else:
        parser = ArgumentParser(description=__doc__)
        parser.add_argument("--controle", type=Path, help="somente o WOLF.pyzw anterior da versão 0.12.0")
        testar(parser.parse_args().controle)
