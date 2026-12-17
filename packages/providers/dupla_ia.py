"""Diálogo local sobre três ensaios fixos de alpha. Nenhum cliente de IA ou arquivo de missão."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from extensions.local import analistas
from packages.missions import cenarios
from wolf_engine import run_job


def _relatorio(pasta, falha):
    job = cenarios.carregar("alpha", falha)
    banco = pasta / (falha + ".sqlite")
    agora = 0
    while True:
        resultado = run_job(banco, job, agora)
        if resultado["state"] != "waiting":
            break
        agora = resultado["retry_at"]
    if resultado["state"] not in ("complete", "partial"):
        raise ValueError("Coleta sintética incompleta.")
    linhas = {r["item"]: (r["quality"], r["value"]) for r in resultado["results"]}
    if set(linhas) != {item for item, _ in job.items}:
        raise ValueError("Referências incompletas.")
    return linhas, sum(resultado["attempts"].values())


def _simular_cliente(provedor, dados):
    """Representações mínimas de saída geradas em memória. Nenhuma execução de CLI."""
    if provedor == "claude-code":
        return dict(type="result", subtype="success", is_error=False, structured_output=dados)
    if provedor == "antigravity":
        return dict(status="SUCCESS", structured_output=dados)
    if provedor == "codex":
        return dict(type="item.completed", item=dict(type="agent_message", text=json.dumps(dados)))
    raise ValueError("Cliente não habilitado.")


def _extrair(provedor, resposta):
    if type(resposta) is not dict or resposta.get("error") is not None:
        raise ValueError("Falha do cliente simulado.")
    if provedor == "claude-code" and (resposta.get("type") == "result"
            and resposta.get("subtype") == "success" and resposta.get("is_error") is False):
        return resposta.get("structured_output")
    if provedor == "antigravity" and resposta.get("status") == "SUCCESS":
        return resposta.get("structured_output")
    if provedor == "codex" and resposta.get("type") == "item.completed":
        item = resposta.get("item")
        if type(item) is dict and item.get("type") == "agent_message" and type(item.get("text")) is str:
            return json.loads(item["text"])
    raise ValueError("Formato de resposta inválido.")


def _parecer(provedor, agente, modelo, linhas, consulta):
    dados = analistas.analisar(agente, modelo, linhas, consulta=consulta)
    resposta = _extrair(provedor, _simular_cliente(provedor, dados))
    analistas.conferir_dialogo(agente, modelo, linhas, consulta, resposta)
    return resposta


def integridade(provedor):
    # Mesmos identificadores, condições de falha distintas, bancos independentes.
    with TemporaryDirectory(prefix="wolf-dupla-") as tmp:
        base, n1 = _relatorio(Path(tmp), "nenhuma")
        anterior, n2 = _relatorio(Path(tmp), "permanente")
        atual, n3 = _relatorio(Path(tmp), "transitoria")
    ocultas, pares, recuperados = [], [], {}
    for i, item in enumerate(sorted(atual), 1):
        ref = f"r{i:05d}"
        qa, a = anterior[item]
        qb, b = atual[item]
        ocultas.append([ref, qa, None, qb, None])
        if qb == "known":
            if qa == "known":
                pares.append([ref, qa, a, qb, b])
            elif base[item][0] == "known":
                recuperados[ref] = [ref, "known", base[item][1], qb, b]
    parecer = _parecer(provedor, "integridade", "cobertura", ocultas, [])
    consulta = [recuperados[ref] for ref in parecer["pedidos"]]
    resumo = dict(**parecer, leituras=[n1, n2, n3], conhecidos=len(pares) + len(consulta),
                  zeros=sum(q == "known" and v == 0 for q, v in atual.values()))
    # Somente pares conhecidos da entrada sintética, separados por base de comparação.
    return resumo, dict(pares=pares, consulta=consulta)


def variacao(provedor, resumo, entrega):
    pares = entrega["pares"]
    consulta = entrega["consulta"]
    analistas.validar("variacao", "robusto", pares, consulta=consulta)
    if ([linha[0] for linha in consulta] != resumo["pedidos"]
            or len(pares) + len(consulta) != resumo["conhecidos"]):
        raise ValueError("Encaminhamento incompleto.")
    return _parecer(provedor, "variacao", "robusto", pares, consulta)
