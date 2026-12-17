"""Disputa de um turno em dois processos independentes com o WOLF.pyzw empacotado."""

from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Timer
from unittest.mock import patch


ANTERIOR = "f52ab95d0491473e7fc90f7a35c9e10ff397f880bbe9f78019325c7a90286a9b"
PAR = ("exemplo", "revisao")
OUTRO = ("base", "revisao")
ESCOPO = ("sintetico", "alpha")
LOCAL = {
    "integridade": dict(provedor="local", modelo="cobertura", alternativa=None, timeout=15),
    "variacao": dict(provedor="local", modelo="robusto", alternativa=None, timeout=15),
}
MISTA = dict(LOCAL, integridade=dict(LOCAL["integridade"], provedor="hermes", alternativa="local", timeout=60))


def emitir(**dados):
    print(json.dumps(dados, ensure_ascii=True), flush=True)


def filho(fase, antiga):
    """O observador opera em outro processo. A barreira está dentro do transporte em memória."""
    sys.path.insert(0, str(Path("WOLF.pyzw").resolve()))
    from extensions.local.analistas import analisar
    from wolf_engine import LocalConnector, WorkerBusy
    from packages.core import VERSAO
    from packages.memory.copia import salvar
    from packages.orchestration.fila import Fila

    assert VERSAO == ("0.10.0" if antiga else "0.22.0")
    enviado = False
    agora = 100

    def canal(etapa, modelo, linhas, fim, *, consulta):
        nonlocal enviado, agora
        assert not enviado and etapa == "integridade" and consulta == []
        enviado = True
        emitir(barreira=True)
        assert sys.stdin.readline() == "devolver\n"
        agora = 102
        return analisar(etapa, modelo, linhas, consulta=consulta)

    if fase == "dono":
        fila = Fila(Path("dados"), *ESCOPO, relogio=lambda: agora, hermes=canal)
        for codigo in ("base", *PAR):
            s = fila.nova(codigo, arquivo=Path(f"catalogo-{codigo}.csv"))
            s = fila.agir(codigo, "autorizar", s["pedido"])
            s = fila.processar(codigo, s["pedido"])
            assert s["leituras"] == 10
            fila.agir(codigo, "aprovar", s["pedido"])
        fila.configurar_time("dupla", MISTA, 3)
        fila.configurar_time("local", LOCAL, 2)
        s = fila.analise(*PAR, "criar", equipe="dupla", versao=1, base="base")
        with patch.object(LocalConnector, "call", side_effect=AssertionError):
            s = fila.analise(*PAR, "passo", pedido=s["pedido"])
        assert enviado and s["saldo"] == 2 and s["pareceres"] == 1
        emitir(confirmado=True)
        return

    with patch.object(LocalConnector, "call", side_effect=AssertionError):
        try:
            fila = Fila(Path("dados"), *ESCOPO, relogio=lambda: 101 if fase == "ver" else 103)
        except WorkerBusy:
            assert fase == "ver" and antiga
            emitir(estado="projeto_ocupado", recusas=0, outro_par=0)
            return
        s = fila.analise(*PAR)
        if fase == "ver":
            assert not antiga and s["estado"] == fila.revisoes()[0]["estado"] == "executando"
            codigo = s["tentativas"][0]["reserva"]
            assert fila.conferir_tentativa(*PAR, 1, codigo)["estado_rodada"] == "executando"
            recusas = 0
            for acao in ("passo", "processar", "resolver", "cancelar", "copiar"):
                try:
                    if acao == "copiar":
                        salvar(fila, Path("copia"))
                    else:
                        fila.analise(*PAR, acao, pedido=s["pedido"])
                except WorkerBusy:
                    recusas += 1
            assert recusas == 5 and not Path("copia").exists()
            outro = fila.analise(*OUTRO, "criar", equipe="local", versao=1)
            outro = fila.analise(*OUTRO, "processar", pedido=outro["pedido"])
            assert outro["estado"] == "revisao" and outro["pareceres"] == 2
            assert s == fila.analise(*PAR)
            emitir(estado=s["estado"], recusas=recusas, outro_par=outro["pareceres"])
            return
        assert fase in ("corte", "retorno")
        if fase == "corte":
            assert s["estado"] == "incerta" and s["saldo"] == 2
            try:
                fila.analise(*PAR, "processar", pedido=s["pedido"])
            except PermissionError:
                pass
            else:
                raise AssertionError("Retomada sem supervisão.")
            s = fila.analise(*PAR, "resolver", pedido=s["pedido"])
        else:
            assert s["estado"] == "pronta" and s["pareceres"] == 1
        s = fila.analise(*PAR, "processar", pedido=s["pedido"])
        assert len(s["achados"]) == 5 and s["estado"] == "revisao"
        assert [t["estado"] for t in s["tentativas"]] == ["incerta"] * (fase == "corte") + ["confirmada"] * 2
        assert s["leituras"] == 0 and s["saldo"] == int(fase == "retorno")
        s = fila.analise(*PAR, "aprovar", pedido=s["pedido"])
        assert s == fila.analise(*PAR) and s["estado"] == "concluida"
        with closing(sqlite3.connect(fila.indice)) as db:
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        emitir(estado=s["estado"], saldo=s["saldo"], confirmados=s["pareceres"], leituras=s["leituras"])


