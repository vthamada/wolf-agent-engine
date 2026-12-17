"""Exemplo independente de leitura de estoque. Não acessa cadastros ou canais reais."""
from packages.evolution import evolution
from .ajuste import simular

# Cada variante tem sua própria quantidade. A qualidade da consulta é independente do saldo.
_MESTRE = {("A01", "38"): 20, ("A01", "39"): 0, ("B02", "40"): 29, ("C03", "41"): 3, ("D04", "42"): 8}
_CANAL = {("A01", "38"): ("known", 6), ("A01", "39"): ("known", 0), ("B02", "40"): ("known", 4),
          ("C03", "41"): ("failed", None), ("E05", "43"): ("known", 2)}
_LOTE = "sintetico-v1"
_BETA = {("A01", "38"): 10, ("A01", "39"): 1, ("C03", "41"): 4}
_CANAL_BETA = {("A01", "38"): ("known", 2), ("A01", "39"): ("known", 0), ("C03", "41"): ("known", 2)}


def comparar(mestre, canal):
    for chave in sorted(mestre.keys() | canal.keys()):
        base = mestre.get(chave)
        qualidade, valor = canal.get(chave, ("missing", None))
        if qualidade not in ("failed", "missing", "known") or (
                (qualidade == "known" and type(valor) is not int) or
                (qualidade != "known" and valor is not None) or
                (base is not None and type(base) is not int)):
            raise ValueError("Valor incompatível com a qualidade da fonte.")
        if base is None and qualidade == "known":
            qualidade = "missing"
        yield dict(sku=chave[0], variante=chave[1], mestre=base, canal=valor, qualidade=qualidade,
                   diferenca=valor-base if qualidade == "known" else None)


def demonstrar(pasta, pedido):
    projeto = pedido.get("projeto", "alpha")
    if projeto not in ("alpha", "beta"):
        raise ValueError("Projeto desconhecido.")
    alpha = projeto == "alpha"
    mestre = _MESTRE if alpha else {k: max(0, n-2) for k, n in _BETA.items()}
    linhas = list(comparar(mestre, _CANAL if alpha else _CANAL_BETA))
    lote = _LOTE if alpha else "reserva-v1"
    if pedido.get("acao") == "feedback":
        if (not alpha or pedido.keys() - {"projeto"} != {"acao", "linha", "prioridade", "versao"} or type(pedido["linha"]) is not int
                or not 0 <= pedido["linha"] < len(linhas)):
            raise ValueError("Linha indisponível.")
        item = linhas[pedido["linha"]]
        evolution.executar(pasta, dict(acao="feedback", versao=pedido["versao"],
                                      evidencia=".".join((_LOTE, item["sku"], item["variante"])),
                                      diferenca=item["diferenca"], prioridade=pedido["prioridade"]), supervisor=True)
    elif pedido.get("acao") == "estado" and pedido.keys() - {"projeto"} != {"acao"}:
        raise ValueError("Operação indisponível.")
    simular(pasta, projeto, lote, linhas, {"acao":"estado"} if pedido.get("acao") == "feedback" else pedido)
    if not alpha:
        for item in linhas:
            item["prioridade"] = abs(item["diferenca"]) >= 5 if item["diferenca"] is not None else None
        return dict(itens=linhas, projeto=projeto, lote=lote, limiar=5, pode=False, feedbacks=0)
    e = evolution.executar(pasta, {"acao": "estado"}, supervisor=True)
    for item in linhas:
        item["prioridade"] = evolution.classificar(pasta, item["diferenca"], versao=e["ativa"])["prioridade"]
    return dict(itens=linhas, projeto=projeto, lote=lote, versao=e["versao"], ativa=e["ativa"], limiar=e["limiar"],
                feedbacks=e["feedbacks"], pode="feedback" in e["acoes"])
