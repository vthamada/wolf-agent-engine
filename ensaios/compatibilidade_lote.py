"""Troca o aplicativo entre etapas de uma coleta e de uma rodada de especialistas."""

from argparse import ArgumentParser
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from migracao_consultas import _indice
from migracao_times import PAR, PERFIS, _antes_das_rotas, _resumo

ANTERIORES = {
    "7b9854770e679b8e9231c773cd6d62b7a9163faf97df0765759562c3ce9b463d": "0.21.0",
    "9d3bcd64432d9ea63d10e104b9fb894489e678ef70259d926b44e57d4ab80a73": "0.20.0",
    "8b91182e838f633299364db1530cb01c66dc90ca5eb76576d397a71d680e2553": "0.19.0",
    "11b41c63410c3f326984c6d3e97a568995a0c63dc1d72964a4d95b70818af42d": "0.18.0",
    "34621f2d86ea29f8727fdf5824de8291a87781e57f42501b5584b95c5f15828b": "0.17.0",
    "83d87bb2d974eb1eef389b7d1ec1a08e99f98ffb898301b29c87a3ebd086966c": "0.16.0",
    "636ba400d67f4133a9140a665487df3630e209778082fe2192d924b7a9371be5": "0.15.0",
    "b923762565142be0d6004e8b8c3a6b0b8a07ffbace0d91c47e0b2f2dab68f3ba": "0.13.0",
    "069fd15c6799a68c504a3f51e290df122706f443b4ed6f9538cee6a538071e1d": "0.14.0",
}
EXECUTOR = "0.13.0"
DESTINO = "0.22.0"
MISSAO = "batch-01"


def _conferir(fila, final, *, incluidos=False):
    _indice(fila, 25)
    s = fila.ver(MISSAO)
    c = fila.coleta(MISSAO)
    r = fila.analise(*PAR, rodada=1)
    assert c["pedido"] == s["pedido"]
    assert c["reservas"] == c["leituras"] == s["leituras"] == (11 if final else 5)
    itens = {i["item"]: (i["quality"], i["value"]) for i in s["resultados"]}
    assert len(itens) == len(s["resultados"]) == c["confirmados"] == (10 if final else 4)
    assert itens["i02"] == ("known", 0)
    assert s["estado"] == ("aprovacao" if final else "espera")
    tentativas = [(t["item"], t["numero"], t["inicio"]) for t in c["tentativas"]]
    previstas = [(f"i{i:02}", 1, 100) for i in range(1, 6)]
    if final:
        assert itens["i06"] == ("missing", None)
        previstas += [("i05", 2, 103)] + [(f"i{i:02}", 1, 103) for i in range(6, 11)]
    assert tentativas == previstas
    assert c["tentativas"][4]["leitura"] == "rate_limited" and c["tentativas"][4]["proximo"] == 103
    assert r["leituras"] == r["chamadas_externas"] == 0
    n = 2 if final else 1
    assert r["pareceres"] == len(r["tentativas"]) == n and r["saldo"] == 3 - n
    assert r["estado"] == ("revisao" if final else "pronta")
    if final:
        assert len(r["achados"]) == (6 if incluidos else 4)
        if incluidos:
            assert r["inclusoes"] == 2
            assert [e["referencia"] for e in r["historico"][-2:]] == ["r00001", "r00006"]
            assert [e["item"] for e in r["achados"] if e["etapa"] == "supervisor"] == ["SKU-001", "SKU-006"]
    else:
        assert r["etapas"]["variacao"] == "pronta"
    evidencias = set()
    especialistas = [("integridade", "wolf-acp"), ("variacao", "wolf-processo")]
    for t, (etapa, executor) in zip(r["tentativas"], especialistas[:n], strict=True):
        assert (t["etapa"], t["executor"]) == (etapa, executor)
        for campo in ("reserva", "recibo"):
            assert t[campo] not in evidencias
            evidencias.add(t[campo])
            info = fila.conferir_tentativa(*PAR, 1, t[campo])
            assert info["tipo"] == campo and info["etapa"] == etapa and info["executor"] == executor
            assert info["revisao_executor"] == EXECUTOR and info["desfecho"] == "confirmada"
    return _resumo([s, c, _antes_das_rotas(r), fila.times(), *(fila.ver(codigo) for codigo in PAR)])


