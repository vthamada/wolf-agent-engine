"""Comparação retrospectiva de triagens em uma rodada aprovada. Não altera a fila."""

from itertools import product
from time import monotonic_ns

from extensions.local.analistas import MOTIVOS, MODELOS, validar
from extensions.local.triagem import METODOS
from packages.orchestration import prioridades


_ETAPAS = ("integridade", "variacao")
_OPCOES = (None, *METODOS)


def _exigir(condicao):
    if not condicao:
        raise ValueError("Evidências incompatíveis com a avaliação da rodada.")


def _historico(s, refs, itens):
    """Mantém as respostas sem alerta. Só uma consulta respondida entrega números."""
    if "base" not in s:
        _exigir("consultas" not in s)
        return None, []
    elegiveis = [r for r, i in itens.items() if i["qualidade_antes"] in ("failed", "missing")
                 and i["qualidade_depois"] == "known"]
    consultas = s["consultas"]
    _exigir(type(consultas) is list and [refs[c["item"]] for c in consultas] == elegiveis)
    linhas, respostas = [], []
    for ref, c in zip(elegiveis, consultas, strict=True):
        _exigir(c["depois"] == itens[ref]["depois"] and c["origem"] == itens[ref]["qualidade_antes"])
        if c["estado"] == "sem_base":
            _exigir(c["qualidade_base"] in ("missing", "failed", "fora")
                    and c["valor_base"] is None and c["motivo"] is None)
            continue
        _exigir(c["estado"] == "respondida" and c["qualidade_base"] == "known"
                and c["motivo"] in (*MOTIVOS["variacao"], "sem_alerta"))
        linhas.append([ref, "known", c["valor_base"], "known", c["depois"]])
        respostas.append(dict(ref=ref, motivo=c["motivo"]))
    return linhas, respostas


def _entradas(s, linhas, itens):
    refs = {r["item"]: ref for ref, r in itens.items()}
    _exigir(len(refs) == len(itens) <= 10000)
    consulta, respostas = _historico(s, refs, itens)
    consultas = dict(integridade=None if consulta is None else [], variacao=consulta)
    entregas = {etapa: {"achados": []} for etapa in _ETAPAS}
    if consulta is not None:
        entregas["variacao"]["respostas"] = respostas
    # Confirme o recorte de cada especialista antes de expor qualquer cópia ao método.
    for etapa in _ETAPAS:
        validar(etapa, MODELOS[etapa][0], linhas[etapa], consulta=consultas[etapa])
    _exigir(linhas["integridade"] == [[ref, i["qualidade_antes"], None, i["qualidade_depois"], None]
                                     for ref, i in itens.items()])
    pares = [[ref, "known", i["antes"], "known", i["depois"]] for ref, i in itens.items()
             if i["qualidade_antes"] == i["qualidade_depois"] == "known"]
    _exigir(linhas["variacao"] == pares)

    historicos = {r["ref"]: (r["motivo"], consulta[i][2]) for i, r in enumerate(respostas)
                  if r["motivo"] != "sem_alerta"}
    ordem, humanas, manuais, gravadas = [], set(), set(), {}
    for achado in s["achados"]:
        ref, etapa = refs[achado["item"]], achado["etapa"]
        _exigir(all(achado[k] == v for k, v in itens[ref].items()))
        ordem.append(ref)
        _exigir(achado["prioridade_humana"] in ("alta", "normal"))
        if achado["prioridade_humana"] == "alta":
            humanas.add(ref)
        if etapa == "supervisor":
            _exigir("prioridade" not in achado)
            manuais.add(ref)
            continue
        _exigir(achado["motivo"] in MOTIVOS[etapa])
        if "base" in achado:
            _exigir(etapa == "variacao" and achado["base"] == s["base"]
                    and historicos.pop(ref) == (achado["motivo"], achado["valor_base"]))
        else:
            entregas[etapa]["achados"].append(dict(ref=ref, motivo=achado["motivo"]))
        if "prioridade" in achado:
            _exigir(achado["prioridade"] in ("alta", "normal"))
            gravadas[ref] = achado["prioridade"]

    _exigir(not historicos and len(ordem) == len(set(ordem)))
    conferencia = s["conferencia"]
    esperados = dict(total=len(ordem), conferidos=len(ordem), pendentes=0, altas=len(humanas),
                     normais=len(ordem) - len(humanas),
                     divergencias=sum((v == "alta") != (r in humanas) for r, v in gravadas.items()))
    _exigir(all(type(conferencia[k]) is int and conferencia[k] == n for k, n in esperados.items()))
    return ordem, humanas, manuais, gravadas, consultas, entregas


