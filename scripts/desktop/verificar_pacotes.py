"""Verifica a distribuição a partir do ZIP de fontes em uma pasta temporária."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]


def montar(raiz, tipo, destino):
    subprocess.run([sys.executable, "-IBS", f"scripts/desktop/empacotar_{tipo}.py", destino],
                   cwd=raiz, check=True, timeout=120)


def conferir(zip_path, manifesto):
    with ZipFile(zip_path) as pacote:
        nomes = pacote.namelist()
        if len(nomes) != len(set(nomes)) or pacote.testzip() is not None:
            raise ValueError("Arquivo duplicado ou corrompido.")
        somas = sorted(f"{sha256(pacote.read(n)).hexdigest()}  {n}"
                       for n in nomes if n != manifesto)
        if sorted(pacote.read(manifesto).decode("utf8").splitlines()) != somas:
            raise ValueError("Inventário divergente.")


def main():
    with TemporaryDirectory() as pasta:
        raiz = Path(pasta).resolve()
        copia = raiz / "copia"
        for tipo, manifesto in (("fontes", "SHA256SUMS"), ("linux", "SHA256SUMS.txt")):
            original = raiz / f"{tipo}.zip"
            novo = raiz / f"{tipo}-reconstruido.zip"
            montar(ROOT, tipo, original)
            conferir(original, manifesto)
            if tipo == "fontes":
                with ZipFile(original) as fontes:
                    fontes.extractall(copia)
            montar(copia, tipo, novo)
            if novo.read_bytes() != original.read_bytes():
                raise ValueError(f"Reconstrução divergente de {tipo}.")
        subprocess.run([sys.executable, "-E", "-s", "-B", "-m", "unittest",
                        "tests.test_wolf_engine", "tests.test_desktop053"],
                       cwd=copia, check=True, timeout=240)


if __name__ == "__main__":
    main()
