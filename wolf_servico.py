"""Entrada do trabalhador de operações locais."""
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from packages.orchestration.servico import main
    main()
