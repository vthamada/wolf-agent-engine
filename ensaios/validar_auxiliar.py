"""Corta o Estúdio durante a revisão. Os auxiliares usam somente clientes sintéticos."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep
from unittest.mock import patch


# Esta substituição só existe no ensaio. Não há opção de simulação no protocolo do auxiliar.
_SIMULAR = r"""
import json, os, sys, time
from pathlib import Path
from packages.agents import livre
def recusar(evento, args):
    if evento == "subprocess.Popen":
        raise AssertionError
sys.addaudithook(recusar)
def simular(prompt, modelo, parar):
    fase = json.loads(prompt.rsplit("\n", 1)[1])["etapa"]
    with Path(fase + "-" + modelo).open("x") as f:
        f.write(str(os.getpid()))
    if fase == "revisao":
        fim = time.monotonic() + 60
        while not Path("liberar").exists():
            if parar.is_set() or time.monotonic() >= fim:
                raise AssertionError
            time.sleep(.05)
    if fase == "correcao":
        assert "RevisaoSintetica" in prompt
    return {"plano":"1|Entrada\n2|Saida", "parecer":"ParecerSintetico", "revisao":"RevisaoSintetica",
            "correcao":"Corrigido", "final":"Resultado"}[fase], int(fase=="revisao"), 17, 5
livre._cliente = lambda nome: (None, simular)
"""


def aguardar(condicao):
    prazo = monotonic() + 60
    while not condicao():
        assert monotonic() < prazo
        sleep(.05)


def filho(app, modo):
    sys.path.insert(0, app)
    from estudio import preparar
    from packages.orchestration import turno
    from apps.studio.mesa_ui import ErroMesa

    modelos = ["sonnet", "gpt-teste", "gemini-4-hydrogen-low"]
    patch("packages.providers.assinaturas._cliente", side_effect=AssertionError).start()
    patch("packages.agents.livre._modelos", return_value=modelos).start()
    turno._INICIO = turno._INICIO.removesuffix("principal()") + "\n" + _SIMULAR + "\nprincipal()"
    mesa = preparar("dados")
    controle = mesa.livre
    if modo == "cortar":
        c = mesa.executar(dict(acao="equipe_mista", versao=0))
        g = c["grupos"][0]
        perfis = {a["id"]: dict(provedor=a["provedor"], modelo=m, teto=t, confirmado=True)
                  for a, m, t in zip(c["agentes"], modelos, (2, 2, 3))}

        def cortar():
            aguardar(Path("revisao-" + modelos[2]).exists)
            os._exit(77)

        Thread(target=cortar, daemon=True).start()
        controle.executar(dict(acao="coordenar", canal="grupo", id=g["id"], destino=g["membros"][2],
                               versao=c["versao"], perfis=perfis, autorizo=True, texto="PedidoSintetico", teto=6, maximo=6))
        raise AssertionError

    def catalogo():
        return mesa.executar(dict(acao="catalogo"))

    canal = dict(canal="grupo", id=catalogo()["grupos"][0]["id"])

    def historico():
        h = controle.executar(dict(acao="historico_livre", **canal))
        item, = h["trocas"]
        return item, dict(acao="retomar_livre", **canal, rodada=item["rodada"], versao=h["versao"], autorizo=True)

    if modo == "aguardar":
        item, pedido = historico()
        assert item["estado"] == "executando" and len(item["respostas"]) == 3
        assert catalogo()["uso"]["detalhe"]["ativo"]
        for d in (pedido, dict(acao="baixar_livre", pendente=4)):
            try:
                controle.executar(d)
            except ErroMesa:
                continue
            raise AssertionError
        Path("liberar").touch()
        aguardar(lambda: not turno.ativo(controle.catalogo, 4))
        item, _ = historico()
        assert item["estado"] == "pausada" and item["restantes"] == 2
        assert item["respostas"][3]["texto"] == "RevisaoSintetica"
        return

    item, pedido = historico()
    assert item["estado"] == ("pausada" if modo == "retomar" else "concluida")
    r = controle.executar(pedido)
    assert not r["aviso"] and len(r["respostas"]) == 6 and r["respostas"][-1]["texto"] == "Resultado"
    u = catalogo()["uso"]
    assert (u["tentativas"], u["pendente"], u["sem_medicao"], u["entrada"], u["saida"]) == (6, 0, 0, 102, 30)


def validar():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar_estudio import montar
    with TemporaryDirectory() as raiz:
        app = Path(raiz) / "estudio.pyz"
        app.write_bytes(montar())
        print("SHA256", sha256(app.read_bytes()).hexdigest(), flush=True)
        env = dict.fromkeys(("HOME", "TEMP", "TMP", "TMPDIR", "USERPROFILE", "APPDATA", "LOCALAPPDATA"), raiz)
        env["SystemRoot"] = os.environ["SystemRoot"]
        try:
            for modo, codigo, total in (("cortar", 77, 4), ("aguardar", 0, 4), ("retomar", 0, 6), ("ler", 0, 6)):
                r = subprocess.run([sys.executable, "-I", "-B", "-S", str(Path(__file__).resolve()),
                                    str(app), modo], cwd=raiz, env=env, timeout=140, capture_output=True)
                linhas = [l.split("line ")[1].split(",")[0] for l in r.stderr.decode(errors="ignore").splitlines()
                          if ", line " in l]
                assert r.returncode == codigo, (modo, r.returncode, [n for n in linhas if n.isdigit()])
                chamadas = [p for p in Path(raiz).glob("*-*") if p.is_file()]
                assert len(chamadas) == total
                print("OK", modo, total, "chamadas acumuladas", flush=True)
        finally:
            (Path(raiz) / "liberar").touch()
        for p in (Path(raiz) / "dados").rglob("*"):
            if p.is_file():
                assert b"RevisaoSintetica" not in p.read_bytes()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        validar()
    else:
        filho(*sys.argv[1:])
