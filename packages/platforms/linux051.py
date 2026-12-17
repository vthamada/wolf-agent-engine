"""Suporte do Desktop Linux. A chave fica no perfil local, fora do diretório de dados."""
import os
from pathlib import Path
import secrets
import stat
import sys


def _pasta(pasta):
    if not pasta.is_absolute() or ".." in pasta.parts or pasta.resolve() != pasta:
        raise ValueError("Caminho de perfil inválido.")
    pasta.mkdir(mode=0o700, parents=True, exist_ok=True)
    s = pasta.lstat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid != os.getuid() or s.st_mode & 0o077:
        raise PermissionError("Use um diretório privado do usuário.")
    return pasta


def preparar():
    if os.getuid() == 0 or sys.version_info < (3, 12):
        raise RuntimeError("Use Python 3.12+ sem privilégios de root.")
    os.umask(0o077)
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    _pasta(base / "WOLF")
    os.environ["LOCALAPPDATA"] = str(base)
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    AESGCM.generate_key(bit_length=256)  # verifica a disponibilidade do backend antes de iniciar


def navegador():
    for nome in ("/usr/bin/chromium", "/usr/bin/google-chrome-stable", "/usr/bin/google-chrome",
                 "/usr/bin/microsoft-edge-stable"):
        exe = Path(nome)
        if exe.is_file() and exe.stat().st_uid == 0 and not exe.stat().st_mode & 0o022 and os.access(exe, os.X_OK):
            return nome
    raise OSError("Instale Chromium ou Chrome em /usr/bin.")


def _chave(criar):
    pasta = _pasta(Path.home() / ".config/wolf-agent-engine")
    arquivo = pasta / "historico-v1.key"
    if criar and not arquivo.exists():
        # Publicar só depois da gravação completa. Dois processos não substituem uma chave existente.
        tmp = pasta / (secrets.token_hex(16) + ".tmp")
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as saida:
            try:
                saida.write(secrets.token_bytes(32))
                saida.flush()
                os.fsync(saida.fileno())
                os.link(tmp, arquivo)
            except FileExistsError:
                pass
            finally:
                tmp.unlink()
    with os.fdopen(os.open(arquivo, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as entrada:
        s = os.fstat(entrada.fileno())
        if (not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_uid != os.getuid()
                or s.st_mode & 0o077 or s.st_size != 32):
            raise PermissionError("Chave de perfil inválida.")
        return entrada.read(32)


def proteger(dados, contexto, criar):
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    prefixo = b"WOLF-LINUX\x01"
    try:
        aes = AESGCM(_chave(criar))
        if criar:
            nonce = secrets.token_bytes(12)
            return prefixo + nonce + aes.encrypt(nonce, dados, prefixo + contexto)
        if not dados.startswith(prefixo) or len(dados) < len(prefixo) + 28:
            raise ValueError()
        bloco = dados[len(prefixo):]
        return aes.decrypt(bloco[:12], bloco[12:], prefixo + contexto)
    except (OSError, InvalidTag, ValueError):
        raise ValueError("Não foi possível validar a chave ou o histórico do Linux.") from None
