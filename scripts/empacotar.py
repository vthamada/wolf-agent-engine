"""Constrói o pacote local com arquivos permitidos. Não inclui estado, conta ou dependências."""

from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]


def com_pacotes(arquivos, base=()):
    """Inclui os inicializadores exigidos pelo zipimport, sem repetir os da base."""
    if len(set(arquivos)) != len(arquivos) or set(base).intersection(arquivos):
        raise ValueError("Arquivo repetido no manifesto.")
    inits = {f"{p.as_posix()}/__init__.py" for nome in arquivos if nome.endswith(".py")
             for p in Path(nome).parents if p != Path(".")}
    return tuple(sorted(inits.difference(arquivos, base))) + arquivos


MODULOS = com_pacotes((
    "integrations/mcp/mcp.py", "integrations/mcp/consulta_mcp.py",
    "packages/orchestration/rodadas.py", "apps/desktop/painel_rodadas.py",
    "packages/orchestration/cobertura.py", "apps/desktop/painel_cobertura.py",
    "packages/orchestration/lote.py", "apps/desktop/painel_lote.py",
    "packages/orchestration/coleta.py", "apps/desktop/painel_coleta.py",
    "packages/orchestration/treinos.py",
    "packages/orchestration/turnos.py",
    "packages/orchestration/conferencia.py", "apps/desktop/painel_conferencia.py",
    "packages/orchestration/avaliacao.py", "apps/desktop/painel_avaliacao.py",
    "packages/orchestration/prioridades.py", "extensions/local/triagem.py",
    "packages/core/execucao.py",
    "packages/orchestration/consultas.py",
    "wolf.py", "wolf_engine.py", "fixtures/estudo-001.json",
    "packages/core/identidade.py", "packages/core/caminhos.py", "packages/core/estado.py",
    "packages/core/__init__.py", "packages/core/arquivos.py", "apps/cli/cli.py",
    "packages/security/acesso.py", "packages/security/cifra.py", "apps/desktop/operadores.py", "packages/security/cofre.py",
    "packages/agents/times.py", "packages/agents/roteamento.py", "apps/desktop/painel_times.py", "packages/providers/acp.py",
    "packages/orchestration/fila.py", "apps/desktop/janela.py", "packages/orchestration/comparacao.py", "packages/memory/copia.py",
    "packages/memory/inventario.py",
    "packages/agents/analise.py", "apps/desktop/mesa.py", "packages/providers/processo.py", "extensions/local/analistas.py",
    "packages/missions/adaptadores.py", "packages/missions/cenarios.py", "packages/missions/cotas.py",
    "packages/missions/equipe.py", "packages/missions/fluxo.py", "packages/missions/politicas.py",
    "packages/missions/recibos.py", "packages/missions/revisao.py", "extensions/local/catalogo.py",
))
INICIAR = """@echo off
python -I -B -S "%~dp0WOLF.pyzw"
if errorlevel 1 pause
"""


def incluir(pacote, nome, conteudo):
    info = ZipInfo(nome)
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    pacote.writestr(info, conteudo, compress_type=ZIP_DEFLATED)


def conteudo(nome, origem):
    if nome != "fixtures/estudo-001.json":
        return origem
    # O verificador no checkout mantém os resultados esperados. As duas
    # distribuições usam a mesma projeção e aceitam empacotá-la novamente.
    dados = json.loads(origem)
    dados.pop("expected", None)
    dados["permanent_fault_case"].pop("expected", None)
    entrada = json.dumps(dados, sort_keys=True, separators=(",", ":")).encode()
    if sha256(entrada).hexdigest() != "b8a67de9b60d65192f94c925bc1d93676c7a920fdc08859c4034f5abba1b6897":
        raise ValueError("Entrada sintética divergente da revisão estudada.")
    return entrada


def aplicativo():
    arquivo = BytesIO()
    with ZipFile(arquivo, "w") as app:
        incluir(app, "__main__.py", "import sys\nfrom wolf import main\nsys.exit(main(sys.argv[1:]))\n")
        for nome in MODULOS:
            incluir(app, nome, conteudo(nome, (ROOT / nome).read_bytes()))
    return arquivo.getvalue()


def criar(destino):
    app = aplicativo()
    itens = {"WOLF.pyzw": app, "Iniciar WOLF.cmd": INICIAR.replace("\n", "\r\n").encode("ascii"),
             "LEIA-ME.txt": (ROOT / "docs/guia-local.md").read_bytes()}
    # Manter o conjunto de nomes aceito pelos verificadores de versões anteriores.
    for nome in ("LICENSE", "NOTICE", "MARCA.md", "TERCEIROS.md"):
        itens["LEIA-ME.txt"] += b"\n\n" + (ROOT / nome).read_bytes()
    for nome in ("catalogo-exemplo.csv", "catalogo-revisao.csv", "catalogo-base.csv"):
        itens[nome] = (ROOT / "fixtures" / nome).read_bytes()
    with ZipFile(destino, "x") as pacote:
        for nome, conteudo in itens.items():
            incluir(pacote, nome, conteudo)
        incluir(pacote, "SHA256SUMS.txt", "".join(
            f"{sha256(conteudo).hexdigest()}  {nome}\n" for nome, conteudo in itens.items()))


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("destino", type=Path)
    alvo = p.parse_args().destino
    if alvo.suffix.lower() != ".zip":
        p.error("use um novo arquivo .zip")
    criar(alvo)
    print(sha256(alvo.read_bytes()).hexdigest())
