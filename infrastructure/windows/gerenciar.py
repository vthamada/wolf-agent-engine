"""Gerencia versões locais por usuário. O histórico nunca entra na árvore de programas."""

from contextlib import closing
from hashlib import sha256
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory, NamedTemporaryFile

FONTE = Path(__file__).absolute().parent
BASE = Path(os.environ["LOCALAPPDATA"])
RAIZ = BASE / "Programs" / "WOLF-Desktop"
DADOS = BASE / "WOLF" / "Desktop"
ABRIR = RAIZ / "WOLF Desktop.cmd"
MENU = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/WOLF Desktop.cmd"
LISTA = "SHA256SUMS.txt"
APP = "WOLF-Estudio.pyz"
MENU_CMD = b'@echo off\r\ncall "%LOCALAPPDATA%\\Programs\\WOLF-Desktop\\WOLF Desktop.cmd"\r\n'
ID = r"[a-f0-9]{64}"
LOGIN = MENU.parent / "Startup/WOLF Rotinas.cmd"


def exigir(ok):
    if not ok:
        raise ValueError("Instalação inconsistente.")


def local(p):
    exigir(p.is_absolute() and ".." not in p.parts and not p.drive.startswith("\\"))
    for item in (p, *p.parents):
        exigir(not item.is_junction() and not item.is_symlink())
    if p.is_file():
        exigir(p.stat().st_nlink == 1)
    return p


def conferir(p, esperado=None):
    itens = {local(i).name for i in local(p).iterdir()}
    dados = (p / LISTA).read_bytes()
    versao = sha256(dados).hexdigest()
    exigir(esperado is None or esperado == versao)
    nomes = {LISTA}
    for linha in dados.decode("ascii").splitlines():
        soma, nome = linha.split("  ")
        exigir(nome in itens and nome not in nomes)
        exigir(sha256((p / nome).read_bytes()).hexdigest() == soma)
        nomes.add(nome)
    exigir(nomes == itens and {"python.exe", "LICENSE.txt", "gerenciar.py", APP} <= nomes)
    return versao


def testar(p):
    subprocess.run([str(p / "python.exe"), "-I", "-B", "-S", str(p / APP), "despacho", "--help"],
                   cwd=p, check=True, timeout=30, capture_output=True)


def comando(atual, anterior):
    exigir(re.fullmatch(ID, atual) and (anterior == "-" or re.fullmatch(ID, anterior)))
    return (f"@rem WOLF1 {atual} {anterior}\r\n@echo off\r\nsetlocal\r\n"
            f'"%~dp0{atual}\\python.exe" -I -B -S "%~dp0{atual}\\gerenciar.py" abrir\r\n'
            "if errorlevel 1 pause\r\n").encode("ascii")


def estado():
    if not local(ABRIR).exists():
        return "-", "-"
    dados = ABRIR.read_bytes()
    _, _, atual, anterior = dados.decode("ascii").splitlines()[0].split()
    exigir(dados == comando(atual, anterior))
    return atual, anterior


def ativar(atual, anterior):
    with NamedTemporaryFile(dir=RAIZ, delete=False) as tmp:
        tmp.write(comando(atual, anterior))
        tmp.flush()
        os.fsync(tmp.fileno())
    try:
        os.replace(tmp.name, ABRIR)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def instalar(atual, anterior):
    nova = conferir(FONTE)
    destino = RAIZ / nova
    if local(destino).exists():
        conferir(destino, nova)
        testar(destino)
    else:
        with TemporaryDirectory(dir=RAIZ) as tmp:
            pasta = Path(tmp)
            for item in FONTE.iterdir():
                (pasta / item.name).write_bytes(item.read_bytes())
            conferir(pasta, nova)
            testar(pasta)
            pasta.rename(destino)
    if atual != nova:
        ativar(nova, atual)
    try:
        local(MENU).parent.mkdir(parents=True, exist_ok=True)
        if not MENU.exists():
            with MENU.open("xb") as f:
                f.write(MENU_CMD)
        exigir(MENU.read_bytes() == MENU_CMD)
        print("Abra WOLF Desktop no menu Iniciar.")
    except (ValueError, OSError):
        print(r"Abra %LOCALAPPDATA%\Programs\WOLF-Desktop\WOLF Desktop.cmd")
    print("Versao ativa", nova[:12])


