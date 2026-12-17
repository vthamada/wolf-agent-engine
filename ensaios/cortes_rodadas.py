"""Seis cortes no mesmo volume antes e depois de incluir, priorizar e aprovar um achado."""

from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from secrets import token_urlsafe
import signal
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4


ANTIGO = "069fd15c6799a68c504a3f51e290df122706f443b4ed6f9538cee6a538071e1d"
PAR = ("exemplo", "revisao")
ALVO = "SKU-011"
COMUNS = ["SKU-003", "SKU-005", "SKU-007", "SKU-009"]
ACOES = ("incluir", "marcar-normal", "aprovar")
CORTES = [(acao, ponto) for acao in ACOES for ponto in ("antes_commit", "apos_commit")]


def negar(funcao, *args, **campos):
    try:
        funcao(*args, **campos)
    except PermissionError:
        return
    raise AssertionError("Operação indevida aceita.")


def preparar(gestor, op, sup, contas):
    for nome in PAR:
        s = gestor.nova(nome, arquivo=Path("/app") / f"catalogo-{nome}.csv")
        s = gestor.agir(nome, "autorizar", s["pedido"])
        s = gestor.processar(nome, s["pedido"])
        assert s["estado"] == "aprovacao" and s["leituras"] == 10
        gestor.agir(nome, "aprovar", s["pedido"])

    gestor.proteger("gestor", token_urlsafe(24))
    for papel, senha in contas.items():
        gestor.operador("criar", papel, papel, senha)
    op.entrar("operador", contas["operador"])
    sup.entrar("supervisor", contas["supervisor"])
    for i, modelo in enumerate(("cadastro", "cobertura")):
        a, b = ("processo", "acp") if i else ("acp", "processo")
        perfis = {
            "integridade": dict(provedor=a, modelo=modelo, timeout=30, alternativa="local", triagem="bayes:padrao"),
            "variacao": dict(provedor=b, modelo="limiar", timeout=30, alternativa="local", triagem="vizinhos:k3"),
        }
        gestor.configurar_time("dupla", perfis, 3, versao=i)
        if i == 0:
            s = op.analise(*PAR, "criar", equipe="dupla", versao=1)
        else:
            s = op.analise(*PAR, "reiniciar", equipe="dupla", versao=2, pedido=s["pedido"])
        s = op.analise(*PAR, "processar", pedido=s["pedido"])
        assert s["estado"] == "revisao"
        assert sorted(a["item"] for a in s["achados"]) == (COMUNS if i else COMUNS + [ALVO])
        s = sup.analise(*PAR, "marcar-normal", itens=COMUNS, pedido=s["pedido"])
        if i == 0:
            s = sup.analise(*PAR, "marcar-alta", item=ALVO, pedido=s["pedido"])
            s = sup.analise(*PAR, "aprovar", pedido=s["pedido"])


