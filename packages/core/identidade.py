"""Identidade persistente de projetos e registros. Mudanças exigem migração."""
from hashlib import sha256
import json
import re


def validar_identificador(x: str) -> str:
    if type(x) is not str or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,31}", x):
        raise ValueError("Use até 32 caracteres com letras minúsculas, números e hífen.")
    return x


def chave_registro(dados) -> str:
    """Mantém o formato JSON usado nos índices e recibos desde antes da 055."""
    return sha256(json.dumps(dados, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
