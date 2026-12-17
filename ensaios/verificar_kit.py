"""Exercita o terminal do ZIP da revisão local em uma pasta temporária no Windows."""

from argparse import ArgumentParser
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
from secrets import token_urlsafe
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile


def _conferir():
    sys.path.insert(0, str(Path.cwd() / "WOLF.pyzw"))
    import wolf
    assert "WOLF.pyzw" in wolf.__file__
    gestor, senha_copia, op, sup = [token_urlsafe(24) for _ in range(4)]

    def entrada(comandos, senhas, *, pasta="fila", esperado=0):
        out, erro = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(erro), patch("getpass.getpass", side_effect=senhas) as pedir:
            codigo = wolf.main(["--pasta", pasta, *comandos.split()])
            assert codigo == esperado and pedir.call_count == len(senhas)
        assert all(x not in out.getvalue() + erro.getvalue() for x in (gestor, senha_copia, op, sup))
        if codigo == 0:
            return json.loads(out.getvalue())

    entrada("proteger gestor", [gestor] * 2)
    entrada("--usuario gestor operador criar op --papel operador", [gestor, op, op])
    entrada("--usuario gestor operador criar sup --papel supervisor", [gestor, sup, sup])
    s = entrada("--usuario op importar exemplo catalogo-exemplo.csv", [op])
    s = entrada("--usuario sup agir exemplo autorizar --pedido " + s["pedido"], [sup])
    s = entrada("--usuario op processar exemplo --pedido " + s["pedido"], [op])
    assert s["estado"] == "aprovacao"
    entrada("--usuario op agir exemplo aprovar --pedido " + s["pedido"], [op], esperado=3)
    info = entrada("--usuario gestor copiar-cifrada copia.wolf", [gestor, senha_copia, senha_copia])
    assert entrada("restaurar-cifrada copia.wolf", [senha_copia], pasta="nova") == info
    entrada("listar", [], pasta="nova", esperado=3)
    r = entrada("--usuario sup agir exemplo aprovar --pedido " + s["pedido"], [sup], pasta="nova")
    assert r["estado"] == "concluida" and r["leituras"] == 10 and r["trilha"][-1]["usuario"] == "sup"
    entrega = entrada("--usuario op exportar exemplo lote.csv", [op], pasta="nova")
    assert entrega["exportados"] == 10 and len(Path("lote.csv").read_bytes().splitlines()) == 11
    publicar = ("--usuario gestor publicar-equipe dupla --versao 0 --teto 3 "
                "--integridade acp cobertura local 15 --variacao processo robusto local 15 "
                "--triagem-integridade bayes:padrao --triagem-variacao vizinhos:k3")
    time = entrada(publicar, [gestor], pasta="nova")
    s = entrada("--usuario op importar revisao catalogo-revisao.csv", [op], pasta="nova")
    s = entrada("--usuario sup agir revisao autorizar --pedido " + s["pedido"], [sup], pasta="nova")
    s = entrada("--usuario op processar revisao --pedido " + s["pedido"], [op], pasta="nova")
    entrada("--usuario sup agir revisao aprovar --pedido " + s["pedido"], [sup], pasta="nova")
    s = entrada("--usuario op importar base catalogo-base.csv", [op], pasta="nova")
    s = entrada("--usuario sup agir base autorizar --pedido " + s["pedido"], [sup], pasta="nova")
    s = entrada("--usuario op processar base --pedido " + s["pedido"], [op], pasta="nova")
    entrada("--usuario sup agir base aprovar --pedido " + s["pedido"], [sup], pasta="nova")
    assert entrada("--usuario op bases exemplo revisao", [op], pasta="nova") == ["base"]
    operador = "--usuario op analise exemplo revisao "
    s = entrada(operador + "criar --equipe dupla --versao 1 --base base", [op], pasta="nova")
    s = entrada(operador + "passo --pedido " + s["pedido"], [op], pasta="nova")
    assert s["pareceres"] == 1 and s["saldo"] == 2
    recibo = s["tentativas"][0]["recibo"]
    consulta = "--usuario op conferir-tentativa exemplo revisao --rodada 1 --codigo " + recibo
    evidencia = entrada(consulta, [op], pasta="nova")
    assert evidencia["triagem"] == "bayes:padrao" and evidencia["estado_triagem"] == "confirmada"
    assert (evidencia["tipo"], evidencia["executor"], evidencia["desfecho"]) == (
        "recibo", "wolf-acp", "confirmada")
    assert [p["estado"] for p in s["consultas"]] == ["pendente"]
    info = entrada("--usuario gestor copiar-cifrada com-equipe.wolf", [gestor, senha_copia, senha_copia],
                   pasta="nova")
    assert entrada("restaurar-cifrada com-equipe.wolf", [senha_copia], pasta="final") == info
    assert entrada("--usuario op equipes", [op], pasta="final") == [time]
    assert entrada(operador, [op], pasta="final") == s
    assert entrada(consulta, [op], pasta="final") == evidencia
    s = entrada(operador + "processar --pedido " + s["pedido"], [op], pasta="final")
    assert s["saldo"] == 1 and s["pareceres"] == 2 and len(s["achados"]) == 5
    triagem = entrada("--usuario sup triagem exemplo revisao --rodada 1", [sup], pasta="final")
    assert triagem["classificados"] == 5 and triagem["altas"] > 0
    assert all(t["estado_triagem"] == "confirmada" for t in triagem["tentativas"])
    assert triagem["modelos"] == {"integridade": "bayes:padrao", "variacao": "vizinhos:k3"}
    assert s["consultas"] == [dict(item="SKU-006", origem="missing", qualidade_base="known",
                                    valor_base=8, depois=2, estado="respondida", motivo="queda")]
    supervisor = "--usuario sup analise exemplo revisao "
    marcar = "marcar-alta --item SKU-003 --item SKU-005 --item SKU-009 --pedido "
    entrada(operador + marcar + s["pedido"], [op], pasta="final", esperado=3)
    s = entrada(supervisor + marcar + s["pedido"], [sup], pasta="final")
    assert s["conferencia"]["pendentes"] == 2
    entrada(supervisor + "aprovar --pedido " + s["pedido"], [sup], pasta="final", esperado=3)
    info = entrada("--usuario gestor copiar-cifrada parcial.wolf", [gestor, senha_copia, senha_copia], pasta="final")
    assert entrada("restaurar-cifrada parcial.wolf", [senha_copia], pasta="retomada") == info
    assert entrada(operador, [op], pasta="retomada") == s
    s = entrada(supervisor + "marcar-normal --item SKU-006 --item SKU-007 --pedido " + s["pedido"],
                [sup], pasta="retomada")
    s = entrada(supervisor + "aprovar --pedido " + s["pedido"], [sup], pasta="retomada")
    assert s["estado"] == "concluida"
    medidas = entrada("--usuario op avaliar-triagem exemplo revisao --rodada 1 --limite 3", [op], pasta="retomada")
    assert len(medidas["combinacoes"]) == 36 and medidas["altas_humanas"] == 3
    assert not any(c["falhas"] for c in medidas["combinacoes"])
    assert entrada(operador, [op], pasta="retomada") == s
    entrada(operador + "exportar --destino revisao.csv --pedido " + s["pedido"], [op], pasta="retomada")
    assert "SKU-006;variacao;queda;missing;;known;2;base;8;alta;vizinhos:k3;confirmada;normal" in (
        Path("revisao.csv").read_text(encoding="utf-8-sig"))
    assert [e["confirmadas"] for e in entrada("--usuario op consumo", [op], pasta="retomada")] == [1, 1]


