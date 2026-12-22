"""Monta o Estúdio local sem contas nem estado de execução."""

from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.empacotar import ROOT, MODULOS, aplicativo, com_pacotes, incluir

ESTUDIO = com_pacotes(("packages/computer/desktop053.py", "packages/computer/maquina053.py", "packages/computer/convidado053.py",
           "packages/evolution/pesquisa053.py", "packages/computer/controle052.py", "packages/computer/estacao052.py", "packages/browser/roteiro052.py",
           "packages/platforms/windows.py",
           "packages/browser/roteiro052.cjs", "packages/platforms/linux051.py", "estudio.py", "apps/studio/web/index.html", "apps/studio/web/estilo.css", "apps/studio/web/app.js", "apps/studio/web/serra.svg",
           "integrations/mcp/missao_mcp.py",
           "packages/memory/conhecimento.py", "packages/evolution/laboratorio.py", "packages/evolution/evolution.py",
           "packages/enterprise/operacao.py", "extensions/local/estoque.py",
           "packages/orchestration/servico.py", "packages/memory/continuidade_desktop.py", "wolf_servico.py", "packages/memory/biblioteca.py",
           "packages/enterprise/empresa.py", "packages/orchestration/entregas.py", "packages/agents/equipes.py", "integrations/olist/conferencia_estoque.py",
           "packages/providers/consumo.py", "packages/agents/ferramentas.py", "apps/desktop/atualizacao.py",
           "packages/evolution/modulo.py", "packages/evolution/pesquisa.py", "packages/evolution/evolution_pesquisa.py",
           "packages/evolution/engenharia.py", "packages/providers/contas.py", "packages/security/custodia.py",
           "packages/security/estacao.py",
           "packages/security/governanca.py", "packages/enterprise/implantacao.py", "apps/studio/web/operacao.js",
           "apps/studio/empresa_ui.py", "apps/studio/contas_ui.py", "apps/studio/diario_ui.py",
           "apps/studio/recuperacao_ui.py", "apps/studio/web/empresa.js", "apps/studio/web/empresa.css",
           "apps/studio/web/aprovacoes.js", "apps/studio/web/contas.js", "apps/studio/web/homologacao.js", "apps/studio/web/recuperacao.js",
           "packages/memory/recuperacao.py", "packages/enterprise/homologacao.py", "packages/orchestration/despacho.py",
           "packages/providers/recibos.py", "packages/providers/transporte.py",
           "integrations/olist/conferir_avaliacao.py", "integrations/olist/triagem_olist.py",
           "apps/studio/web/laboratorio.js", "apps/studio/web/laboratorio.css", "extensions/local/ajuste.py",
           "integrations/mcp/conector.py", "integrations/mcp/servidor.py",
           "apps/studio/web/grupos.js", "apps/studio/web/grupos.css", "packages/agents/catalogo_grupos.py",
           "apps/studio/web/conversas.js", "apps/studio/web/conversas.css", "packages/agents/mensagens_grupo.py",
           "apps/studio/web/navegacao050.js", "apps/studio/web/navegacao050.css", "packages/browser/navegacao050.py",
           "packages/computer/computador051.py", "packages/computer/aplicativo051.py", "packages/browser/sessao051.py",
           "packages/computer/ambientes051.py", "apps/studio/web/computador051.js", "apps/studio/web/computador051.css",
           "packages/browser/supervisao050.py", "packages/browser/vinculos050.py",
           "apps/studio/web/rotinas.js", "apps/studio/web/rotinas.css", "packages/orchestration/rotinas.py",
           "packages/browser/navegador049.py", "packages/browser/revisao049.py",
           "apps/studio/web/livre.js", "apps/studio/web/livre.css", "packages/agents/livre.py", "packages/providers/assinaturas.py",
           "packages/providers/config_modelos.py", "packages/providers/modelos_http.py",
           "packages/providers/claude.py", "packages/providers/antigravity.py", "packages/agents/coordenacao.py",
           "packages/memory/memoria_livre.py", "packages/security/protecao_local.py", "packages/orchestration/turno.py",
           "apps/studio/web/wolf-minimalista-horizontal.png", "apps/studio/web/wolf.png",
           "packages/providers/ia.py", "packages/providers/contratos_ia.py", "packages/providers/dupla_ia.py", "apps/studio/mesa_ui.py", "packages/orchestration/piloto.py"), MODULOS)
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