def _medir(ordem, humanas, topo, metodos, classes, falhas):
    # Mesma ordenação estável da mesa. Uma posição no topo não implica uma sugestão alta.
    altas = {r for r, classe in classes.items() if classe == "alta"}
    iniciais = sorted(ordem, key=lambda r: r not in altas)[:topo]
    return dict(integridade=metodos[0], variacao=metodos[1], altas_no_topo=len(humanas.intersection(iniciais)),
                acertos_altas=len(altas & humanas), falsos_positivos=len(altas - humanas),
                falsos_negativos=len((humanas & classes.keys()) - altas), classificados=len(classes),
                sem_classe=len(ordem) - len(classes), altas_sem_classe=len(humanas - classes.keys()),
                falhas=falhas)


def _comparar(s, linhas, itens, limite):
    ordem, humanas, manuais, gravadas, consultas, entregas = _entradas(s, linhas, itens)
    topo = min(limite, len(ordem))
    usadas = tuple(s["perfis"][e].get("triagem") for e in _ETAPAS)
    _exigir(all(m in _OPCOES for m in usadas))
    falhas = [t["etapa"] for t in s.get("tentativas", []) if t.get("estado_triagem") in ("falha", "tempo")]
    _exigir(all(e in _ETAPAS for e in falhas))
    for etapa, metodo in zip(_ETAPAS, usadas, strict=True):
        _exigir(all(("prioridade" in a) == (metodo is not None and etapa not in falhas)
                    for a in s["achados"] if a["etapa"] == etapa))
    original = _medir(ordem, humanas, topo, (None, None), {}, [])
    registrada = _medir(ordem, humanas, topo, usadas, gravadas, falhas)
    treinos = {etapa: p["treino"] for etapa, p in s["perfis"].items() if "treino" in p}
    if treinos:
        registrada["treinos"] = treinos

    # Uma execução por etapa e método. Não há nova reserva, treino ou contato com o executor.
    resultados = {}
    fim = monotonic_ns() + 60_000_000_000
    for etapa in _ETAPAS:
        entrega = entregas[etapa]
        resultados[etapa] = {None: {}}
        for metodo in METODOS:
            registro = prioridades.executar(metodo, etapa, linhas[etapa], consultas[etapa], entrega, fim)
            resultados[etapa][metodo] = prioridades.conferir(dict(entrega, triagem=registro),
                                                            {"estado_triagem": None})
    combinacoes = []
    for dupla in product(_OPCOES, repeat=2):
        classes, falhas = {}, []
        for etapa, metodo in zip(_ETAPAS, dupla, strict=True):
            propostas = resultados[etapa][metodo]
            if propostas is None:
                falhas.append(etapa)
            else:
                classes.update(propostas)
        combinacoes.append(_medir(ordem, humanas, topo, dupla, classes, falhas))
    combinacoes.sort(key=lambda c: (bool(c["falhas"]), -c["altas_no_topo"], -c["acertos_altas"],
                                    c["falsos_positivos"], c["sem_classe"]))
    return dict(rodada=s["rodada"], total=len(ordem), manuais=len(manuais), altas_manuais=len(manuais & humanas),
                altas_humanas=len(humanas), limite=limite, topo=topo, original=original,
                registrada=registrada, combinacoes=combinacoes)


def avaliar(s, linhas, itens, *, limite=10):
    """Exige uma projeção de revisão autorizada. Retorna apenas métricas da rodada."""
    if type(limite) is not int or not 1 <= limite <= 10000:
        raise ValueError("Escolha um limite de 1 a 10000 achados.")
    if (type(s) is not dict or s.get("estado") != "concluida" or type(s.get("conferencia")) is not dict
            or s["conferencia"].get("pendentes") != 0):
        raise PermissionError("Conclua a conferência por item e aprove a rodada antes de avaliar.")
    try:
        _exigir(type(s["rodada"]) is int and s["rodada"] > 0 and type(s["achados"]) is list)
        return _comparar(s, linhas, itens, limite)
    except (TypeError, AttributeError, KeyError):
        raise ValueError("Estrutura incompatível com a avaliação da rodada.") from None
