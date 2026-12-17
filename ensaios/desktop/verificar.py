"""Exercita os pacotes locais de duas revisões sem tocar no perfil da instalação."""

from argparse import ArgumentParser
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]


def exigir(ok):
    if not ok:
        raise RuntimeError("Verificação do ciclo de instalação falhou.")


def verificar(antigo, novo):
    with TemporaryDirectory(dir=ROOT / ".private") as tmp:
        base = Path(tmp)
        perfil = base / "Perfil local"
        menu = base / "Perfil movel"
        env = dict(os.environ, LOCALAPPDATA=str(perfil), APPDATA=str(menu))
        raiz = perfil / "Programs/WOLF-Desktop"
        dados = perfil / "WOLF/Desktop/WOLF-sessao.sqlite"
        atalho = menu / "Microsoft/Windows/Start Menu/Programs/WOLF Desktop.cmd"
        a, b = base / "Primeira", base / "Segunda"
        for pacote, alvo in ((antigo, a), (novo, b)):
            with ZipFile(pacote) as arquivo:
                arquivo.extractall(alvo)

        def executar(pasta, acao, sucesso=True):
            programa = pasta / "programa"
            r = subprocess.run([str(programa / "python.exe"), "-I", "-B", "-S",
                                str(programa / "gerenciar.py"), acao], env=env, cwd=programa,
                               timeout=55, capture_output=True)
            if (r.returncode == 0) != sucesso:
                raise RuntimeError("Falha na operação " + acao)

        def atual():
            return (raiz / "WOLF Desktop.cmd").read_text().splitlines()[0].split()[2]

        executar(a, "instalar")
        exigir(atalho.is_file() and dados.is_file())
        inicial = atual()
        executar(a, "verificar")
        executar(a, "voltar", False)
        with closing(sqlite3.connect(dados)) as db:
            db.execute("BEGIN EXCLUSIVE")
            executar(b, "instalar", False)
            exigir(atual() == inicial)
        executar(b, "instalar")
        exigir(atual() != inicial)
        executar(b, "instalar")
        login = atalho.parent / "Startup/WOLF Rotinas.cmd"
        exigir(not login.exists())
        executar(b, "ativar-login")
        exigir(login.is_file())
        executar(b, "desativar-login")
        exigir(not login.exists())
        executar(b, "ativar-login")
        for trava in ("WOLF-rotinas-lock.sqlite", "WOLF-supervisao-lock.sqlite"):
            with closing(sqlite3.connect(dados.with_name(trava))) as db:
                db.execute("BEGIN EXCLUSIVE")
                executar(b, "voltar", False)
                exigir(login.exists())
        instalado = raiz / atual()
        def rodar(*args):
            return subprocess.run([str(instalado / "python.exe"), "-I", "-B", "-S", *args],
                env=env, cwd=instalado, timeout=40, capture_output=True, check=True)
        rodar("-c", """import sys
sys.path.insert(0, 'WOLF-Estudio.pyz')
from packages.computer.aplicativo051 import Aplicativo
from packages.browser.sessao051 import Sessoes
from packages.computer.ambientes051 import Ambientes
from packages.browser.roteiro052 import _preparar
from packages.computer.controle052 import Controle
from tempfile import TemporaryDirectory
from pathlib import Path
with TemporaryDirectory() as d:
    _preparar(Path(d))
    assert (Path(d)/"package"/"NOTICE").is_file()
leitor = Controle(_oculto=True)
try:
    perfil = "a"*32
    p = leitor.executar(dict(acao="abrir", texto="Leitura", confirmar=True), perfil)
    p = leitor.executar(dict(acao="ampliar", confirmar=True, sessao=p["sessao"], versao=p["versao"]), perfil)
    assert p["zoom"] == 125
finally:
    leitor.fechar()
a = Aplicativo(_oculto=True)
try:
    p = a.executar(dict(acao="abrir", confirmar=True))
    p = a.executar(dict(acao="preparar", sessao=p["sessao"], versao=p["versao"],
                        operacao="escrever", trecho="Pacote"))
    p = a.executar(dict(acao="confirmar", sessao=p["sessao"], versao=p["versao"], confirmar=True))
    assert p["texto"] == "Pacote"
finally:
    a.fechar()
""")
        rodar("gerenciar.py", "retomar")
        exigir(not dados.with_name("rotinas-049.sqlite").exists())
        # Executa o .pyz instalado com o Python incorporado e a DPAPI do perfil descartável.
        rodar("-c", """import sys
sys.path.insert(0, 'WOLF-Estudio.pyz')
from packages.orchestration.rotinas import Rotinas
from uuid import uuid4
from unittest.mock import patch
s = Rotinas()
with patch.object(s, 'iniciar'):
    s.executar(dict(acao='criar', nome='Leitura', agente='Estudos', tipo='lembrete',
        id=str(uuid4()), alvo='', termo='', atraso=0, intervalo=0, limite=1, confirmar=True))
""")
        rodar("gerenciar.py", "retomar")
        rodar("-c", """import sys, time
sys.path.insert(0, 'WOLF-Estudio.pyz')
from packages.orchestration.rotinas import Rotinas
s = Rotinas()
for i in range(80):
    p = s.executar({'acao':'painel'})
    if len(p['avisos']) == 1 and not p['executor'] and not p.get('supervisor'):
        break
    time.sleep(.2)
else:
    raise RuntimeError('Falha de retomada')
""")
        # Exercita o emissor externo através do mesmo CLI disponível no pacote.
        import json
        from uuid import uuid4
        chave, evento = str(uuid4()), str(uuid4())
        rodar("-c", """import sys
sys.path.insert(0, 'WOLF-Estudio.pyz')
from packages.orchestration.rotinas import Rotinas
s = Rotinas()
s.executar(dict(acao='criar', nome='Avisar', agente='Estudos', tipo='lembrete',
    id=sys.argv[1], alvo='', termo='', atraso=0, intervalo=0, limite=1, confirmar=True, por_evento=True))
s.trabalhar()
assert len(s.executar(dict(acao='painel'))['avisos']) == 1
""", chave)
        for repetido in (False, True):
            resposta = rodar("WOLF-Estudio.pyz", "rotinas", "evento", chave, evento)
            exigir(json.loads(resposta.stdout) == dict(aceito=True, repetido=repetido))
        rodar("-c", """import sys, time
sys.path.insert(0, 'WOLF-Estudio.pyz')
from packages.orchestration.rotinas import Rotinas
s = Rotinas()
for i in range(80):
    p = s.executar({'acao':'painel'})
    if len(p['avisos']) == 2 and not p['executor'] and not p['supervisor']:
        break
    time.sleep(.2)
else:
    raise RuntimeError('Falha no evento')
""")
        executar(b, "voltar")
        exigir(not login.exists())
        print("Inicialização optativa, recibo único no pacote e bloqueio durante execução conferidos.")
        exigir(atual() == inicial)
        executar(a, "verificar")
        executar(b, "remover")
        exigir(not raiz.exists() and not atalho.exists() and dados.is_file())
        print("Instalação, integridade, exclusão mútua, atualização, reinstalação, reversão e remoção conferidas.")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("anterior", type=Path)
    parser.add_argument("atual", type=Path)
    args = parser.parse_args()
    verificar(args.anterior, args.atual)
