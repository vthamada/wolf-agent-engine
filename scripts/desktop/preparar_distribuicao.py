"""Prepara ou confere uma candidata local. Não publica nem assina artefatos."""
from argparse import ArgumentParser
from hashlib import file_digest
import json
from pathlib import Path
import re
from shutil import copyfile
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.desktop.comum import APLICATIVO
from scripts.desktop.verificar_pacotes import conferir

SUMS = "SHA256SUMS"
META = "manifesto.json"


def digest(arquivo):
    with arquivo.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def nomes(versao):
    if not re.fullmatch(r"[0-9]{3}(?:\.[0-9]{1,3})?", versao):
        raise ValueError("Use uma versão como 056 ou 056.1.")
    return tuple(f"WOLF-{tipo}-{versao}.zip" for tipo in ("Desktop", "Linux", "Fontes"))


def manifesto(pasta, versao, commit):
    if not re.fullmatch("[0-9a-f]{40}", commit):
        raise ValueError("Commit inválido.")
    arquivos = {n: {"bytes": (pasta / n).stat().st_size, "sha256": digest(pasta / n)}
                for n in nomes(versao)}
    dados = dict(versao=versao, commit=commit, canal="homologacao", assinatura=False, arquivos=arquivos)
    return (json.dumps(dados, indent=2, sort_keys=True) + "\n").encode()


def somas(pasta, versao):
    return "".join(f"{digest(pasta / n)}  {n}\n" for n in (*nomes(versao), META)).encode()


def verificar(pasta, versao, esperado):
    """O digest de SHA256SUMS precisa vir de um canal confiável independente."""
    arquivos = {*nomes(versao), META, SUMS}
    if (pasta.is_symlink() or pasta.is_junction() or {p.name for p in pasta.iterdir()} != arquivos
            or any(p.is_symlink() or not p.is_file() or p.stat().st_nlink != 1 for p in pasta.iterdir())):
        raise ValueError("Inventário de distribuição inválido.")
    if digest(pasta / SUMS) != esperado or (pasta / SUMS).read_bytes() != somas(pasta, versao):
        raise ValueError("Soma externa divergente.")
    meta = (pasta / META).read_bytes()
    if meta != manifesto(pasta, versao, json.loads(meta)["commit"]):
        raise ValueError("Manifesto divergente.")
    windows, linux, fontes = (pasta / n for n in nomes(versao))
    conferir(fontes, "SHA256SUMS")
    conferir(linux, "SHA256SUMS.txt")
    conferir(windows, "SHA256SUMS.txt")
    with ZipFile(windows) as w, ZipFile(linux) as l:
        if w.read("programa/" + APLICATIVO) != l.read(APLICATIVO):
            raise ValueError("Aplicações divergentes entre sistemas.")


def construir(raiz, script, destino):
    subprocess.run([sys.executable, "-IBS", "scripts/desktop/" + script, destino],
                   cwd=raiz, check=True, timeout=300)


def preparar(destino, versao):
    from packages.browser.roteiro052 import PACOTE
    from scripts.desktop.empacotar import PYTHON

    windows, linux, fontes = nomes(versao)
    if destino.exists() or destino.is_symlink():
        raise FileExistsError(destino)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    with TemporaryDirectory(dir=destino.parent) as tmp:
        base = Path(tmp).resolve()
        lote = base / "lote"
        lote.mkdir()
        # Isolar o código rastreado do perfil local e de mudanças ainda sem commit.
        arquivo = base / "origem.zip"
        subprocess.run(["git", "archive", "--format=zip", "-o", arquivo, commit], cwd=ROOT, check=True)
        origem = base / "origem"
        with ZipFile(arquivo) as repo:
            repo.extractall(origem)
        construir(origem, "empacotar_fontes.py", lote / fontes)
        conferir(lote / fontes, "SHA256SUMS")
        copia = base / "fontes"
        with ZipFile(lote / fontes) as pacote:
            pacote.extractall(copia)
        construir(copia, "empacotar_fontes.py", base / fontes)
        if digest(base / fontes) != digest(lote / fontes):
            raise ValueError("Fontes não reproduzíveis.")
        for raiz in (origem, copia):
            (raiz / ".private").mkdir()
            for nome in (PYTHON, PACOTE):
                copyfile(ROOT / ".private" / nome, raiz / ".private" / nome)
            for script, nome in (("empacotar.py", windows), ("empacotar_linux.py", linux)):
                construir(raiz, script, raiz / nome)
        for nome in (windows, linux):
            if digest(origem / nome) != digest(copia / nome):
                raise ValueError("Instalador não reproduzível.")
            (copia / nome).rename(lote / nome)
        (lote / META).write_bytes(manifesto(lote, versao, commit))
        (lote / SUMS).write_bytes(somas(lote, versao))
        soma = digest(lote / SUMS)
        verificar(lote, versao, soma)
        if destino.exists() or destino.is_symlink():
            raise FileExistsError(destino)
        lote.rename(destino)
    return soma


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("versao")
    parser.add_argument("pasta", type=Path)
    parser.add_argument("--verificar", metavar="SHA256", help="Digest confiável do arquivo SHA256SUMS")
    args = parser.parse_args()
    if args.verificar is None:
        print("SHA256SUMS", preparar(args.pasta.absolute(), args.versao))
    else:
        verificar(args.pasta, args.versao, args.verificar)
        print("Integridade do conjunto confirmada.")
