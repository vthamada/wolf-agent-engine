"""Inicia a área de trabalho local ou os comandos de terminal do WOLF."""

import argparse
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))


def main(argv):
    if argv and "--janela" not in argv:
        from apps.cli.cli import main as terminal
        return terminal(argv)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--janela", action="store_true")
    p.add_argument("--pasta", type=Path)
    p.add_argument("--organizacao", default="local")
    p.add_argument("--projeto", default="alpha")
    op = p.parse_args(argv)
    raiz = op.pasta or Path(os.getenv("LOCALAPPDATA") or os.getenv("XDG_DATA_HOME")
                            or Path.home() / ".local" / "share") / "WolfAgentEngine"
    from apps.desktop.janela import iniciar
    return iniciar(raiz, op.organizacao, op.projeto)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
