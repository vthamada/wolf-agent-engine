"""Lado WOLF da prova. O perfil escolhe o executor e o processo concede o canal Hermes."""

from contextlib import closing
import json
import os
from pathlib import Path
import signal
import sqlite3
import sys
from time import monotonic
from unittest.mock import patch


PAR = ("exemplo", "revisao")
ETAPAS = ("integridade", "variacao")
FALHAS = {"omitir": "omissao", "cancelar": "cancelada", "cair": "interrompida"}
MOTIVOS = {"omitir": "omitida", "cancelar": "turno_cancelado", "cair": "interrompida"}
HERMES = dict(executor="hermes-acp", revisao_executor="750c82d8c6ea29fe0d431cd71d4baef86692eb64",
              modelo_ia="custom:synthetic")
PERFIS = {
    "integridade": dict(provedor="hermes", modelo="cobertura", alternativa="local", timeout=60,
                        triagem="bayes:padrao"),
    "variacao": dict(provedor="hermes", modelo="robusto", alternativa="processo", timeout=60,
                     triagem="vizinhos:k3"),
}
ESPERADOS = [("SKU-005", "ausente"), ("SKU-009", "saiu"), ("SKU-003", "ficou_zero"),
             ("SKU-007", "queda"), ("SKU-006", "queda")]
ALTAS = ["SKU-003", "SKU-005", "SKU-009"]
NORMAIS = ["SKU-006", "SKU-007"]


def perfis_para(fase):
    perfis = {nome: dict(p) for nome, p in PERFIS.items()}
    if fase == "iniciar_controle":
        for p in perfis.values():
            p["provedor"] = "acp"
    elif fase != "iniciar":
        nome = fase.removeprefix("iniciar_")
        assert nome in ETAPAS and fase == "iniciar_" + nome
        perfis[nome].update(provedor=perfis[nome]["alternativa"], alternativa=None)
    return perfis


def identidade(t, versao):
    """Oráculo independente do cadastro e da escolha de executor no pacote."""
    if t["provedor"] == "hermes":
        return HERMES.copy()
    nome = {"acp": "wolf-acp", "local": "wolf-local", "processo": "wolf-processo"}[t["provedor"]]
    return dict(executor=nome, revisao_executor=versao, modelo_ia=PERFIS[t["etapa"]]["triagem"])


def inicializar(fila, fase):
    for nome in (*PAR, "base"):
        s = fila.nova(nome, arquivo=Path("/app") / f"catalogo-{nome}.csv")
        s = fila.agir(nome, "autorizar", s["pedido"])
        s = fila.processar(nome, s["pedido"])
        assert (s["estado"], s["leituras"]) == ("aprovacao", 10)
        fila.agir(nome, "aprovar", s["pedido"])
    fila.configurar_time("dupla", perfis_para(fase), 3)


def negar(fila, s):
    for acao in ("passo", "processar"):
        try:
            fila.analise(*PAR, acao, pedido=s["pedido"])
        except PermissionError:
            continue
        raise AssertionError("Reenvio permitido")


def supervisionar(fila, s):
    assert [(a["item"], a["motivo"]) for a in s["achados"]] == ESPERADOS
    assert [a["prioridade"] for a in s["achados"]] == ["alta", "alta", "alta", "normal", "alta"]
    assert len(s["consultas"]) == 1 and s["consultas"][0]["motivo"] == "queda"
    antes = s
    s = fila.analise(*PAR, "marcar-alta", pedido=s["pedido"], itens=ALTAS)
    assert s["conferencia"]["pendentes"] == 2
    try:
        fila.analise(*PAR, "aprovar", pedido=s["pedido"])
    except PermissionError:
        assert fila.analise(*PAR) == s
    else:
        raise AssertionError("Aprovação com pendências")
    s = fila.analise(*PAR, "marcar-normal", pedido=s["pedido"], itens=NORMAIS)
    s = fila.analise(*PAR, "aprovar", pedido=s["pedido"])
    assert s == fila.analise(*PAR) and s["estado"] == "concluida"
    assert s["conferencia"] == dict(total=5, conferidos=5, altas=3, normais=2, pendentes=0, divergencias=1)
    assert [a["item"] for a in s["achados"] if a["prioridade"] != a["prioridade_humana"]] == ["SKU-006"]
    assert all(s[k] == antes[k] for k in ("tentativas", "saldo", "consultas"))
    assert sum(e["acao"] == "aprovar" for e in s["historico"]) == 1
    negar(fila, s)
    return s


def comparar(fila, s):
    from extensions.local.triagem import METODOS

    dados = fila.avaliar_triagem(*PAR, 1, pedido=s["pedido"], limite=3)
    assert fila.analise(*PAR) == s
    assert dados["total"] == 5 and dados["altas_humanas"] == 3 and dados["topo"] == 3
    combinacoes = dados["combinacoes"]
    assert len(combinacoes) == 36 and not any(r["falhas"] for r in combinacoes)
    opcoes = (None, *METODOS)
    assert {(c["integridade"], c["variacao"]) for c in combinacoes} == {(i, v) for i in opcoes for v in opcoes}
    registrada = dados["registrada"]
    assert registrada in combinacoes and dados["original"] in combinacoes
    assert [registrada[k] for k in ETAPAS] == ["bayes:padrao", "vizinhos:k3"]
    assert (registrada["acertos_altas"], registrada["falsos_positivos"], registrada["falsos_negativos"],
            registrada["classificados"]) == (3, 1, 0, 5)
    return len(combinacoes)