def _preparar(fila):
    fila.configurar_time("dupla", PERFIS, 3)
    for codigo in PAR:
        csv = Path(codigo + ".csv")
        s = fila.nova(codigo, arquivo=csv)
        csv.unlink()  # Cópia descartável do catálogo sintético.
        s = fila.agir(codigo, "autorizar", s["pedido"])
        s = fila.processar(codigo, s["pedido"])
        s = fila.agir(codigo, "aprovar", s["pedido"])
        assert s["estado"] == "concluida" and s["leituras"] == len(s["resultados"]) == 10
    s = fila.nova(MISSAO, fonte="transitoria")
    s = fila.agir(MISSAO, "autorizar", s["pedido"])
    s = fila.processar(MISSAO, s["pedido"])
    assert s["proximo"] == 103
    r = fila.analise(*PAR, "criar", equipe="dupla", versao=1)
    r = fila.analise(*PAR, "passo", pedido=r["pedido"])
    assert r["etapas"]["integridade"] == "concluida"
    return _conferir(fila, False)


def _retomar(fila, parcial):
    from wolf_engine import LocalConnector
    if "wolf_local" in sys.modules:
        from wolf_local import analise
    else:
        from packages.agents import analise

    assert _conferir(fila, False) == parcial
    previa = fila.analise(*PAR)
    fontes = [fila.ver(c)["pedido"] for c in PAR]
    s = fila.ver(MISSAO)
    pedidos = {MISSAO: s["pedido"]}
    fila.relogio = lambda: 102
    with patch.object(LocalConnector, "call", side_effect=AssertionError("Leitura antecipada")):
        limite = fila.executar_lote(pedidos)
        assert limite["motivo"] == "limite" and limite["passos"] == 0
        assert fila.ver(MISSAO)["pedido"] == s["pedido"]

    fila.relogio = lambda: 103
    original = LocalConnector.call
    with patch.object(LocalConnector, "call", autospec=True, side_effect=original) as leituras:
        lote = fila.executar_lote(pedidos)
        assert lote["motivo"] == "concluida"
        assert [c.args[3:] for c in leituras.call_args_list] == [
            ("i05", 2, 103), *((f"i{i:02}", 1, 103) for i in range(6, 11))]
    assert fila.ver(MISSAO)["resultados"][:4] == s["resultados"]
    with patch.object(LocalConnector, "call", side_effect=AssertionError("Releitura")), \
            patch.object(analise, "despachar", wraps=analise.despachar) as chamadas:
        r = fila.analise(*PAR, "passo", pedido=previa["pedido"])
        assert r["etapas"]["consolidacao"] == "pronta"
        assert r["tentativas"][:1] == previa["tentativas"]
        fila.analise(*PAR, "passo", pedido=r["pedido"])
        assert [fila.ver(c)["pedido"] for c in PAR] == fontes
        resultado = _conferir(fila, True)
        assert [c.args[:2] for c in chamadas.call_args_list] == [("processo", "variacao")]
        return resultado


