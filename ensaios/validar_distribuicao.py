"""Reconstrução limpa e atualização de um catálogo fictício do Estúdio 12 no mesmo perfil."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
ANTERIOR = "2e466d5d22f206753df3bae99cdf7e9348fd4e6fd88b5c9cfb68deab460562b1"

# As duas versões rodam em processos distintos. O programa antigo é conferido antes do uso.
_PROVA = """
from pathlib import Path
import sys
from unittest.mock import patch
sys.path.insert(0, sys.argv[1])
from estudio import preparar
from zipfile import ZipFile
with ZipFile(sys.argv[1]) as arquivo:
    legado = "wolf_local/__init__.py" in arquivo.namelist()
if legado:
    from wolf_local import turno, assinaturas
else:
    from packages.orchestration import turno
    from packages.providers import assinaturas
def negar(evento, args):
    if evento in ('subprocess.Popen','socket.connect'):
        raise AssertionError
sys.addaudithook(negar)
patch.object(assinaturas, '_cliente', side_effect=AssertionError).start()
patch.object(assinaturas, 'modelos_chatgpt', return_value=['gpt-a']).start()
cliente = patch.object(assinaturas, 'responder_chatgpt', return_value=('RespostaFicticia',0,7,1)).start()
turno._enviar = turno.processar
pasta = Path(sys.argv[2])
mesa = preparar(pasta)
criar = sys.argv[3] == 'criar'
catalogo = mesa.executar(dict(acao='equipe_livre',versao=0) if criar else dict(acao='catalogo'))
a = catalogo['grupos'][0]['membros'][0]
if criar:
    mesa.livre.executar(dict(acao='livre',canal='direto',id=a,versao=catalogo['versao'],
         destino=a,texto='PerguntaFicticia',maximo=1,teto=20,autorizo=True,
         perfis={a:dict(modelo='gpt-a',teto=12,confirmado=True,provedor='codex')}))
h = mesa.livre.executar(dict(acao='historico_livre',canal='direto',id=a))
assert len(h['trocas']) == 1 and h['trocas'][0]['pergunta']=='PerguntaFicticia'
assert mesa.executar(dict(acao='catalogo'))['uso']['tentativas']==1
assert cliente.call_count == int(criar)
if not criar:
    if legado:
        from wolf_local.laboratorio import executar
    else:
        from packages.evolution.laboratorio import executar
    def chamar(area, **pedido):
        return executar(mesa,dict(area=area,pedido=pedido))
    if sys.argv[3]=='atualizar':
        assert chamar('evolution',acao='estado')['nivel']==0
        chamar('memoria',acao='registrar',texto='NotaDeTeste',fonte='Teste',tipo='individual',dias=1)
        chamar('fila',acao='criar',evento='livros-teste',grupo='alpha',prioridade=5)
    assert chamar('memoria',acao='estado')['itens'][0]['texto']=='NotaDeTeste'
    assert len(chamar('fila',acao='estado')['missoes'])==1
for f in pasta.rglob('*'):
    if f.is_file():
        dados=f.read_bytes()
        assert all(x not in dados for x in (b'PerguntaFicticia',b'RespostaFicticia',b'NotaDeTeste'))
"""


def validar(anterior=None):
    sys.path.insert(0, str(ROOT))
    from scripts.empacotar import MODULOS
    from scripts.empacotar_estudio import ESTUDIO, criar
    with TemporaryDirectory() as temp:
        pasta = Path(temp)
        limpo = pasta / "fontes"
        for nome in (*MODULOS, *ESTUDIO, "LICENSE", "NOTICE", "MARCA.md", "TERCEIROS.md", "scripts/empacotar.py", "scripts/empacotar_estudio.py", "docs/guia-estudio.md"):
            (limpo / nome).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / nome, limpo / nome)
        base = pasta / "base.zip"
        criar(base)
        programa = [sys.executable, "-I", "-B", "-S"]
        novo = pasta / "novo.zip"
        subprocess.run([*programa, "scripts/empacotar_estudio.py", novo], cwd=limpo, check=True, timeout=60)
        if base.read_bytes() != novo.read_bytes():
            raise ValueError("A reconstrução divergiu.")
        with ZipFile(novo) as pacote:
            if pacote.testzip() or set(pacote.namelist()) != {"Abrir WOLF.cmd", "WOLF-Estudio.pyz", "LEIA-ME.txt", "SHA256SUMS.txt"}:
                raise ValueError("Pacote inválido.")
            somas = {n: sha256(pacote.read(n)).hexdigest() for n in pacote.namelist() if n != "SHA256SUMS.txt"}
            if pacote.read("SHA256SUMS.txt").decode() != "".join(f"{h}  {n}\n" for n, h in somas.items()):
                raise ValueError("Somas divergentes.")
            app = Path(pacote.extract("WOLF-Estudio.pyz", pasta))
        print("OK copia limpa e somas", somas[app.name])
        if not anterior:
            print("Migracao nao executada. Informe o pyz do piloto 12.")
            return
        antigo = pasta / "anterior.pyz"
        shutil.copyfile(anterior, antigo)
        if sha256(antigo.read_bytes()).hexdigest() != ANTERIOR:
            raise ValueError("Aplicativo diferente da decisão 037.")

        def provar(aplicativo, alvo, acao):
            subprocess.run([*programa, "-c", _PROVA, aplicativo, pasta / alvo, acao],
                           cwd=pasta, timeout=60, check=True)

        provar(antigo, "original", "criar")
        shutil.copytree(pasta / "original", pasta / "copia")
        provar(app, "copia", "atualizar")
        shutil.copytree(pasta / "copia", pasta / "backup")
        # Uma atualização interrompida danifica apenas a cópia de trabalho.
        for arquivo in (pasta / "copia").rglob("conhecimento.sqlite"):
            arquivo.write_bytes(b"interrompida")
            break
        else:
            raise AssertionError("Base de conhecimento ausente.")
        shutil.copytree(pasta / "backup", pasta / "restaurada")
        provar(app, "restaurada", "restaurar")
        print("OK 12 para 13 e restauracao no mesmo perfil, uma tentativa preservada")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--anterior", type=Path)
    validar(parser.parse_args().anterior)
