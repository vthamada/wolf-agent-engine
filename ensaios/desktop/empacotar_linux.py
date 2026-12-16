"""ZIP Linux x86_64 sem dependências, contas, modelos ou estado de execução."""
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from ensaios.empacotar import incluir
from ensaios.empacotar_estudio import montar

ABRIR = b"""#!/bin/sh
set -eu
cd "$(dirname "$0")"
exec .venv/bin/python -I -B WOLF-Estudio.pyz --desktop
"""


def criar(destino):
    arquivos = {nome: (ROOT / nome).read_bytes()
                for nome in ("LICENSE", "NOTICE", "MARCA.md", "TERCEIROS.md", "requirements-linux.txt")}
    arquivos["LEIA-ME.md"] = (ROOT / "docs/linux.md").read_bytes()
    arquivos["WOLF-Estudio.pyz"] = montar()
    arquivos["abrir-wolf.sh"] = ABRIR
    arquivos["SHA256SUMS.txt"] = "".join(f"{sha256(b).hexdigest()}  {k}\n"
                                          for k, b in sorted(arquivos.items())).encode()
    with ZipFile(destino, "x") as z:
        for nome, conteudo in sorted(arquivos.items()):
            incluir(z, nome, conteudo)
    print(sha256(destino.read_bytes()).hexdigest())


if __name__ == "__main__":
    if len(sys.argv) != 2 or Path(sys.argv[1]).suffix != ".zip":
        raise SystemExit("Informe o caminho de um novo ZIP.")
    criar(Path(sys.argv[1]))
