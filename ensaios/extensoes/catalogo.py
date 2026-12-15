"""Triagem local de um único lote sintético já encerrado. Nenhuma ação é executada."""

from math import isfinite
import re


_QUALIDADE = ("dado_ausente", "consulta_falhou", "valor_zero")
_ORDEM = {"qualidade": _QUALIDADE, "disponibilidade": _QUALIDADE[::-1]}


def _motivo(qualidade, valor):
    if qualidade == "known":
        inteiro = type(valor) is int and -(1 << 63) <= valor < (1 << 63)
        decimal = type(valor) is float and isfinite(valor)
        if inteiro or decimal:
            return "valor_zero" if valor == 0 else None
    elif qualidade == "missing" and valor is None:
        return "dado_ausente"
    elif qualidade == "failed" and valor is None:
        return "consulta_falhou"
    raise ValueError("qualidade e valor incompatíveis")


def propostas(resultados: list[dict], perfil: str) -> list[dict]:
    """Ordena as revisões por prioridade (1 primeiro) e por identificador de item."""
    if type(perfil) is not str or perfil not in _ORDEM:
        raise ValueError("perfil de revisão desconhecido")
    if type(resultados) is not list or not resultados:
        raise ValueError("lote de resultados inválido")
    fila = []
    vistos = set()
    for registro in resultados:
        if type(registro) is not dict or registro.keys() != {"item", "quality", "value"}:
            raise ValueError("campos de resultado inválidos")
        item = registro["item"]
        if type(item) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", item):
            raise ValueError("identificador de item inválido")
        if item in vistos:
            raise ValueError("item repetido no lote")
        vistos.add(item)
        motivo = _motivo(registro["quality"], registro["value"])
        if motivo is not None:
            prioridade = _ORDEM[perfil].index(motivo) + 1
            fila.append({"item": item, "motivo": motivo, "prioridade": prioridade})
    return sorted(fila, key=lambda proposta: (proposta["prioridade"], proposta["item"]))
