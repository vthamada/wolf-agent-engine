"""Exercita os pacotes locais de duas revisões sem tocar no perfil da instalação."""

from argparse import ArgumentParser
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]


def exigir(ok):
    if not ok:
        raise RuntimeError("Verificação do ciclo de instalação falhou.")


def verificar(antigo, novo):
    with TemporaryDirectory(dir=ROOT / ".private") as tmp:
        base = Path(tmp)
        perfil = base / "Perfil local"
        menu = base / "Perfil movel"
        env = dict(os.environ, LOCALAPPDATA=str(perfil), APPDATA=str(menu))
        raiz = perfil / "Programs/WOLF-Desktop"
        dados = perfil / "WOLF/Desktop/WOLF-sessao.sqlite"
        atalho = menu / "Microsoft/Windows/Start Menu/Programs/WOLF Desktop.cmd"
        a, b = base / "Primeira", base / "Segunda"
        for pacote, alvo in ((antigo, a), (novo, b)):
            with ZipFile(pacote) as arquivo:
                arquivo.extractall(alvo)

        def executar(pasta, acao, sucesso=True):
            programa = pasta / "programa"
            r = subprocess.run([str(programa / "python.exe"), "-I", "-B", "-S",
                                str(programa / "gerenciar.py"), acao], env=env, cwd=programa,
                               timeout=55, capture_output=True)
            if (r.returncode == 0) != sucesso:
                raise RuntimeError("Falha na operação " + acao)

        def atual():
            return (raiz / "WOLF Desktop.cmd").read_text().splitlines()[0].split()[2]

        executar(a, "instalar")
        exigir(atalho.is_file() and dados.is_file())
        inicial = atual()
        executar(a, "verificar")
        executar(a, "voltar", False)
        with closing(sqlite3.connect(dados)) as db:
            db.execute("BEGIN EXCLUSIVE")
            executar(b, "instalar", False)
            exigir(atual() == inicial)
        executar(b, "instalar")
        exigir(atual() != inicial)
        executar(b, "instalar")
        executar(b, "voltar")
        exigir(atual() == inicial)
        executar(a, "verificar")
        executar(b, "remover")
        exigir(not raiz.exists() and not atalho.exists() and dados.is_file())
        print("Instalação, integridade, exclusão mútua, atualização, reinstalação, reversão e remoção conferidas.")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("anterior", type=Path)
    parser.add_argument("atual", type=Path)
    args = parser.parse_args()
    verificar(args.anterior, args.atual)
