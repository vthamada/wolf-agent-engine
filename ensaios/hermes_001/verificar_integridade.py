"""Exercita listas sintéticas da prova BR em memória, sem banco, Docker, Hermes ou rede."""

from copy import deepcopy
import json
from pathlib import Path
import sys

RAIZ = Path(__file__).resolve().parents[2]
if not __package__:
    sys.path.insert(0, str(RAIZ))

from wolf_engine import Job, SyntheticConnector
from ensaios.hermes_001.integridade import verificar


def _gerar(job, *, cortes=0, enviar=True, parar=False):
    """A fonte vê só a projeção sintética. O relógio avança quatro segundos na reabertura."""
    reservas, recibos, eventos, chamadas = [], [], [], []
    fonte = SyntheticConnector(job, chamadas.append)
    agora = 0
    for item, _ in job.items:
        for n in range(1, job.limit + 1):
            reservas.append(dict(item=item, attempt=n, at=agora))
            corte = item == "i05" and n <= cortes
            if not corte or enviar:
                qualidade, valor, prazo = fonte.call(job.scope[0], "read_item", item, n, agora)
            if corte:
                agora += 4
                if n == job.limit:
                    qualidade, valor = "failed", None
                elif not job.recovery_seconds:
                    continue
                else:
                    qualidade, prazo = "rate_limited", agora + job.recovery_seconds
            if qualidade == "rate_limited":
                if n < job.limit:
                    eventos.append(dict(item=item, attempt=n, due=prazo, recovered=corte))
                    if parar:
                        return dict(job=job, reservations=reservas, history=recibos, scheduled=eventos,
                                    calls=chamadas, status="scheduled", retry_at=prazo, now=agora)
                    agora = prazo
                    continue
                qualidade = "failed"
            recibos.append(dict(item=item, quality=qualidade, value=valor))
            break
    return dict(job=job, reservations=reservas, history=recibos, scheduled=eventos,
                calls=chamadas, status="done", now=agora)


def _retirar(dados, grupo, i):
    exemplo = deepcopy(dados)
    exemplo[grupo].pop(i)
    return exemplo


def _trocar(dados, grupo, i, **campos):
    exemplo = deepcopy(dados)
    exemplo[grupo][i].update(campos)
    return exemplo


