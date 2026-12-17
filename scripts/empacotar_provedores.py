"""Pacote independente da homologação. Nunca inclui a pasta de dados nem clientes externos."""

from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.empacotar import ROOT, aplicativo, incluir

ABRIR = """@echo off
setlocal
if not exist "%~dp0dados\\" (
  python -I -B -S "%~dp0WOLF-Provedores.pyz" --pasta "%~dp0dados" preparar
  if errorlevel 1 goto falha
)
python -I -B -S "%~dp0WOLF-Provedores.pyz" --pasta "%~dp0dados" janela
if not errorlevel 1 exit /b 0
:falha
pause
exit /b 1
"""


def criar(destino):
    arquivo = BytesIO()
    with ZipFile(BytesIO(aplicativo())) as base, ZipFile(arquivo, "w") as app:
        incluir(app, "__main__.py", (ROOT / "homologar.py").read_bytes())
        for nome in base.namelist():
            if nome != "__main__.py":
                incluir(app, nome, base.read(nome))
        for nome in ("packages/providers/ia.py", "packages/providers/contratos_ia.py",
                     "apps/desktop/painel_ia.py", "packages/providers/assinaturas.py",
                     "packages/providers/dupla_ia.py"):
            incluir(app, nome, (ROOT / nome).read_bytes())
    itens = {"WOLF-Provedores.pyz": arquivo.getvalue(),
             "Abrir provedores.cmd": ABRIR.replace("\n", "\r\n").encode("ascii"),
             "LEIA-ME.txt": (ROOT / "docs/guia-provedores.md").read_bytes()}
    with ZipFile(destino, "x") as pacote:
        for nome, dados in itens.items():
            incluir(pacote, nome, dados)
        incluir(pacote, "SHA256SUMS.txt", "".join(
            f"{sha256(dados).hexdigest()}  {nome}\n" for nome, dados in itens.items()))


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("destino", type=Path)
    alvo = p.parse_args().destino
    if alvo.suffix.lower() != ".zip":
        p.error("use um arquivo .zip novo")
    criar(alvo)
    print(sha256(alvo.read_bytes()).hexdigest())
