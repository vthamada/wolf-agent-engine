"""Transporte de um único recibo já despachado, sem redirecionamento."""
from threading import Event

from packages.providers import assinaturas, claude
from packages.providers.consumo import _exigir, _numero


def admite_assinatura(rota):
    return rota.get("modalidade") == "assinatura" and rota.get("provedor") in ("codex", "claude-code")


def enviar_assinatura(recibo, prompt, *, conferir):
    """O cliente confere o titular após a sonda e antes da transmissão."""
    _exigir(recibo.get("estado") == "enviada" and admite_assinatura(recibo) and callable(conferir))
    cliente = {"codex": assinaturas.responder_chatgpt, "claude-code": claude.responder}[recibo["provedor"]]
    resposta, _, entrada, saida = cliente(prompt, recibo["modelo"], Event(), conferir=conferir)
    return resposta, _numero(entrada) + _numero(saida)
