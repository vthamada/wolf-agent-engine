"""Confronta as mudanças dos relatórios com os achados registrados até uma rodada."""

from collections import Counter, defaultdict
from decimal import Decimal
from math import isfinite
import re


def _variacao(item):
    if item["qualidade_antes"] != "known" or item["qualidade_depois"] != "known":
        return None
    a, b = item["antes"], item["depois"]
    if type(a) is type(b) is int:
        return b - a
    # Não arredondar o inteiro antes de subtrair um número decimal. Uma
    # diferença maior que um float finito não deve virar Infinity no JSON.
    delta = float(Decimal(str(b)) - Decimal(str(a)))
    return delta if isfinite(delta) else None


def _ordem(linha):
    grupo = ("sem_alerta", "anterior", "manual", "automatica").index(linha["situacao"])
    delta = linha["variacao"]
    return grupo, delta is not None, -abs(delta or 0), linha["item"]


def projetar(revisao, agora, rodada, pedido):
    if type(rodada) is not int or not 1 <= rodada < 2**63:
        raise ValueError("Selecione o número da rodada.")
    if pedido is not None and (type(pedido) is not str or not re.fullmatch("[0-9a-f]{64}", pedido)):
        raise ValueError("Identificador da rodada inválido.")
    if not revisao.db.execute("SELECT 1 FROM sqlite_schema WHERE name='analises' AND type='table'").fetchone():
        raise ValueError("Este projeto ainda não tem revisões.")
    rodadas = []
    historicos = defaultdict(list)
    alvo = None
    # Validar inclusive os registros posteriores. Eles não podem mudar a
    # cobertura histórica, nem emprestar achados a uma decisão anterior.
    for _, s in revisao.sequencia(agora):
        numero = s["rodada"]
        if numero > rodada or s["estado"] == "cancelada":
            continue
        if numero == rodada:
            alvo = s
        if s["estado"] != "concluida" and not (numero == rodada and s["estado"] == "revisao"):
            continue
        rodadas.append(numero)
        for alerta in s["achados"]:
            historicos[alerta["item"]].append(dict(
                rodada=numero, equipe=s.get("equipe"), versao=s.get("versao"), base=s.get("base"),
                etapa=alerta["etapa"], motivo=alerta["motivo"], prioridade=alerta.get("prioridade"),
                prioridade_humana=alerta.get("prioridade_humana")))
    if not alvo or alvo["estado"] not in ("revisao", "concluida"):
        raise PermissionError("Selecione uma rodada em revisão ou aprovada.")
    if pedido is not None and pedido != alvo["pedido"]:
        raise PermissionError("A rodada mudou. Atualize a lista antes de conferir a cobertura.")

    editavel = alvo["estado"] == "revisao" and not alvo["expirou"]
    linhas = []
    for ref, motivo in revisao.mudancas.items():
        item = revisao.itens[ref]
        registros = historicos.get(item["item"], [])
        if not registros:
            situacao = "sem_alerta"
        elif registros[-1]["rodada"] != rodada:
            situacao = "anterior"
        else:
            situacao = "manual" if registros[-1]["etapa"] == "supervisor" else "automatica"
        linhas.append(dict(**item, motivo=motivo, variacao=_variacao(item), historico=registros,
                           situacao=situacao, incluivel=editavel and situacao in ("sem_alerta", "anterior")))
    linhas.sort(key=_ordem)
    contagem = Counter(l["situacao"] for l in linhas)
    total = len(revisao.itens)
    resumo = dict(itens=total, mudancas=len(linhas), estaveis=total - len(linhas),
                  automaticas=contagem["automatica"], manuais=contagem["manual"],
                  anteriores=contagem["anterior"], sem_alerta=contagem["sem_alerta"],
                  disponiveis=sum(l["incluivel"] for l in linhas))
    return dict(anterior=alvo["anterior"], atual=alvo["atual"], rodada=rodada, pedido=alvo["pedido"],
                estado=alvo["estado"], validade=alvo["validade"], expirou=alvo["expirou"],
                rodadas=rodadas, resumo=resumo, linhas=linhas)
