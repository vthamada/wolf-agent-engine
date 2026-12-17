"""Segunda leitura dos pareceres persistidos no mesmo par de relatórios."""

import re


def selecionar(revisao, agora, referencia, candidata, pedido_referencia, pedido_candidata):
    if (type(referencia) is not int or type(candidata) is not int
            or not 1 <= referencia < candidata < 2**63):
        raise ValueError("Selecione uma rodada anterior à candidata no mesmo par.")
    for pedido in (pedido_referencia, pedido_candidata):
        if pedido is not None and (type(pedido) is not str or not re.fullmatch("[0-9a-f]{64}", pedido)):
            raise ValueError("Identificador de revisão inválido.")
    if not revisao.db.execute("SELECT 1 FROM sqlite_schema WHERE name='analises' AND type='table'").fetchone():
        raise ValueError("Este projeto ainda não tem revisões.")
    # Revalidar toda a sequência, inclusive quando ambas as rodadas são históricas.
    par = {s["rodada"]: s for _, s in revisao.sequencia(agora) if s["rodada"] in (referencia, candidata)}
    if len(par) != 2:
        raise ValueError("Confira as duas rodadas deste par.")
    a, b = par[referencia], par[candidata]
    if ((pedido_referencia is not None and a["pedido"] != pedido_referencia)
            or (pedido_candidata is not None and b["pedido"] != pedido_candidata)):
        raise PermissionError("A revisão mudou. Atualize as rodadas antes de comparar.")
    if a["estado"] != "concluida" or b["estado"] not in ("revisao", "concluida"):
        raise PermissionError("Escolha uma referência aprovada e uma candidata consolidada e não cancelada.")
    return a, b


def _resumo(s):
    bruto = s.get("tentativas")
    # As revisões antigas sem equipe não mediam tempo nem reservavam tentativas.
    tempos = [t["duracao_ms"] for t in bruto or () if t["duracao_ms"] is not None]
    if bruto is None:
        provedores = {etapa: p["provedor"] for etapa, p in s["perfis"].items()}
    else:
        provedores = {t["etapa"]: t["provedor"] for t in bruto if t["estado"] == "confirmada"}
    dados = {k: s.get(k) for k in ("rodada", "pedido", "estado", "expirou", "base", "equipe",
                                   "versao", "perfis", "teto", "saldo")}
    if s.get("redirecionamentos"):
        dados["redirecionamentos"] = [{k: d[k] for k in ("etapa", "de", "para", "instante")}
                                      for d in s["redirecionamentos"]]
    return dict(**dados, achados=len(s["achados"]), manuais=s["inclusoes"],
                automaticos=len(s["achados"]) - s["inclusoes"], provedores=provedores,
                tentativas=len(bruto) if bruto is not None else None,
                sem_tempo=len(bruto) - len(tempos) if bruto is not None else None,
                duracao_ms=sum(tempos) if tempos else None)


def _detalhe(achado):
    if achado is not None:
        return {k: achado.get(k) for k in ("etapa", "motivo", "prioridade", "prioridade_humana",
                                           "base", "valor_base")}


def _situacao(a, b):
    if a is None:
        return "so_candidata"
    if b is None:
        return "so_referencia"
    # A falta de uma marca humana não é um voto contrário.
    for k in a:
        if k == "prioridade_humana" and (a[k] is None or b[k] is None):
            continue
        if a[k] != b[k]:
            return "diferente"
    return "igual"


def comparar(a, b):
    """As duas projeções vêm de uma única leitura validada, sob a trava do projeto."""
    esquerda = {r["item"]: r for r in a["achados"]}
    direita = {r["item"]: r for r in b["achados"]}
    livres = {r["item"] for r in b["outras_mudancas"]} if b["estado"] == "revisao" and not b["expirou"] else set()
    linhas = []
    for item in esquerda.keys() | direita.keys():
        origem = esquerda.get(item) or direita[item]
        x, y = _detalhe(esquerda.get(item)), _detalhe(direita.get(item))
        situacao = _situacao(x, y)
        linhas.append(dict(item=item, antes=origem["antes"], depois=origem["depois"],
                           qualidade_antes=origem["qualidade_antes"], qualidade_depois=origem["qualidade_depois"],
                           referencia=x, candidata=y, situacao=situacao, divergente=situacao != "igual",
                           alta_ausente=y is None and x["prioridade_humana"] == "alta",
                           incluivel=item in livres))
    ordem = {"so_referencia": 0, "so_candidata": 1, "diferente": 2, "igual": 3}
    linhas.sort(key=lambda l: (not l["alta_ausente"], ordem[l["situacao"]], l["item"]))
    comuns = len(esquerda.keys() & direita.keys())
    resumo = dict(itens=a["itens"], uniao=len(linhas), comuns=comuns,
                  so_referencia=len(esquerda) - comuns, so_candidata=len(direita) - comuns,
                  divergentes=sum(l["divergente"] for l in linhas),
                  altas_referencia=sum(r.get("prioridade_humana") == "alta" for r in esquerda.values()),
                  altas_ausentes=sum(l["alta_ausente"] for l in linhas),
                  recuperaveis=sum(l["incluivel"] for l in linhas), sem_achado=a["itens"] - len(linhas))
    return dict(anterior=a["anterior"], atual=a["atual"], mesma_base=a.get("base") == b.get("base"),
                referencia=_resumo(a), candidata=_resumo(b), resumo=resumo, linhas=linhas)
