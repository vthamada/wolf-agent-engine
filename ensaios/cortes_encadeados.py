"""Uma sequência de quedas desde o primeiro HTTP 429 até a aprovação da revisão."""

from contextlib import closing
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
from unittest.mock import patch


PAR = ("batch-01", "atual")
CORTES = ("429", "pedido", "retorno", "resposta", "aprovacao")


def cair(fase):
    print(json.dumps(CORTES[fase]), flush=True)
    os.kill(os.getpid(), signal.SIGKILL)


def negar(funcao, *args, **opcoes):
    try:
        funcao(*args, **opcoes)
    except PermissionError:
        return
    raise AssertionError("Ação indevida")


def executar(fase, numerica):
    if os.geteuid() == 0 or set(os.listdir("/sys/class/net")) != {"lo"}:
        raise RuntimeError("Condições de isolamento inválidas.")
    sys.path.insert(0, "/app/WOLF.pyzw")
    from wolf_engine import LocalConnector
    from packages.providers import acp
    from packages.agents import analise
    from packages.orchestration.fila import Fila

    t = (0, 11, 22, 23, 24, 25)[fase]
    raiz = Path("/tmp") / ("numerica" if numerica else "falha")
    f = Fila(raiz, "sintetica", "alpha", relogio=lambda: t)
    beta = Fila(raiz, "sintetica", "beta", relogio=lambda: t)

    def iniciar(fila, nome, fonte):
        s = fila.nova(nome, fonte=fonte)
        return fila.agir(nome, "autorizar", s["pedido"])

    def concluir(fila, s, limite):
        nonlocal t
        while t <= limite:
            if "avancar" in s["acoes"]:
                s = fila.processar(s["codigo"], s["pedido"])
            if s["estado"] == "aprovacao":
                return fila.agir(s["codigo"], "aprovar", s["pedido"])
            assert s["estado"] == "espera" and s["proximo"] > t
            t += 1
            s = fila.ver(s["codigo"])
        raise AssertionError("Prazo de teste esgotado")

    if fase == 0:
        for nome in ("base", *PAR):
            concluir(beta, iniciar(beta, nome, "nenhuma"), 0)
        base = concluir(f, iniciar(f, "base", "nenhuma" if numerica else "permanente"), 9)
        assert base["leituras"] == (10 if numerica else 12)
        t = 10
        s = iniciar(f, PAR[0], "permanente")

        def apos_429(ponto, item, tentativa, desfecho, prazo):
            if ponto == "after_call" and item == "i05" and tentativa == 1:
                cair(fase)

        f.agir(PAR[0], "avancar", s["pedido"], corte=apos_429)
        raise AssertionError("Primeiro corte não alcançado")

    if fase == 1:
        a = f.ver(PAR[0])
        assert len(a["resultados"]) == 4
        a = concluir(f, a, 20)
        assert t == 20 and a["leituras"] == 12 and a["coleta"] == "partial"
        t = 21
        b = concluir(f, iniciar(f, PAR[1], "nenhuma"), 21)
        assert b["leituras"] == 10 and b["coleta"] == "complete"
        perfis = {e: dict(provedor="acp", modelo=m, alternativa="processo", timeout=30)
                  for e, m in (("integridade", "cobertura"), ("variacao", "limiar"))}
        for fila in (f, beta):
            fila.configurar_time("dupla", perfis, 3)
            fila.analise(*PAR, "criar", equipe="dupla", versao=1, base="base")

    retornou = False

    def cortar(ponto, etapa):
        nonlocal retornou
        if ponto == "apos_retorno":
            retornou = True
        if fase == 1 and retornou and (ponto, etapa) == ("apos_commit", "integridade"):
            cair(fase)
        if fase == 2 and (ponto, etapa) == ("apos_retorno", "variacao"):
            cair(fase)
        if fase == 3 and retornou and (ponto, etapa) == ("apos_commit", "variacao"):
            cair(fase)
        if fase == 4 and (ponto, etapa) == ("apos_commit", "supervisor"):
            cair(fase)

    executar_acp, executar_local = acp.despachar, analise.despachar
    with patch.object(LocalConnector, "call", side_effect=AssertionError("Releitura")), \
            patch.object(analise, "despachar", wraps=analise.despachar) as processo, \
            patch.object(acp, "despachar", wraps=acp.despachar) as via_acp:
        s = f.analise(*PAR)
        negar(beta.analise, *PAR, "processar", pedido=s["pedido"])
        assert beta.analise(*PAR)["consultas"] == [] and beta.ver(PAR[0])["resultados"][0]["value"] == 81
        a = f.ver(PAR[0])
        assert a["resultados"][0]["value"] == 4
        chamadas = [r for r in a["trilha"] if "tool" in r]
        assert len(chamadas) == 12 and len(a["resultados"]) == 10
        assert [(r["attempt"], r["time"]) for r in chamadas if r["item"] == "i05"] == [(1, 10), (2, 14), (3, 17)]
        assert all(sum(r["item"] == item["item"] for r in chamadas) == 1 for item in a["resultados"][:4])
        assert [f.ver(c)["leituras"] for c in ("base", *PAR)] == [10 if numerica else 12, 12, 10]
        assert s["pareceres"] == (0 if fase == 1 else 1 if fase < 4 else 2)
        if fase >= 2:
            pedido, = s["consultas"]
            esperado = ("pendente" if fase < 4 else "respondida") if numerica else "sem_base"
            assert pedido == dict(item="i05", origem="failed", qualidade_base="known" if numerica else "failed",
                                  valor_base=1 if numerica else None, depois=1, estado=esperado,
                                  motivo="sem_alerta" if fase >= 4 and numerica else None)
        if fase == 3:
            assert s["estado"] == "incerta" and s["saldo"] == 1
            negar(f.analise, *PAR, "processar", pedido=s["pedido"])
            s = f.analise(*PAR, "resolver", pedido=s["pedido"])
            assert s["proximo_provedor"] == "processo" and s["saldo"] == 1
        if fase <= 3:
            # Somente a etapa elegível pode ser chamada. O verificador observa
            # inclusive o processo encerrado antes de o comando retornar.
            def permitido(*args, **opcoes):
                if fase == 3:
                    assert args[:2] == ("processo", "variacao") and processo.call_count == 1
                    assert via_acp.call_count == 0
                    return executar_local(*args, **opcoes)
                assert args[0] == ("integridade" if fase == 1 else "variacao") and via_acp.call_count == 1
                assert processo.call_count == 0
                return executar_acp(*args, **opcoes)

            via_acp.side_effect = processo.side_effect = permitido
            f.analise(*PAR, "processar", pedido=s["pedido"], corte=cortar)
        elif fase == 4:
            s = f.analise(*PAR, "processar", pedido=s["pedido"])
            assert via_acp.call_count == processo.call_count == 0 and s["estado"] == "revisao"
            f.analise(*PAR, "aprovar", pedido=s["pedido"], corte=cortar)
        else:
            assert s["estado"] == "concluida" and s["saldo"] == 0
            assert [r["estado"] for r in s["tentativas"]] == ["confirmada", "incerta", "confirmada"]
            assert [r["executor"] for r in s["tentativas"]] == ["wolf-acp", "wolf-acp", "wolf-processo"]
            for tentativa in s["tentativas"]:
                codigo = tentativa["recibo"] or tentativa["reserva"]
                prova = f.conferir_tentativa(*PAR, 1, codigo)
                assert prova["desfecho"] == tentativa["estado"]
                assert prova["tem_recibo"] == (tentativa["estado"] == "confirmada")
                try:
                    beta.conferir_tentativa(*PAR, 1, codigo)
                except ValueError:
                    pass
                else:
                    raise AssertionError("Comprovante aceito por outro projeto")
            assert sum(r["acao"] == "aprovar" for r in s["historico"]) == 1
            assert sum(r["etapa"] == "consolidacao" for r in s["historico"]) == 1
            assert [r["item"] for r in s["achados"]] == ["i06"]
            assert [r["item"] for r in s["outras_mudancas"]] == ["i05"]
            assert s == f.analise(*PAR, "criar", equipe="dupla", versao=1, base="base")
            negar(f.analise, *PAR, "processar", pedido=s["pedido"])
            assert via_acp.call_count == processo.call_count == 0
            with closing(sqlite3.connect(f.indice)) as db:
                assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            print(json.dumps(dict(base=pedido["qualidade_base"], consulta=pedido["estado"],
                                  motivo=pedido["motivo"], tentativas=len(s["tentativas"]),
                                  aprovacoes=1, instantes=[10, 14, 17], releituras=s["leituras"])))
            return
        raise AssertionError("Corte de revisão não alcançado")


def testar():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from cortes_analise import ambiente
    with ambiente(encadeados=True) as base:
        for numerica in (1, 0):
            for fase in range(len(CORTES) + 1):
                r = subprocess.run([*base, str(fase), str(numerica)], stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, text=True, timeout=120)
                assert r.returncode == (137 if fase < len(CORTES) else 0), (fase, r.returncode)
                resultado = json.loads(r.stdout)
                if fase < len(CORTES):
                    assert resultado == CORTES[fase]
                print(numerica, fase, r.returncode, resultado, flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Ative as verificações.")
    if len(sys.argv) == 3:
        executar(int(sys.argv[1]), bool(int(sys.argv[2])))
    elif len(sys.argv) == 1:
        testar()
    else:
        raise SystemExit("Use cortes_encadeados.py")
