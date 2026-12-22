"""Exporta código e testes selecionados com a identidade oficial e sem histórico do Git."""
from hashlib import sha256
from pathlib import Path
import re
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.empacotar import incluir, MODULOS
from scripts.empacotar_estudio import ESTUDIO

EXTRAS = (
    "scripts/__init__.py", "scripts/desktop/__init__.py", "scripts/desktop/comum.py",
    "tests/__init__.py", "LICENSE", "NOTICE", "MARCA.md", "SECURITY.md", "TERCEIROS.md", "requirements-linux.txt",
    "docs/instalacao-desktop.md", "docs/linux.md", "docs/modelos-http.md",
    "wolf_run.py", "scripts/empacotar.py", "scripts/empacotar_estudio.py",
    "infrastructure/windows/gerenciar.py", "scripts/desktop/empacotar.py",
    "scripts/desktop/empacotar_linux.py", "tests/test_wolf_engine.py", "tests/test_linux051.py",
    "tests/test_ambientes051.py", "tests/test_aplicativo051.py", "tests/test_sessao051.py", "tests/test_computador051.py",
    "scripts/desktop/preparar_distribuicao.py", "scripts/desktop/verificar_pacotes.py",
    "scripts/desktop/empacotar_fontes.py", "tests/test_controle052.py", "tests/test_estacao052.py",
    "tests/test_convidado053.py", "tests/test_pesquisa053.py", "tests/test_desktop053.py",
    "ensaios/desktop/provar_vm052.py", "ensaios/desktop/preparar_linux053.py",
    "ensaios/desktop/instalar_vm053.py", "ensaios/desktop/provar_retomada053.py",
    "docs/pesquisa/linux053.md", "docs/pesquisa/vm052.md",
    "tests/test_roteiro052.py", "ensaios/desktop/provar_roteiro.py", "ensaios/desktop/provar_sessao.py",
)
RESERVADOS = {"apps/studio/web/wolf.png", "apps/studio/web/wolf-minimalista-horizontal.png"}
LEIA = """# WOLF Agent Engine · fontes do núcleo e Desktop

Código próprio sob [Apache 2.0](LICENSE). Preserve [NOTICE](NOTICE) e consulte
[MARCA.md](MARCA.md), [TERCEIROS.md](TERCEIROS.md) e [SECURITY.md](SECURITY.md).
Os dois logotipos oficiais estão incluídos para uso nesta edição do projeto.
A licença do código não cobre a marca nem a arte. Substitua esses ativos e
adote identidade própria quando distribuir um produto derivado. Não inclui histórico Git, ambientes
virtuais, modelos, clientes de IA nem os estudos internos.

Com Python 3.12 ou superior, rode `python -B -S -m unittest tests.test_wolf_engine`.
No Windows, abra com `python -I -B -S estudio.py --desktop`.
Para gerar o pacote Linux, execute
`python -I -B -S scripts/desktop/empacotar_linux.py desktop.zip`.
Siga o [guia Linux](docs/linux.md) para instalar as dependências.
Veja também o [guia Windows](docs/instalacao-desktop.md) e os
[provedores](docs/modelos-http.md). Versão em homologação.
"""


def fonte(nome):
    caminho = ROOT / nome
    if not caminho.resolve().is_relative_to(ROOT) or (caminho.suffix == ".png" and nome not in RESERVADOS):
        raise ValueError(nome)
    dados = caminho.read_bytes()
    if re.search(rb"(?i)C:[/\\]Users[/\\]|Nova\s+Estrela|BEGIN (RSA |EC )?PRIVATE KEY|sk-[A-Za-z0-9]{20}", dados):
        raise ValueError(nome)
    return dados


def criar(destino):
    nomes = set(MODULOS + ESTUDIO + EXTRAS)
    if not RESERVADOS <= nomes:
        raise ValueError("Faltam logotipos da distribuição oficial.")
    arquivos = {nome: fonte(nome) for nome in sorted(nomes)}
    arquivos["README.md"] = LEIA.encode()
    arquivos["SHA256SUMS"] = "".join(f"{sha256(b).hexdigest()}  {n}\n"
                                     for n, b in arquivos.items()).encode()
    with ZipFile(destino, "x") as pacote:
        for nome, dados in arquivos.items():
            incluir(pacote, nome, dados)
    print(sha256(destino.read_bytes()).hexdigest())


if __name__ == "__main__":
    criar(Path(sys.argv[1]))
