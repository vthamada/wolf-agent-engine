"""Diferenças entre duas missões aprovadas, somente em memória."""

import re

from packages.core.arquivos import validar


TIPOS = ("entrou", "saiu", "ausente", "falhou", "recuperado", "ficou_zero", "aumentou", "diminuiu")


def _identidade(missao):
    if type(missao) is not dict:
        raise ValueError("Missão inválida.")
    if (missao.get("estado") != "concluida" or type(missao.get("consolidacoes")) is not int
            or missao["consolidacoes"] != 1):
        raise PermissionError("Aprove os dois relatórios antes de comparar.")
    escopo = missao.get("escopo")
    if (type(escopo) not in (tuple, list) or len(escopo) != 4 or escopo[3] != "v1"
            or any(type(x) is not str or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,31}", x) for x in escopo[:3])
            or missao.get("codigo", escopo[2]) != escopo[2]):
        raise ValueError("Identidade de missão inválida.")
    if missao.get("fonte") not in ("arquivo", "nenhuma", "transitoria", "permanente"):
        raise ValueError("Modalidade de entrada inválida.")
    return tuple(escopo)


def _indice(missao):
    resultados = missao.get("resultados")
    if type(resultados) is not list or not 1 <= len(resultados) <= 5000:
        raise ValueError("Lote de evidências inválido.")
    total = missao.get("total", len(resultados))
    if type(total) is not int or total != len(resultados):
        raise ValueError("Quantidade de resultados divergente.")
    linhas = []
    for r in resultados:
        if type(r) is not dict or r.keys() != {"item", "quality", "value"}:
            raise ValueError("Campos de resultado inválidos.")
        qualidade, valor = r["quality"], r["value"]
        if qualidade not in ("known", "missing", "failed") or (qualidade == "known") != (valor is not None):
            raise ValueError("Qualidade e valor incompatíveis.")
        linhas.append((r["item"], valor))
    validar(linhas)  # Mesmos limites de IDs, unicidade e números da importação.
    return {r["item"]: (r["quality"], r["value"]) for r in resultados}


def _tipo(antes, depois):
    # Ausência da chave no lote e evidência registrada com valor nulo são casos distintos.
    if antes is None:
        return "entrou"
    if depois is None:
        return "saiu"
    if depois[0] == "missing":
        return "ausente"
    if depois[0] == "failed":
        return "falhou"
    if antes[0] != "known":
        return "recuperado"
    if depois[1] == 0:
        return "ficou_zero"
    return "aumentou" if depois[1] > antes[1] else "diminuiu"


def indices(anterior: dict, atual: dict) -> tuple[dict, dict]:
    """Valida a autorização e as duas projeções antes de servir qualquer análise."""
    a, b = _identidade(anterior), _identidade(atual)
    if a[:2] != b[:2]:
        raise PermissionError("Use duas missões da mesma organização e projeto.")
    if a[2] == b[2]:
        raise ValueError("Selecione duas missões distintas.")
    if (anterior["fonte"] == "arquivo") != (atual["fonte"] == "arquivo"):
        raise ValueError("Compare dois arquivos ou dois exemplos.")

    return _indice(anterior), _indice(atual)


def comparar(anterior: dict, atual: dict) -> dict:
    """Compara na ordem escolhida pelo operador. Cada ID alterado recebe uma categoria."""
    origem, destino = indices(anterior, atual)
    itens = origem.keys() | destino.keys()
    alteracoes = []
    contagens = dict.fromkeys(TIPOS, 0)
    for item in sorted(itens):
        antes, depois = origem.get(item), destino.get(item)
        if antes == depois:
            continue
        tipo = _tipo(antes, depois)
        contagens[tipo] += 1
        alteracoes.append(dict(item=item, tipo=tipo, antes=antes[1] if antes is not None else None,
                               depois=depois[1] if depois is not None else None))
    return dict(alteracoes=alteracoes, contagens=contagens, iguais=len(itens) - len(alteracoes), total=len(itens))
