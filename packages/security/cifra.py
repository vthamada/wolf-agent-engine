"""Envelope autenticado v1 para uma cópia em memória. Exige Windows CNG."""

from contextlib import contextmanager
import ctypes as c
import os
import struct
import sys


MAX_CLARO = 64 * 1024 * 1024
_VERSAO = b"WOLFBKP\x01"
_ITERACOES = 600_000
_CABECALHO = struct.Struct(">8sI16s12sI")
_TAG = 16
MAX_CIFRADO = MAX_CLARO + _CABECALHO.size + _TAG
_INDISPONIVEL = "Proteção de cópias indisponível neste ambiente."
_INVALIDO = "Senha incorreta ou cópia inválida."

_P, _U, _W = c.c_void_p, c.c_uint32, c.c_wchar_p


class _Auth(c.Structure):
    """BCRYPT_AUTHENTICATED_CIPHER_MODE_INFO de bcrypt.h, com alinhamento nativo."""

    _fields_ = [
        ("cbSize", _U), ("dwInfoVersion", _U),
        ("pbNonce", _P), ("cbNonce", _U),
        ("pbAuthData", _P), ("cbAuthData", _U),
        ("pbTag", _P), ("cbTag", _U),
        ("pbMacContext", _P), ("cbMacContext", _U),
        ("cbAAD", _U), ("cbData", c.c_uint64), ("dwFlags", _U),
    ]


def _biblioteca():
    if sys.platform != "win32":
        raise RuntimeError(_INDISPONIVEL)
    try:
        dll = c.WinDLL("bcrypt.dll", winmode=0x800)  # LOAD_LIBRARY_SEARCH_SYSTEM32
        operacao = (_P, _P, _U, c.POINTER(_Auth), _P, _U, _P, _U, c.POINTER(_U), _U)
        assinaturas = {
            "OpenAlgorithmProvider": (c.POINTER(_P), _W, _W, _U),
            "CloseAlgorithmProvider": (_P, _U),
            "SetProperty": (_P, _W, _P, _U, _U),
            "DeriveKeyPBKDF2": (_P, _P, _U, _P, _U, c.c_uint64, _P, _U, _U),
            "GenerateSymmetricKey": (_P, c.POINTER(_P), _P, _U, _P, _U, _U),
            "DestroyKey": (_P,),
            "Encrypt": operacao,
            "Decrypt": operacao,
        }
        for nome, argumentos in assinaturas.items():
            funcao = getattr(dll, "BCrypt" + nome)
            funcao.argtypes = argumentos
            funcao.restype = c.c_int32
        return dll
    except (AttributeError, OSError):
        raise RuntimeError(_INDISPONIVEL) from None


def _ok(status):
    if status != 0:
        raise RuntimeError(_INDISPONIVEL)


def _sorteio(tamanho):
    try:
        dados = os.urandom(tamanho)
    except OSError:
        raise RuntimeError(_INDISPONIVEL) from None
    if type(dados) is not bytes or len(dados) != tamanho:
        raise RuntimeError(_INDISPONIVEL)
    return dados


@contextmanager
def _algoritmo(dll, nome, flags=0):
    algoritmo = _P()
    _ok(dll.BCryptOpenAlgorithmProvider(c.byref(algoritmo), nome, None, flags))
    try:
        yield algoritmo
    finally:
        _ok(dll.BCryptCloseAlgorithmProvider(algoritmo, 0))


@contextmanager
def _derivar(dll, senha, sal):
    if type(senha) is not str or not 15 <= len(senha) <= 256:
        raise ValueError("Use pelo menos 15 caracteres e no máximo 256 bytes em UTF-8.")
    try:
        segredo = bytearray(senha, "utf-8")
    except UnicodeError:
        raise ValueError("Senha inválida para UTF-8.") from None
    chave = c.create_string_buffer(32)
    try:
        if len(segredo) > 256:
            raise ValueError("A senha excede 256 bytes em UTF-8.")
        buffer = (c.c_ubyte * len(segredo)).from_buffer(segredo)
        with _algoritmo(dll, "SHA256", 0x08) as hmac:  # BCRYPT_ALG_HANDLE_HMAC_FLAG
            _ok(dll.BCryptDeriveKeyPBKDF2(hmac, buffer, len(segredo), sal, len(sal),
                                          _ITERACOES, chave, 32, 0))
        yield chave
    finally:
        c.memset(chave, 0, 32)
        segredo[:] = bytes(len(segredo))


