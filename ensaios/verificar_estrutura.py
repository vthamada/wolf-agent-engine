"""Confere a estrutura do checkout e os links Markdown locais, sem rede."""
import posixpath
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.desktop.empacotar_fontes import EXTRAS
from scripts.empacotar import MODULOS
from scripts.empacotar_estudio import ESTUDIO
from ensaios.liberar_estudio import TESTES
from ensaios.validar import ARQUIVOS


def verificar(arquivos):
    erros = []
    modulos = {nome[:-3].replace("/", ".") for nome in arquivos if nome.endswith(".py")}
    for nome in sorted(arquivos):
        if re.fullmatch(r"test_[^/]+\.py", nome):
            erros.append(f"Mova {nome} para tests/")
    for nome in sorted(set((*EXTRAS, *MODULOS, *ESTUDIO, *ARQUIVOS)) - arquivos):
        erros.append(f"Arquivo ausente no pacote ou ensaio: {nome}")
    for modulo in sorted(set(TESTES) - modulos):
        erros.append(f"Módulo ausente na validação do Estúdio: {modulo}")

    docs = {nome: (ROOT / nome).read_text("utf8") for nome in arquivos if nome.endswith(".md")}
    pastas = {p.as_posix() for nome in arquivos for p in Path(nome).parents}
    destinos = arquivos | pastas
    # Convenção dos guias do projeto, com títulos simples e links em linha.
    ancoras = {
        nome: {re.sub(r"[^\w -]", "", titulo.lower()).replace(" ", "-")
               for titulo in re.findall(r"^#+[ \t]+(.+)$", texto, re.M)}
        for nome, texto in docs.items()
    }
    links = 0
    for nome, texto in sorted(docs.items()):
        for linha, trecho in enumerate(texto.splitlines(), 1):
            for url in re.findall(r"\]\(([^)]+)\)", trecho):
                partes = urlsplit(url)
                if partes.scheme or partes.netloc:
                    continue
                links += 1
                caminho = unquote(partes.path)
                destino = posixpath.normpath(posixpath.join(posixpath.dirname(nome), caminho)) if caminho else nome
                ancora = unquote(partes.fragment)
                if destino not in destinos or (ancora and destino in docs and ancora not in ancoras[destino]):
                    erros.append(f"{nome}:{linha} -> {url}")
            for modulo in re.findall(r"\btests\.test_\w+", trecho):
                if modulo not in modulos:
                    erros.append(f"{nome}:{linha} -> {modulo}")
    return erros, len(docs), links


def main():
    lista = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT
    ).decode("utf8")
    arquivos = {nome for nome in lista.split("\0") if nome and (ROOT / nome).is_file()}
    erros, documentos, links = verificar(arquivos)
    for erro in erros:
        print(erro, file=sys.stderr)
    print(f"{documentos} documentos, {links} links locais, {len(erros)} problemas.")
    return int(bool(erros))


if __name__ == "__main__":
    sys.exit(main())
