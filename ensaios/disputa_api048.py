"""Disputa de cotas por processos independentes no mesmo perfil descartável do Windows."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
import os
import subprocess
import sys
import time


def exigir(ok):
    if not ok:
        raise AssertionError("Divergência na cota da API.")


def filho():
    # A entrada é o PYZ recém-construído pelo próprio ensaio e uma pasta isolada.
    raiz = Path.cwd()
    sys.path.insert(0, str(raiz / "verificado.pyz"))
    from packages.providers.config_modelos import configuracao
    i = sys.argv[2]
    (raiz / ("pronto-" + i)).touch()
    limite = time.monotonic() + 50
    while not (raiz / "partida").exists():
        exigir(time.monotonic() < limite)
        time.sleep(.05)
    try:
        configuracao("openai-api", revisao=sys.argv[3], reservar=True, recibo=sys.argv[4])
    except ValueError:
        return 3
    return 0


def provar():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar_estudio import montar
    from packages.providers import config_modelos as cfg
    exigir(os.name == "nt")
    with TemporaryDirectory() as pasta:
        raiz = Path(pasta)
        os.environ["LOCALAPPDATA"] = pasta
        (raiz / "verificado.pyz").write_bytes(montar())
        p = "openai-api"
        dados = cfg.administrar(dict(acao="configurar_conexao", provedor=p, chave=token_hex(32),
                                     url=cfg.URLS[p], modelos=[], limite=30, max_saida=128,
                                     periodos=dict(dia=1, semana=2, mes=3)))[p]
        recibos = [token_hex(32) for _ in range(6)]

        def disputar(i):
            return subprocess.run([sys.executable, "-I", "-B", "-S", str(Path(__file__).resolve()),
                                   "filho", str(i), dados["revisao"], recibos[i]],
                                  cwd=pasta, timeout=70, stdin=subprocess.DEVNULL).returncode

        with ThreadPoolExecutor(6) as pool:
            tarefas = [pool.submit(disputar, i) for i in range(6)]
            limite = time.monotonic() + 30
            while len(list(raiz.glob("pronto-*"))) != 6:
                exigir(time.monotonic() < limite)
                time.sleep(.05)
            (raiz / "partida").touch()
            saidas = [t.result() for t in tarefas]
        exigir(sorted(saidas) == [0,3,3,3,3,3])
        exigir(disputar(saidas.index(0)) == 0)
        final = cfg.administrar(dict(acao="conexoes"))[p]
        exigir(final["usados"] == 1 and final["restantes"] == 0)
        exigir(final["uso_periodos"] == dict(dia=1, semana=1, mes=1))
        print("6 processos, 1 reserva, 5 recusas, 1 reabertura sem novo débito. Nenhum envio.")


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "filho":
        sys.exit(filho())
    provar()