def executar():
    if not __debug__:
        raise RuntimeError("Ative as verificações do Python.")
    dados = json.loads((RAIZ / "fixtures/estudo-001.json").read_text(encoding="utf8"))
    assert dados["synthetic"] is True and dados["allowed_tools"] == ["read_item"]
    totais = dict(aceitos=0, recusados=0)

    def tarefa(nome=None):
        falha = dados[nome] if nome else None
        if falha:
            falha = {k: v for k, v in falha.items() if k != "expected"}
        return Job.from_source(dados["project_a"], falha, recovery_seconds=3 if falha else 0)

    def aceitar(caso):
        antes = deepcopy(caso)
        resultado = verificar(**caso)
        assert caso == antes and resultado["confirmados"] == len(caso["history"])
        totais["aceitos"] += 1
        return resultado

    def recusar(caso):
        antes = deepcopy(caso)
        try:
            verificar(**caso)
        except ValueError as erro:
            assert caso == antes and str(erro).isascii() and str(erro).replace("-", "").isalpha()
            totais["recusados"] += 1
        else:
            raise AssertionError("O verificador deveria recusar a sequência.")

    transitoria = tarefa("transient_fault")
    permanente = tarefa("permanent_fault_case")
    simples = _gerar(tarefa())
    normal = _gerar(transitoria)
    parcial = _gerar(permanente)
    beta = _gerar(Job.from_source(dados["project_b"], recovery_seconds=0))
    for caso, reservas in ((simples, 10), (beta, 1), (normal, 11), (parcial, 12)):
        assert aceitar(caso)["reservas"] == reservas
        assert aceitar(dict(caso, calls=None))["pendente"] is None
    assert beta["history"][0]["value"] == 81 and normal["history"][0]["value"] == 4
    assert [r["item"] for r in normal["history"] if r["value"] == 0] == ["i02", "i08"]
    assert normal["history"][5] == dict(item="i06", quality="missing", value=None)
    assert parcial["history"][4] == dict(item="i05", quality="failed", value=None)
    assert aceitar(_gerar(tarefa(), cortes=1))["reservas"] == 11
    limite = _gerar(tarefa(), cortes=2, enviar=False)
    assert aceitar(limite)["reservas"] == 12
    excesso = deepcopy(limite)
    excesso["reservations"].insert(7, dict(item="i05", attempt=4, at=8))
    recusar(dict(excesso, calls=None))
    assert aceitar(dict(job=transitoria, reservations=[], history=[], scheduled=[]))["pendente"] == "i01"
    espera = _gerar(transitoria, parar=True)
    assert aceitar(espera)["prazo"] == 3
    assert aceitar(dict(espera, now=2))["pendente"] == "i05"
    assert aceitar(dict(espera, now=3, status="ready", retry_at=None))["prazo"] == 3
    for job, cortes in ((transitoria, 1), (permanente, 1), (permanente, 3)):
        antes = _gerar(job, cortes=cortes, enviar=False)
        depois = _gerar(job, cortes=cortes)
        assert len(depois["calls"]) - len(antes["calls"]) == cortes
        assert aceitar(antes) == aceitar(depois)
        assert all(antes[k] == depois[k] for k in ("reservations", "history", "scheduled"))
    print("OK | dois projetos | zeros | ausencia | falha | espera | cortes | quarta reserva recusada")

    # Cada exclusão rompe o prefixo ou o vínculo da tentativa. Sem apoio da trilha externa.
    for grupo in ("reservations", "history", "scheduled"):
        for i in range(len(parcial[grupo])):
            recusar(dict(_retirar(parcial, grupo, i), calls=None))
    for grupo in ("reservations", "history", "scheduled", "calls"):
        recusar(dict(normal, **{grupo: normal[grupo] * 2}))
        recusar(dict(parcial, **{grupo: parcial[grupo][::-1]}))
        recusar(_trocar(normal, grupo, 0, texto="conteudo-fora-do-contrato"))
    for campos in (dict(at=-1), dict(at=False), dict(attempt=True), dict(attempt=2), dict(item="i99")):
        recusar(_trocar(normal, "reservations", 0, **campos))
    recusar(_trocar(normal, "reservations", 5, at=2))
    recusar(_trocar(normal, "reservations", 6, at=2))
    recusar(dict(normal, reservations=None))
    recusar(dict(normal, history=[None]))
    recusar(dict(normal, calls=[None]))
    recusar(dict(normal, scheduled=[{}]))
    recusar(dict(normal, now=2))
    recusar(dict(espera, retry_at=2))
    recusar(dict(espera, status="running", retry_at=None, now=2))
    recusar(dict(espera, status="done", retry_at=None))
    recusar(_trocar(espera, "scheduled", 0, recovered=1))
    recusar(_trocar(espera, "scheduled", 0, due=2))
    recusar(_trocar(espera, "scheduled", 0, due=4, recovered=True))
    recusar(_trocar(espera, "scheduled", 0, attempt=True))
    for i, campos in ((1, dict(value=False)), (1, dict(value=0.0)), (1, dict(quality="missing", value=None)),
                      (4, dict(quality="failed", value=None)), (5, dict(quality="known", value=0)),
                      (5, dict(quality="failed")), (9, dict(item="i09")), (0, dict(value=81))):
        recusar(_trocar(normal, "history", i, **campos))
    recusar(_trocar(parcial, "history", 4, quality="missing"))
    recusar(_trocar(parcial, "history", 4, value=0))
    recusar(_trocar(parcial, "history", 4, quality="known", value=1))
    print("OK | perdas | ordinais | relogio | prazos | qualidade | valores | cobertura")

    for i in range(len(normal["calls"])):
        recusar(_retirar(normal, "calls", i))
    for campos in (dict(project="beta"), dict(task="outra"), dict(snapshot="v2"), dict(tool="write_item"),
                   dict(kind="model"), dict(version=True), dict(attempt=True), dict(attempt=2), dict(item="i02"),
                   dict(time=1), dict(outcome="denied"), dict(outcome="missing")):
        recusar(_trocar(normal, "calls", 0, **campos))
    aceitar(dict(normal, calls=[dict(e, kind="connector") for e in normal["calls"]]))
    recusar(_trocar(normal, "calls", 4, outcome="known"))
    print("OK | escopo | ferramenta | versao | desfecho | instante | chamada extra ou ausente")

    # A mesma observação pode descrever uma queda normal ou um histórico truncado.
    sem_recibo = dict(_retirar(simples, "history", -1), status="running")
    assert aceitar(sem_recibo)["incerta"]
    recusar(dict(sem_recibo, status="done"))
    sem_cauda = _retirar(sem_recibo, "reservations", -1)
    recusar(sem_cauda)
    prefixo = aceitar(dict(sem_cauda, calls=None))
    assert prefixo["pendente"] == "i10" and not prefixo["incerta"]
    sem_agenda = dict(espera, scheduled=[], status="running", retry_at=None)
    assert aceitar(sem_agenda)["incerta"]
    recusar(dict(sem_agenda, status="scheduled", retry_at=3))
    print("OK | tres ambiguidades de sufixo preservadas | sem permissao de reenvio")
    print(json.dumps(totais, sort_keys=True))


if __name__ == "__main__":
    executar()
