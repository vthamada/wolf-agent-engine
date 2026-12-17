"""Seis SIGKILL no mesmo volume. Cada retomada reabre o aplicativo em outro contêiner."""

from contextlib import closing
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
from secrets import token_urlsafe
import signal
import sqlite3
import subprocess
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cortes_analise import ACHADOS, PAR, ambiente, importar, negar


PERFIS = {
    "integridade": dict(provedor="acp", modelo="cobertura", alternativa="local", timeout=30,
                        triagem="bayes:padrao"),
    "variacao": dict(provedor="processo", modelo="robusto", alternativa="local", timeout=30,
                     triagem="vizinhos:k3"),
}
LOTE = ["SKU-006", "SKU-007"]
MANUAL = "SKU-011"
RESTANTES = ["SKU-003", "SKU-005", "SKU-009", MANUAL]
ACOES = [("marcar-normal", dict(itens=LOTE)), ("marcar-alta", dict(item=LOTE[0])), ("aprovar", {})]
CORTES = [(acao, ponto) for acao, _ in ACOES for ponto in ("antes_commit", "apos_commit")]


def preparar(gestor, op, sup, contas):
    s = gestor.nova("base", arquivo=Path("/app/catalogo-base.csv"))
    s = gestor.agir("base", "autorizar", s["pedido"])
    s = gestor.processar("base", s["pedido"])
    gestor.agir("base", "aprovar", s["pedido"])
    importar(gestor)
    gestor.proteger("gestor", contas["gestor"])
    for papel in ("operador", "supervisor"):
        gestor.operador("criar", papel, papel, contas[papel])
    gestor.configurar_time("dupla", PERFIS, 3)
    op.entrar("operador", contas["operador"])
    sup.entrar("supervisor", contas["supervisor"])
    s = op.analise(*PAR, "criar", equipe="dupla", versao=1, base="base")
    s = op.analise(*PAR, "processar", pedido=s["pedido"])
    assert [(a["item"], a["motivo"]) for a in s["achados"]] == [
        *((a[0], a[2]) for a in ACHADOS), ("SKU-006", "queda")]
    assert s["achados"][-1]["prioridade"] == "alta"
    sup.analise(*PAR, "incluir", item=MANUAL, pedido=s["pedido"])


def conferir(s, etapa):
    # etapa é a quantidade de decisões humanas confirmadas após a inclusão manual.
    assert s["estado"] == ("concluida" if etapa == 4 else "revisao")
    assert (s["pareceres"], s["saldo"], s["versao"], s["perfis"]) == (2, 1, 1, PERFIS)
    assert (s["leituras"], s["chamadas_externas"]) == (0, 0)
    assert [c["estado"] for c in s["consultas"]] == ["respondida"]
    assert [(t["executor"], t["modelo_ia"], t["estado_triagem"]) for t in s["tentativas"]] == [
        ("wolf-acp", "bayes:padrao", "confirmada"), ("wolf-processo", "vizinhos:k3", "confirmada")]
    assert len(s["achados"]) == 6 and {a["item"] for a in s["achados"]} == set(LOTE + RESTANTES)
    assert sum("prioridade" in a for a in s["achados"]) == 5
    historico = s["historico"]
    assert [e["acao"] for e in historico[:7]] == [
        "criar", "reservar", "confirmar", "reservar", "confirmar", "confirmar", "incluir"]
    assert [e["usuario"] for e in historico] == ["operador"] * 6 + ["supervisor"] * (1 + etapa)
    assert [e["acao"] for e in historico[7:]] == ["marcar-normal", "marcar-alta", "marcar-alta", "aprovar"][:etapa]
    assert [e["quantidade"] for e in historico[7:10]] == [2, 1, 4][:etapa]
    esperado = dict.fromkeys(LOTE, "normal") if etapa else {}
    if etapa >= 2:
        esperado[LOTE[0]] = "alta"
    if etapa >= 3:
        esperado.update(dict.fromkeys(RESTANTES, "alta"))
    assert {a["item"]: a["prioridade_humana"] for a in s["achados"] if "prioridade_humana" in a} == esperado
    for a in s["achados"]:
        if a["item"] in esperado:
            instante = 4 if a["item"] in RESTANTES else 3 if etapa >= 2 and a["item"] == LOTE[0] else 1
            assert (a["conferido_por"], a["conferido_em"]) == ("supervisor", instante)
        else:
            assert not {"conferido_por", "conferido_em"}.intersection(a)
    if not etapa:
        assert "conferencia" not in s
    else:
        altas = sum(v == "alta" for v in esperado.values())
        erros = sum(a["prioridade"] != esperado[a["item"]] for a in s["achados"]
                    if a["item"] in esperado and "prioridade" in a)
        assert s["conferencia"] == dict(total=6, conferidos=len(esperado), pendentes=6 - len(esperado),
                                         altas=altas, normais=len(esperado) - altas, divergencias=erros)
    return esperado


def evidencia(s):
    # Comparar os recibos, as sugestões e a consulta sem transmitir seu conteúdo entre processos.
    sugestoes = [(a["item"], a["etapa"], a["motivo"], a.get("prioridade")) for a in s["achados"]]
    dados = json.dumps([s["tentativas"], s["consultas"], sugestoes], sort_keys=True)
    return sha256(dados.encode()).hexdigest()