def _executar():
    fase, versao, resumo = json.load(sys.stdin)
    pacote = Path(versao + ".pyzw").resolve()
    sys.path.insert(0, str(pacote))
    from zipfile import ZipFile
    with ZipFile(pacote) as app:
        legado = "wolf_local/__init__.py" in app.namelist()
    if legado:
        import wolf_local
    else:
        import packages.core as wolf_local
    if "wolf_local" in sys.modules:
        from wolf_local.fila import Fila
    else:
        from packages.orchestration.fila import Fila

    assert Path(wolf_local.__loader__.archive) == pacote and wolf_local.VERSAO == versao
    if versao == DESTINO:
        assert wolf_local.VERSAO_EXECUTOR == EXECUTOR
    if fase == "preparar":
        return _preparar(Fila("estado", "local", "alpha", relogio=lambda: 100))

    with ExitStack() as pilha:
        bloqueios = ["wolf_local.fila.importar" if legado else "packages.orchestration.fila.importar", "wolf_local.acp.despachar" if legado else "packages.providers.acp.despachar"]
        if fase != "retomar":
            bloqueios += ["wolf_engine.LocalConnector.call", "wolf_local.analise.despachar" if legado else "packages.agents.analise.despachar"]
        vetos = [pilha.enter_context(patch(nome, side_effect=AssertionError("Chamada indevida")))
                 for nome in bloqueios]
        if fase == "retomar":
            resumo = _retomar(Fila("estado", "local", "alpha", relogio=lambda: 100), resumo)
        else:
            fila = Fila("estado", "local", "alpha", relogio=lambda: 103)
            if fase == "incluir":
                assert _conferir(fila, True) == resumo
                c = fila.cobertura(*PAR, 1)
                assert c["resumo"]["sem_alerta"] == 3
                fila.analise(*PAR, "incluir-lote", pedido=c["pedido"], itens=["SKU-006", "SKU-001"])
                assert fila.cobertura(*PAR, 1)["resumo"]["sem_alerta"] == 1
                resumo = _conferir(fila, True, incluidos=True)
            else:
                assert fase in ("conferir", "reabrir")
                assert _conferir(fila, True, incluidos=fase == "reabrir") == resumo
        for veto in vetos:
            veto.assert_not_called()
        return resumo


def verificar(antigo):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import ROOT, aplicativo

    anterior = antigo.read_bytes()
    origem = ANTERIORES.get(sha256(anterior).hexdigest())
    if origem is None:
        raise ValueError("Use o arquivo .pyzw verificado de uma das versões de 0.13.0 a 0.21.0.")
    atual = aplicativo()
    with TemporaryDirectory(prefix="wolf-lote-") as tmp:
        pasta = Path(tmp)
        for versao, dados in ((origem, anterior), (DESTINO, atual)):
            (pasta / (versao + ".pyzw")).write_bytes(dados)
        for nome in (Path(__file__).name, "migracao_consultas.py", "migracao_times.py"):
            (pasta / nome).write_bytes(Path(__file__).with_name(nome).read_bytes())
        for nome in PAR:
            (pasta / (nome + ".csv")).write_bytes((ROOT / "fixtures" / f"catalogo-{nome}.csv").read_bytes())
        ambiente = {k: tmp for k in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR")}
        ambiente["SystemRoot"] = os.environ["SystemRoot"]
        programa = "import runpy; print(runpy.run_path('compatibilidade_lote.py')['_executar']())"
        resumo = None
        for fase, versao in (("preparar", origem), ("retomar", DESTINO), ("conferir", origem), ("conferir", DESTINO),
                             ("incluir", DESTINO), ("reabrir", origem), ("reabrir", DESTINO)):
            leitura = fase in ("conferir", "reabrir")
            if leitura:
                indice, = pasta.glob("estado/*/indice.sqlite")
                antes = indice.read_bytes()
            r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", programa], capture_output=True,
                               input=json.dumps([fase, versao, resumo]).encode(), cwd=pasta, env=ambiente, timeout=120)
            if r.returncode:
                raise RuntimeError(f"Falha na etapa {fase} com a versão {versao}.")
            resumo = r.stdout.decode("ascii").strip()
            assert len(bytes.fromhex(resumo)) == 32
            if leitura:
                assert indice.read_bytes() == antes
            print(f"{versao} | {fase} | indice 25 OK", flush=True)
    print("10 resultados | 11 leituras | 0 releituras de confirmados | 2 recibos | 2 inclusoes | executor", EXECUTOR)
    print("WOLF.pyzw", sha256(atual).hexdigest())


if __name__ == "__main__":
    if os.name != "nt" or not __debug__:
        raise SystemExit("Este ensaio exige Windows e verificações habilitadas.")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("antigo", type=Path)
    try:
        verificar(parser.parse_args().antigo)
    except (OSError, subprocess.SubprocessError):
        raise SystemExit("Falha de acesso ou prazo no ensaio de compatibilidade.") from None
    except (ValueError, RuntimeError) as exc:
        raise SystemExit(str(exc)) from None
