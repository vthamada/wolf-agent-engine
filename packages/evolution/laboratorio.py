"""Fronteira da sessão local do Estúdio. O laboratório não recebe comandos de modelos."""
from packages.orchestration.piloto import ErroMesa


def _comparar(pasta, pedido):
    """Projeção opcional de recibos. A análise não persiste cópias de entregas."""
    from packages.evolution import evolution
    from packages.enterprise.operacao import Operacao
    if pedido.keys() != {"acao", "grupo"} or pedido["grupo"] not in ("alpha", "beta"):
        raise ValueError
    nivel = evolution.executar(pasta, {"acao": "estado"})["nivel"]
    if nivel < 1:
        raise ValueError
    estado = Operacao(pasta).executar({"acao": "estado"})
    amostras, participantes = [], {}
    for solo in (True, False):
        m = max((m for m in estado["missoes"] if m["estado"] == "concluida"
                 and m["grupo"] == pedido["grupo"] and m["solo"] == solo),
                key=lambda m: m["id"], default=None)
        if m is None:
            continue
        for h in m["historico"]:
            if h["estado"] not in ("confirmada", "falha"):
                continue
            chave = solo, h["agente"]
            p = participantes.setdefault(chave, dict(agente=h["agente"], solo=solo, entregas=0, falhas=0))
            p["entregas" if h["estado"] == "confirmada" else "falhas"] += 1
        amostras.append(dict(id=m["id"], solo=solo, correto=m["resultado"] == 14, turnos=m["tentativas"]))
    parecer = "Conclua e aprove uma missão em cada modo no mesmo grupo."
    if len(amostras) == 2:
        a, b = amostras
        if nivel < 2:
            parecer = "Nível de observação. A recomendação requer nível 2."
        elif not all(m["correto"] for m in amostras):
            parecer = "Investigue a divergência antes de mudar a equipe."
        elif a["turnos"] == b["turnos"]:
            parecer = "Resultados equivalentes. Mantenha a configuração."
        else:
            modo = "um agente" if a["turnos"] < b["turnos"] else "a equipe"
            parecer = f"Experimente {modo} na próxima conferência. Ambos acertaram e esse modo usou menos turnos."
    estado["comparacao"] = dict(grupo=pedido["grupo"], amostras=amostras,
                                participantes=list(participantes.values()), parecer=parecer)
    return estado


def executar(mesa, requisicao):
    if (type(requisicao) is not dict or requisicao.keys() != {"area", "pedido"}
            or type(requisicao["pedido"]) is not dict or type(requisicao["area"]) is not str):
        raise ErroMesa("Pedido de laboratório inválido.")
    area, d = requisicao["area"], requisicao["pedido"]
    # O caminho, o escopo e o papel do operador não fazem parte do contrato HTTP.
    mesa.executar({"acao": "catalogo"})
    pasta = mesa.livre.catalogo.arquivo.parent
    try:
        if area == "evolution":
            from packages.evolution import evolution
            if d.get("acao") != "feedback":
                return evolution.executar(pasta, d, supervisor=True)
        if area == "mcp":
            from integrations.mcp import missao_mcp
            return missao_mcp.executar(pasta, d, perfis=lambda: mesa.executar({"acao": "catalogo"})["agentes"])
        if area == "biblioteca":
            from packages.memory import biblioteca
            return biblioteca.executar(pasta, d, supervisor=True, ator="operador")
        if area == "estoque":
            from extensions.local.estoque import demonstrar
            return demonstrar(pasta, d)
        if area == "memoria":
            from packages.memory.conhecimento import executar as consultar, Identidade
            return consultar(pasta, d, identidade=Identidade("local", "piloto", "conselho", "analista", True, "estudio"))
        if area == "fila":
            from packages.enterprise.operacao import Operacao
            from packages.evolution import evolution
            if d.get("acao") == "comparar":
                return _comparar(pasta, d)
            resultado = Operacao(pasta).executar(d)
            from packages.orchestration.servico import Servico
            resultado["servico"] = Servico(pasta).painel()
            resultado["observacao"] = evolution.executar(pasta, {"acao": "estado"})["nivel"] >= 1
            return resultado
    except (ValueError, TypeError, KeyError, OverflowError):
        raise ErroMesa("Operação recusada. Confira os campos, a autorização e a versão atual.") from None
    raise ErroMesa("Operação indisponível no laboratório.")
