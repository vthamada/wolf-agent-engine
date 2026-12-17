"""Prepara um projeto de treino do WOLF em uma nova pasta local, fora do checkout."""

from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path, PureWindowsPath
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile


INICIAR = """@echo off
python -I -B -S "%~dp0WOLF.pyzw" --janela --pasta "%~dp0dados" --organizacao local --projeto demonstracao
if errorlevel 1 pause
"""
GUIA = """WOLF · Demonstração local com dados fictícios

Abra Abrir demonstracao.cmd. Requer Python 3.12 com Tk.
Em Revisões, selecione a rodada 1 já aprovada e clique em Avaliar métodos.
Compare a ordem original, a gravada e as 36 combinações. Clique em Voltar.
Clique em Revisões, selecione a rodada 2 e clique em Abrir rodada.
Em Consultas, confira o pedido pendente para o SKU-006.
Em Tentativas, selecione a confirmação de Integridade e confira a reserva e o recibo.
Clique em Processar. A resposta deve indicar queda de 8 para 2.
Em Triagem, compare as sugestões locais de Bayes e dos três vizinhos mais próximos.
Em Conferência, marque cada achado como Alta ou Normal, conforme o seu julgamento.
Confira os cinco achados e as outras mudanças antes de decidir.
Em Revisões e Consumo, compare os dois executores e os desfechos.

A preparação simulou as aprovações dos três relatórios e da rodada 1.
O projeto de treino é aberto e isolado da pasta padrão da central.
Esta pasta guarda seu progresso em claro. Use somente dados sintéticos.
"""


def _preparar():
    sys.path.insert(0, str(Path("WOLF.pyzw").resolve()))
    from packages.core import VERSAO
    from packages.orchestration.fila import Fila

    def abrir():
        return Fila("dados", "local", "demonstracao")

    f = abrir()
    par = ("exemplo", "revisao")
    for nome in ("base", *par):
        s = f.nova(nome, arquivo=Path("catalogo-" + nome + ".csv"))
        s = f.agir(nome, "autorizar", s["pedido"])
        s = f.processar(nome, s["pedido"])
        s = f.agir(nome, "aprovar", s["pedido"])
        assert s["estado"] == "concluida" and s["leituras"] == 10
    perfis = {
        "integridade": dict(provedor="acp", modelo="cobertura", alternativa="local", timeout=30,
                            triagem="bayes:padrao"),
        "variacao": dict(provedor="processo", modelo="robusto", alternativa="local", timeout=30,
                         triagem="vizinhos:k3"),
    }
    f.configurar_time("dupla", perfis, 3)
    s = f.analise(*par, "criar", equipe="dupla", versao=1)
    s = f.analise(*par, "processar", pedido=s["pedido"])
    assert s["estado"] == "revisao" and len(s["achados"]) == 4
    assert [t["estado_triagem"] for t in s["tentativas"]] == ["confirmada", "confirmada"]
    # Classificação de demonstração definida por ID, sem consultar as sugestões dos modelos.
    s = f.analise(*par, "marcar-alta", itens=["SKU-003", "SKU-005", "SKU-009"], pedido=s["pedido"])
    s = f.analise(*par, "marcar-normal", item="SKU-007", pedido=s["pedido"])
    s = f.analise(*par, "aprovar", pedido=s["pedido"])
    resultado = f.avaliar_triagem(*par, 1, limite=2)
    assert resultado["altas_humanas"] == 3 and len(resultado["combinacoes"]) == 36
    s = f.analise(*par, "reiniciar", pedido=s["pedido"], equipe="dupla", versao=1, base="base")
    s = f.analise(*par, "passo", pedido=s["pedido"])
    assert s == abrir().analise(*par)
    assert (s["rodada"], s["estado"], s["saldo"]) == (2, "pronta", 2)
    tentativa, = s["tentativas"]
    recibo = abrir().conferir_tentativa(*par, 2, tentativa["recibo"])
    assert recibo["modelo_ia"] == "bayes:padrao" and recibo["estado_triagem"] == "confirmada"
    assert (recibo["tipo"], recibo["executor"], recibo["desfecho"]) == ("recibo", "wolf-acp", "confirmada")
    assert s["consultas"] == [dict(item="SKU-006", estado="pendente", origem="missing",
                                    qualidade_base="known", valor_base=8, depois=2, motivo=None)]
    assert [r["rodada"] for r in abrir().revisoes()] == [2, 1]
    print(f"WOLF {VERSAO} | 30 itens | rodada 1 aprovada em simulacao | rodada 2 com 1 pedido pendente")


