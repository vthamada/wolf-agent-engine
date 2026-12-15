"""Perda da posse do Kanban com o antigo executor ainda ativo. Apenas para a fixture da Issue #1."""

import argparse
from contextlib import ExitStack, closing
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Timer
from zipfile import ZipFile


ANTERIOR = "400f0bbfe88dfa82e38be9422c5867b6bfe520a6d7537c62f4cc7df05da604ef"
CASOS = ("leitura", "recibo", "429", "simultanea")


def trabalhar():
    """A barreira é externa ao adaptador, no mesmo ponto do controle e do candidato."""
    sys.path.insert(0, "/app")
    import worker

    worker.request = json.loads(sys.stdin.readline())
    ponto = worker.request.pop("ponto")
    auditar, corte = worker.audit, worker.barrier

    def parar():
        worker.emit("pausa", ponto=ponto)
        worker.check(sys.stdin.readline() == "seguir\n", "protocolo")

    def chamada(evento):
        auditar(evento)
        if ponto in ("leitura", "429", "simultanea") and evento["item"] == "i05":
            # O conector já emitiu a leitura e ainda não devolveu a resposta ao agente.
            parar()

    def registro(fase, item, numero, desfecho, prazo):
        corte(fase, item, numero, desfecho, prazo)
        if ponto == "recibo" and fase == "after_commit" and item == "i05":
            parar()

    worker.audit, worker.barrier = chamada, registro
    try:
        worker.main()
    except RuntimeError as erro:
        if str(erro) not in ("complete", "schedule", "incomplete", "duplicates", "receipts", "posse-perdida"):
            raise
        worker.emit("recusa", motivo=str(erro))


