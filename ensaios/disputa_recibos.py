"""Duas instâncias disputam o mesmo recibo em cópias temporárias da edição portátil."""

from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
from io import BytesIO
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
from zipfile import ZipFile


ATUAL = "6516f7fb2d1476630ed8eb60ebb3fb7a287a409a26f658f901c760221802b240"
ANTIGA = "8b91182e838f633299364db1530cb01c66dc90ca5eb76576d397a71d680e2553"
PORTATIL = "c8cb4be422c4f36f37f67a30d55e665e7461922bcdb23e6af122a8390aa5ff45"
ANTERIOR = "3ee2842408ef8dfd1dafe7d77a06fd5af26b0d9916034998fcebe49bd465b50f"
PYTHON = [sys.executable, "-I", "-B", "-S"]


def conferir(dados, esperado):
    if sha256(dados).hexdigest() != esperado:
        raise ValueError("Revisão divergente.")
    return dados


def preparar(raiz, pacote, anterior=False):
    pasta = "recuperacao" if anterior else "recibos"
    programa = "anterior.pyzw" if anterior else "WOLF.pyzw"
    with ZipFile(BytesIO(pacote)) as z:
        app = conferir(z.read("programa/WOLF.pyzw"), ANTIGA if anterior else ATUAL)
        (raiz / programa).write_bytes(app)
        for nome in z.namelist():
            if nome.startswith(pasta + "/dados/"):
                assert (raiz / nome).resolve().is_relative_to(raiz)
                z.extract(nome, raiz)
    return app


