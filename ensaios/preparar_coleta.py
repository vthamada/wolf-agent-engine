"""Cria, verifica e entrega uma demonstração portátil da recuperação da coleta."""

from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import time
from zipfile import ZipFile


INICIAR = r"""@echo off
setlocal DisableDelayedExpansion
python -I -B -S "%~dp0WOLF.pyzw" --janela --pasta "%~dp0dados" --organizacao local --projeto coleta
if errorlevel 1 pause
"""

GUIA = """WOLF · Demonstração de recuperação da coleta

Extraia todo o ZIP em uma pasta nova e abra Abrir coleta.cmd no Windows
com Python 3.12 e Tk. O projeto local / coleta usa dados fictícios.
A pasta guarda seu progresso em claro. O exemplo dispensa contas e rede.

1. Selecione retomada e clique em Coleta. O quinto item, i05, ficou sem
   registro de leitura. São cinco reservas, quatro leituras observadas e
   quatro resultados confirmados. Em Mostrar, escolha Cota pendente.
   A primeira interrupção ocorreu antes da chamada. A segunda ocorreu
   depois de salvar a decisão de reconciliação e antes de liberar a cota.
2. Feche o painel e selecione em-fila. A leitura está autorizada e o
   processamento aguarda a liberação da cota compartilhada.
3. Volte a retomada. Clique em Reconciliar cota. A decisão anterior será
   preservada e a cota ficará livre. O prazo de três segundos já passou.
   Em Coleta, confira a primeira tentativa incerta de i05. Feche o painel.
4. Clique em Processar na missão retomada. Confira a referência i05 em
   Coleta. São duas tentativas para esse item e uma leitura observada.
   O lote inteiro deve ter 11 reservas, dez leituras e dez resultados.
   A conferência e a aprovação do relatório ficam a seu critério.
5. Selecione em-fila e clique em Processar para verificar a liberação.
6. Selecione historico e abra Coleta. Em Mostrar, escolha HTTP 429.
   O quinto item recebeu um HTTP 429 na primeira leitura e foi confirmado
   na segunda tentativa. A aprovação desse relatório foi simulada.

A demonstração começa com duas missões autorizadas pelo roteiro. Se a
validade para aprovar um relatório vencer, use Renovar e confira o
relatório antes de decidir. As missões têm prazo de 365 dias a partir da
preparação. Para repetir, extraia o ZIP original em outra pasta nova.
"""


def _interromper(fase):
    def corte(ponto, item, *_):
        if ponto == fase and item == "i05":
            raise InterruptedError
    return corte


def _preparar():
    from packages.orchestration.fila import Fila

    # O prazo da decisão já venceu na primeira abertura com o relógio real.
    instante = int(time()) - 120
    fila = Fila("dados", "local", "coleta", relogio=lambda: instante)

    def autorizar(nome, prioridade, fonte="nenhuma"):
        s = fila.nova(nome, prioridade=prioridade, fonte=fonte, duracao=365 * 86400)
        return fila.agir(nome, "autorizar", s["pedido"])

    s = autorizar("historico", 3, "transitoria")
    s = fila.processar("historico", s["pedido"])
    assert s["estado"] == "espera" and s["proximo"] == instante + 3
    instante += 3
    s = fila.processar("historico", s["pedido"])
    s = fila.agir("historico", "aprovar", s["pedido"])
    assert s["estado"] == "concluida" and s["leituras"] == 11
    instante += 20
    s = autorizar("retomada", 1)
    autorizar("em-fila", 2)
    for acao, ponto in (("avancar", "before_call"), ("reconciliar_cota", "apos_registro_cota")):
        try:
            fila.agir("retomada", acao, s["pedido"], corte=_interromper(ponto))
        except InterruptedError:
            pass
        else:
            raise AssertionError("Interrupção não observada.")
        s = fila.ver("retomada")
        assert s["acoes"] == ["reconciliar_cota"] and s["leituras"] == 4
        instante += 1
    assert s["proximo"] == instante + 2 < int(time())
    assert fila.cota()["pendentes"] == 1