def inspecionar():
    """Observar os comentários reais mesmo se o cartão concluído esconder duplicações."""
    with closing(sqlite3.connect("file:/tmp/disputa/alpha/kanban.db?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        (tarefa, estado, resultado), = db.execute("SELECT id, status, result FROM tasks")
        linhas = db.execute("SELECT author, body FROM task_comments WHERE task_id=? ORDER BY id", (tarefa,)).fetchall()
        eventos = db.execute("SELECT kind,run_id FROM task_events WHERE task_id=? ORDER BY id", (tarefa,)).fetchall()
        assert all(autor in ("reserve", "study") for autor, _ in linhas)
        print(json.dumps(dict(estado=estado, resultado=json.loads(resultado) if resultado else None,
                              recibos=[json.loads(b) for a, b in linhas if a == "study"],
                              reservas=[json.loads(b) for a, b in linhas if a == "reserve"],
                              conclusoes=sum(k == "completed" for k, _ in eventos),
                              posses=[r for k, r in eventos if k == "claimed"])))


def evento(processo):
    linha = processo.stdout.readline(65537)
    if len(linha) > 65536 or not linha.endswith(b"\n"):
        raise RuntimeError("Término inesperado do trabalhador.")
    return json.loads(linha)


def conferir_processo(filho, chamadas, modelos):
    while True:
        dados = evento(filho)
        if dados["kind"] == "connector":
            chamadas.append(dados)
        elif dados["kind"] == "model":
            modelos.append(dados["operation"])
        else:
            if dados["kind"] == "pausa":
                assert filho.poll() is None
            else:
                assert dados["kind"] in ("result", "recusa")
                assert filho.wait(timeout=20) == 0 and not filho.stdout.read(1)
            return dados


def rodada(c, runtime, worker, caso, controle):
    persistente = caso == "429"
    falha = c.DATA["permanent_fault_case"] if persistente else None
    projeto = c.DATA["project_a"]
    esperado = c.PERMANENT if persistente else c.EXPECTED["project_a"]
    chamadas, modelos = [], []
    with ExitStack() as stack:
        volume = c.volume(stack)
        cmd = [*c.BASE, "--network=none", "--init", "-i", "--user=65534:65534", "--cpus=1",
               "--memory=768m", "--log-driver=none", *c.mount(c.ROOT / "wolf_engine.py", "/app/wolf_engine.py"),
               *c.mount(worker, "/app/worker.py"), *c.mount(Path(__file__).resolve(), "/app/disputa.py"),
               "--mount", f"type=volume,source={runtime},target=/runtime,readonly",
               "--mount", f"type=volume,source={volume},target=/tmp",
               c.IMAGE, "timeout", "-k", "3", "480", "python", "-I", "-B", "-S", "/app/disputa.py"]

        def iniciar(agora, ponto=None):
            filho = subprocess.Popen([*cmd, "--trabalhar"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL)
            prazo = Timer(500, filho.kill)
            prazo.start()
            stack.callback(prazo.join)
            stack.callback(prazo.cancel)
            stack.enter_context(filho)
            plano = dict(mode="BR", case="disputa", project=projeto, now=agora, fault=falha, security=False,
                         delay=falha["retry_after_seconds"] if falha else 0, ponto=ponto)
            filho.stdin.write(json.dumps(plano).encode("ascii") + b"\n")
            filho.stdin.flush()
            if not ponto:
                filho.stdin.close()
            return filho

        def banco():
            resultado = subprocess.run([*cmd, "--inspecionar"], timeout=60, capture_output=True, check=True)
            return json.loads(resultado.stdout)

        def passo(agora):
            return conferir_processo(iniciar(agora), chamadas, modelos)

        def liberar(filho):
            filho.stdin.write(b"seguir\n")
            filho.stdin.close()
            return conferir_processo(filho, chamadas, modelos)

        antigo = iniciar(0, caso)
        pausa = conferir_processo(antigo, chamadas, modelos)
        assert pausa == dict(kind="pausa", ponto=caso)
        assert [r["item"] for r in chamadas] == [r["id"] for r in projeto["items"][:5]]
        assert len(modelos) == 5
        ocupado = passo(1)
        confirmados = 5 if caso == "recibo" else 4
        assert ocupado["state"] == "busy" and not ocupado["reclaimed"] and len(ocupado["results"]) == confirmados
        assert len(chamadas) == len(modelos) == 5 and antigo.poll() is None
        sucessor = None
        if caso == "simultanea":
            sucessor = iniciar(4, caso)
            assert conferir_processo(sucessor, chamadas, modelos) == pausa
        else:
            novo = passo(4)
            assert novo["reclaimed"] == 1 and novo["identity"] == ocupado["identity"]
        assert antigo.poll() is None
        if persistente:
            assert (novo["state"], novo["retry_at"]) == ("waiting", 7)
            assert len(chamadas) == len(modelos) == 5
        elif not sucessor:
            assert novo["state"] == "complete"
        antes = banco()
        assert len(antes["posses"]) == len(set(antes["posses"])) == 2
        if sucessor:
            assert antes["estado"] == "running" and len(antes["recibos"]) == 4 and len(chamadas) == 6
        leituras = len(chamadas)
        tardio = liberar(antigo)
        depois = banco()
        adicionais = len(chamadas) - leituras
        if sucessor:
            assert sucessor.poll() is None and depois["estado"] == "running"
            novo = liberar(sucessor)
            if controle:
                assert novo == dict(kind="recusa", motivo="receipts")
                assert len(depois["recibos"]) == 10 and len(depois["reservas"]) == 11
            else:
                assert novo["reclaimed"] == 1 and novo["identity"] == ocupado["identity"]
                assert novo["state"] == "complete"
        if controle:
            if persistente:
                print("controle de espera", tardio["motivo"], "tardias", adicionais,
                      "reservas", len(depois["reservas"]), "recibos", len(depois["recibos"]), flush=True)
            assert tardio == dict(kind="recusa", motivo="incomplete" if persistente else "complete")
            assert adicionais == 5
            assert depois["resultado"] == antes["resultado"] and depois["conclusoes"] == antes["conclusoes"]
            assert len(depois["reservas"]) == len(antes["reservas"]) + adicionais
            if not persistente:
                depois = banco()
                assert len(depois["recibos"]) == 20 - confirmados and depois["conclusoes"] == 1
                assert passo(9) == dict(kind="recusa", motivo="duplicates")
        else:
            assert tardio == dict(kind="recusa", motivo="posse-perdida")
            assert adicionais == 0 and depois == antes
        if persistente:
            cedo = passo(6)
            assert (cedo["state"], cedo["retry_at"]) == ("waiting", 7) and len(chamadas) == 5 + adicionais
            segunda = passo(7)
            assert (segunda["state"], segunda["retry_at"]) == ("waiting", 10) and len(chamadas) == 6 + adicionais
            novo = passo(10)
        if not controle or persistente:
            quantidade = 12 if persistente else 10 if caso == "recibo" else 11
            c.verify(novo, chamadas, esperado, quantidade, projeto)
            ordinais = [(e["time"], e["attempt"]) for e in chamadas if e["item"] == "i05"]
            assert ordinais == ([(0, 1), (7, 2), (10, 3)] if persistente else
                                [(0, 1)] if caso == "recibo" else [(0, 1), (4, 2)])
            gravado = banco()
            assert gravado["conclusoes"] == 1 and gravado["estado"] == "done"
            assert gravado["resultado"] == gravado["recibos"] == novo["results"]
            assert gravado["reservas"] == [dict(item=e["item"], attempt=e["attempt"], at=e["time"])
                                            for e in chamadas]
            total = len(modelos)
            repetido = passo(14)
            assert repetido["results"] == novo["results"] and repetido["identity"] == ocupado["identity"]
            assert (len(chamadas), len(modelos)) == (quantidade, total)
            assert banco() == gravado
            depois = gravado
        print("controle" if controle else "BR", caso, "posses", len(depois["posses"]),
              "leituras", len(chamadas), "tardias", adicionais, "modelos", len(modelos),
              "reservas", len(depois["reservas"]), "recibos", len(depois["recibos"]),
              "conclusoes", depois["conclusoes"], "antigo", tardio["motivo"], flush=True)


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import comparar as c
    p = argparse.ArgumentParser(description=__doc__)
    fonte = p.add_mutually_exclusive_group(required=True)
    fonte.add_argument("--runtime", help="Volume de dependências preparado neste estudo")
    fonte.add_argument("--archive", type=Path, help="Hermes oficial v1.0.2, com download público de wheels")
    p.add_argument("--controle", type=Path, help="ZIP de fontes 0.10.0 para reproduzir a falha anterior")
    p.add_argument("--caso", choices=CASOS, help="Executar apenas uma modalidade")
    args = p.parse_args()
    assert c.DATA["synthetic"] and c.DATA["allowed_tools"] == ["read_item"]
    with ExitStack() as stack:
        worker = c.HERE / "worker.py"
        if args.controle:
            with ZipFile(args.controle) as zipado:
                info = zipado.getinfo("ensaios/hermes_001/worker.py")
                assert info.file_size == 14668
                original = zipado.read(info)
            assert sha256(original).hexdigest() == ANTERIOR
            worker = Path(stack.enter_context(TemporaryDirectory(prefix="wolf-controle-"))) / "worker.py"
            worker.write_bytes(original)
        runtime = args.runtime or c.prepare(stack, args.archive)
        assert re.fullmatch("wolf-estudo-001-[0-9a-f]{32}", runtime)
        assert c.control("volume", "inspect", "--format", '{{index .Labels "wolf.study"}}', runtime) == "001"
        print("worker.py", sha256(worker.read_bytes()).hexdigest(), flush=True)
        for caso in (args.caso,) if args.caso else CASOS:
            rodada(c, runtime, worker, caso, bool(args.controle))
    print("OK. Volumes de estado descartados.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Ative as verificações do Python.")
    if sys.argv[1:] == ["--trabalhar"]:
        trabalhar()
    elif sys.argv[1:] == ["--inspecionar"]:
        inspecionar()
    else:
        main()
