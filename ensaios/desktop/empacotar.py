"""Cria o ZIP de instalação do WOLF Desktop x64 sem o perfil do autor."""

from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sys
from urllib.request import urlopen
from zipfile import ZipFile

PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA.parents[1]))
from ensaios.empacotar import ROOT, incluir
from ensaios.empacotar_estudio import montar

PYTHON = "python-3.14.11-embed-amd64.zip"
ORIGEM = "https://www.python.org/ftp/python/3.14.11/" + PYTHON
# https://www.python.org/downloads/release/python-31411/
SOMA = "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964"
COMANDOS = {"Instalar ou atualizar": "instalar", "Restaurar anterior": "voltar",
            "Ativar rotinas ao entrar": "ativar-login", "Desativar rotinas ao entrar": "desativar-login",
            "Remover WOLF": "remover", "Verificar instalacao": "verificar"}
INICIAR = r"""@echo off
setlocal
"%~dp0programa\python.exe" -I -B -S "%~dp0programa\gerenciar.py" {}
if errorlevel 1 (
  pause
  exit /b 1
)
pause
"""


def incorporar():
    cache = ROOT / ".private" / PYTHON
    if cache.is_file():
        dados = cache.read_bytes()
    else:
        with urlopen(ORIGEM, timeout=60) as resposta:
            dados = resposta.read(16 * 1024 * 1024)
    if sha256(dados).hexdigest() != SOMA:
        raise ValueError("SHA-256 do Python divergente.")
    with ZipFile(BytesIO(dados)) as pacote:
        return {nome: pacote.read(nome) for nome in pacote.namelist()}


def criar(destino):
    from wolf_local.roteiro052 import PACOTE, pacote
    itens = incorporar()
    itens[PACOTE] = pacote(ROOT / ".private" / PACOTE)
    itens["WOLF-Estudio.pyz"] = montar()
    with ZipFile(BytesIO(itens["WOLF-Estudio.pyz"])) as app:
        if b'"--desktop"' not in app.read("estudio.py"):
            raise ValueError("Este aplicativo não oferece o modo Desktop.")
    for nome in ("LICENSE", "NOTICE", "MARCA.md", "TERCEIROS.md"):
        itens[nome] = (ROOT / nome).read_bytes()
    itens["gerenciar.py"] = (PASTA / "gerenciar.py").read_bytes()
    itens["LEIA-ME.txt"] = (ROOT / "docs/instalacao-desktop.md").read_bytes()
    itens["PROVEDORES.txt"] = (ROOT / "docs/modelos-http.md").read_bytes()
    itens["SHA256SUMS.txt"] = "".join(
        f"{sha256(b).hexdigest()}  {n}\n" for n, b in sorted(itens.items())).encode()
    with ZipFile(destino, "x") as pacote:
        for nome, conteudo in sorted(itens.items()):
            incluir(pacote, "programa/" + nome, conteudo)
        for nome, comando in COMANDOS.items():
            script = INICIAR.format(comando)
            if comando == "ativar-login":
                script = script.replace("setlocal\n", "setlocal\n"
                    "choice /C SN /N /M \"Iniciar rotinas autorizadas ao entrar no Windows? [S/N]\"\n"
                    "if not \"%errorlevel%\"==\"1\" exit /b 1\n")
            incluir(pacote, nome + ".cmd", script.replace("\n", "\r\n").encode("ascii"))
        incluir(pacote, "LEIA-ME.txt", itens["LEIA-ME.txt"])
        incluir(pacote, "PROVEDORES.txt", itens["PROVEDORES.txt"])
        for nome in ("LICENSE", "NOTICE", "MARCA.md", "TERCEIROS.md"):
            incluir(pacote, nome, itens[nome])
    print(sha256(destino.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("destino", type=Path)
    alvo = parser.parse_args().destino
    if alvo.suffix.lower() != ".zip":
        parser.error("informe um novo arquivo .zip")
    criar(alvo)