def comando_login(ativo):
    exigir(re.fullmatch(ID, ativo))
    return (f"@rem WOLF-ROTINAS-049 {ativo}\r\n@echo off\r\nsetlocal\r\n"
            f'set "app=%LOCALAPPDATA%\\Programs\\WOLF-Desktop\\{ativo}"\r\n'
            '"%app%\\python.exe" -I -B -S "%app%\\gerenciar.py" retomar\r\n').encode("ascii")


def desativar_login():
    if local(LOGIN).exists():
        conteudo = LOGIN.read_bytes()
        exigir(conteudo == comando_login(conteudo.decode("ascii").splitlines()[0].split()[-1]))
        LOGIN.unlink()


def ativar_login(ativo):
    exigir(ativo == conferir(FONTE))
    conferir(RAIZ / ativo, ativo)
    local(LOGIN).parent.mkdir(parents=True, exist_ok=True)
    conteudo = comando_login(ativo)
    if not LOGIN.exists():
        with LOGIN.open("xb") as f:
            f.write(conteudo)
    exigir(LOGIN.read_bytes() == conteudo)
    print("Ao entrar no Windows, apenas as rotinas autorizadas poderao continuar.")


def remover(atual):
    exigir(atual != "-")
    pastas = []
    for item in RAIZ.iterdir():
        if item == ABRIR:
            continue
        exigir(re.fullmatch(ID, item.name) and local(item).is_dir() and item != FONTE)
        conferir(item, item.name)
        pastas.append(item)
    if local(MENU).is_file() and MENU.read_bytes() == MENU_CMD:
        MENU.unlink()
    for pasta in sorted(pastas, key=lambda p: p.name == atual):
        for arquivo in pasta.iterdir():
            local(arquivo).unlink()
        pasta.rmdir()
    ABRIR.unlink()
    RAIZ.rmdir()
    print("WOLF removido. Historico e preferencias preservados.")


def executar(acao):
    if acao in ("abrir", "retomar"):
        ativo, _ = estado()
        exigir(FONTE == RAIZ / ativo)
        conferir(FONTE, ativo)
        if acao == "retomar":
            exigir(local(LOGIN).read_bytes() == comando_login(ativo))
            return subprocess.call([sys.executable, "-I", "-B", "-S", str(FONTE / APP),
                                    "rotinas", "iniciar"], cwd=FONTE)
        return subprocess.call([sys.executable, "-I", "-B", "-S", str(FONTE / APP), "--desktop"], cwd=FONTE)
    if acao == "desativar-login":
        desativar_login()
        print("Inicio ao entrar desativado. Para pausar agora, use Rotinas no Desktop.")
        return 0
    exigir(acao in ("instalar", "verificar", "voltar", "remover", "ativar-login"))
    local(RAIZ).mkdir(parents=True, exist_ok=True)
    local(DADOS).mkdir(parents=True, exist_ok=True)
    with (closing(sqlite3.connect(local(DADOS / "WOLF-sessao.sqlite"), timeout=0)) as trava,
          closing(sqlite3.connect(local(DADOS / "WOLF-supervisao-lock.sqlite"), timeout=0)) as supervisor,
          closing(sqlite3.connect(local(DADOS / "WOLF-rotinas-lock.sqlite"), timeout=0)) as rotinas):
        trava.execute("BEGIN EXCLUSIVE")
        supervisor.execute("BEGIN EXCLUSIVE")
        rotinas.execute("BEGIN EXCLUSIVE")
        atual, anterior = estado()
        if acao == "ativar-login":
            ativar_login(atual)
        elif acao == "instalar":
            if atual != conferir(FONTE):
                desativar_login()
            instalar(atual, anterior)
        elif acao == "remover":
            desativar_login()
            remover(atual)
        else:
            alvo = anterior if acao == "voltar" else atual
            exigir(alvo != "-")
            conferir(RAIZ / alvo, alvo)
            testar(RAIZ / alvo)
            if acao == "voltar":
                desativar_login()
                ativar(alvo, atual)
            print("Versao verificada", alvo[:12])
    return 0


if __name__ == "__main__":
    try:
        sys.exit(executar(sys.argv[1]))
    except sqlite3.OperationalError:
        print("Pause as rotinas, feche o WOLF e confira o acesso a pasta de dados.")
        sys.exit(1)
    except Exception:
        print("Confira o ZIP, a instalacao e a disponibilidade da versao. Preserve os dados.")
        sys.exit(1)
