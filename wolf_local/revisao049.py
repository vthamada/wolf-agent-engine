"""Leitura local de HEAD em repositório Git comum, sem invocar o cliente ou hooks."""
from io import BytesIO
import os
from pathlib import Path
import re
import stat
from typing import Callable


_ERRO = "Escolha uma pasta de repositório Git local, sem atalhos e com revisão disponível."
_TETO_PACK = 4 * 1024 * 1024
_PREFIXO = b"ref: refs/heads/"


def _exigir(condicao):
    if not condicao:
        raise ValueError(_ERRO)


def _componente(nome):
    _exigir(nome and not nome.endswith((" ", ".")) and not re.search(r'[<>:"|?*\x00-\x1f]', nome))
    _exigir(not re.fullmatch(r"CON|CONIN\$|CONOUT\$|PRN|AUX|NUL|(?:COM|LPT)[0-9¹²³]",
                             nome.partition(".")[0].rstrip(), re.I))


def _local(caminho, *, pasta):
    if os.name == "nt":
        # lstat pode seguir tipos de reparse que não são links simbólicos.
        from ctypes import windll
        atributos = windll.kernel32.GetFileAttributesW(str(caminho))
        if atributos != -1:
            _exigir(not atributos & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    info = caminho.lstat()
    _exigir(not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    if pasta:
        _exigir(stat.S_ISDIR(info.st_mode))
    else:
        _exigir(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    return info


def validar_pasta(alvo: str) -> str:
    """Valida a raiz declarada sem buscar repositórios ascendentes nem seguir gitdir."""
    _exigir(type(alvo) is str and 1 <= len(alvo) <= 2048 and alvo.isprintable())
    _exigir(not alvo.startswith(("//", "\\")))
    raiz = Path(alvo)
    _exigir(raiz.is_absolute() and 2 <= len(raiz.parts) <= 64)
    if os.name == "nt":
        from ctypes import windll
        _exigir(re.fullmatch(r"[A-Za-z]:", raiz.drive))
        _exigir(windll.kernel32.GetDriveTypeW(raiz.anchor) in (2, 3, 6))
    else:
        _exigir("\\" not in alvo)
    for parte in raiz.parts[1:]:
        _componente(parte)
    try:
        for pasta in (*reversed(raiz.parents), raiz, raiz / ".git"):
            _local(pasta, pasta=True)
        _local(raiz / ".git" / "HEAD", pasta=False)
    except OSError:
        raise ValueError(_ERRO) from None
    return str(raiz)


def _ativo(continuar):
    if not continuar():
        raise InterruptedError("Observação interrompida.")


def _ler(arquivo, teto, continuar):
    _ativo(continuar)
    antes = _local(arquivo, pasta=False)
    _exigir(0 < antes.st_size <= teto)
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(arquivo, flags), "rb") as entrada:
        _exigir(os.path.samestat(antes, os.fstat(entrada.fileno())))
        dados = bytearray()
        while len(dados) < antes.st_size:
            _ativo(continuar)
            bloco = entrada.read(min(65536, antes.st_size - len(dados)))
            _exigir(bloco)
            dados.extend(bloco)
        depois = os.fstat(entrada.fileno())
        _exigir((antes.st_size, antes.st_mtime_ns) == (depois.st_size, depois.st_mtime_ns))
    return bytes(dados)


def _hash(bruto):
    _exigir(re.fullmatch(rb"(?:[a-fA-F0-9]{40}|[a-fA-F0-9]{64})", bruto) and bruto.strip(b"0"))
    return bruto.decode("ascii").lower()


def _ramo(git, nome, continuar):
    _exigir(1 <= len(nome) <= 512 and b".." not in nome)
    partes = nome.decode("ascii").split("/")
    _exigir(len(partes) <= 32)
    for parte in partes:
        _exigir(re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9._-]*", parte)
                 and not parte.lower().endswith(".lock"))
        _componente(parte)
    _exigir(not nome.startswith(b"-"))
    try:
        local = git
        for parte in ["refs", "heads", *partes[:-1]]:
            local /= parte
            _local(local, pasta=True)
        return _hash(_ler(local / partes[-1], 128, continuar).removesuffix(b"\n").removesuffix(b"\r"))
    except FileNotFoundError:
        # Só a ausência da referência solta permite recorrer à compactada.
        pass
    ref = b"refs/heads/" + nome
    candidato = None
    for i, linha in enumerate(BytesIO(_ler(git / "packed-refs", _TETO_PACK, continuar))):
        _exigir(i < 100_000)
        if i % 256 == 0:
            _ativo(continuar)
        oid, _, chave = linha.removesuffix(b"\n").removesuffix(b"\r").partition(b" ")
        if chave == ref:
            _exigir(candidato is None)
            candidato = _hash(oid)
    _exigir(candidato)
    return candidato


def observar(alvo: str, continuar: Callable[[], bool]) -> str:
    """Devolve só o identificador da revisão. Erros não expõem a pasta nem a referência."""
    _ativo(continuar)
    git = Path(validar_pasta(alvo)) / ".git"
    try:
        head = _ler(git / "HEAD", 1024, continuar)
        linha = head.removesuffix(b"\n").removesuffix(b"\r")
        if linha.startswith(_PREFIXO):
            resultado = _ramo(git, linha[len(_PREFIXO):], continuar)
            _exigir(_ler(git / "HEAD", 1024, continuar) == head)
        else:
            resultado = _hash(linha)
    except InterruptedError:
        raise
    except (OSError, UnicodeError):
        raise OSError(_ERRO) from None
    _ativo(continuar)
    return resultado
