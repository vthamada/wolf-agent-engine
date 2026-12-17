"""Migra uma rodada sintética da distribuição 0.3.1 para um projeto protegido na versão local."""

from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
from secrets import token_urlsafe
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch


ANTERIOR = "c342a9db99f419e7da08b3ef797716928daf5a29b227867d6b7868992ff15c96"
PAR = ("exemplo", "revisao")


def _antigo(*args, recusar=False):
    r = subprocess.run([sys.executable, "-I", "-B", "-S", "antigo.pyzw", "--pasta", "estado", *args],
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=45)
    if recusar:
        assert r.returncode == 2 and not r.stdout and r.stderr.startswith(b"Confira a entrada")
        return
    assert r.returncode == 0
    return json.loads(r.stdout)


def _preparar():
    origens = {}
    for nome in PAR:
        arquivo = Path(nome + ".csv")
        s = _antigo("importar", nome, arquivo.name)
        arquivo.unlink()  # Apenas a cópia sintética dentro da pasta temporária.
        s = _antigo("agir", nome, "autorizar", "--pedido", s["pedido"])
        s = _antigo("processar", nome, "--pedido", s["pedido"])
        s = _antigo("agir", nome, "aprovar", "--pedido", s["pedido"])
        assert s["estado"] == "concluida" and s["leituras"] == len(s["resultados"]) == 10
        assert len({r["item"] for r in s["resultados"]}) == 10
        origens[nome] = s
    rodada = _antigo("analise", *PAR, "criar")
    rodada = _antigo("analise", *PAR, "passo", "--pedido", rodada["pedido"])
    assert rodada["rodada"] == 1 and rodada["estado"] == "pronta" and rodada["pareceres"] == 1
    assert rodada["etapas"]["integridade"] == "concluida"
    assert _antigo("analise", *PAR) == rodada
    return origens, rodada


def _negar(operacao, *args, **kwargs):
    try:
        operacao(*args, **kwargs)
    except PermissionError:
        return
    raise AssertionError("Operação incompatível com a sessão foi aceita.")


def _ensaiar(versao_local):
    """Executado em processo isolado com os dois pacotes e os CSV de teste."""
    origens, rodada = _preparar()
    sys.path.insert(0, str(Path("novo.pyzw").resolve()))
    from wolf_engine import LocalConnector
    from packages.agents import analise
    from packages.core import VERSAO
    from packages.orchestration.fila import Fila

    assert VERSAO == versao_local

    def abrir():
        return Fila("estado", "local", "alpha")

    def conferir(fila):
        for nome, salvo in origens.items():
            atual = fila.ver(nome)
            assert atual == dict(salvo, relogio=atual["relogio"])

    with patch.object(LocalConnector, "call", side_effect=AssertionError("Releitura da fonte")) as fonte, \
            patch("packages.orchestration.fila.importar", side_effect=AssertionError("Reabertura do CSV")) as csv, \
            patch.object(analise, "despachar", wraps=analise.despachar) as espiao:
        gestor = abrir()
        assert not gestor.identidade()["protegido"] and gestor.analise(*PAR) == rodada
        conferir(gestor)
        gestor.proteger("admin", token_urlsafe(24))
        assert gestor.identidade()["protegido"]
        contas = {}
        for papel in ("operador", "supervisor"):
            senha = token_urlsafe(24)
            gestor.operador("criar", papel, papel=papel, senha=senha)
            contas[papel] = abrir()
            contas[papel].entrar(papel, senha)
            del senha
        gestor.sair()
        _negar(gestor.listar)
        _negar(abrir().analise, *PAR)

        antes = sha256(gestor.indice.read_bytes()).digest()
        _antigo("analise", *PAR, recusar=True)
        _antigo("analise", *PAR, "processar", "--pedido", rodada["pedido"], recusar=True)
        assert sha256(gestor.indice.read_bytes()).digest() == antes

        operador, supervisor = contas["operador"], contas["supervisor"]
        assert operador.analise(*PAR) == supervisor.analise(*PAR) == rodada
        _negar(supervisor.analise, *PAR, "processar", pedido=rodada["pedido"])
        s = operador.analise(*PAR, "processar", pedido=rodada["pedido"])
        assert s["estado"] == "revisao" and s["pareceres"] == 2
        _negar(operador.analise, *PAR, "aprovar", pedido=s["pedido"])
        final = supervisor.analise(*PAR, "aprovar", pedido=s["pedido"])
        _negar(supervisor.analise, *PAR, "aprovar", pedido=s["pedido"])
        assert final["estado"] == "concluida" and len(final["achados"]) == 4
        assert final["leituras"] == final["chamadas_externas"] == 0
        assert final["historico"][:2] == rodada["historico"]
        assert [e["usuario"] for e in final["historico"][2:]] == ["operador", "operador", "supervisor"]
        assert operador.analise(*PAR, rodada=1) == final
        assert len(supervisor.revisoes()) == 1
        conferir(supervisor)
        assert [c.args[1] for c in espiao.call_args_list] == ["variacao"]
        fonte.assert_not_called()
        csv.assert_not_called()
        with closing(sqlite3.connect(gestor.indice.as_uri() + "?mode=ro", uri=True)) as db:
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            assert db.execute("SELECT versao FROM projeto").fetchall() == [(2,)]
    print(f"0.3.1 -> {VERSAO} OK | 20 confirmados | 0 releituras | 2 recusas na 0.3.1")
    print("Rodada 1 concluida | retomada variacao | 4 achados | integridade SQLite OK")


def verificar(antigo):
    dados = antigo.read_bytes()
    if sha256(dados).hexdigest() != ANTERIOR:
        raise ValueError("Use o WOLF.pyzw da distribuição Windows 0.3.1 verificada.")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import ROOT, aplicativo

    with TemporaryDirectory(prefix="wolf-migracao-") as tmp:
        pasta = Path(tmp)
        novo = aplicativo()
        (pasta / "antigo.pyzw").write_bytes(dados)
        (pasta / "novo.pyzw").write_bytes(novo)
        (pasta / "ensaio.py").write_bytes(Path(__file__).read_bytes())
        for nome in PAR:
            (pasta / (nome + ".csv")).write_bytes((ROOT / "fixtures" / f"catalogo-{nome}.csv").read_bytes())
        ambiente = {k: tmp for k in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR")}
        if os.name == "nt":
            ambiente["SystemRoot"] = os.environ["SystemRoot"]
        from runpy import run_path
        versao = run_path(str(ROOT / "packages/core/__init__.py"))["VERSAO"]
        programa = "import runpy, sys; runpy.run_path('ensaio.py')['_ensaiar'](sys.argv[1])"
        r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", programa, versao], env=ambiente, cwd=pasta,
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=180)
        if r.returncode:
            raise RuntimeError("Falha na migração do estado sintético.")
        print(r.stdout.decode("ascii").strip())
        print("WOLF.pyzw", sha256(novo).hexdigest())


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("antigo", type=Path)
    verificar(parser.parse_args().antigo)
