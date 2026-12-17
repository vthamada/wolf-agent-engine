"""Dois supervisores com a mesma leitura em processos distintos do aplicativo empacotado."""

from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
from secrets import token_urlsafe
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Timer
from unittest.mock import patch


CODIGO = "batch-01"
COMANDO = [sys.executable, "-I", "-B", "-S", "disputa.py"]


def abrir():
    from packages.orchestration.fila import Fila
    return Fila(Path("dados"), "sintetico", "alpha", relogio=lambda: 100)


def recuperar(fila, c, **opcoes):
    return fila.recuperar_leitura(CODIGO, c["pedido"], c["recuperavel"]["comprovante"], **opcoes)


def primeiro(fase):
    from wolf_engine import LocalConnector
    f = abrir()
    f.entrar("primeiro", sys.stdin.readline().strip())
    c = f.coleta(CODIGO)

    def parar(ponto, *_):
        if ponto == fase:
            print("pronto", flush=True)
            assert sys.stdin.readline() == "seguir\n"

    with patch.object(LocalConnector, "call", side_effect=AssertionError):
        recuperar(f, c, corte=parar)
    assert f.coleta(CODIGO)["confirmados"] == 2


def observar(fase, matar):
    from wolf_engine import LocalConnector, WorkerBusy

    class Corte(Exception):
        pass

    def interromper(ponto, item, *_):
        if ponto == "before_commit" and item == "i02":
            raise Corte

    gestor = abrir()
    s = gestor.nova(CODIGO, fonte="nenhuma")
    s = gestor.agir(CODIGO, "autorizar", s["pedido"])
    try:
        gestor.agir(CODIGO, "avancar", s["pedido"], corte=interromper)
    except Corte:
        pass
    else:
        raise AssertionError("O corte não ocorreu.")
    gestor.proteger("gestor", token_urlsafe(24))
    senhas = {nome: token_urlsafe(24) for nome in ("primeiro", "segundo", "operador")}
    for nome, senha in senhas.items():
        gestor.operador("criar", nome, "operador" if nome == "operador" else "supervisor", senha)
    outro = abrir()
    outro.entrar("segundo", senhas["segundo"])
    c = outro.coleta(CODIGO)
    custo = outro.cota()
    assert c["recuperavel"]["item"] == "i02" and c["leituras"] == 2 and c["confirmados"] == 1

    with patch.object(LocalConnector, "call", side_effect=AssertionError):
        with subprocess.Popen([*COMANDO, "primeiro", fase], text=True, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE) as dono:
            limite = Timer(90, dono.kill)
            limite.start()
            try:
                dono.stdin.write(senhas["primeiro"] + "\n")
                dono.stdin.flush()
                assert dono.stdout.readline() == "pronto\n"
                try:
                    recuperar(outro, c)
                except WorkerBusy:
                    pass
                else:
                    raise AssertionError("A segunda instância entrou durante a decisão.")
                assert dono.poll() is None
                if matar:
                    dono.kill()
                    assert dono.wait(15) != 0
                else:
                    dono.communicate("seguir\n", timeout=30)
                    assert dono.returncode == 0
            finally:
                limite.cancel()
                limite.join()
                if dono.poll() is None:
                    dono.kill()
        pendente = matar and fase == "antes_commit"
        if pendente:
            assert outro.coleta(CODIGO) == c
            recuperar(outro, c)
        try:
            recuperar(outro, c)
        except PermissionError:
            pass
        else:
            raise AssertionError("O comprovante foi aceito duas vezes.")
        assert outro.cota() == custo
        autor = "segundo" if pendente else "primeiro"
        s = outro.ver(CODIGO)
        assert s["pedido"] != c["pedido"] and s["leituras"] == 2 and len(s["resultados"]) == 2
        assert s["resultados"][1] == dict(item="i02", quality="known", value=0)
        assert "recuperavel" not in outro.coleta(CODIGO)
        for eventos in (s["trilha"], [e for e in gestor.auditoria() if e["resultado"] == "concluida"]):
            assert [e["usuario"] for e in eventos if e.get("acao") == "recuperar_leitura"] == [autor]
    operador = abrir()
    operador.entrar("operador", senhas["operador"])
    fim = operador.processar(CODIGO, s["pedido"])
    assert fim["estado"] == "aprovacao" and fim["leituras"] == 10
    assert len(fim["resultados"]) == len({r["item"] for r in fim["resultados"]}) == 10
    assert fim["resultados"][:2] == s["resultados"]
    for arquivo in gestor.pasta.rglob("*.sqlite"):
        with closing(sqlite3.connect(arquivo.as_uri() + "?mode=ro", uri=True)) as db:
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            assert not db.execute("PRAGMA foreign_key_check").fetchall()
    print(json.dumps(dict(fase=fase, interrompido=matar, autor=autor, leituras=fim["leituras"])))


def main():
    if not __debug__:
        raise RuntimeError("Execute com verificações habilitadas.")
    if len(sys.argv) > 1:
        sys.path.insert(0, str(Path("WOLF.pyzw").resolve()))
        if sys.argv[1] == "primeiro":
            primeiro(sys.argv[2])
        else:
            observar(sys.argv[2], sys.argv[1] == "corte")
        return
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import aplicativo
    programa = aplicativo()
    print(sha256(programa).hexdigest(), sys.version.split()[0], sqlite3.sqlite_version, flush=True)
    for fase in ("antes_commit", "apos_commit"):
        for modo in ("retorno", "corte"):
            with TemporaryDirectory(prefix="wolf-disputa-") as tmp:
                pasta = Path(tmp)
                (pasta / "WOLF.pyzw").write_bytes(programa)
                shutil.copyfile(__file__, pasta / "disputa.py")
                env = dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR"), tmp)
                if os.name == "nt":
                    env["SystemRoot"] = os.environ["SystemRoot"]
                subprocess.run([*COMANDO, modo, fase], cwd=pasta, env=env, stdin=subprocess.DEVNULL,
                               timeout=150, check=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as erro:
        trace = erro.__traceback__
        linhas = []
        while trace:
            if trace.tb_frame.f_code.co_filename == __file__:
                linhas.append(trace.tb_lineno)
            trace = trace.tb_next
        raise SystemExit(f"Falha na disputa de leitura ({type(erro).__name__}, linhas {linhas}).") from None
