"""Validação de caminhos locais, sem dependência da fila ou do backup."""
from pathlib import Path, PureWindowsPath


def _exigir(condicao):
    if not condicao:
        raise ValueError("Caminho local inválido ou redirecionado.")


def verificar_entrada(p: Path) -> None:
    """Valida só a entrada. Para receber um caminho externo use caminho_local."""
    _exigir(not p.is_symlink() and not p.is_junction())
    if p.exists() and not p.is_dir():
        _exigir(p.is_file() and p.stat().st_nlink == 1)


def caminho_local(p: str | Path) -> Path:
    """Confere a cadeia de diretórios existente e devolve o caminho absoluto."""
    p = Path(p)
    _exigir(".." not in p.parts and not PureWindowsPath(p).drive.startswith("\\\\"))
    p = p.absolute()
    for parte in (*reversed(p.parents), p):
        verificar_entrada(parte)
    return p
