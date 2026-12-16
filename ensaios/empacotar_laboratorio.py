"""Monta o ZIP descartável do laboratório, sem executar a central ou baixar o Hermes."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ensaios.empacotar import MODULOS, ROOT, conteudo, incluir


ARQUIVOS = (
    *MODULOS, "LICENSE", "NOTICE", "MARCA.md", "TERCEIROS.md",
    "fixtures/catalogo-exemplo.csv", "fixtures/catalogo-revisao.csv", "fixtures/catalogo-base.csv",
    "ensaios/empacotar.py",
    "ensaios/hermes_001/ambiente.py", "ensaios/hermes_001/preparar.py",
    "ensaios/hermes_acp/central.py", "ensaios/hermes_acp/cliente.py", "ensaios/hermes_acp/ponte.py",
    "ensaios/hermes_acp/prova.py", "ensaios/hermes_acp/servidor.py",
)
INICIAR = r"""@echo off
setlocal DisableDelayedExpansion
echo WOLF - Laboratorio Hermes com provedor simulado
echo A inicializacao baixa o codigo publico do Hermes e as dependencias Python (wheels).
echo Se estiver ausente, a imagem oficial do Python na versao fixada tambem sera baixada.
echo Use somente dados sinteticos. Os dados da sessao serao descartados ao fechar.
"%SystemRoot%\System32\choice.exe" /C SN /N /M "Autoriza os downloads e a abertura do laboratorio? [S/N] "
if errorlevel 3 exit /b 1
if errorlevel 2 exit /b 0
if not errorlevel 1 exit /b 1
python -I -B -S "%~dp0ensaios\hermes_acp\central.py" --obter --janela
if errorlevel 1 pause
"""


def _ler(nome):
    origem = ROOT / nome
    if origem.resolve(strict=True) != origem or not origem.is_file():
        raise ValueError("Use os arquivos originais do projeto, sem redirecionamentos.")
    return origem.read_bytes()


def criar(destino: Path):
    if destino.suffix.lower() != ".zip":
        raise ValueError("Use um novo arquivo .zip.")
    itens = {
        "Abrir laboratorio.cmd": INICIAR.replace("\n", "\r\n").encode("ascii"),
        "LEIA-ME.txt": _ler("docs/guia-laboratorio.md"),
    }
    for nome in ARQUIVOS:
        itens[nome] = conteudo(nome, _ler(nome))
    with ZipFile(destino, "x") as pacote:
        for nome, dados in itens.items():
            incluir(pacote, nome, dados)
        incluir(pacote, "SHA256SUMS.txt", "".join(
            f"{sha256(dados).hexdigest()}  {nome}\n" for nome, dados in itens.items()))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("destino", type=Path)
    alvo = parser.parse_args().destino
    try:
        criar(alvo)
    except FileExistsError:
        parser.error("o destino já existe")
    except ValueError as erro:
        parser.error(str(erro))
    print(sha256(alvo.read_bytes()).hexdigest())
