"""Migra uma equipe da distribuição 0.5.0 e ativa uma revisão com base histórica."""

from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
from runpy import run_path
from secrets import token_urlsafe
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parent))
from migracao_times import PAR, PERFIS, _abrir, _entrar, _negar, _resumo

ANTERIOR = "06d3f7c2dca2e7510fcd4a984c845b2e3c4627767dbbe5898f305062f7923294"
LOTES = ("base", *PAR)


def _anterior():
    sys.path.insert(0, str(Path("antigo.pyzw").resolve()))
    from wolf_local import VERSAO

    assert VERSAO == "0.5.0"
    fase, senhas = json.load(sys.stdin)
    if fase == "recusar":
        try:
            _abrir()
        except ValueError as erro:
            assert str(erro) == "Projeto ou versão incompatível."
            return True
        raise AssertionError("A versão antiga abriu o projeto com consultas.")
    if fase == "consultar":
        return _resumo(_entrar("operador", senhas["operador"]).analise(*PAR))

    assert fase == "iniciar"
    gestor = _abrir()
    gestor.proteger("gestor", senhas["gestor"])
    for papel in ("operador", "supervisor"):
        gestor.operador("criar", papel, papel=papel, senha=senhas[papel])
    equipe = gestor.configurar_time("dupla", PERFIS, 3)
    gestor.sair()
    operador = _entrar("operador", senhas["operador"])
    supervisor = _entrar("supervisor", senhas["supervisor"])
    origens = {}
    for nome in LOTES:
        arquivo = Path(nome + ".csv")
        s = operador.nova(nome, arquivo=arquivo)
        arquivo.unlink()  # Apenas a cópia temporária da entrada sintética.
        s = supervisor.agir(nome, "autorizar", s["pedido"])
        s = operador.processar(nome, s["pedido"])
        s = supervisor.agir(nome, "aprovar", s["pedido"])
        assert s["estado"] == "concluida" and s["leituras"] == len(s["resultados"]) == 10
        assert len({r["item"] for r in s["resultados"]}) == 10
        origens[nome] = _resumo(s)
    s = operador.analise(*PAR, "criar", equipe="dupla", versao=1)
    s = operador.analise(*PAR, "passo", pedido=s["pedido"])
    assert s["rodada"] == 1 and s["estado"] == "pronta" and s["pareceres"] == 1
    assert s["saldo"] == 2 and s["etapas"]["integridade"] == "concluida"
    assert s["tentativas"][0]["provedor"] == "acp" and "base" not in s
    return dict(origens=origens, equipe=_resumo(equipe), rodada=_resumo(s))


def _legado(fase, senhas=None):
    programa = "import json, runpy; print(json.dumps(runpy.run_path('ensaio.py')['_anterior']()))"
    r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", programa], capture_output=True,
                       input=json.dumps([fase, senhas]).encode(), timeout=100)
    if r.returncode:
        raise RuntimeError("Falha ao conferir a distribuição 0.5.0.")
    return json.loads(r.stdout)


