"""Atalho da área de trabalho. Não altera o diretório atual."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wolf import main

if __name__ == "__main__":
    raise SystemExit(main(["--janela", *sys.argv[1:]]))