def executar(fase, ponto):
    if not __debug__ or os.geteuid() != 65534 or set(os.listdir("/sys/class/net")) != {"lo"}:
        raise RuntimeError("Isolamento inválido")
    os.environ.clear()
    os.environ.update(HOME="/tmp", TMPDIR="/tmp", PATH="/usr/local/bin:/usr/bin:/bin")
    sys.path[:0] = ["/app/WOLF.pyzw", "/app"]
    from wolf_engine import LocalConnector
    from extensions.local import triagem
    from packages.core import VERSAO_EXECUTOR, execucao
    from packages.providers import acp
    from packages.agents import analise
    from packages.orchestration.fila import Fila
    from packages.agents.roteamento import consumo
    from cliente import RespostasOmitidas, TurnoIncompleto, executar as turno

    telemetria = {}
    retornou = False
    envios = []

    def transportar(etapa, modelo, linhas, fim, *, consulta=None):
        assert consulta == ([] if etapa == "integridade" else [["r00006", "known", 8, "known", 2]])
        assert fase in (*ETAPAS, *FALHAS)
        assert etapa == (fase if fase in ETAPAS else "variacao")
        assert not envios and modelo == PERFIS[etapa]["modelo"]
        envios.append(etapa)
        try:
            resultado, medidas = turno(sys.stdin.buffer, sys.stdout.buffer, "/tmp/agente",
                                        etapa, modelo, linhas, consulta=consulta, cancelar=fase == "cancelar")
        except RespostasOmitidas:
            telemetria["omissao"] = 1
            raise execucao.RespostaOmitida() from None
        except TurnoIncompleto:
            telemetria["interrompida"] = 1
            raise execucao.TurnoInterrompido() from None
        telemetria.update(medidas)
        if fase == "cancelar":
            telemetria["cancelada"] = int(resultado is None)
            raise execucao.TurnoCancelado()
        if monotonic() >= fim:
            raise TimeoutError()
        return resultado

    def corte(momento, etapa):
        nonlocal retornou
        if momento == "apos_retorno":
            retornou = True
        if retornou and momento == ponto:
            assert etapa == fase and telemetria["fragmentos"] > 0
            print(json.dumps(dict(corte=ponto, etapa=etapa)), flush=True)
            os.kill(os.getpid(), signal.SIGKILL)

    iniciando = fase in ("iniciar", "iniciar_controle", "iniciar_integridade", "iniciar_variacao")
    # Somente o cadastro com Hermes e o processo que executa o turno recebem o canal.
    canal = transportar if (iniciando and fase != "iniciar_controle") or fase in (*ETAPAS, *FALHAS) else None
    fila = Fila(Path("/tmp/fila"), "sintetico", "alpha", relogio=lambda: 0, hermes=canal)
    if iniciando:
        inicializar(fila, fase)
    with patch.object(LocalConnector, "call", side_effect=AssertionError("Releitura")), \
            patch("packages.orchestration.fila.importar", side_effect=AssertionError("Reabertura")), \
            patch.object(analise, "despachar", wraps=analise.despachar) as alternativas, \
            patch.object(acp, "despachar", wraps=acp.despachar) as despachos, \
            patch.object(triagem, "classificar", wraps=triagem.classificar) as classificar:
        if iniciando:
            s = fila.analise(*PAR, "criar", equipe="dupla", versao=1, base="base")
            assert (s["estado"], s["saldo"], s["pareceres"]) == ("pronta", 3, 0)
            assert s["perfis"] == perfis_para(fase)
        else:
            s = fila.analise(*PAR)
        inicio = s["pareceres"]
        if fase == "interno":
            n = s["pareceres"]
            nome = ETAPAS[n]
            provedor = PERFIS[nome]["alternativa"]
            assert s["perfis"][nome]["provedor"] == provedor
            s = fila.analise(*PAR, "passo", pedido=s["pedido"])
            assert s["pareceres"] == n + 1 and s["saldo"] == 2 - n
            assert alternativas.call_args.args[:2] == (provedor, nome)
        elif fase == "resolver":
            assert s["estado"] == "incerta" and s["tentativas"][-1]["estado"] == "reservada"
            negar(fila, s)
            n = s["pareceres"]
            assert s["saldo"] == 2 - n and n in (0, 1)
            s = fila.analise(*PAR, "resolver", pedido=s["pedido"])
            assert s["tentativas"][-1]["estado"] == "incerta" and s["saldo"] == 2 - n
            s = fila.analise(*PAR, "passo", pedido=s["pedido"])
            assert s["pareceres"] == n + 1 and s["saldo"] == 1 - n
            assert alternativas.call_args.args[:2] == (PERFIS[ETAPAS[n]]["alternativa"], ETAPAS[n])
        elif fase in (*ETAPAS, *FALHAS):
            s = fila.analise(*PAR, "passo", pedido=s["pedido"], corte=corte)
            assert ponto == "-"
            if fase in ETAPAS:
                n = ETAPAS.index(fase) + 1
                assert (s["estado"], s["pareceres"]) == ("pronta", n)
                assert s["tentativas"][-1]["estado"] == "confirmada" and telemetria["fragmentos"]
            else:
                assert (s["estado"], s["impedimento"], s["pareceres"], s["saldo"]) == (
                    "bloqueada", MOTIVOS[fase], 1, 1)
                assert s["tentativas"][-1]["estado"] == MOTIVOS[fase]
                assert telemetria[FALHAS[fase]] == 1
                negar(fila, s)
        elif fase in ("controle", "finalizar"):
            if fase == "finalizar":
                assert s["pareceres"] == 2
            s = fila.analise(*PAR, "processar", pedido=s["pedido"])
            assert s["estado"] == "revisao" and s["leituras"] == 0
            assert [t["etapa"] for t in s["tentativas"] if t["estado"] == "confirmada"] == list(ETAPAS)
            s = supervisionar(fila, s)
        else:
            assert iniciando
        assert [p["estado"] for p in s["consultas"]] == [[], ["pendente"], ["respondida"]][s["pareceres"]]
        reaberta = Fila(Path("/tmp/fila"), "sintetico", "alpha", relogio=lambda: 0)
        assert reaberta.analise(*PAR) == s
        if s.get("proximo_provedor") == "hermes" and s["estado"] == "pronta":
            negar(reaberta, s)
            assert reaberta.analise(*PAR) == s
        uso = consumo(reaberta.revisoes())
        assert sum(g["reservas"] for g in uso) == len(s["tentativas"])
        for t in s["tentativas"]:
            esperado = identidade(t, VERSAO_EXECUTOR)
            assert all(t[k] == v for k, v in esperado.items())
            assert t["triagem"] == PERFIS[t["etapa"]]["triagem"]
            if t["estado"] == "confirmada":
                assert t["estado_triagem"] == "confirmada"
                assert t["classificados"] == (2 if t["etapa"] == "integridade" else 3)
                assert t["altas"] == 2
            else:
                assert all(t[k] is None for k in ("estado_triagem", "classificados", "altas"))
            assert len(t["reserva"]) == 64
            assert (t["recibo"] is None) == (t["estado"] == "incerta")
            prova = reaberta.conferir_tentativa(*PAR, 1, t["recibo"] or t["reserva"])
            assert prova["desfecho"] == t["estado"] and prova["numero"] == t["numero"]
            assert all(prova[k] == t[k] for k in ("provedor", "triagem", "estado_triagem", "classificados", "altas"))
            assert all(prova[k] == v for k, v in esperado.items())
            assert any(all(g[k] == v for k, v in esperado.items()) and g["etapa"] == t["etapa"]
                       and g["provedor"] == t["provedor"] and g["triagem"] == t["triagem"]
                       and g["desfechos"].get(t["estado"]) == 1 for g in uso)
        assert [c.args[:2] for c in classificar.call_args_list] == [
            (PERFIS[k]["triagem"], k) for k in ETAPAS[inicio:s["pareceres"]]]
        classificacoes = classificar.call_count
        comparacoes = comparar(reaberta, s) if s["estado"] == "concluida" else 0
        assert classificar.call_count == classificacoes + (10 if comparacoes else 0)
        assert [fila.ver(c)["leituras"] for c in (*PAR, "base")] == [10, 10, 10]
        assert alternativas.call_count == int(fase in ("resolver", "interno"))
        assert len(envios) == int(fase in (*ETAPAS, *FALHAS))
        assert despachos.call_count == (2 if fase == "controle" else len(envios))
        assert [c.args[0] for c in despachos.call_args_list] == (list(ETAPAS) if fase == "controle" else envios)
        with closing(sqlite3.connect(fila.indice)) as db:
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        print(json.dumps(dict(estado=s["estado"], saldo=s["saldo"], confirmados=s["pareceres"],
                              locais=alternativas.call_count, despachos=despachos.call_count,
                              classificacoes=classificacoes, comparacoes=comparacoes,
                              conferidos=s.get("conferencia", {}).get("conferidos", 0),
                              divergencias=s.get("conferencia", {}).get("divergencias", 0),
                              provedores=[t["provedor"] for t in s["tentativas"]],
                              executores=[t["executor"] for t in s["tentativas"]],
                              modelos=[t["modelo_ia"] for t in s["tentativas"]],
                              triagens=[t["triagem"] for t in s["tentativas"]],
                              desfechos=[t["estado"] for t in s["tentativas"]],
                              tempos=[t["duracao_ms"] for t in s["tentativas"]], **telemetria)), flush=True)


if __name__ == "__main__":
    executar(*sys.argv[1:])
