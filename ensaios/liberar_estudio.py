"""Entrega reproduzível da candidata. Assinatura do distribuidor é uma etapa separada."""
from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.empacotar_estudio import criar
from apps.desktop.atualizacao import VERSAO


TESTES = """test_laboratorio test_evolution test_operacao test_evolution_pesquisa test_missao_mcp test_estudio test_coordenacao test_memoria_livre test_conector_mcp test_wolf_engine test_acesso test_governanca test_politicas test_protecao_missao test_cotas test_cofre test_biblioteca test_conhecimento test_equipes test_entregas test_servico test_consumo test_empresa test_ferramentas test_modulo test_atualizacao test_pesquisa""".split()


TESTES.extend(["test_promocao", "test_contas", "test_custodia", "test_continuidade", "test_piloto15", "test_triagem15"])
TESTES.extend(["test_despacho", "test_homologacao16", "test_recuperacao16"])
TESTES.extend(["test_implantacao", "test_empresa_ui", "test_contas_ui", "test_diario_ui", "test_recuperacao_ui"])
TESTES.extend(["test_assinaturas", "test_contratos_ia"])


TESTES = ["tests." + nome for nome in TESTES]


def liberar(destino):
    if destino.exists():
        raise FileExistsError("Escolha uma pasta nova.")
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT)
    if git("status", "--porcelain"):
        raise ValueError("A entrega requer fontes versionados e limpos.")
    rev = git("rev-parse", "HEAD").decode().strip()
    fonte = git("archive", "--format=zip", rev)
    with TemporaryDirectory() as d, ZipFile(BytesIO(fonte)) as z:
        copia = Path(d)
        z.extractall(copia)
        py = [sys.executable, "-E", "-s", "-B", "-S"]
        subprocess.run([*py, "-m", "unittest", *TESTES], cwd=copia, check=True, timeout=1200)
        subprocess.run([sys.executable, "-I", "-B", "-S", "scripts/empacotar_estudio.py", "copia.zip"],
                       cwd=copia, check=True, timeout=90)
        criar(copia / "local.zip")
        pacote = (copia / "copia.zip").read_bytes()
        if pacote != (copia / "local.zip").read_bytes():
            raise ValueError("O pacote do Git diverge do checkout.")
    with ZipFile(BytesIO(pacote)) as z:
        if z.testzip():
            raise ValueError("Pacote corrompido.")
        itens = {n: z.read(n) for n in z.namelist()}
    with ZipFile(BytesIO(itens["WOLF-Estudio.pyz"])) as app:
        inventario = {n: sha256(app.read(n)).hexdigest() for n in app.namelist()}
    itens[f"WOLF-Estudio-{VERSAO}.zip"] = pacote
    itens["WOLF-Estudio-fontes.zip"] = fonte
    manifesto = dict(versao=VERSAO, revisao=rev, assinatura="homologação interna, verificar inventario.sig separadamente",
                     testes=TESTES, notas="docs/decisoes/043-estudio-18.md",
                     licencas={"Python": "PSF e avisos agregados", "Git": "GPLv2",
                               "Node": "MIT e avisos de terceiros",
                               "Windows e Edge": "termos Microsoft", "Chrome": "termos Google"},
                     ambiente=dict(python=sys.version.split()[0], bibliotecas_externas_python=[]),
                     requisitos="Windows com DPAPI e Edge ou Chrome. Node opcional para WebAssembly e Git para engenharia.",
                     arquivos=inventario, somas={n: sha256(b).hexdigest() for n,b in itens.items()})
    destino.mkdir()
    for nome, dados in itens.items():
        with (destino / nome).open("xb") as f:
            f.write(dados)
    with (destino / "inventario.json").open("x", encoding="utf8") as f:
        json.dump(manifesto, f, sort_keys=True, indent=2, ensure_ascii=False)
    print("Candidata local conferida", rev, sha256(pacote).hexdigest())


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("destino", type=Path)
    liberar(p.parse_args().destino.absolute())
