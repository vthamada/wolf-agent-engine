"""Monta o Estúdio 18 e testa a ida e volta com os ZIPs originais 13 a 17."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.empacotar_estudio import criar
from ensaios.validar_distribuicao import _PROVA
from apps.desktop.atualizacao import atualizar, restaurar, instalar

_ORIGEM = "528442a9e69894b70c644c171d9553fcdf311ff8121c233889271fcb632f837f"


def validar(antigo):
    edicao = {
        _ORIGEM: 13,
        "58e22b115e24937dbc4a6309cdf74c6b934bd92f460f8594079372369d1520d4": 14,
        "a87858e8dfae81a96948281f465c0e1db7c98a9b07db5c52bb6fcc4a0f2739d2": 15,
        "e7043b10b4ba86062692781bc0ac74e9732bb8c5e777bee8bf415478faf63a2e": 16,
        "c22a3924b003e98183df768fed0afbd6fab5e813142f845ca44ff9293b4e3c48": 17,
    }.get(sha256(antigo.read_bytes()).hexdigest())
    if not edicao:
        raise ValueError("Use a distribuição original 13, 14, 15, 16 ou 17.")
    with TemporaryDirectory() as d:
        raiz = Path(d)
        origem = raiz / "original"
        with ZipFile(antigo) as z:
            for nome in ("WOLF-Estudio.pyz", "LEIA-ME.txt", "Abrir WOLF.cmd", "SHA256SUMS.txt"):
                z.extract(nome, origem)

        def prova(pasta, acao, nova=False):
            app = pasta / "WOLF-Estudio.pyz"
            dados = pasta / ("dados-estudio-18" if nova else f"dados-estudio-{edicao}" if edicao >= 14 else "dados-estudio")
            if edicao >= 14 and acao == "criar":
                inicializar = ("import sys; from pathlib import Path; sys.path.insert(0,sys.argv[1]); "
                               "from wolf_local.atualizacao import sessao\nwith sessao(Path(sys.argv[2])): pass")
                subprocess.run([sys.executable, "-I", "-B", "-S", "-c", inicializar, app, dados],
                               cwd=raiz, check=True, timeout=60)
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
        print(f"OK {edicao} -> 18 -> {edicao}, uma tentativa, nota, conversa e fila", digest)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("anterior", type=Path)
    validar(p.parse_args().anterior)
