"""ZIP Linux x86_64 sem dependências, contas, modelos ou estado de execução."""
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.empacotar import incluir
from scripts.desktop.comum import manifesto, produto

ABRIR = b"""#!/bin/sh
set -eu
cd "$(dirname "$0")"
exec .venv/bin/python -I -B WOLF-Estudio.pyz --desktop
"""


def criar(destino):
    arquivos = produto()
    arquivos["requirements-linux.txt"] = (ROOT / "requirements-linux.txt").read_bytes()
    arquivos["LEIA-ME.md"] = (ROOT / "docs/linux.md").read_bytes()
    arquivos["abrir-wolf.sh"] = ABRIR
    arquivos["SHA256SUMS.txt"] = manifesto(arquivos)
    with ZipFile(destino, "x") as z:
        for nome, conteudo in sorted(arquivos.items()):
            incluir(z, nome, conteudo)
    print(sha256(destino.read_bytes()).hexdigest())


if __name__ == "__main__":
    if len(sys.argv) != 2 or Path(sys.argv[1]).suffix != ".zip":
        raise SystemExit("Informe o caminho de um novo ZIP.")
    criar(Path(sys.argv[1]))