def ambiente(raiz):
    env = dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR"), str(raiz))
    if os.name == "nt":
        env["SystemRoot"] = os.environ["SystemRoot"]
    return dict(cwd=raiz, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def migrar(pacote, app):
    with TemporaryDirectory(prefix="wolf-leituras-") as nome:
        raiz = Path(nome).resolve()
        preparar(raiz, pacote, anterior=True)
        (raiz / "WOLF.pyzw").write_bytes(app)

        def executar(exe, *args):
            cmd = [*PYTHON, exe, "--pasta", "recuperacao/dados", "--projeto", "leituras", *args]
            r = subprocess.run(cmd, stdin=subprocess.DEVNULL, timeout=90, **ambiente(raiz))
            assert not r.returncode and not r.stderr
            return json.loads(r.stdout)

        for codigo, total in (("zero", 10), ("ausente", 10), ("limite", 11)):
            a = executar("anterior.pyzw", "coleta", codigo)
            b = executar("WOLF.pyzw", "coleta", codigo)
            assert all(a[k] == b[k] for k in ("recuperavel", "pedido", "leituras", "tentativas"))
            s = executar("WOLF.pyzw", "recuperar-leitura", codigo, "--pedido", a["pedido"],
                         "--comprovante", a["recuperavel"]["comprovante"])
            assert s["leituras"] == a["leituras"]
            fim = executar("WOLF.pyzw", "processar", codigo, "--pedido", s["pedido"])
            assert fim["leituras"] == total and fim["estado"] == "aprovacao"
            itens = fim["resultados"]
            assert itens[1]["value"] == 0 and itens[5]["quality"] == "missing"
            assert len({r["item"] for r in itens}) == len(itens) == 10
            print("0.19 -> 0.22", codigo, total, "leituras, 10 resultados distintos", flush=True)


def disputar(codigo, ponto, primeiro):
    programa = Path("WOLF.pyzw").resolve()
    conferir(programa.read_bytes(), ATUAL)
    sys.path.insert(0, str(programa))
    from wolf_engine import LocalConnector, WorkerBusy
    from packages.orchestration.fila import Fila

    # Os dois supervisores trabalham no instante do corte da amostra.
    indice, = Path("recibos/dados").glob("projeto-*/indice.sqlite")
    with closing(sqlite3.connect(indice.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        instante, = db.execute("SELECT instante FROM projeto").fetchone()

    def abrir():
        return Fila("recibos/dados", "local", "recibos", existente=True, relogio=lambda: instante)

    def parar(fase, *_):
        if fase == ponto:
            print("barreira", flush=True)
            assert sys.stdin.readline() == "voltar\n"

    def decisao(fila, c, **opcoes):
        return fila.recuperar_leitura(codigo, c["pedido"], c["recuperavel"]["comprovante"], **opcoes)

    with patch.object(LocalConnector, "call", side_effect=AssertionError("Consulta inesperada.")):
        if primeiro:
            fila = abrir()
            fila.entrar("primeiro", sys.stdin.readline().strip())
            decisao(fila, fila.coleta(codigo), corte=parar)
            return
        gestor = abrir()
        gestor.proteger("gestor", token_urlsafe(24))
        senha = token_urlsafe(24)
        gestor.operador("criar", "primeiro", "supervisor", senha)
        outra = token_urlsafe(24)
        gestor.operador("criar", "segundo", "supervisor", outra)
        segundo = abrir()
        segundo.entrar("segundo", outra)
        antes = segundo.coleta(codigo)
        cota = segundo.cota()
        assert cota["pendentes"] == 1
        cmd = [*PYTHON, "ensaio.py", "primeiro", codigo, ponto]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE, **ambiente(Path.cwd())) as p:
            vigia = Timer(90, p.kill)
            vigia.start()
            try:
                p.stdin.write(senha.encode() + b"\n")
                p.stdin.flush()
                assert p.stdout.readline(64).strip() == b"barreira"
                try:
                    decisao(segundo, antes)
                except WorkerBusy:
                    pass
                else:
                    raise AssertionError("Segunda operação concorrente aceita.")
                assert p.poll() is None
                p.kill()
                assert p.wait(15) != 0
            finally:
                if p.poll() is None:
                    p.kill()
                vigia.cancel()
                vigia.join()
        if ponto == "antes_commit":
            assert segundo.coleta(codigo) == antes
            assert segundo.cota() == cota
            decisao(segundo, antes)
        try:
            decisao(segundo, antes)
        except PermissionError:
            pass
        else:
            raise AssertionError("Reenvio aceito.")
        depois = segundo.coleta(codigo)
        estado = segundo.ver(codigo)
        assert "recuperavel" not in depois and antes["leituras"] == depois["leituras"]
        assert sum(e.get("acao") == "recuperar_leitura" for e in estado["trilha"]) == 1
        auditoria = [a for a in gestor.auditoria() if a["acao"] == "recuperar_leitura"]
        assert [a["usuario"] for a in auditoria if a["resultado"] == "concluida"] == [
            "segundo" if ponto == "antes_commit" else "primeiro"]
        assert auditoria[0]["resultado"] == "negada"
        final = segundo.cota()
        assert final["gasto"] == cota["gasto"]
        if codigo == "arquivo":
            assert final == cota and depois["confirmados"] == 2 and estado["resultados"][1]["value"] == 0
        else:
            assert final["pendentes"] == 0 and depois["confirmados"] == 4
            assert estado["proximo"] == antes["recuperavel"]["proximo"]
            assert depois["tentativas"][-1]["cota"] == "429"


def main():
    if not __debug__:
        raise RuntimeError("Execute com verificações habilitadas.")
    if len(sys.argv) == 4 and sys.argv[1] in ("primeiro", "segundo"):
        disputar(sys.argv[2], sys.argv[3], sys.argv[1] == "primeiro")
        return
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("portatil", type=Path, help="WOLF-0.22.0-portatil.zip da decisão 025")
    parser.add_argument("--anterior", type=Path, help="WOLF-0.19.0-portatil.zip da decisão 022")
    args = parser.parse_args()
    pacote = conferir(args.portatil.read_bytes(), PORTATIL)
    for codigo in ("reserva", "arquivo"):
        for ponto in ("antes_commit", "apos_commit"):
            with TemporaryDirectory(prefix="wolf-disputa-") as nome:
                raiz = Path(nome).resolve()
                app = preparar(raiz, pacote)
                shutil.copyfile(__file__, raiz / "ensaio.py")
                cmd = [*PYTHON, "ensaio.py", "segundo", codigo, ponto]
                r = subprocess.run(cmd, timeout=150, stdin=subprocess.DEVNULL, **ambiente(raiz))
                if r.returncode or r.stderr:
                    if r.stderr.startswith(b"Falha na disputa"):
                        print(r.stderr.decode("ascii", "replace").strip())
                    raise RuntimeError("Falha no observador.")
                print(codigo, ponto, "1 conclusao, reenvio negado, 0 consultas", flush=True)
    if args.anterior:
        migrar(conferir(args.anterior.read_bytes(), ANTERIOR), app)


if __name__ == "__main__":
    try:
        main()
    except Exception as erro:
        tb = erro.__traceback__
        linhas = []
        while tb:
            if tb.tb_frame.f_code.co_filename == __file__:
                linhas.append(tb.tb_lineno)
            tb = tb.tb_next
        raise SystemExit(f"Falha na disputa ({type(erro).__name__}, linhas {linhas}).") from None
