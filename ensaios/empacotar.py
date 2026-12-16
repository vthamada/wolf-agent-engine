"""Constrói o pacote local com arquivos permitidos. Não inclui estado, conta ou dependências."""

from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
MODULOS = (
    "wolf_local/mcp.py", "wolf_local/consulta_mcp.py",
    "wolf_local/rodadas.py", "wolf_local/painel_rodadas.py",
    "wolf_local/cobertura.py", "wolf_local/painel_cobertura.py",
    "wolf_local/lote.py", "wolf_local/painel_lote.py",
    "wolf_local/coleta.py", "wolf_local/painel_coleta.py",
    "wolf_local/treinos.py",
    "wolf_local/turnos.py",
    "wolf_local/conferencia.py", "wolf_local/painel_conferencia.py",
    "wolf_local/avaliacao.py", "wolf_local/painel_avaliacao.py",
    "wolf_local/prioridades.py", "ensaios/extensoes/triagem.py",
    "wolf_local/execucao.py",
    "wolf_local/consultas.py",
    "wolf.py", "wolf_engine.py", "fixtures/estudo-001.json",
    "wolf_local/__init__.py", "wolf_local/arquivos.py", "wolf_local/cli.py",
    "wolf_local/acesso.py", "wolf_local/cifra.py", "wolf_local/operadores.py", "wolf_local/cofre.py",
    "wolf_local/times.py", "wolf_local/roteamento.py", "wolf_local/painel_times.py", "wolf_local/acp.py",
    "wolf_local/fila.py", "wolf_local/janela.py", "wolf_local/comparacao.py", "wolf_local/copia.py",
    "wolf_local/analise.py", "wolf_local/mesa.py", "wolf_local/processo.py", "ensaios/extensoes/analistas.py",
    "ensaios/missao/adaptadores.py", "ensaios/missao/cenarios.py", "ensaios/missao/cotas.py",
    "ensaios/missao/equipe.py", "ensaios/missao/fluxo.py", "ensaios/missao/politicas.py",
    "ensaios/missao/recibos.py", "ensaios/missao/revisao.py", "ensaios/extensoes/catalogo.py",
)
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
        for modulo in ("ensaios", "ensaios/missao", "ensaios/extensoes"):
            incluir(app, f"{modulo}/__init__.py", "")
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
