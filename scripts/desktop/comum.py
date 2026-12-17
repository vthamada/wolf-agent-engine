"""Contrato comum dos instaladores do WOLF Desktop para Windows e Linux."""

from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

from scripts.empacotar import ROOT
from scripts.empacotar_estudio import montar

AVISOS = ("LICENSE", "NOTICE", "MARCA.md", "TERCEIROS.md")
APLICATIVO = "WOLF-Estudio.pyz"


def produto():
    """Monta a mesma aplicação para os dois sistemas e verifica o ponto de entrada."""
    app = montar()
    with ZipFile(BytesIO(app)) as z:
        nomes = z.namelist()
        if len(set(nomes)) != len(nomes) or b'"--desktop"' not in z.read("estudio.py"):
            raise ValueError("Aplicativo Desktop inválido.")
    return {APLICATIVO: app, **{nome: (ROOT / nome).read_bytes() for nome in AVISOS}}


def manifesto(arquivos):
    return "".join(f"{sha256(dados).hexdigest()}  {nome}\n"
                   for nome, dados in sorted(arquivos.items())).encode()
