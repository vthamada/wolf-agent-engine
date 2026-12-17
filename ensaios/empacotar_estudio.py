"""Monta o Estúdio local sem contas nem estado de execução."""

from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ensaios.empacotar import ROOT, aplicativo, incluir

ESTUDIO = ("wolf_local/desktop053.py", "wolf_local/maquina053.py", "wolf_local/convidado053.py",
           "wolf_local/pesquisa053.py", "wolf_local/controle052.py", "wolf_local/estacao052.py", "wolf_local/roteiro052.py",
           "wolf_local/roteiro052.cjs", "wolf_local/linux051.py", "estudio.py", "estudio/index.html", "estudio/estilo.css", "estudio/app.js", "estudio/serra.svg",
           "wolf_local/missao_mcp.py", "ensaios/mcp_001/__init__.py",
           "wolf_local/conhecimento.py", "wolf_local/laboratorio.py", "wolf_local/evolution.py",
           "wolf_local/operacao.py", "ensaios/extensoes/estoque.py",
           "wolf_local/servico.py", "wolf_local/continuidade_desktop.py", "wolf_servico.py", "wolf_local/biblioteca.py",
           "wolf_local/empresa.py", "wolf_local/entregas.py", "wolf_local/equipes.py", "wolf_local/conferencia_estoque.py",
           "wolf_local/consumo.py", "wolf_local/ferramentas.py", "wolf_local/atualizacao.py",
           "wolf_local/modulo.py", "wolf_local/pesquisa.py", "ensaios/evolution_pesquisa.py",
           "wolf_local/engenharia.py", "wolf_local/contas.py", "wolf_local/custodia.py",
           "wolf_local/governanca.py", "wolf_local/implantacao.py", "estudio/operacao.js",
           "wolf_local/empresa_ui.py", "wolf_local/contas_ui.py", "wolf_local/diario_ui.py",
           "wolf_local/recuperacao_ui.py", "estudio/empresa.js", "estudio/empresa.css",
           "estudio/aprovacoes.js", "estudio/contas.js", "estudio/homologacao.js", "estudio/recuperacao.js",
           "wolf_local/recuperacao.py", "wolf_local/homologacao.py", "wolf_local/despacho.py",
           "ensaios/conferir_avaliacao.py", "ensaios/triagem_olist.py",
           "estudio/laboratorio.js", "estudio/laboratorio.css", "ensaios/extensoes/ajuste.py",
           "ensaios/mcp_001/conector.py", "ensaios/mcp_001/servidor.py",
           "estudio/grupos.js", "estudio/grupos.css", "wolf_local/grupos_ui.py",
           "estudio/conversas.js", "estudio/conversas.css", "wolf_local/conversas_ui.py",
           "estudio/navegacao050.js", "estudio/navegacao050.css", "wolf_local/navegacao050.py",
           "wolf_local/computador051.py", "wolf_local/aplicativo051.py", "wolf_local/sessao051.py",
           "wolf_local/ambientes051.py", "estudio/computador051.js", "estudio/computador051.css",
           "wolf_local/supervisao050.py", "wolf_local/vinculos050.py",
           "estudio/rotinas.js", "estudio/rotinas.css", "wolf_local/rotinas.py",
           "wolf_local/navegador049.py", "wolf_local/revisao049.py",
           "estudio/livre.js", "estudio/livre.css", "wolf_local/livre.py", "wolf_local/assinaturas.py",
           "wolf_local/config_modelos.py", "wolf_local/modelos_http.py",
           "wolf_local/claude.py", "wolf_local/antigravity.py", "wolf_local/coordenacao.py",
           "wolf_local/memoria_livre.py", "wolf_local/protecao_local.py", "wolf_local/turno.py",
           "estudio/wolf-minimalista-horizontal.png", "estudio/wolf.png",
           "wolf_local/ia.py", "wolf_local/contratos_ia.py", "wolf_local/dupla_ia.py", "wolf_local/mesa_ui.py")
ABRIR = """@echo off
setlocal
python -I -B -S "%~dp0WOLF-Estudio.pyz"
if errorlevel 1 pause
"""


def montar():
    arquivo = BytesIO()
    with ZipFile(BytesIO(aplicativo())) as base, ZipFile(arquivo, "w") as app:
        incluir(app, "__main__.py", "from estudio import main\nmain()\n")
        for nome in base.namelist():
            if nome != "__main__.py":
                incluir(app, nome, base.read(nome))
        for nome in ESTUDIO:
            incluir(app, nome, (ROOT / nome).read_bytes())
    return arquivo.getvalue()


def criar(destino):
    itens = {"WOLF-Estudio.pyz": montar(), "Abrir WOLF.cmd": ABRIR.replace("\n", "\r\n").encode("ascii"),
             "LEIA-ME.txt": (ROOT / "docs/guia-estudio.md").read_bytes()}
    for nome in ("LICENSE", "NOTICE", "MARCA.md", "TERCEIROS.md"):
        itens["LEIA-ME.txt"] += b"\n\n" + (ROOT / nome).read_bytes()
    with ZipFile(destino, "x") as pacote:
        for nome, dados in itens.items():
            incluir(pacote, nome, dados)
        incluir(pacote, "SHA256SUMS.txt", "".join(
            f"{sha256(dados).hexdigest()}  {nome}\n" for nome, dados in itens.items()))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("destino", type=Path)
    alvo = parser.parse_args().destino
    if alvo.suffix.lower() != ".zip":
        parser.error("use um novo arquivo .zip")
    criar(alvo)
    print(sha256(alvo.read_bytes()).hexdigest())