def verificar(kit):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import criar

    with TemporaryDirectory(prefix="wolf-kit-") as tmp:
        pasta = Path(tmp)
        esperado = pasta / "referencia.zip"
        criar(esperado)
        if kit.stat().st_size != esperado.stat().st_size or kit.read_bytes() != esperado.read_bytes():
            raise ValueError("Use a distribuição gerada a partir desta revisão local.")
        with ZipFile(esperado) as arquivo:
            for nome in ("WOLF.pyzw", "catalogo-exemplo.csv", "catalogo-revisao.csv", "catalogo-base.csv"):
                (pasta / nome).write_bytes(arquivo.read(nome))
        (pasta / "verificar.py").write_bytes(Path(__file__).read_bytes())
        env = {k: tmp for k in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR")}
        env["SystemRoot"] = os.environ["SystemRoot"]
        comando = "import runpy; runpy.run_path('verificar.py')['_conferir']()"
        r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", comando], cwd=pasta, env=env,
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=180)
        if r.returncode:
            raise RuntimeError("Falha no fluxo local do terminal.")
        print("OK · 10 itens exportados após recuperação e nova entrada")
        print("OK · consulta pendente recuperada, cinco achados exportados e uma tentativa de saldo")
        print("OK · triagem por agente e prioridades exportadas após restauração cifrada")
        print("OK · conferência parcial restaurada, decisão distinta da sugestão e 36 combinações")
        print("ZIP", sha256(esperado.read_bytes()).hexdigest())


if __name__ == "__main__":
    if os.name != "nt" or not __debug__:
        raise SystemExit("Este ensaio requer Windows CNG e verificações habilitadas.")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("kit", type=Path)
    verificar(parser.parse_args().kit)
