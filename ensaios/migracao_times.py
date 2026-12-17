"""Retoma uma análise da 0.4.0 e testa equipes versionadas no aplicativo empacotado."""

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


ANTERIOR = "80e776340820428f490eb4714ae3bd4ef541d01a21e98ba8385c22664c372ea3"
PAR = ("exemplo", "revisao")
PERFIS = {
    "integridade": dict(provedor="acp", modelo="cobertura", alternativa="local", timeout=30),
    "variacao": dict(provedor="processo", modelo="robusto", alternativa="acp", timeout=30),
}


def _resumo(estado):
    return sha256(json.dumps(estado, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _antes_das_rotas(rodada):
    """Confere os dois campos derivados da 0.18 e compara todo o contrato anterior."""
    if "wolf_local" in sys.modules:
        from wolf_local import VERSAO
    else:
        from packages.core import VERSAO
    if VERSAO not in ("0.18.0", "0.19.0", "0.20.0", "0.21.0", "0.22.0"):
        assert "redirecionamentos" not in rodada and "alternativa_disponivel" not in rodada
        return rodada
    dados = rodada.copy()
    assert dados.pop("redirecionamentos") == []
    prevista = None
    if dados["estado"] == "pronta":
        # Nessas provas a migração ocorre entre os dois especialistas.
        assert [t["etapa"] for t in dados["tentativas"]] == ["integridade"]
        perfil = dados["perfis"]["variacao"]
        if perfil["alternativa"]:
            prevista = dict(etapa="variacao", de=perfil["provedor"], para=perfil["alternativa"],
                            modelo=perfil["modelo"], timeout=perfil["timeout"])
    assert dados.pop("alternativa_disponivel") == prevista
    return dados


def _abrir():
    if "wolf_local" in sys.modules:
        from wolf_local.fila import Fila
    else:
        from packages.orchestration.fila import Fila
    return Fila("estado", "local", "alpha", relogio=lambda: 100)


def _entrar(papel, senha):
    fila = _abrir()
    fila.entrar(papel, senha)
    assert fila.identidade()["papel"] == papel
    return fila


def _anterior():
    sys.path.insert(0, str(Path("antigo.pyzw").resolve()))
    from wolf_local import VERSAO

    assert VERSAO == "0.4.0"
    senhas = json.load(sys.stdin)
    if senhas is None:
        try:
            _abrir()
        except ValueError as erro:
            assert str(erro) == "Projeto ou versão incompatível."
            print("true")
            return
        raise AssertionError("A versão antiga abriu o índice com equipes.")

    gestor = _abrir()
    gestor.proteger("gestor", senhas["gestor"])
    for papel in ("operador", "supervisor"):
        gestor.operador("criar", papel, papel=papel, senha=senhas[papel])
    gestor.sair()
    operador = _entrar("operador", senhas["operador"])
    supervisor = _entrar("supervisor", senhas["supervisor"])
    origens = {}
    for nome in PAR:
        arquivo = Path(nome + ".csv")
        s = operador.nova(nome, arquivo=arquivo)
        arquivo.unlink()  # Cópia da fixture no diretório descartável.
        s = supervisor.agir(nome, "autorizar", s["pedido"])
        s = operador.processar(nome, s["pedido"])
        s = supervisor.agir(nome, "aprovar", s["pedido"])
        assert s["estado"] == "concluida" and s["leituras"] == len(s["resultados"]) == 10
        assert len({r["item"] for r in s["resultados"]}) == 10
        origens[nome] = _resumo(s)
    s = operador.analise(*PAR, "criar")
    s = operador.analise(*PAR, "passo", pedido=s["pedido"])
    assert s["rodada"] == 1 and s["estado"] == "pronta" and s["pareceres"] == 1
    assert s["etapas"]["integridade"] == "concluida"
    print(json.dumps(dict(origens=origens, rodada=_resumo(s))))


def _chamar_antigo(senhas):
    programa = "import runpy; runpy.run_path('ensaio.py')['_anterior']()"
    r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", programa], capture_output=True,
                       input=json.dumps(senhas).encode(), timeout=90)
    assert r.returncode == 0
    return json.loads(r.stdout)


def _negar(operacao, *args, **kwargs):
    try:
        operacao(*args, **kwargs)
    except PermissionError:
        return
    raise AssertionError("Operação indevida aceita.")


def _migrar(versao):
    # Só o processo da versão anterior recebe as senhas transitórias via stdin.
    senhas = {papel: token_urlsafe(24) for papel in ("gestor", "operador", "supervisor")}
    anterior = _chamar_antigo(senhas)
    sys.path.insert(0, str(Path("novo.pyzw").resolve()))
    from wolf_engine import LocalConnector
    from packages.core import VERSAO
    from packages.providers import acp
    from packages.agents import analise, times

    assert VERSAO == versao
    with patch.object(LocalConnector, "call", side_effect=AssertionError("Releitura")) as fonte, \
            patch("packages.orchestration.fila.importar", side_effect=AssertionError("Reimportação")) as csv, \
            patch.object(analise, "despachar", wraps=analise.despachar) as chamadas, \
            patch.object(acp, "despachar", wraps=acp.despachar) as via_acp:
        _negar(_abrir().times)
        gestor, operador, supervisor = (_entrar(p, senhas[p]) for p in ("gestor", "operador", "supervisor"))
        assert gestor.times() == [] and _resumo(operador.analise(*PAR)) == anterior["rodada"]
        _negar(operador.configurar_time, "geral", PERFIS, 3)
        v1 = gestor.configurar_time("geral", PERFIS, 3)
        assert v1["versao"] == 1 and v1["usuario"] == "gestor" and operador.times() == [v1]
        antes = sha256(gestor.indice.read_bytes()).digest()
        assert _chamar_antigo(None) is True
        assert sha256(gestor.indice.read_bytes()).digest() == antes

        s = operador.analise(*PAR)
        assert _resumo(s) == anterior["rodada"]
        s = operador.analise(*PAR, "processar", pedido=s["pedido"])
        primeira = supervisor.analise(*PAR, "aprovar", pedido=s["pedido"])
        assert primeira["estado"] == "concluida" and len(primeira["achados"]) == 4
        assert [c.args[1] for c in chamadas.call_args_list] == ["variacao"]
        via_acp.assert_not_called()

        s = operador.analise(*PAR, "reiniciar", pedido=primeira["pedido"], equipe="geral", versao=1)
        assert s["rodada"] == 2 and s["saldo"] == s["teto"] == 3
        with closing(sqlite3.connect(gestor.indice.as_uri() + "?mode=ro", uri=True)) as db:
            assert db.execute("SELECT versao FROM projeto").fetchall() == [(4,)]
        s = operador.analise(*PAR, "passo", pedido=s["pedido"])
        assert s["saldo"] == 2 and s["pareceres"] == 1
        v2 = gestor.configurar_time("geral", PERFIS, 4, versao=1)
        operador = _entrar("operador", senhas["operador"])
        assert operador.times() == [v2] and operador.analise(*PAR) == s
        s = operador.analise(*PAR, "processar", pedido=s["pedido"])
        _negar(operador.analise, *PAR, "aprovar", pedido=s["pedido"])
        final = supervisor.analise(*PAR, "aprovar", pedido=s["pedido"])
        assert final["estado"] == "concluida" and final["achados"] == primeira["achados"]
        assert final["versao"] == 1 and final["teto"] == 3 and final["saldo"] == 1
        assert [(t["provedor"], t["estado"], t["usuario"]) for t in final["tentativas"]] == [
            ("acp", "confirmada", "operador"), ("processo", "confirmada", "operador")]
        assert final["historico"][-1]["usuario"] == "supervisor"
        _negar(operador.analise, *PAR, "reiniciar", pedido=final["pedido"], equipe="geral", versao=1)
        assert [c.args[0] for c in via_acp.call_args_list] == ["integridade"]
        assert [c.args[1] for c in chamadas.call_args_list] == ["variacao", "variacao"]
        assert len(operador.revisoes()) == 2
        for r in (primeira, final):
            assert r["leituras"] == r["chamadas_externas"] == 0
            assert operador.analise(*PAR, rodada=r["rodada"]) == r
        for nome in PAR:
            assert _resumo(supervisor.ver(nome)) == anterior["origens"][nome]
        fonte.assert_not_called()
        csv.assert_not_called()
        with closing(sqlite3.connect(gestor.indice.as_uri() + "?mode=ro", uri=True)) as db:
            times.conferir(db)
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            assert db.execute("SELECT versao FROM projeto").fetchall() == [(26,)]
        for arquivo in Path("estado").rglob("*.sqlite"):
            dados = arquivo.read_bytes()
            assert all(senha.encode() not in dados for senha in senhas.values())


def verificar(antigo):
    dados = antigo.read_bytes()
    if sha256(dados).hexdigest() != ANTERIOR:
        raise ValueError("Use o WOLF.pyzw da distribuição Windows 0.4.0 verificada.")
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
        programa = "import runpy,sys; runpy.run_path('ensaio.py')['_migrar'](sys.argv[1])"
        r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", programa, versao], env=ambiente, cwd=pasta,
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=210)
        if r.returncode:
            raise RuntimeError("Falha na migração sintética das equipes.")
        print(f"0.4.0 -> {versao} OK | 20 confirmados | 0 releituras | abertura pela 0.4.0 recusada")
        print("2 rodadas | 4 achados iguais | equipe v1 | saldo 3 -> 2 -> 1 | v2 vigente | SQLite OK")
        print("WOLF.pyzw", sha256(novo).hexdigest())


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("antigo", type=Path)
    verificar(parser.parse_args().antigo)
