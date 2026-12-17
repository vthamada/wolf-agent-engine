"""Histórico individual protegido por DPAPI no Windows ou AES-GCM no Linux."""

import ctypes as c
from hashlib import sha256
from hmac import compare_digest
import sys


_VERSAO = b"WOLF-HIST\x01"
_UI_FORBIDDEN = 1
_INDISPONIVEL = "Proteção do histórico indisponível neste perfil do Windows."
_INVALIDO = "Não foi possível validar o histórico neste perfil do Windows."


class _Blob(c.Structure):
    _fields_ = [("tamanho", c.c_uint32), ("ponteiro", c.c_void_p)]


def _dpapi(dados, entropia, proteger):
    if sys.platform != "win32":
        raise RuntimeError(_INDISPONIVEL)
    try:
        # Carrega somente DLLs do System32. Sem descrição, interface ou escopo de máquina.
        api = c.WinDLL("crypt32.dll", winmode=0x800)
        liberar = c.WinDLL("kernel32.dll", winmode=0x800).LocalFree
        liberar.argtypes = (c.c_void_p,)
        liberar.restype = c.c_void_p
        operar = api.CryptProtectData if proteger else api.CryptUnprotectData
        blob = c.POINTER(_Blob)
        operar.argtypes = (blob, c.c_void_p, blob, c.c_void_p, c.c_void_p, c.c_uint32, blob)
        operar.restype = c.c_int
        entrada = _Blob(len(dados), c.cast(c.c_char_p(dados), c.c_void_p))
        contexto = _Blob(len(entropia), c.cast(c.c_char_p(entropia), c.c_void_p))
        saida = _Blob()
        if not operar(c.byref(entrada), None, c.byref(contexto), None, None, _UI_FORBIDDEN, c.byref(saida)):
            if proteger:
                raise RuntimeError(_INDISPONIVEL)
            raise ValueError(_INVALIDO)
        try:
            if not saida.ponteiro or not saida.tamanho:
                raise ValueError(_INVALIDO)
            return c.string_at(saida.ponteiro, saida.tamanho)
        finally:
            if saida.ponteiro:
                c.memset(saida.ponteiro, 0, saida.tamanho)
                liberar(saida.ponteiro)
    except (AttributeError, OSError, c.ArgumentError):
        raise RuntimeError(_INDISPONIVEL) from None


def _entropia(dados, contexto):
    if type(dados) is not bytes or len(dados) > 0xFFFFFFFF - 32 or type(contexto) is not bytes or not contexto:
        raise ValueError(_INVALIDO)
    return sha256(_VERSAO + contexto).digest()


def selar(dados: bytes, contexto: bytes) -> bytes:
    """Vincula o conteúdo ao contexto informado e ao perfil local."""
    entropia = _entropia(dados, contexto)
    if sys.platform == "linux":
        from packages.platforms.linux051 import proteger
        return proteger(dados, entropia, True)
    # Verificação adicional do texto recuperado, também protegida pela DPAPI.
    conteudo = sha256(entropia + dados).digest() + dados
    cifrado = _dpapi(conteudo, entropia, True)
    return _VERSAO + len(cifrado).to_bytes(4) + cifrado


def abrir(dados: bytes, contexto: bytes) -> bytes:
    """Recusa outro contexto, perfil incompatível ou dados corrompidos."""
    entropia = _entropia(dados, contexto)
    if sys.platform == "linux":
        from packages.platforms.linux051 import proteger
        return proteger(dados, entropia, False)
    inicio = len(_VERSAO) + 4
    if (not dados.startswith(_VERSAO) or len(dados) <= inicio
            or int.from_bytes(dados[len(_VERSAO):inicio]) != len(dados) - inicio):
        raise ValueError(_INVALIDO)
    conteudo = _dpapi(dados[inicio:], entropia, False)
    claro = conteudo[32:]
    if not compare_digest(conteudo[:32], sha256(entropia + claro).digest()):
        raise ValueError(_INVALIDO)
    return claro
