"""Confere a abertura de uma fila e de uma cópia produzidas pela distribuição 0.2.0."""

from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ANTERIOR = "023997c9702fb08c26a9b02827880b26a3497d5a28a0fad627f808f4ec260f66"


def verificar(antigo):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import ROOT, aplicativo

    dados = antigo.read_bytes()
    if sha256(dados).hexdigest() != ANTERIOR:
        raise ValueError("Use o WOLF.pyzw da distribuição Windows 0.2.0 verificada.")
    with TemporaryDirectory(prefix="wolf-migracao-") as tmp:
        pasta = Path(tmp)
        (pasta / "antigo.pyzw").write_bytes(dados)
        novo = aplicativo()
        (pasta / "novo.pyzw").write_bytes(novo)
        ambiente = {k: tmp for k in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR")}
        if os.name == "nt":
            ambiente["SystemRoot"] = os.environ["SystemRoot"]

        def chamar(app, raiz, *args):
            r = subprocess.run([sys.executable, "-I", "-B", "-S", app + ".pyzw",
                                "--pasta", raiz, *args], cwd=pasta, env=ambiente, capture_output=True, timeout=45)
            if r.returncode:
                raise RuntimeError("Falha na migração do estado sintético.")
            return json.loads(r.stdout)

        def criar(acao, *args):
            return chamar("antigo", "original", acao, *args)

        for nome in ("exemplo", "revisao"):
            arq = pasta / (nome + ".csv")
            arq.write_bytes((ROOT / "fixtures" / f"catalogo-{nome}.csv").read_bytes())
            s = criar("importar", nome, arq.name)
            arq.unlink()
            s = criar("agir", nome, "autorizar", "--pedido", s["pedido"])
            if nome == "exemplo":
                s = criar("processar", nome, "--pedido", s["pedido"])
                aprovado = criar("agir", nome, "aprovar", "--pedido", s["pedido"])
        fila = criar("listar")
        criar("copiar", "copia")
        chamar("novo", "restaurada", "restaurar", "copia")
        for raiz in ("original", "restaurada"):
            def atuar(*args):
                return chamar("novo", raiz, *args)

            assert atuar("listar") == fila and atuar("revisoes") == []
            antes = atuar("ver", "exemplo")
            assert antes == dict(aprovado, relogio=antes["relogio"])
            assert atuar("ver", "revisao")["pedido"] == s["pedido"]
            pendente = atuar("processar", "revisao", "--pedido", s["pedido"])
            atual = atuar("agir", "revisao", "aprovar", "--pedido", pendente["pedido"])
            assert atual["leituras"] == 10 and atual["estado"] == "concluida"
            par = ("analise", "exemplo", "revisao")
            rodada = atuar(*par, "criar")
            rodada = atuar(*par, "processar", "--pedido", rodada["pedido"])
            assert len(rodada["achados"]) == 4 and rodada["leituras"] == 0
            assert [m["leituras"] for m in atuar("listar")] == [10, 10]
            print(raiz, "OK", flush=True)
        print("WOLF.pyzw", sha256(novo).hexdigest())


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Execute com as verificações habilitadas.")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("antigo", type=Path)
    verificar(parser.parse_args().antigo)