def executar(programa, antiga, corte):
    with TemporaryDirectory(prefix="wolf-posse-") as tmp:
        pasta = Path(tmp)
        (pasta / "WOLF.pyzw").write_bytes(programa)
        shutil.copyfile(__file__, pasta / "ensaio.py")
        for nome in ("base", *PAR):
            arquivo = f"catalogo-{nome}.csv"
            shutil.copyfile(Path(__file__).resolve().parents[1] / "fixtures" / arquivo, pasta / arquivo)
        env = dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR"), tmp)
        if os.name == "nt":
            env["SystemRoot"] = os.environ["SystemRoot"]
        cmd = [sys.executable, "-I", "-B", "-S", "ensaio.py", "--filho", str(int(antiga))]
        opcoes = dict(cwd=pasta, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        fase = "corte" if corte else "retorno"

        def observar(acao):
            r = subprocess.run([*cmd, acao], stdin=subprocess.DEVNULL, timeout=100, **opcoes)
            assert r.returncode == 0 and not r.stderr, "Falha no observador " + acao
            return json.loads(r.stdout)

        with subprocess.Popen([*cmd, "dono"], stdin=subprocess.PIPE, **opcoes) as dono:
            vigia = Timer(200, dono.kill)
            vigia.start()
            try:
                assert json.loads(dono.stdout.readline(128)) == {"barreira": True}
                parcial = observar("ver")
                assert dono.poll() is None
                if corte:
                    dono.kill()
                    assert dono.wait(10) != 0
                else:
                    saida, erro = dono.communicate(b"devolver\n", timeout=60)
                    assert dono.returncode == 0 and not erro and json.loads(saida) == {"confirmado": True}
            finally:
                if dono.poll() is None:
                    dono.kill()
                vigia.cancel()
                vigia.join()
        final = observar(fase)
        emitir(versao="0.10.0" if antiga else "0.22.0", caso=fase, durante=parcial, final=final)


def main():
    if not __debug__:
        raise RuntimeError("Execute com verificações habilitadas.")
    if len(sys.argv) == 4 and sys.argv[1] == "--filho":
        filho(sys.argv[3], bool(int(sys.argv[2])))
        return
    p = ArgumentParser(description=__doc__)
    p.add_argument("--anterior", type=Path, help="WOLF-0.10.0.pyzw para o controle histórico")
    args = p.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import aplicativo
    if args.anterior:
        programa = args.anterior.read_bytes()
        if sha256(programa).hexdigest() != ANTERIOR:
            raise ValueError("Aplicativo anterior divergente.")
        executar(programa, True, False)
    programa = aplicativo()
    emitir(sha256=sha256(programa).hexdigest(), python=sys.version.split()[0], sqlite=sqlite3.sqlite_version)
    for corte in (False, True):
        executar(programa, False, corte)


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
        raise SystemExit(f"Falha na prova de disputa ({type(erro).__name__}, linhas {linhas}).") from None