def executar(fase):
    if os.geteuid() == 0 or set(os.listdir("/sys/class/net")) != {"lo"}:
        raise RuntimeError("Condições de isolamento inválidas.")
    sys.path.insert(0, "/app/WOLF.pyzw")
    from extensions.local import triagem
    from wolf_engine import LocalConnector
    from packages.providers import acp
    from packages.agents import analise
    from packages.orchestration.fila import Fila

    entrada = json.load(sys.stdin)
    contas = entrada["contas"]
    pasta = Path("/tmp/conferencia")
    gestor, op, sup = [Fila(pasta, "sintetico", "alpha", relogio=lambda: fase) for _ in range(3)]
    if fase == 0:
        preparar(gestor, op, sup, contas)
    with patch.object(LocalConnector, "call", side_effect=AssertionError("Releitura")), \
            patch("packages.orchestration.fila.importar", side_effect=AssertionError("Reabertura do CSV")), \
            patch.object(analise, "despachar", side_effect=AssertionError("Novo parecer local")), \
            patch.object(acp, "despachar", side_effect=AssertionError("Novo parecer ACP")), \
            patch.object(triagem, "classificar", side_effect=AssertionError("Nova triagem")) as modelo:
        if fase:
            negar(sup.analise, *PAR)
            negar(op.listar)
            op.entrar("operador", contas["operador"])
            sup.entrar("supervisor", contas["supervisor"])
        s = sup.analise(*PAR)
        esperado = conferir(s, (0, 0, 1, 1, 2, 3, 4)[fase])
        resumo = evidencia(s)
        if fase:
            assert resumo == entrada["evidencia"]
            # A fase ímpar retoma o corte anterior ao commit. A par retoma o corte posterior.
            assert (s["pedido"] == entrada["pedido"]) == bool(fase % 2)
            if not fase % 2:
                acao, campos = ACOES[fase // 2 - 1]
                negar(sup.analise, *PAR, acao, pedido=entrada["pedido"], **campos)
        with closing(sqlite3.connect(sup.indice)) as db:
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            assert not db.execute("PRAGMA foreign_key_check").fetchall()
            assert db.execute("SELECT count(*) FROM analises").fetchone() == (1,)
            assert db.execute("SELECT versao FROM projeto").fetchone() == (26,)
        if fase in (2, 3, 4):
            negar(sup.analise, *PAR, "aprovar", pedido=s["pedido"])
        if fase == 4:
            s = sup.analise(*PAR, "marcar-alta", itens=RESTANTES, pedido=s["pedido"])
            conferir(s, 3)
        if fase < len(CORTES):
            acao, ponto = CORTES[fase]
            _, campos = ACOES[fase // 2]
            negar(op.analise, *PAR, acao, pedido=s["pedido"], **campos)
            assert op.analise(*PAR) == s

            def interromper(limite, nome):
                if (limite, nome) == (ponto, "supervisor"):
                    modelo.assert_not_called()
                    print(json.dumps(dict(corte=[acao, ponto], pedido=s["pedido"], evidencia=resumo)), flush=True)
                    os.kill(os.getpid(), signal.SIGKILL)

            sup.analise(*PAR, acao, pedido=s["pedido"], corte=interromper, **campos)
            raise AssertionError("Corte não alcançado")

        negar(sup.analise, *PAR, "aprovar", pedido=s["pedido"])
        assert op.analise(*PAR, rodada=1) == s
        for t in s["tentativas"]:
            r = op.conferir_tentativa(*PAR, 1, t["recibo"])
            assert r["tipo"] == "recibo" and r["desfecho"] == "confirmada" and r["modelo_ia"] == t["modelo_ia"]
        assert [op.ver(c)["leituras"] for c in ("base", *PAR)] == [10, 10, 10]
        destino = pasta / "revisao.csv"
        op.exportar_analise(*PAR, destino, pedido=s["pedido"])
        with destino.open(encoding="utf-8-sig", newline="") as arquivo:
            registros = list(csv.DictReader(arquivo, delimiter=";"))
        assert len(registros) == 6 and {r["item"]: r["prioridade_humana"] for r in registros} == esperado
        modelo.assert_not_called()
        print(json.dumps(dict(pareceres=2, aprovacoes=1, saldo=1, releituras=0, reclassificacoes=0,
                              python=sys.version.split()[0], sqlite=sqlite3.sqlite_version, **s["conferencia"])))


def testar():
    dados = dict(contas={p: token_urlsafe(24) for p in ("gestor", "operador", "supervisor")})
    with ambiente(conferencia=True, consultas=True) as base:
        for fase in range(len(CORTES) + 1):
            r = subprocess.run([*base, str(fase)], input=json.dumps(dados), stdout=subprocess.PIPE,
                               text=True, timeout=120)
            assert r.returncode == (137 if fase < len(CORTES) else 0), (fase, r.returncode)
            resultado = json.loads(r.stdout)
            if fase < len(CORTES):
                assert tuple(resultado["corte"]) == CORTES[fase]
                dados.update(pedido=resultado["pedido"], evidencia=resultado["evidencia"])
                print(fase, *CORTES[fase], r.returncode, flush=True)
            else:
                print(fase, r.returncode, resultado, flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ative as verificações.")
    if len(sys.argv) == 2 and Path(__file__).resolve() == Path("/app/cortar.py"):
        executar(int(sys.argv[1]))
    elif len(sys.argv) == 1:
        testar()
    else:
        raise SystemExit("Use cortes_conferencia.py")
