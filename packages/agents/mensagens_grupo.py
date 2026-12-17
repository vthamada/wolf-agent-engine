"""Canais do piloto. Apenas tarefas fechadas e recibos de análises sintéticas."""

import json

from packages.agents import catalogo_grupos
from packages.agents.catalogo_grupos import ErroCatalogo

_INDISPONIVEL = "Canal ou participante indisponível."
_ORIGEM = "Escolha uma entrega confirmada neste grupo."


def _recibos(db, d):
    if not catalogo_grupos._tem_canais(db):
        return []
    registros = db.execute("""SELECT seq, instante, agente, nome, icone, cor, modelo, provedor,
                                     resumo, tarefa, origem, automatico
                              FROM entregas WHERE canal=? AND alvo=? AND ativo=1
                              ORDER BY seq DESC LIMIT 50""", (d["canal"], d["id"]))
    chaves = [c[0] for c in registros.description]
    return [dict(zip(chaves, linha), automatico=bool(linha[-1])) for linha in reversed(registros.fetchall())]


def _contexto(db, d, membros, agentes):
    """Recupera o parecer imediato e a projeção da raiz, sem atravessar o canal."""
    visitados = set()
    seq, anterior = d["origem"], None
    while seq:
        linha = db.execute("""SELECT agente,origem,parecer,lote FROM entregas
                              WHERE seq=? AND canal='grupo' AND alvo=? AND ativo=1""",
                           (seq, d["id"])).fetchone()
        if not linha or linha[0] not in membros or linha[0] in visitados:
            raise ErroCatalogo(_ORIGEM)
        agente, seq, parecer, lote = linha
        if not visitados:
            if "enviar" not in agentes[agente]["permissoes"]:
                raise ErroCatalogo("O remetente precisa de permissão para enviar.")
            anterior = json.loads(parecer)
        visitados.add(agente)
    if not visitados:
        return None, None, visitados
    if len(visitados) >= 8:
        raise ErroCatalogo("A cadeia atingiu oito agentes.")
    return anterior, json.loads(lote), visitados


def _bloqueio(p, d, visitados, destinos):
    if p["id"] in visitados:
        return "Esse agente já participou desta cadeia. Escolha outro."
    if p["id"] in destinos:
        return "A entrega já foi encaminhada a esse agente."
    ferramenta = catalogo_grupos._ferramenta(p)
    if d["tarefa"] not in ("analisar", ferramenta):
        return "O modelo não corresponde à tarefa solicitada."
    if ferramenta not in p["ferramentas"]:
        return "Habilite a ferramenta correspondente ao modelo."
    if d["origem"] and "receber" not in p["permissoes"]:
        return "O agente precisa de permissão para receber."
    if not d["origem"] and "ler" not in p["permissoes"]:
        return "O agente precisa de permissão para ler o lote."
    if p["gasto"] >= p["teto"]:
        return "O agente não tem saldo de turnos."
    return None


def _escolher(db, d, membros, agentes, visitados):
    destinos = set()
    if d["origem"]:
        destinos = {r[0] for r in db.execute("SELECT agente FROM entregas WHERE origem=? AND ativo=1",
                                            (d["origem"],))}
    for chave in ([d["destino"]] if d["destino"] else membros):
        perfil = agentes[chave]
        motivo = _bloqueio(perfil, d, visitados, destinos)
        if not motivo:
            return perfil
        if d["destino"]:
            raise ErroCatalogo(motivo)
    raise ErroCatalogo("Nenhum agente elegível. Confira a cadeia, as ferramentas, os acessos e os saldos.")


def _entregar(db, d, membros, agentes, instante):
    if d["destino"] and d["destino"] not in membros:
        raise ErroCatalogo(_INDISPONIVEL)
    anterior, lote, visitados = _contexto(db, d, membros, agentes)
    p = _escolher(db, d, membros, agentes, visitados)
    if not d["origem"]:
        lote = catalogo_grupos._coletar()
    parecer, resumo = catalogo_grupos._analisar(p, lote, anterior)
    db.execute("""INSERT INTO entregas(canal,alvo,origem,agente,instante,nome,icone,cor,modelo,provedor,
                                       resumo,tarefa,automatico,parecer,lote)
                  VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
               (d["canal"], d["id"], d["origem"], p["id"], instante, p["nome"], p["icone"], p["cor"],
                p["modelo"], p["provedor"], resumo, d["tarefa"], not d["destino"], json.dumps(parecer),
                json.dumps(lote) if not d["origem"] else None))


def executar(db, d, agentes, grupos, versao, instante):
    """Chamado dentro da transação do Catálogo, após conferir o pedido e a versão."""
    alvo = d["id"]
    if d["canal"] == "direto" and alvo in agentes:
        membros = [alvo]
    elif d["canal"] == "grupo" and alvo in grupos:
        membros = grupos[alvo]["membros"]
    else:
        raise ErroCatalogo(_INDISPONIVEL)
    if d["acao"] == "mensagem":
        _entregar(db, d, membros, agentes, instante)
        versao += 1
        db.execute("UPDATE origem SET versao=?", (versao,))
    return dict(versao=versao, recibos=_recibos(db, d))
