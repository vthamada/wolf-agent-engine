"""Revisão sintética de cobertura v1. Não recebe valores nem acesso ao conector."""

import re

UNIDADES = {"direto": 1, "eventos": 2}


def limite_da_rota(principal, alternativa, chamadas, teto):
    """Autoriza só o prefixo da rota que cabe nos dois limites, sem pular o titular."""
    rota = (principal,) if alternativa is None else (principal, alternativa)
    saldo = teto
    for i, nome in enumerate(rota[:chamadas]):
        if saldo < UNIDADES[nome]:
            return i
        saldo -= UNIDADES[nome]
    return min(chamadas, len(rota))


def consumo(tentativas):
    return sum(UNIDADES[t["provedor"]] for t in tentativas)


def _itens(ids: tuple[str, ...]) -> set[str]:
    if type(ids) is not tuple or len(ids) > 5000 or any(
        type(i) is not str or not re.fullmatch(r"i[0-9]{2,5}", i) for i in ids
    ):
        raise ValueError("identificador de evidência inválido")
    unicos = set(ids)
    if len(unicos) != len(ids):
        raise ValueError("evidência duplicada")
    return unicos


def conferir(esperados: tuple[str, ...], recebidos: tuple[str, ...]) -> list[str]:
    """Referência determinística. O chamador já deve ter delimitado o projeto."""
    permitidos, presentes = _itens(esperados), _itens(recebidos)
    if not presentes <= permitidos:
        raise ValueError("evidência fora da lista autorizada")
    return [item for item in esperados if item not in presentes]


def _simular(provedor, esperados, recebidos, invalida):
    # Nenhum simulador recebe o resultado de conferir ou o gabarito da fixture.
    presentes = set(recebidos)
    if provedor == "direto":
        return {"omitidos": None if invalida else [i for i in esperados if i not in presentes]}

    # Um evento de progresso não confirma o relatório. Mesmo após todos os
    # identificadores, o último evento pode invalidar a resposta inteira.
    fluxo = [("omissao", i) for i in esperados if i not in presentes]
    fluxo.append(("erro" if invalida else "fim", None))
    itens = []
    for tipo, item in fluxo:
        if tipo == "omissao":
            itens.append(item)
        elif tipo == "fim":
            return {"omitidos": itens}
        else:
            return None


def revisar(
    esperados: tuple[str, ...],
    recebidos: tuple[str, ...],
    *,
    provedor: str,
    alternativa: str | None = None,
    falha: str | None = None,
    limite: int = 2,
) -> dict:
    """Uma revisão, no máximo uma troca explícita e um único orçamento de chamadas."""
    rota = (provedor,) if alternativa is None else (provedor, alternativa)
    if any(type(p) is not str or p not in ("direto", "eventos") for p in rota) or alternativa == provedor:
        raise ValueError("perfil de revisão inválido")
    if type(limite) is not int or limite < 0 or falha not in (None, "quota", "timeout", "invalida", "tardia"):
        raise ValueError("política de revisão inválida")

    tentativas = []
    resultado = dict(estado="revisao", omitidos=[], chamadas=0, provedor=provedor, tentativas=tentativas)
    try:
        referencia = conferir(esperados, recebidos)
    except ValueError:
        return resultado

    # A revisão expirada pode responder depois da substituta. Fechar uma
    # tentativa invalida sua identidade inclusive quando não há substituta.
    pendentes = []
    vigente = None
    for numero, nome in enumerate(rota[:limite], 1):
        erro = falha if numero == 1 else None
        tentativa = dict(numero=numero, provedor=nome, desfecho=erro)
        tentativas.append(tentativa)
        resultado.update(chamadas=numero, provedor=nome)
        if erro in ("quota", "timeout"):
            continue
        resposta = _simular(nome, esperados, recebidos, erro == "invalida")
        if erro == "tardia":
            pendentes.append((numero, resposta))
            continue
        vigente = numero
        pendentes.insert(0, (numero, resposta))
        break

    for numero, resposta in pendentes:
        if numero != vigente:
            tentativas[numero - 1]["desfecho"] = "tardia_descartada"
            continue
        if resposta != {"omitidos": referencia}:
            tentativas[numero - 1]["desfecho"] = "invalida"
            continue
        tentativas[numero - 1]["desfecho"] = "ok"
        resultado.update(estado="ok", omitidos=referencia)
    return resultado