def banco(fila, etapa, antigo, fase=None):
    # A conexão independente enxerga apenas as decisões que chegaram ao commit.
    with closing(sqlite3.connect(fila.indice.as_uri() + "?mode=ro", uri=True, timeout=0)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert db.execute("SELECT versao FROM projeto").fetchall() == [(26,)]
        registros = db.execute("SELECT rodada, dados, resumo FROM analises ORDER BY rodada").fetchall()
        assert [r[0] for r in registros] == [1, 2]
        eventos = json.loads(registros[1][1])["eventos"]
        assert [e["acao"] for e in eventos if e["instante"] >= 20] == list(ACOES[:etapa])
        linhas = db.execute("""SELECT instante,acao FROM auditoria
            WHERE instante>=20 AND usuario='supervisor' AND alvo='exemplo/revisao'
            AND acao IN ('analise_incluir','analise_marcar-normal','analise_aprovar')
            AND resultado='concluida' ORDER BY seq""").fetchall()
        esperado = [(21 + 2 * i, "analise_" + a) for i, a in enumerate(ACOES[:etapa])]
        assert linhas == ([] if antigo else esperado)
        if fase is not None:
            # Uma ação recusada no mesmo instante pode produzir outra linha. Só a
            # tentativa da barreira corrente deve ter o par início e fim esperado.
            trilha = db.execute("""SELECT resultado FROM auditoria
                WHERE instante=? AND usuario='supervisor' AND alvo='exemplo/revisao'
                AND acao=? ORDER BY seq""", (20 + fase, "analise_" + CORTES[fase][0])).fetchall()
            assert trilha == ([("iniciada",)] if antigo or fase % 2 == 0 else [("iniciada",), ("concluida",)])
        return dict(referencia=registros[0][2], candidata=registros[1][2], concluidas=len(linhas))


def conferir(fila, referencia, candidata, etapa, antigo):
    assert referencia["estado"] == "concluida" and referencia["conferencia"]["altas"] == 1
    assert candidata["estado"] == ("concluida" if etapa == 3 else "revisao")
    assert candidata["conferencia"]["pendentes"] == int(etapa == 1)
    assert candidata["inclusoes"] == int(etapa >= 1)
    assert {a["item"]: a["prioridade_humana"] for a in referencia["achados"]} == {
        **dict.fromkeys(COMUNS, "normal"), ALVO: "alta"}
    esperadas = COMUNS + ([ALVO] if etapa >= 2 else [])
    assert {a["item"]: a["prioridade_humana"] for a in candidata["achados"]
            if "prioridade_humana" in a} == dict.fromkeys(esperadas, "normal")
    for i, s in enumerate((referencia, candidata), 1):
        assert (s["rodada"], s["versao"], s["saldo"], s["pareceres"]) == (i, i, 1, 2)
        assert [t["provedor"] for t in s["tentativas"]] == (["acp", "processo"] if i == 1 else ["processo", "acp"])
        assert all(t["estado"] == t["estado_triagem"] == "confirmada" for t in s["tentativas"])
    if not antigo:
        r = fila.comparar_rodadas(*PAR, 1, 2, pedido_referencia=referencia["pedido"],
                                  pedido_candidata=candidata["pedido"])
        resumo = r["resumo"]
        assert r["mesma_base"] and (resumo["itens"], resumo["uniao"], resumo["sem_achado"]) == (11, 5, 6)
        assert resumo["altas_referencia"] == 1
        assert resumo["altas_ausentes"] == resumo["recuperaveis"] == int(etapa == 0)
        assert r["candidata"]["automaticos"] == 4 and r["candidata"]["manuais"] == int(etapa > 0)
        linha, = [a for a in r["linhas"] if a["item"] == ALVO]
        assert linha["referencia"]["prioridade_humana"] == "alta"
        assert linha["incluivel"] == (etapa == 0)
        if etapa == 0:
            assert linha["alta_ausente"] and linha["candidata"] is None
        else:
            assert linha["candidata"]["etapa"] == "supervisor"
            assert linha["candidata"]["prioridade_humana"] == ("normal" if etapa >= 2 else None)
    dados = [referencia["pedido"], candidata["tentativas"],
             [a for a in candidata["achados"] if a["etapa"] != "supervisor"]]
    return sha256(json.dumps(dados, sort_keys=True).encode()).hexdigest()


def executar(fase):
    assert os.geteuid() == 65534 and set(os.listdir("/sys/class/net")) == {"lo"}
    sys.path.insert(0, "/app/WOLF.pyzw")
    from extensions.local import triagem
    from wolf_engine import LocalConnector
    from packages.core import VERSAO
    from packages.providers import acp
    from packages.agents import analise
    from packages.orchestration.fila import Fila

    dados = json.load(sys.stdin)
    antigo = dados["controle"]
    assert VERSAO == ("0.14.0" if antigo else "0.22.0")
    etapa = fase // 2
    agora = 0
    op, sup = [Fila("/tmp/estado", "sintetico", "alpha", relogio=lambda: agora) for _ in range(2)]
    if fase == 0:
        preparar(Fila("/tmp/estado", "sintetico", "alpha", relogio=lambda: agora), op, sup, dados["contas"])
    agora = 20 + fase
    if fase:
        negar(sup.analise, *PAR)
        if not antigo:
            negar(op.comparar_rodadas, *PAR, 1, 2)
        op.entrar("operador", dados["contas"]["operador"])
        sup.entrar("supervisor", dados["contas"]["supervisor"])
    with (patch.object(LocalConnector, "call", side_effect=AssertionError("Releitura")) as fonte,
          patch("packages.orchestration.fila.importar", side_effect=AssertionError("Reabertura de CSV")) as arquivo,
          patch.object(analise, "despachar", side_effect=AssertionError("Novo parecer")) as local,
          patch.object(acp, "despachar", side_effect=AssertionError("Novo despacho ACP")) as remoto,
          patch.object(triagem, "classificar", side_effect=AssertionError("Nova triagem")) as modelo):
        def sem_chamadas():
            # Mesmo se o chamador tratar a exceção, a tentativa continua detectável.
            for observador in (fonte, arquivo, local, remoto, modelo):
                observador.assert_not_called()

        a, b = (sup.analise(*PAR, rodada=i) for i in (1, 2))
        atual = banco(sup, etapa, antigo)
        assert (atual["referencia"], atual["candidata"]) == (a["pedido"], b["pedido"])
        prova = conferir(sup, a, b, etapa, antigo)
        assert [sup.ver(c)["leituras"] for c in PAR] == [10, 10]
        if fase:
            assert atual == dados["banco"] and prova == dados["prova"]
            assert (b["pedido"] == dados["pedido"]) == bool(fase % 2)
            if not fase % 2:
                acao = ACOES[etapa - 1]
                negar(sup.analise, *PAR, acao, pedido=dados["pedido"], item=None if acao == "aprovar" else ALVO)
                if not antigo:
                    negar(sup.comparar_rodadas, *PAR, 1, 2, pedido_candidata=dados["pedido"])
        if etapa == 1:
            negar(sup.analise, *PAR, "aprovar", pedido=b["pedido"])
        if fase < len(CORTES):
            acao, ponto = CORTES[fase]
            item = None if acao == "aprovar" else ALVO
            negar(op.analise, *PAR, acao, pedido=b["pedido"], item=item)

            def interromper(limite, nome):
                if (limite, nome) == (ponto, "supervisor"):
                    registro = banco(sup, etapa + fase % 2, antigo, fase)
                    sem_chamadas()
                    print(json.dumps(dict(corte=[acao, ponto], pedido=b["pedido"], prova=prova,
                                          banco=registro)), flush=True)
                    os.kill(os.getpid(), signal.SIGKILL)

            sup.analise(*PAR, acao, pedido=b["pedido"], item=item, corte=interromper)
            raise AssertionError("Barreira não atingida.")
        negar(sup.analise, *PAR, "aprovar", pedido=b["pedido"])
        assert op.analise(*PAR, rodada=1) == a and op.analise(*PAR) == b
        for s in (a, b):
            for t in s["tentativas"]:
                r = op.conferir_tentativa(*PAR, s["rodada"], t["recibo"])
                assert (r["tipo"], r["desfecho"]) == ("recibo", "confirmada")
        sem_chamadas()
        print(json.dumps(dict(wolf=VERSAO, python=sys.version.split()[0], sqlite=sqlite3.sqlite_version,
                              concluidas=atual["concluidas"], confirmados=20, recibos=4, releituras=0)))


def testar(controle):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from ensaios.cortes_analise import CSV
    from ensaios.disputa_executor import volume
    from scripts.empacotar import ROOT, aplicativo
    from ensaios.hermes_acp.ponte import docker, _parar
    from ensaios.validar import IMAGE

    app = aplicativo() if controle is None else controle.read_bytes()
    digest = sha256(app).hexdigest()
    if controle is not None and digest != ANTIGO:
        raise ValueError("Use o aplicativo Windows 0.14.0 verificado.")
    print("WOLF.pyzw", digest, flush=True)
    with TemporaryDirectory(prefix="wolf-rodadas-") as tmp:
        pasta = Path(tmp) / "app"
        pasta.mkdir()
        (pasta / "WOLF.pyzw").write_bytes(app)
        (pasta / "cortar.py").write_bytes(Path(__file__).read_bytes())
        for nome, esperado in CSV.items():
            arquivo = ROOT / "fixtures" / f"catalogo-{nome}.csv"
            bruto = arquivo.read_bytes().replace(b"\r\n", b"\n")
            assert sha256(bruto).hexdigest() == esperado
            (pasta / arquivo.name).write_bytes(bruto)
        comando, env = docker(tmp)

        def cliente(*args, dados=None):
            return subprocess.run([*comando, *args], env=env, capture_output=True, timeout=120,
                                  input=dados, stdin=subprocess.DEVNULL if dados is None else None)

        with volume(cliente) as nome:
            contas = {p: token_urlsafe(24) for p in ("operador", "supervisor")}
            dados = dict(controle=controle is not None, contas=contas)
            for fase in range(len(CORTES) + 1):
                cid = Path(tmp) / (uuid4().hex + ".cid")
                try:
                    r = cliente("run", "--rm", "-i", "--pull=never", "--init", "--read-only", "--network=none",
                                "--cidfile", str(cid), "--log-driver=none", "--cap-drop=ALL",
                                "--security-opt=no-new-privileges", "--cpus=1", "--memory=128m",
                                "--pids-limit=32", "--user=65534:65534", "-e", "HOME=/tmp",
                                "--mount", f"type=bind,source={pasta},target=/app,readonly",
                                "--mount", f"type=volume,source={nome},target=/tmp", IMAGE, "timeout", "-k", "2",
                                "100", "python", "-I", "-B", "-S", "/app/cortar.py", str(fase),
                                dados=json.dumps(dados).encode())
                except (subprocess.TimeoutExpired, KeyboardInterrupt):
                    _parar(comando, env, cid)
                    raise
                if r.returncode != (137 if fase < len(CORTES) else 0):
                    erro = r.stderr.decode(errors="replace")
                    linhas = re.findall(r'File "(?:.*/)?([a-z_]+\.py)", line (\d+)', erro)
                    tipos = re.findall(r'^(\w+(?:Error|Exception))', erro, flags=re.MULTILINE)
                    raise RuntimeError((fase, r.returncode, linhas, tipos))
                resultado = json.loads(r.stdout)
                if fase < len(CORTES):
                    assert tuple(resultado["corte"]) == CORTES[fase]
                    dados.update(resultado)
                    print(fase, *CORTES[fase], 137, "concluidas", resultado["banco"]["concluidas"], flush=True)
                else:
                    print(fase, r.returncode, resultado)
    print("OK. Volume descartado.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Habilite as verificações do Python.")
    if Path(__file__).resolve() == Path("/app/cortar.py"):
        executar(int(sys.argv[1]))
    else:
        parser = ArgumentParser(description=__doc__)
        parser.add_argument("--controle", type=Path, help="Usa somente o WOLF.pyzw original da versão 0.14.0.")
        try:
            testar(parser.parse_args().controle)
        except (OSError, subprocess.SubprocessError):
            parser.error("Falha de acesso ao ambiente local ou prazo esgotado.")
