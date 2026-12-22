"""Prova local de transferência. A identificação depende do sal da operação."""
from hashlib import sha256
import json
from secrets import token_urlsafe

from packages.security import protecao_local


CONTEXTO = b"wolf-continuidade-16"


def _exigir(condicao):
    if not condicao:
        raise ValueError("Condição da prova não atendida.")


def _json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def identidade(sal):
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
                        winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
        valor, tipo = winreg.QueryValueEx(k, "MachineGuid")
    _exigir(tipo == winreg.REG_SZ and len(valor) >= 32)
    return sha256(_json([sal, valor.lower()])).hexdigest()


def prova_origem():
    sal = token_urlsafe(24)
    desafio = protecao_local.selar(sal.encode(), CONTEXTO)
    _exigir(protecao_local.abrir(desafio, CONTEXTO) == sal.encode())
    return dict(sal=sal, maquina=identidade(sal), desafio=desafio.hex())


def validar_destino(meta):
    _exigir(meta["maquina"] != identidade(meta["sal"]))
    try:
        protecao_local.abrir(bytes.fromhex(meta["desafio"]), CONTEXTO)
    except ValueError:
        # Uma segunda operação deve funcionar com a proteção local do destino.
        selado = protecao_local.selar(b"destino", CONTEXTO)
        _exigir(protecao_local.abrir(selado, CONTEXTO) == b"destino")
        return
    raise ValueError("O destino ainda consegue abrir o desafio da origem.")
