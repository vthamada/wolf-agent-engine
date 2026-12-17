"""Prepara dois exemplos revistos e uma missão a retomar em uma pasta nova."""

from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path, PureWindowsPath
import re
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile


INICIAR = r"""@echo off
python -I -B -S "%~dp0WOLF.pyzw" --janela --pasta "%~dp0dados" --organizacao local --projeto treino
if errorlevel 1 pause
"""
GUIA = """WOLF · Treino de prioridades com dois especialistas

Abra Abrir treino.cmd no Windows com Python 3.12 e Tk. Entre em Revisões.
Os três grupos de relatórios abaixo são fictícios e usam identificadores diferentes.
A pasta guarda o seu progresso em claro. Esta demonstração não usa contas ou rede.

1. O par origem-anterior e origem-atual forneceu o treino 1. A supervisão simulada
   conferiu 42 achados. Em Equipes, confira a equipe expansao e a amostra escolhida.
2. Selecione prova-a-anterior e prova-a-atual em Revisões. Use Avaliar métodos.
   A linha Gravada usou o treino 1 nos dois especialistas. As 36 combinações
   usam exemplos padrão. Compare os erros e quantos achados de alta prioridade
   aparecem entre os dez primeiros. A precisão só vale para este exemplo.
3. Selecione prova-b-anterior e prova-b-atual. Abra a rodada e veja em Tentativas
   o recibo de Integridade. Use Processar para concluir a parte de Variação.
   Nessa equipe, Integridade usa Bayes e Variação usa três vizinhos.
4. Em Conferência, decida se cada achado merece prioridade alta ou normal.
   A prioridade simulada de expansão destaca novos IDs, inclusive sem valor,
   e aumentos de pelo menos 80% com destino positivo, incluindo a passagem de
   zero ou negativo para positivo. O exemplo não define uma política comercial.
   Reveja as respostas com base histórica e marque todos os achados antes de aprovar.
   Se o prazo de decisão vencer, renove e confira a revisão antes de decidir.
5. Depois de aprovar, compare o resultado em Avaliar métodos. Não use o mesmo
   relatório para treinar e testar. Publicar outra equipe não altera as rodadas antigas.

A criação dos relatórios, as aprovações de origem e prova-a e as escolhas do
supervisor nesses dois pares foram simuladas. A decisão sobre prova-b está em aberto.
"""


def preparar(pasta):
    # A prova usa o programa empacotado e um controlador descartável, sem importar o checkout.
    sys.path.insert(0, str((pasta / "WOLF.pyzw").resolve()))
    from packages.core import VERSAO
    from packages.orchestration.fila import Fila
    from wolf_engine import LocalConnector
    from unittest.mock import patch

    roteiro = runpy.run_path(str(Path(__file__).with_name("avaliar_treino.py")))
    lotes = [roteiro["catalogo"](*definicao) for definicao in roteiro["LOTES"]]
    origem, prova, aberta = lotes

    def abrir():
        return Fila(pasta / "dados", "local", "treino")

    fila = abrir()
    for entradas, _, _ in lotes:
        roteiro["importar"](fila, pasta, entradas)
    with patch.object(LocalConnector, "call", side_effect=AssertionError):
        info = roteiro["formar"](fila, origem)
        assert info["treino"] == 1
        entradas, esperados, gabaritos = prova
        _, *par = entradas
        config = roteiro["perfis"](("bayes:padrao", "bayes:padrao"), (1, 1))
        s = roteiro["processar"](fila, entradas, "expansao", 1, config, esperados)
        altas = gabaritos["expansao"]
        for acao, itens in (("marcar-alta", altas), ("marcar-normal", esperados.keys() - altas)):
            s = fila.analise(*par, acao, pedido=s["pedido"], itens=sorted(itens))
        s = fila.analise(*par, "aprovar", pedido=s["pedido"])
        medicao = abrir().avaliar_triagem(*par, 1)
        assert medicao["registrada"]["treinos"] == {"integridade": 1, "variacao": 1}
        assert len(medicao["combinacoes"]) == 36 and medicao["total"] == 42
        base, *par = aberta[0]
        config = roteiro["perfis"](("bayes:padrao", "vizinhos:k3"), (1, 1))
        fila.configurar_time("mista", config, 3)
        s = fila.analise(*par, "criar", equipe="mista", versao=1, base=base)
        s = fila.analise(*par, "passo", pedido=s["pedido"])
        t, = s["tentativas"]
        assert t["resumo_treino"] == info["resumo"] and s == abrir().analise(*par)
        assert s["estado"] == "pronta" and s["saldo"] == 2
        # Aferir a retomada em uma cópia preservando o trabalho pendente que será entregue.
        with TemporaryDirectory() as temporaria:
            destino = Path(temporaria) / "dados"
            shutil.copytree(pasta / "dados", destino)
            outra = Fila(destino, "local", "treino")
            fim = outra.analise(*par, "processar", pedido=s["pedido"])
            assert fim["estado"] == "revisao" and fim["tentativas"][0] == t
            assert len(fim["achados"]) == 42 and fim["saldo"] == 1 and fim["leituras"] == 0
            assert all(a["estado_triagem"] == "confirmada" for a in fim["tentativas"])
        assert s == abrir().analise(*par)
    print(f"WOLF {VERSAO} | 9 relatorios | 1 treino | 2 revisoes aprovadas | 1 pendente | 42 achados na copia")