def _verificar():
    from packages.core import VERSAO
    from packages.orchestration.fila import Fila

    fila = Fila("dados", "local", "coleta")
    assert not fila.identidade()["protegido"]
    assert [m["codigo"] for m in fila.listar()] == ["retomada", "em-fila", "historico"]
    s = fila.ver("retomada")
    h = fila.coleta("historico")
    assert [(t["numero"], t["leitura"]) for t in h["tentativas"] if t["item"] == "i05"] == [
        (1, "rate_limited"), (2, "known")]
    assert fila.ver("historico")["estado"] == "concluida"
    inicio = fila.coleta("retomada")
    assert (inicio["reservas"], inicio["leituras"], inicio["confirmados"], inicio["pendentes"]) == (5, 4, 4, 1)
    t = inicio["tentativas"][-1]
    assert (t["item"], t["leitura"], t["cota"], t["proximo"]) == ("i05", None, "pendente", s["proximo"])
    assert s["proximo"] < s["relogio"] < s["prazo"]
    outra = fila.ver("em-fila")
    assert outra["restricao"] == "concorrencia" and "avancar" not in outra["acoes"]
    for acao in (lambda: fila.processar("em-fila", outra["pedido"]),
                 lambda: fila.processar("retomada", s["pedido"]),
                 lambda: fila.agir("retomada", "reconciliar_cota", outra["pedido"])):
        try:
            acao()
        except PermissionError:
            pass
        else:
            raise AssertionError("Uma ação bloqueada foi aceita.")
    assert fila.cota()["pendentes"] == 1 and fila.ver("em-fila")["leituras"] == 0
    depois = fila.agir("retomada", "reconciliar_cota", s["pedido"])
    assert depois["proximo"] == s["proximo"] and depois["trilha"] == s["trilha"]
    assert fila.cota()["pendentes"] == 0 and "avancar" in fila.ver("em-fila")["acoes"]
    for nome in ("retomada", "em-fila"):
        fim = fila.processar(nome, fila.ver(nome)["pedido"])
        assert fim["estado"] == "aprovacao" and fim["leituras"] == len(fim["resultados"]) == 10
    fim = fila.coleta("retomada")
    assert fim["reservas"] == 11 and fim["incertas"] == 1
    assert fim["tentativas"][:4] == inicio["tentativas"][:4]
    assert [(t["item"], t["numero"]) for t in fim["tentativas"] if t["numero"] > 1] == [("i05", 2)]
    assert [(t["numero"], t["leitura"], t["resultado"]) for t in fim["tentativas"] if t["item"] == "i05"] == [
        (1, None, None), (2, "known", "known")]
    print(f"WOLF {VERSAO} | 3 missoes | 3 recusas | 1 reconciliacao | 11 reservas e 10 leituras na retomada")


def _pacote(base, *, atalho="Abrir coleta.cmd"):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import incluir

    h = "[a-f0-9]{64}"
    controle = rf"(?:controle\.v1|controle\.runner\.sqlite|indice\.sqlite|cotas-{h}\.sqlite)"
    missao = rf"{h}/{h}/(?:missao\.sqlite|(?:fila|missao\.sqlite)\.runner\.sqlite)"
    interno = re.compile(rf"dados/projeto-{h}/(?:{controle}|{missao})")
    principais = {atalho, "LEIA-ME.txt", "WOLF.pyzw"}
    memoria = BytesIO()
    with ZipFile(memoria, "w") as pacote:
        for arquivo in sorted(base.rglob("*")):
            if arquivo.is_symlink() or arquivo.is_junction() or not arquivo.resolve().is_relative_to(base):
                raise ValueError("Redirecionamento na amostra.")
            if arquivo.is_dir():
                continue
            nome = arquivo.relative_to(base).as_posix()
            if (not arquivo.is_file() or arquivo.stat().st_nlink != 1
                    or nome not in principais and not interno.fullmatch(nome)):
                raise ValueError("Arquivo inesperado na amostra.")
            incluir(pacote, nome, arquivo.read_bytes())
        if len(pacote.namelist()) != 15 or not principais.issubset(pacote.namelist()):
            raise ValueError("Amostra incompleta.")
    return memoria.getvalue()


def gerar(destino):
    if not __debug__:
        raise RuntimeError("Ative as verificações do Python.")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import ROOT, aplicativo

    if (destino.suffix.lower() != ".zip" or PureWindowsPath(destino).drive.startswith("\\\\")
            or any(p.is_symlink() or p.is_junction() for p in (destino, *destino.absolute().parents))
            or destino.resolve().is_relative_to(ROOT)):
        raise ValueError("Escolha um arquivo ZIP novo fora do repositório.")
    destino = destino.resolve()
    if destino.exists():
        raise FileExistsError()
    with TemporaryDirectory(prefix="wolf-coleta-") as tmp:
        pasta = Path(tmp)
        base = pasta / "amostra"
        base.mkdir(mode=0o700)
        programa = aplicativo()
        (base / "WOLF.pyzw").write_bytes(programa)
        (base / "Abrir coleta.cmd").write_text(INICIAR, encoding="ascii", newline="\r\n")
        (base / "LEIA-ME.txt").write_text(GUIA, encoding="utf8")
        shutil.copyfile(__file__, pasta / "controle.py")
        env = dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TMP", "TEMP", "TMPDIR"), tmp)
        if os.name == "nt":
            env["SystemRoot"] = os.environ["SystemRoot"]

        def executar(raiz, funcao):
            comando = ("import pathlib,runpy,sys;sys.path.insert(0,str(pathlib.Path('WOLF.pyzw').resolve()));"
                       "runpy.run_path('../controle.py')[sys.argv[1]]()")
            r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", comando, funcao], cwd=raiz,
                               env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=240, check=True)
            return r.stdout.decode("ascii").strip()

        executar(base, "_preparar")
        dados = _pacote(base)
        copia = pasta / "copia"
        with ZipFile(BytesIO(dados)) as zipado:
            if zipado.testzip() is not None:
                raise ValueError("ZIP inválido.")
            for nome in zipado.namelist():
                alvo = copia / nome
                if not alvo.resolve().is_relative_to(copia):
                    raise ValueError("Destino da cópia inválido.")
                alvo.parent.mkdir(parents=True, exist_ok=True)
                with alvo.open("xb") as f:
                    f.write(zipado.read(nome))
        prova = executar(copia, "_verificar")
    with destino.open("xb") as f:
        f.write(dados)
    print(prova)
    print("WOLF.pyzw", sha256(programa).hexdigest())
    print("ZIP", sha256(dados).hexdigest())


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("destino", type=Path)
    try:
        gerar(parser.parse_args().destino)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
        parser.error("Criação recusada ou prova incompleta. Use um novo ZIP local fora do repositório.")