def _verificar_janela(destino, pasta, ambiente):
    """Usa o programa distribuído em uma cópia. Deixa a consulta original pendente."""
    def resumos():
        return {p.relative_to(destino): sha256(p.read_bytes()).digest()
                for p in destino.rglob("*") if p.is_file()}

    antes = resumos()
    shutil.copytree(destino / "dados", pasta / "dados")
    shutil.copyfile(destino / "WOLF.pyzw", pasta / "WOLF.pyzw")
    roteiro = pasta / "scripts" / "verificar_consultas.py"
    roteiro.parent.mkdir()
    shutil.copyfile(Path(__file__).with_name(roteiro.name), roteiro)
    programa = """import runpy, sys
from pathlib import Path
sys.path.insert(0, str(Path('WOLF.pyzw').resolve()))
verificar = runpy.run_path('scripts/verificar_consultas.py')['verificar']
verificar(Path('dados'), demonstracao=True)
"""
    r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", programa], cwd=pasta, env=ambiente,
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=180)
    if r.returncode or resumos() != antes:
        raise RuntimeError("Falha na verificação da demonstração.")
    print("Tk OK | 5 achados | saldo 1 | 0 reenvios | original preservado")


def gerar(destino, *, verificar_janela=False):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import ROOT, criar

    if (PureWindowsPath(destino).drive.startswith("\\\\") or destino.resolve().is_relative_to(ROOT)
            or any(p.is_symlink() or p.is_junction() for p in (destino, *destino.absolute().parents))):
        raise ValueError("Escolha uma nova pasta local fora do repositório.")
    destino = destino.resolve()
    destino.mkdir(mode=0o700)
    with TemporaryDirectory() as tmp:
        pasta = Path(tmp)
        kit = pasta / "kit.zip"
        criar(kit)
        with ZipFile(BytesIO(kit.read_bytes())) as pacote:
            for nome in ("WOLF.pyzw", "catalogo-base.csv", "catalogo-exemplo.csv", "catalogo-revisao.csv"):
                with (destino / nome).open("xb") as arq:
                    arq.write(pacote.read(nome))
        (pasta / "ensaio.py").write_bytes(Path(__file__).read_bytes())
        env = {k: tmp for k in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR")}
        if os.name == "nt":
            env["SystemRoot"] = os.environ["SystemRoot"]
        programa = "import runpy,sys; runpy.run_path(sys.argv[1])['_preparar']()"
        r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", programa, str(pasta / "ensaio.py")],
                           cwd=destino, env=env, capture_output=True, stdin=subprocess.DEVNULL, timeout=180)
        if r.returncode:
            raise RuntimeError("Falha na preparação do projeto de treino.")
        print(r.stdout.decode("ascii").strip())
        if verificar_janela:
            _verificar_janela(destino, pasta, env)
    with (destino / "LEIA-ME.txt").open("x", encoding="utf-8") as arq:
        arq.write(GUIA)
    with (destino / "Abrir demonstracao.cmd").open("x", encoding="ascii", newline="\r\n") as arq:
        arq.write(INICIAR)
    print("WOLF.pyzw", sha256((destino / "WOLF.pyzw").read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("destino", type=Path)
    parser.add_argument("--verificar-janela", action="store_true",
                        help="testa a retomada em uma cópia descartável com Tk oculto")
    args = parser.parse_args()
    try:
        gerar(args.destino, verificar_janela=args.verificar_janela)
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError):
        parser.error("A demonstração exige uma pasta nova fora do repositório e os arquivos originais do projeto.")
