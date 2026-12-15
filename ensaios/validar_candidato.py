"""Monta o Estúdio 14 e prova a migração e restauração com o ZIP 13 fixado na decisão 038."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ensaios.empacotar_estudio import criar
from ensaios.validar_distribuicao import _PROVA
from wolf_local.atualizacao import atualizar, restaurar, instalar

_ORIGEM = "528442a9e69894b70c644c171d9553fcdf311ff8121c233889271fcb632f837f"


def validar(antigo):
    if sha256(antigo.read_bytes()).hexdigest() != _ORIGEM:
        raise ValueError("Use a distribuição 13 da decisão 038.")
    with TemporaryDirectory() as d:
        raiz = Path(d)
        origem = raiz / "original"
        with ZipFile(antigo) as z:
            for nome in ("WOLF-Estudio.pyz", "LEIA-ME.txt", "Abrir WOLF.cmd", "SHA256SUMS.txt"):
                z.extract(nome, origem)

        def prova(pasta, acao, nova=False):
            app = pasta / "WOLF-Estudio.pyz"
            dados = pasta / ("dados-estudio-14" if nova else "dados-estudio")
            subprocess.run([sys.executable, "-I", "-B", "-S", "-c", _PROVA, app, dados, acao],
                           cwd=raiz, check=True, timeout=60)

        prova(origem, "criar")
        prova(origem, "atualizar")
        pacote = raiz / "candidata.zip"
        criar(pacote)
        digest = sha256(pacote.read_bytes()).hexdigest()
        instalar(pacote, digest, raiz / "limpa")
        nova, backup, retorno = [raiz / p for p in ("nova", "backup", "retorno")]
        recibo = atualizar(pacote, digest, origem, nova, backup)
        prova(nova, "restaurar", nova=True)
        restaurar(backup, recibo, retorno)
        prova(retorno, "restaurar")
        prova(origem, "restaurar")
        print("OK 13 -> 14 -> 13, uma tentativa, nota, conversa e fila", digest)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("anterior", type=Path)
    validar(p.parse_args().anterior)