def _gcm(dll, chave, nonce, cabecalho, dados, tag=None):
    if c.sizeof(chave) != 32 or len(nonce) != 12 or (tag is not None and len(tag) != _TAG):
        raise ValueError(_INVALIDO)
    iv = c.create_string_buffer(nonce)
    aad = c.create_string_buffer(cabecalho)
    etiqueta = c.create_string_buffer(tag if tag is not None else bytes(_TAG), _TAG)
    # Equivalente à inicialização de BCRYPT_INIT_AUTH_MODE_INFO, uma chamada por mensagem.
    info = _Auth(c.sizeof(_Auth), 1, c.addressof(iv), len(nonce),
                 c.addressof(aad) if cabecalho else None, len(cabecalho), c.addressof(etiqueta), _TAG)
    tamanho = _U()
    saida = c.create_string_buffer(len(dados)) if dados else None
    try:
        with _algoritmo(dll, "AES") as aes:
            modo = c.create_unicode_buffer("ChainingModeGCM")
            _ok(dll.BCryptSetProperty(aes, "ChainingMode", modo, c.sizeof(modo), 0))
            handle = _P()
            _ok(dll.BCryptGenerateSymmetricKey(aes, c.byref(handle), None, 0, chave, 32, 0))
            try:
                operacao = dll.BCryptEncrypt if tag is None else dll.BCryptDecrypt
                status = operacao(handle, dados or None, len(dados), c.byref(info), None, 0,
                                  saida, len(dados), c.byref(tamanho), 0)
                if tag is not None and status != 0:
                    raise ValueError(_INVALIDO)
                _ok(status)
                if tamanho.value != len(dados):
                    raise RuntimeError(_INDISPONIVEL)
            finally:
                _ok(dll.BCryptDestroyKey(handle))
        return (saida.raw if saida is not None else b""), etiqueta.raw
    finally:
        if saida is not None:
            c.memset(saida, 0, len(dados))


def disponivel() -> bool:
    """Verifica os provedores e uma operação curta com material efêmero."""
    try:
        dll = _biblioteca()
        with _algoritmo(dll, "SHA256", 0x08):
            chave = c.create_string_buffer(_sorteio(32), 32)
            try:
                nonce = _sorteio(12)
                cifrado, tag = _gcm(dll, chave, nonce, _VERSAO, b"teste")
                return _gcm(dll, chave, nonce, _VERSAO, cifrado, tag)[0] == b"teste"
            finally:
                c.memset(chave, 0, 32)
    except (OSError, RuntimeError, ValueError):
        return False


def cifrar(dados: bytes, senha: str) -> bytes:
    if type(dados) is not bytes or len(dados) > MAX_CLARO:
        raise ValueError("Use uma cópia em bytes de até 64 MiB.")
    dll = _biblioteca()
    sal, nonce = _sorteio(16), _sorteio(12)
    cabecalho = _CABECALHO.pack(_VERSAO, _ITERACOES, sal, nonce, len(dados))
    with _derivar(dll, senha, sal) as chave:
        corpo, tag = _gcm(dll, chave, nonce, cabecalho, dados)
    return b"".join((cabecalho, corpo, tag))


def decifrar(dados: bytes, senha: str) -> bytes:
    if type(dados) is not bytes or not _CABECALHO.size + _TAG <= len(dados) <= MAX_CIFRADO:
        raise ValueError(_INVALIDO)
    cabecalho = dados[:_CABECALHO.size]
    versao, iteracoes, sal, nonce, tamanho = _CABECALHO.unpack(cabecalho)
    if (versao != _VERSAO or iteracoes != _ITERACOES or
            tamanho != len(dados) - _CABECALHO.size - _TAG):
        raise ValueError(_INVALIDO)
    dll = _biblioteca()
    with _derivar(dll, senha, sal) as chave:
        return _gcm(dll, chave, nonce, cabecalho, dados[_CABECALHO.size:-_TAG], dados[-_TAG:])[0]
