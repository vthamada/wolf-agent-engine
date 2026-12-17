"""Confere os oito arquivos da entrega sem extrair nem executar código dos pacotes."""

from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import empacotar
from ensaios import empacotar_laboratorio
from packages.core import VERSAO


PREFIXO = "WOLF-" + VERSAO
PACOTES = (".pyzw", ".zip", "-portatil.zip", "-coleta.zip", "-lote.zip", "-treino.zip",
           "-laboratorio.zip", "-fontes.zip")


def _ler(arquivo, limite):
    if not arquivo.is_file() or arquivo.resolve(strict=True) != arquivo.absolute():
        raise ValueError("Use arquivos locais regulares sem redirecionamento.")
    with arquivo.open("rb") as origem:
        dados = origem.read(limite + 1)
    if len(dados) > limite:
        raise ValueError("Tamanho incompatível com a entrega.")
    return dados


def _manifesto(dados, esperado):
    if sha256(dados).hexdigest() != esperado.lower():
        raise ValueError("Resumo do manifesto divergente.")
    nomes = {PREFIXO + sufixo for sufixo in PACOTES}
    entradas = {}
    for linha in dados.decode("ascii").splitlines():
        soma, _, nome = linha.partition("  ")
        if not re.fullmatch("[0-9a-f]{64}", soma) or nome not in nomes or nome in entradas:
            raise ValueError("Entrada inesperada ou repetida no manifesto.")
        entradas[nome] = soma
    if entradas.keys() != nomes:
        raise ValueError("Manifesto incompleto.")
    return entradas


def _programa(pacote, sufixo, app):
    alvo = "programa/WOLF.pyzw" if sufixo == "-portatil.zip" else "WOLF.pyzw"
    with ZipFile(BytesIO(pacote)) as z:
        if z.namelist().count(alvo) != 1 or z.getinfo(alvo).file_size != len(app) or z.read(alvo) != app:
            raise ValueError("Aplicativo incorporado divergente.")


def verificar(pasta, esperado):
    entradas = _manifesto(_ler(pasta / "SHA256SUMS.txt", 2048), esperado)
    app = empacotar.aplicativo()
    with TemporaryDirectory(prefix="wolf-conferencia-") as temp:
        for sufixo in PACOTES:
            nome = PREFIXO + sufixo
            dados = _ler(pasta / nome, 16 * 1024 * 1024)
            if sha256(dados).hexdigest() != entradas[nome]:
                raise ValueError(f"Conteúdo divergente em {nome}.")
            if sufixo == ".pyzw":
                if dados != app:
                    raise ValueError("Aplicativo diferente do checkout.")
            elif sufixo in (".zip", "-laboratorio.zip"):
                local = Path(temp) / nome
                gerador = empacotar if sufixo == ".zip" else empacotar_laboratorio
                gerador.criar(local)
                if dados != local.read_bytes():
                    raise ValueError(f"Kit diferente do checkout em {nome}.")
            elif sufixo != "-fontes.zip":
                _programa(dados, sufixo, app)
    return len(entradas)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("pasta", type=Path, help="Pasta local com os oito arquivos e SHA256SUMS.txt")
    parser.add_argument("--sha256", required=True, help="SHA-256 esperado de SHA256SUMS.txt, obtido separadamente")
    args = parser.parse_args()
    try:
        total = verificar(args.pasta, args.sha256)
    except (OSError, ValueError, RuntimeError, BadZipFile, NotImplementedError):
        parser.error("Verificação incompleta. Confira o manifesto, os arquivos e a revisão local.")
    print(f"WOLF {VERSAO} | {total} arquivos conferidos | kits e aplicativo iguais aos fontes locais")