def _indice(fila, versao):
    with closing(sqlite3.connect(fila.indice.as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("SELECT versao FROM projeto").fetchall() == [(versao,)]
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert not db.execute("PRAGMA foreign_key_check").fetchall()


def _migrar(versao_local):
    senhas = {papel: token_urlsafe(24) for papel in ("gestor", "operador", "supervisor")}
    anterior = _legado("iniciar", senhas)
    sys.path.insert(0, str(Path("novo.pyzw").resolve()))
    from wolf_engine import LocalConnector
    from packages.core import VERSAO
    from packages.providers import acp
    from packages.agents import analise

    assert VERSAO == versao_local
    with patch.object(LocalConnector, "call", side_effect=AssertionError("Releitura")) as fonte, \
            patch("packages.orchestration.fila.importar", side_effect=AssertionError("Reimportação")) as csv, \
            patch.object(analise, "despachar", wraps=analise.despachar) as chamadas, \
            patch.object(acp, "despachar", wraps=acp.despachar) as via_acp:
        _negar(_abrir().bases, *PAR)
        operador = _entrar("operador", senhas["operador"])
        supervisor = _entrar("supervisor", senhas["supervisor"])
        _indice(operador, 4)
        assert operador.bases(*PAR) == ["base"]
        assert _resumo(operador.times()[0]) == anterior["equipe"]
        parcial = operador.analise(*PAR)
        assert _resumo(parcial) == anterior["rodada"]

        def antes_da_reserva(fase, etapa):
            if fase == "antes_commit" and etapa == "variacao":
                raise InterruptedError()

        try:
            operador.analise(*PAR, "passo", pedido=parcial["pedido"], corte=antes_da_reserva)
        except InterruptedError:
            pass
        else:
            raise AssertionError("A interrupção da reserva não foi exercitada.")
        chamadas.assert_not_called()
        via_acp.assert_not_called()
        _indice(operador, 4)
        assert _legado("consultar", senhas) == anterior["rodada"]
        s = operador.analise(*PAR, "processar", pedido=parcial["pedido"])
        primeira = supervisor.analise(*PAR, "aprovar", pedido=s["pedido"])
        _indice(operador, 26)
        assert primeira["estado"] == "concluida" and len(primeira["achados"]) == 4
        assert primeira["tentativas"][:1] == parcial["tentativas"] and primeira["saldo"] == 1
        assert [c.args[1] for c in chamadas.call_args_list] == ["variacao"]
        via_acp.assert_not_called()

        def interromper(fase, etapa):
            if fase == "antes_commit" and etapa == "supervisor":
                raise InterruptedError()

        opcoes = dict(pedido=primeira["pedido"], equipe="dupla", versao=1, base="base")
        try:
            operador.analise(*PAR, "reiniciar", **opcoes, corte=interromper)
        except InterruptedError:
            pass
        else:
            raise AssertionError("A interrupção antes do commit não foi exercitada.")
        _indice(operador, 26)
        assert operador.analise(*PAR) == primeira and len(operador.revisoes()) == 1
        _negar(supervisor.analise, *PAR, "reiniciar", **opcoes)
        s = operador.analise(*PAR, "reiniciar", **opcoes)
        assert s["rodada"] == 2 and s["base"] == "base" and s["saldo"] == 3
        _indice(operador, 26)
        digest = sha256(operador.indice.read_bytes()).digest()
        assert _legado("recusar") is True
        assert sha256(operador.indice.read_bytes()).digest() == digest

        s = operador.analise(*PAR, "passo", pedido=s["pedido"])
        consulta, = s["consultas"]
        assert consulta["item"] == "SKU-006" and consulta["estado"] == "pendente"
        assert consulta["origem"] == "missing" and consulta["valor_base"] == 8 and consulta["depois"] == 2
        operador.sair()
        operador = _entrar("operador", senhas["operador"])
        assert operador.analise(*PAR) == s
        s = operador.analise(*PAR, "processar", pedido=s["pedido"])
        _negar(operador.analise, *PAR, "aprovar", pedido=s["pedido"])
        final = supervisor.analise(*PAR, "aprovar", pedido=s["pedido"])
        assert final["consultas"] == [dict(consulta, estado="respondida", motivo="queda")]
        assert final["estado"] == "concluida" and final["saldo"] == 1 and final["versao"] == 1
        assert final["achados"][:-1] == primeira["achados"]
        extra = final["achados"][-1]
        assert extra["item"] == "SKU-006" and extra["motivo"] == "queda" and extra["base"] == "base"
        assert extra["valor_base"] == 8 and extra["antes"] is None and extra["depois"] == 2
        assert [c.args[0] for c in via_acp.call_args_list] == ["integridade"]
        assert [c.args[1] for c in chamadas.call_args_list] == ["variacao", "variacao"]
        assert len(operador.revisoes()) == 2
        for r in (primeira, final):
            assert r["leituras"] == r["chamadas_externas"] == 0
            assert operador.analise(*PAR, rodada=r["rodada"]) == r
        for nome in LOTES:
            assert _resumo(supervisor.ver(nome)) == anterior["origens"][nome]
        fonte.assert_not_called()
        csv.assert_not_called()
        _indice(operador, 26)
        for arquivo in Path("estado").rglob("*.sqlite"):
            dados = arquivo.read_bytes()
            assert all(senha.encode() not in dados for senha in senhas.values())


def verificar(antigo):
    dados = antigo.read_bytes()
    if sha256(dados).hexdigest() != ANTERIOR:
        raise ValueError("Use o WOLF.pyzw da distribuição Windows 0.5.0 verificada.")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import ROOT, aplicativo

    versao = run_path(str(ROOT / "packages/core/__init__.py"))["VERSAO"]
    novo = aplicativo()
    with TemporaryDirectory(prefix="wolf-migracao-") as tmp:
        pasta = Path(tmp)
        (pasta / "antigo.pyzw").write_bytes(dados)
        (pasta / "novo.pyzw").write_bytes(novo)
        (pasta / "ensaio.py").write_bytes(Path(__file__).read_bytes())
        apoio = Path(__file__).with_name("migracao_times.py")
        (pasta / apoio.name).write_bytes(apoio.read_bytes())
        for nome in LOTES:
            (pasta / (nome + ".csv")).write_bytes((ROOT / "fixtures" / f"catalogo-{nome}.csv").read_bytes())
        ambiente = {k: tmp for k in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR")}
        if os.name == "nt":
            ambiente["SystemRoot"] = os.environ["SystemRoot"]
        programa = "import runpy, sys; runpy.run_path('ensaio.py')['_migrar'](sys.argv[1])"
        r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", programa, versao], env=ambiente,
                           cwd=pasta, stdin=subprocess.DEVNULL, capture_output=True, timeout=210)
        if r.returncode:
            raise RuntimeError("Falha na migração sintética das consultas.")
    print(f"0.5.0 -> {versao} OK | 30 confirmados | 0 releituras | 4 e 5 achados")
    print("Interrupcao antes do commit manteve indice 4 | 0.5.0 recusou indice 26 | SQLite OK")
    print("WOLF.pyzw", sha256(novo).hexdigest())


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("antigo", type=Path)
    verificar(parser.parse_args().antigo)
