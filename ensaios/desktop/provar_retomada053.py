"""VM TCG real com perfis, discos e páginas sintéticos. Requer Docker local."""
from base64 import b64decode
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import sleep, monotonic
from unittest.mock import patch
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
if len(sys.argv) == 2:
    perfil = Path(os.environ["LOCALAPPDATA"]).resolve()
    if perfil.parent != ROOT / ".private" or not perfil.name.startswith("tmp"):
        raise SystemExit(1)
    sys.path.insert(0, str(perfil / "WOLF-Estudio.pyz"))
from packages.computer import desktop053 as vm
from packages.computer import maquina053 as m
from packages.browser import navegador049 as leitor

A, B = "a"*32, "b"*32


def conferir(ok):
    if not ok:
        raise RuntimeError("Falha na prova de retomada.")


def fase(pasta, numero):
    conferir(hasattr(m.__loader__, "archive"))
    servico = vm.Maquinas()
    inicio = monotonic()
    visitas = pasta / "leituras"

    def baixar(url, conferir_prazo):
        with visitas.open("ab") as f:
            f.write(b".")
            f.flush()
            os.fsync(f.fileno())
        if url.endswith("/pendente"):
            os._exit(37)
        if url.endswith("/segunda"):
            return "text/html", "<h1>Entrega disponível</h1>"
        return "text/html", '<a href="/segunda">Consultar</a>'

    def estado(a):
        return servico.executar(dict(acao="estado"), a)

    def aguardar(a):
        while monotonic()-inicio < 270:
            r = estado(a)
            if r["estado"] == "pronta":
                conferir(b64decode(r["png"]).startswith(b"\x89PNG"))
                return r
            if r["estado"] == "erro":
                raise RuntimeError("Falha ao iniciar ou exibir.")
            sleep(.25)
        raise TimeoutError()

    def aplicar(a, acao, **dados):
        s = aguardar(a)
        d = dict(acao=acao, confirmar=True, sessao=s["sessao"], versao=s["versao"], id=str(uuid4()), **dados)
        servico.executar(d, a)
        try:
            servico.executar(d, a)
        except ValueError:
            pass
        else:
            raise RuntimeError("Repetiu pedido.")
        return aguardar(a)

    with patch.object(leitor, "_baixar", baixar):
        try:
            for a in (A, B):
                servico.executar(dict(acao="abrir", confirmar=True), a)
            x, y = aguardar(A), aguardar(B)
            print("Fase", numero, "duas telas prontas em segundos", round(monotonic()-inicio, 2), flush=True)
            if numero == 1:
                conferir(x["anterior"] is None and y["anterior"] is None)
                aplicar(A, "anotar", nota="Agenda A")
                aplicar(B, "anotar", nota="Agenda B")
                y = aplicar(B, "calcular", conta="41+1")
                conferir(y["resultado"] == "42")
                x = aplicar(A, "pesquisar", url="https://portal.example/", termo="disponível")
                conferir(x["encontrado"] and x["paginas"] == 2 and visitas.read_bytes() == b"..")
                print("Pesquisa confirmada em duas páginas. Corte na próxima consulta.", flush=True)
                aplicar(B, "pesquisar", url="https://portal.example/pendente", termo="outro")
                raise AssertionError("Interrupção ausente")
            conferir(x["nota"] == "Agenda A" and x["anterior"] == x["versao"] == 2)
            conferir(y["nota"] == "Agenda B" and y["anterior"] == y["versao"] == 2)
            conferir(x["app"] == "navegador" and x["encontrado"] and not x["pendente"])
            conferir(y["app"] == "calculadora" and y["resultado"] == "42" and y["pendente"])
            conferir(not aplicar(B, "conciliar")["pendente"])
            conferir(visitas.read_bytes() == b"...")
            print("Dois discos recuperados. Pesquisa confirmada e consulta incerta sem reenvio.", flush=True)
        finally:
            servico.fechar()


def provar():
    with TemporaryDirectory(dir=ROOT / ".private") as p, patch.dict(os.environ, LOCALAPPDATA=p):
        pasta = Path(p).resolve()
        from scripts.empacotar_estudio import montar
        from ensaios.desktop.instalar_vm053 import instalar
        conferir(instalar() and not instalar())
        (pasta / "WOLF-Estudio.pyz").write_bytes(montar())
        cli, op = m._cliente(p)
        def chamar(*args):
            return m._chamar(cli, op, list(args), monotonic()+20)
        volumes = [m._perfil(a) for a in (A, B)]
        for marca, _ in volumes:
            conferir(not chamar("volume", "ls", "-q", "--filter", "name=^wolf-vm053-"+marca+"$"))
        try:
            for n, esperado in ((1, 37), (2, 0)):
                proc = subprocess.run([sys.executable, "-IBS", __file__, str(n)], timeout=330)
                conferir(proc.returncode == esperado)
        finally:
            for marca, registro in volumes:
                arquivo = registro.with_suffix(".vm053")
                if arquivo.exists():
                    selo = "wolf.sessao053=" + arquivo.read_text("ascii")
                    ativo = chamar("ps", "-aq", "--no-trunc", "--filter", "label="+selo)
                    if ativo:
                        conferir(m._descartar(cli, op, selo, ativo))
                nome = "wolf-vm053-" + marca
                if chamar("volume", "ls", "-q", "--filter", "label="+m._ROTULO+"="+marca) == nome.encode():
                    conferir(chamar("volume", "rm", nome) == nome.encode())


if __name__ == "__main__":
    if len(sys.argv) == 1:
        provar()
    elif sys.argv[1:] in (["1"], ["2"]):
        raiz = Path(os.environ["LOCALAPPDATA"]).resolve()
        conferir(raiz.parent == ROOT / ".private" and raiz.name.startswith("tmp"))
        fase(raiz, int(sys.argv[1]))
