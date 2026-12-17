"""Interrupções do aplicativo distribuído nas duas transações de um parecer gerenciado."""

from contextlib import closing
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


ETAPAS = ("integridade", "variacao")
PONTOS = ("antes_reserva", "apos_reserva", "apos_retorno", "antes_recibo", "apos_recibo")
CASOS = [(e, p) for e in ETAPAS for p in PONTOS]
PERFIS = {
    "integridade": dict(provedor="acp", modelo="cobertura", alternativa="local", timeout=15),
    "variacao": dict(provedor="acp", modelo="robusto", alternativa="processo", timeout=15),
}
METODOS = {"integridade": "bayes:padrao", "variacao": "vizinhos:k3"}


def executar(indice, cortar, consultas, triagem):
    if os.geteuid() == 0 or set(os.listdir("/sys/class/net")) != {"lo"}:
        raise RuntimeError("Condições de isolamento inválidas.")
    sys.path.insert(0, "/app/WOLF.pyzw")
    from wolf_engine import LocalConnector
    from packages.providers import acp
    from packages.agents import analise
    from packages.orchestration.fila import Fila
    from extensions.local import triagem as modelos

    senhas = json.load(sys.stdin)
    pasta = Path("/tmp") / f"equipe-{indice}"
    alvo, ponto = CASOS[indice]
    perfis = {k: dict(p, triagem=METODOS[k]) for k, p in PERFIS.items()} if triagem else PERFIS
    anteriores = ETAPAS.index(alvo)
    gerencia = Fila(pasta, "sintetico", "alpha", relogio=lambda: 0 if cortar else 1)
    if cortar:
        if consultas:
            s = gerencia.nova("base", arquivo=Path("/app/catalogo-base.csv"))
            s = gerencia.agir("base", "autorizar", s["pedido"])
            s = gerencia.processar("base", s["pedido"])
            gerencia.agir("base", "aprovar", s["pedido"])
        importar(gerencia)
        gerencia.proteger("gestor", senhas["gestor"])
        for papel in ("operador", "supervisor"):
            gerencia.operador("criar", papel, papel, senhas[papel])
        gerencia.configurar_time("dupla", perfis, 3)
    else:
        negar(gerencia.listar)
        gerencia.entrar("gestor", senhas["gestor"])
        atual = dict(PERFIS, integridade=dict(PERFIS["integridade"], modelo="cadastro"))
        gerencia.configurar_time("dupla", atual, 4, versao=1)

    op, sup = [Fila(pasta, *gerencia.escopo, relogio=gerencia.relogio) for _ in range(2)]
    op.entrar("operador", senhas["operador"])
    sup.entrar("supervisor", senhas["supervisor"])
    with patch.object(LocalConnector, "call", side_effect=AssertionError("Releitura da fonte")), \
            patch("packages.orchestration.fila.importar", side_effect=AssertionError("Reabertura do CSV")), \
            patch.object(modelos, "classificar", wraps=modelos.classificar) as classificar, \
            patch.object(analise, "despachar", wraps=analise.despachar) as locais, \
            patch.object(acp, "despachar", wraps=acp.despachar) as remotos:
        if cortar:
            s = op.analise(*PAR, "criar", equipe="dupla", versao=1, base="base" if consultas else None)
            retornou = False

            def interromper(fase, etapa):
                nonlocal retornou
                if etapa != alvo:
                    return
                if fase == "apos_retorno":
                    retornou = True
                limite = {"antes_commit": "antes_recibo" if retornou else "antes_reserva",
                          "apos_commit": "apos_recibo" if retornou else "apos_reserva"}.get(fase, fase)
                if limite == ponto:
                    assert locais.call_count == 0
                    assert remotos.call_count == anteriores + int(retornou)
                    assert classificar.call_count == (remotos.call_count if triagem else 0)
                    print(json.dumps([etapa, ponto, remotos.call_count]), flush=True)
                    os.kill(os.getpid(), signal.SIGKILL)

            op.analise(*PAR, "processar", pedido=s["pedido"], corte=interromper)
            raise AssertionError("Corte não atingido")

        s = op.analise(*PAR)
        assert (s["perfis"], s["versao"], s["teto"]) == (perfis, 1, 3)
        classificar.assert_not_called()
        n = anteriores + int(ponto == "apos_recibo")
        consumidas = anteriores + int(ponto != "antes_reserva")
        assert (s["pareceres"], s["saldo"]) == (n, 3 - consumidas)
        assert len(s["tentativas"]) == consumidas
        preservadas = list(s["tentativas"])
        for i, tentativa in enumerate(preservadas):
            assert tentativa["executor"] == "wolf-acp"
            evidencia = op.conferir_tentativa(*PAR, 1, tentativa["reserva"])
            assert evidencia["tipo"] == "reserva" and evidencia["tem_recibo"] == (i < n)
            if triagem:
                assert evidencia["modelo_ia"] == METODOS[tentativa["etapa"]]
                assert evidencia["estado_triagem"] == ("confirmada" if i < n else None)
        if consultas:
            assert s["base"] == "base" and op.ver("base")["leituras"] == 10
            assert [p["estado"] for p in s["consultas"]] == [[], ["pendente"], ["respondida"]][n]
        else:
            assert "consultas" not in s
        incerta = consumidas > n
        if incerta:
            assert s["estado"] == "incerta" and s["tentativas"][-1]["estado"] == "reservada"
            for acao in ("resolver", "processar", "passo"):
                negar(op.analise, *PAR, acao, pedido=s["pedido"])
            assert remotos.call_count == locais.call_count == 0
            s = sup.analise(*PAR, "resolver", pedido=s["pedido"])
            assert s["saldo"] == 3 - consumidas and s["tentativas"][-1]["estado"] == "incerta"
        assert s["estado"] == "pronta"
        s = op.analise(*PAR, "processar", pedido=s["pedido"])
        assert [c.args[0] for c in remotos.call_args_list] == list(ETAPAS[consumidas:])
        assert [c.args[:2] for c in locais.call_args_list] == (
            [(PERFIS[alvo]["alternativa"], alvo)] if incerta else [])
        assert (s["pareceres"], s["saldo"], s["estado"], s["leituras"]) == (2, 1 - incerta, "revisao", 0)
        assert [t["etapa"] for t in s["tentativas"] if t["estado"] == "confirmada"] == list(ETAPAS)
        assert s["tentativas"][:n] == preservadas[:n]
        if incerta:
            assert s["tentativas"][n]["reserva"] == preservadas[n]["reserva"]
            assert s["tentativas"][n]["recibo"] is None
            assert s["tentativas"][n + 1]["executor"] == "wolf-" + PERFIS[alvo]["alternativa"]
        for t in s["tentativas"]:
            if t["recibo"]:
                r = sup.conferir_tentativa(*PAR, 1, t["recibo"])
                assert (r["numero"], r["tipo"], r["desfecho"]) == (t["numero"], "recibo", "confirmada")
        esperados = [(x[0], x[2]) for x in ACHADOS]
        if consultas:
            esperados.append(("SKU-006", "queda"))
            assert s["consultas"] == [dict(item="SKU-006", origem="missing", qualidade_base="known",
                                           valor_base=8, depois=2, estado="respondida", motivo="queda")]
            for i, chamada in [(0, c) for c in remotos.call_args_list] + [(1, c) for c in locais.call_args_list]:
                esperado = [] if chamada.args[i] == "integridade" else [["r00006", "known", 8, "known", 2]]
                assert chamada.kwargs["consulta"] == esperado
        assert [(x["item"], x["motivo"]) for x in s["achados"]] == esperados
        negar(op.analise, *PAR, "aprovar", pedido=s["pedido"])
        s = sup.analise(*PAR, "aprovar", pedido=s["pedido"])
        assert s["historico"][-1]["usuario"] == "supervisor"
        assert s == op.analise(*PAR, rodada=1)
        if triagem:
            assert [c.args[:2] for c in classificar.call_args_list] == [(METODOS[e], e) for e in ETAPAS[n:]]
            assert sum(t["classificados"] or 0 for t in s["tentativas"]) == len(esperados)
            assert all(t["modelo_ia"] == METODOS[t["etapa"]] for t in s["tentativas"])
            assert all(a["prioridade"] in ("alta", "normal") for a in s["achados"])
            assert [a["prioridade"] for a in s["achados"] if a["item"] == "SKU-006"] == (["alta"] if consultas else [])
        else:
            classificar.assert_not_called()
        assert [op.ver(c)["leituras"] for c in PAR] == [10, 10]
        with closing(sqlite3.connect(op.indice)) as db:
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        print(json.dumps(dict(confirmadas=n, reservas=consumidas, retomada_acp=remotos.call_count,
                              classificacoes=classificar.call_count,
                              respostas=len(s.get("consultas", [])), achados=len(s["achados"]),
                              alternativas=locais.call_count, saldo_final=s["saldo"])))


def testar(consultas, triagem=False):
    with ambiente(equipes=True, consultas=consultas) as base:
        for indice, (etapa, ponto) in enumerate(CASOS):
            dados = json.dumps({p: token_urlsafe(24) for p in ("gestor", "operador", "supervisor")})
            for cortar in (1, 0):
                r = subprocess.run([*base, str(indice), str(cortar), str(int(consultas)), str(int(triagem))],
                                   input=dados, stdout=subprocess.PIPE,
                                   text=True, timeout=90)
                assert r.returncode == (137 if cortar else 0), (etapa, ponto, r.returncode)
                retorno = json.loads(r.stdout)
                if cortar:
                    assert retorno[:2] == [etapa, ponto]
            print(etapa, ponto, 137, retorno, flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Execute com verificações habilitadas.")
    if len(sys.argv) == 5:
        executar(int(sys.argv[1]), *(bool(int(v)) for v in sys.argv[2:]))
    elif sys.argv[1:] in ([], ["--consultas"], ["--triagem"], ["--consultas", "--triagem"]):
        testar("--consultas" in sys.argv, "--triagem" in sys.argv)
    else:
        raise SystemExit("Use cortes_equipes.py [--consultas] [--triagem]")
