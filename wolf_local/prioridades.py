"""Triagem consultiva dentro da reserva do parecer. Não aprova nem retira achados."""

from time import monotonic_ns

from ensaios.extensoes import triagem


def _exigir(condicao):
    if not condicao:
        raise ValueError("Triagem incompatível com o parecer.")


def ordenar(achados):
    """As altas vêm primeiro, sem deslocar inclusões manuais dentro dos demais itens."""
    return sorted(achados, key=lambda item: item.get("prioridade") != "alta")


def _referencias(evento):
    for grupo in (evento["achados"], evento.get("respostas", [])):
        _exigir(type(grupo) is list and all(type(r) is dict and type(r.get("ref")) is str
                                          and type(r.get("motivo")) is str for r in grupo))
    refs = [r["ref"] for r in evento["achados"]]
    refs.extend(r["ref"] for r in evento.get("respostas", []) if r["motivo"] != "sem_alerta")
    return sorted(refs)


def executar(escolha, etapa, linhas, consulta, entrega, fim, *, treino=None):
    """Classifica em cópias de dados opacos dentro do prazo que restou para a etapa."""
    if monotonic_ns() >= fim:
        return {"estado": "tempo"}
    try:
        # Defina o contrato antes do modelo e entregue apenas cópias das evidências autorizadas.
        refs = _referencias(entrega)
        resultado = triagem.classificar(
            escolha, etapa, [r.copy() for r in linhas], [r.copy() for r in entrega["achados"]],
            consulta=None if consulta is None else [r.copy() for r in consulta],
            respostas=[r.copy() for r in entrega["respostas"]] if "respostas" in entrega else None,
            **({"treino": [r.copy() for r in treino]} if treino is not None else {}))
        _exigir(type(resultado) is list and len(resultado) == len(refs))
        altas = []
        for ref, item in zip(refs, resultado, strict=True):
            _exigir(type(item) is dict and item.keys() == {"ref", "prioridade"}
                    and type(item["ref"]) is str and item["ref"] == ref
                    and type(item["prioridade"]) is str and item["prioridade"] in ("alta", "normal"))
            if item["prioridade"] == "alta":
                altas.append(ref)
    except TimeoutError:
        return {"estado": "tempo"}
    except Exception:
        # Isolar o componente opcional. Uma exceção não invalida as evidências das regras.
        return {"estado": "falha"}
    if monotonic_ns() >= fim:
        return {"estado": "tempo"}
    # O conjunto completo já está no parecer. Basta guardar a seleção dentro do recibo.
    return dict(estado="confirmada", total=len(refs), altas=altas)


def conferir(evento, tentativa):
    """Reconstrói sem treinar ou consultar o classificador. Exige cobertura integral ou falha explícita."""
    if "estado_triagem" not in tentativa:
        _exigir("triagem" not in evento)
        return None
    registro = evento.get("triagem")
    _exigir(type(registro) is dict and type(registro.get("estado")) is str)
    estado = registro["estado"]
    tentativa["estado_triagem"] = estado
    if estado in ("tempo", "falha"):
        _exigir(registro.keys() == {"estado"})
        return None
    _exigir(estado == "confirmada" and registro.keys() == {"estado", "total", "altas"})
    refs = _referencias(evento)
    altas = registro["altas"]
    _exigir(type(registro["total"]) is int and registro["total"] == len(refs)
            and type(altas) is list and len(altas) <= len(refs)
            and all(type(ref) is str for ref in altas) and altas == sorted(set(altas)))
    selecao = set(altas)
    _exigir(selecao.issubset(refs))
    tentativa.update(classificados=len(refs), altas=len(altas))
    return {ref: "alta" if ref in selecao else "normal" for ref in refs}


def resumir(rodada):
    if not rodada or not any("triagem" in p for p in rodada["perfis"].values()):
        raise ValueError("Escolha uma revisão com triagem configurada.")
    achados = ordenar(rodada["achados"])
    return dict(rodada=rodada["rodada"], estado=rodada["estado"], equipe=rodada["equipe"],
                versao=rodada["versao"], achados=achados,
                altas=sum(a.get("prioridade") == "alta" for a in achados),
                classificados=sum("prioridade" in a for a in achados),
                modelos={k: p.get("triagem") for k, p in rodada["perfis"].items()},
                tentativas=[{k: t[k] for k in ("numero", "etapa", "modelo_ia", "estado", "estado_triagem",
                                               "classificados", "altas", "treino", "resumo_treino") if k in t}
                            for t in rodada["tentativas"]
                            if "estado_triagem" in t])