def _compactar(base, destino):
    """Só recebe a pasta sintética que o próprio gerador acabou de produzir."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import incluir

    h = "[a-f0-9]{64}"
    controle = rf"(?:controle\.v1|controle\.runner\.sqlite|indice\.sqlite|turno-{h}\.runner\.sqlite)"
    missao = rf"{h}/{h}/(?:missao\.sqlite|(?:fila|missao\.sqlite)\.runner\.sqlite)"
    interno = re.compile(rf"dados/projeto-{h}/(?:{controle}|{missao})")
    exemplos = {f"{grupo}-{fase}.csv" for grupo in ("origem", "prova-a", "prova-b")
                for fase in ("base", "anterior", "atual")}
    esperados = exemplos | {"Abrir treino.cmd", "LEIA-ME.txt", "WOLF.pyzw"}
    memoria = BytesIO()
    with ZipFile(memoria, "w") as pacote:
        for arq in sorted(base.rglob("*")):
            if arq.is_symlink() or arq.is_junction() or not arq.resolve().is_relative_to(base):
                raise ValueError("Redirecionamento na demonstração.")
            if arq.is_dir():
                continue
            nome = arq.relative_to(base).as_posix()
            if (not arq.is_file() or arq.stat().st_nlink != 1
                    or (nome not in esperados and not interno.fullmatch(nome))):
                raise ValueError("Arquivo inesperado na demonstração.")
            incluir(pacote, nome, arq.read_bytes())
        if len(pacote.namelist()) != 45 or not esperados.issubset(pacote.namelist()):
            raise ValueError("Demonstração incompleta.")
    with destino.open("xb") as arquivo:
        arquivo.write(memoria.getvalue())
    print("ZIP", sha256(memoria.getvalue()).hexdigest())


def gerar(destino, *, compactar=False):
    if not __debug__:
        raise RuntimeError("Ative as verificações do Python.")
    if compactar and destino.suffix.lower() != ".zip":
        raise ValueError("Escolha um novo arquivo ZIP.")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import ROOT, aplicativo

    if (PureWindowsPath(destino).drive.startswith("\\\\") or destino.resolve().is_relative_to(ROOT)
            or any(p.is_symlink() or p.is_junction() for p in (destino, *destino.absolute().parents))):
        raise ValueError("Escolha uma pasta local nova fora do repositório.")
    destino = destino.resolve()
    if destino.exists():
        raise FileExistsError()
    with TemporaryDirectory(dir=destino.parent) as tmp:
        pasta = Path(tmp)
        base = pasta / "amostra"
        base.mkdir(mode=0o700)
        programa = aplicativo()
        (base / "WOLF.pyzw").write_bytes(programa)
        for nome in ("preparar_treino.py", "avaliar_treino.py"):
            shutil.copyfile(Path(__file__).with_name(nome), pasta / nome)
        env = {k: tmp for k in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TMP", "TEMP", "TMPDIR")}
        if os.name == "nt":
            env["SystemRoot"] = os.environ["SystemRoot"]
        comando = "import runpy,pathlib;runpy.run_path('preparar_treino.py')['preparar'](pathlib.Path('amostra'))"
        r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", comando], env=env, cwd=tmp,
                           timeout=240, capture_output=True, stdin=subprocess.DEVNULL, check=True)
        (base / "Abrir treino.cmd").write_text(INICIAR, encoding="ascii", newline="\r\n")
        (base / "LEIA-ME.txt").write_text(GUIA, encoding="utf8")
        if destino.exists():
            raise FileExistsError()
        if compactar:
            _compactar(base, destino)
        else:
            base.rename(destino)
        print(r.stdout.decode("ascii").strip())
        print("WOLF.pyzw", sha256(programa).hexdigest())


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("destino", type=Path)
    parser.add_argument("--zip", action="store_true", help="gera um ZIP portátil com a demonstração nova")
    try:
        args = parser.parse_args()
        gerar(args.destino, compactar=args.zip)
    except (OSError, ValueError, subprocess.SubprocessError):
        parser.error("Use um destino novo fora do repositório. Com --zip, informe um nome terminado em .zip.")
