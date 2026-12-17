"""Dez SIGKILL antes e depois de incluir, marcar e aprovar dois lotes no mesmo volume."""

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


PAR = ("exemplo", "revisao")
COMUNS = ["SKU-003", "SKU-005", "SKU-007", "SKU-009"]
SEM_ALERTA = ["SKU-001", "SKU-006"]
CEM = [f"SKU-{i:03}" for i in range(12, 112)]
UM = ["SKU-011"]
ACOES = [("incluir-lote", CEM), ("incluir-lote", UM),
         ("marcar-normal", CEM), ("marcar-alta", UM), ("aprovar", None)]
PONTOS = ["antes_commit", "apos_commit"]
CORTES = len(ACOES) * len(PONTOS)


def recusar(funcao, *args, erro=PermissionError, **kwargs):
    try:
        funcao(*args, **kwargs)
    except erro:
        return
    raise AssertionError("Operação indevida aceita.")


def preparar(gestor, op, sup, contas):
    for nome, total in zip(PAR, (10, 110)):
        s = gestor.nova(nome, arquivo=Path("/app") / f"catalogo-{nome}.csv")
        s = gestor.agir(nome, "autorizar", s["pedido"])
        s = gestor.processar(nome, s["pedido"])
        assert s["estado"] == "aprovacao" and s["leituras"] == total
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
        if not i:
            s = op.analise(*PAR, "criar", equipe="dupla", versao=1)
        else:
            s = op.analise(*PAR, "reiniciar", equipe="dupla", versao=2, pedido=s["pedido"])
        s = op.analise(*PAR, "processar", pedido=s["pedido"])
        assert s["estado"] == "revisao"
        assert sorted(a["item"] for a in s["achados"]) == (COMUNS if i else COMUNS + UM + CEM)
        s = sup.analise(*PAR, "marcar-normal", itens=COMUNS, pedido=s["pedido"])
        if not i:
            s = sup.analise(*PAR, "marcar-alta", itens=UM + CEM, pedido=s["pedido"])
            s = sup.analise(*PAR, "aprovar", pedido=s["pedido"])


def banco(fila, cortes):
    """Só decisões já confirmadas devem aparecer nesta conexão independente."""
    with closing(sqlite3.connect(fila.indice.as_uri() + "?mode=ro", uri=True, timeout=0)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert db.execute("SELECT versao FROM projeto").fetchall() == [(26,)]
        linhas = db.execute("SELECT rodada, dados, resumo FROM analises ORDER BY rodada").fetchall()
        assert [x[0] for x in linhas] == [1, 2]
        eventos = [e for e in json.loads(linhas[1][1])["eventos"] if e["instante"] >= 20]
        # Instantes pares reservados a leituras e recusas, ímpares às operações sob corte.
        auditoria = db.execute("""SELECT instante,acao,resultado FROM auditoria
            WHERE usuario='supervisor' AND alvo='exemplo/revisao' AND instante>=20
            AND acao GLOB 'analise_*' AND (instante%2=1 OR resultado='concluida') ORDER BY seq""").fetchall()
        esperados, trilha = [], []
        for fase in range(cortes):
            acao, itens = ACOES[fase // 2]
            t = 21 + 2 * fase
            trilha.append((t, "analise_" + acao, "iniciada"))
            if fase % 2 == 0:
                continue
            trilha.append((t, "analise_" + acao, "concluida"))
            refs = [f"r{int(item[4:]):05}" for item in itens or ()]
            if acao == "incluir-lote":
                esperados.extend((t, "incluir", ref) for ref in refs)
            else:
                esperados.append((t, acao, refs or None))
        assert trilha == auditoria
        assert all(e["usuario"] == e["etapa"] == "supervisor" for e in eventos)
        assert [(e["instante"], e["acao"], e.get("ref", e.get("refs"))) for e in eventos] == esperados
        return dict(referencia=linhas[0][2], candidata=linhas[1][2],
                    inclusoes=sum(e["acao"] == "incluir" for e in eventos),
                    concluidas=sum(a[2] == "concluida" for a in auditoria))


def cobertura(fila, s, manuais):
    c = fila.cobertura(*PAR, s["rodada"], pedido=s["pedido"])
    primeira = s["rodada"] == 1
    assert c["rodadas"] == ([1] if primeira else [1, 2])
    assert all(c[k] == s[k] for k in ("anterior", "atual", "rodada", "estado", "pedido", "expirou"))
    anteriores = set() if primeira else set(CEM + UM) - set(manuais)
    livres = anteriores.union(SEM_ALERTA) if c["estado"] == "revisao" else set()
    assert c["resumo"] == dict(itens=111, mudancas=107, estaveis=4, automaticas=105 if primeira else 4,
                               manuais=len(manuais), anteriores=len(anteriores), sem_alerta=2,
                               disponiveis=len(livres))
    linhas = {l["item"]: l for l in c["linhas"]}
    assert len(c["linhas"]) == 107 and linhas.keys() == set(COMUNS + UM + CEM + SEM_ALERTA)
    assert {i for i, l in linhas.items() if l["incluivel"]} == livres
    assert {i for i, l in linhas.items() if l["situacao"] == "anterior"} == anteriores
    assert {i for i, l in linhas.items() if l["situacao"] == "manual"} == set(manuais)
    assert {i for i, l in linhas.items() if l["situacao"] == "sem_alerta"} == set(SEM_ALERTA)
    assert linhas["SKU-001"]["variacao"] == 1 and linhas["SKU-003"]["variacao"] == -5
    assert linhas["SKU-006"]["motivo"] == "recuperado" and linhas["SKU-006"]["variacao"] is None
    assert all(linhas[i]["historico"] == [] for i in SEM_ALERTA)
    por_item = {a["item"]: a for a in s["achados"]}
    for item in UM + CEM:
        l = linhas[item]
        assert l["motivo"] == "entrou" and l["variacao"] is None
        hist = l["historico"]
        assert [h["rodada"] for h in hist] == ([1, 2] if item in manuais else [1])
        assert hist[0]["prioridade_humana"] == "alta" and hist[0]["etapa"] == "integridade"
        if item in manuais:
            assert hist[1]["etapa"] == "supervisor"
            assert hist[1]["prioridade_humana"] == por_item[item].get("prioridade_humana")
    return c


def conferir(fila, a, b, etapa):
    manuais = [[], CEM, CEM + UM][min(etapa, 2)]
    assert a["estado"] == "concluida" and a["conferencia"]["altas"] == 101
    assert b["estado"] == ("concluida" if etapa == len(ACOES) else "revisao")
    assert b["conferencia"]["pendentes"] == [0, 100, 101, 1, 0, 0][etapa]
    assert b["inclusoes"] == len(manuais)
    marcas = dict.fromkeys(COMUNS + (CEM if etapa >= 3 else []), "normal")
    if etapa >= 4:
        marcas[UM[0]] = "alta"
    assert {r["item"]: r["prioridade_humana"] for r in b["achados"] if "prioridade_humana" in r} == marcas
    for i, s in enumerate((a, b), 1):
        assert (s["rodada"], s["versao"], s["teto"], s["saldo"], s["pareceres"]) == (i, i, 3, 1, 2)
        assert [t["provedor"] for t in s["tentativas"]] == (["acp", "processo"] if i == 1 else ["processo", "acp"])
        assert all(t["estado"] == t["estado_triagem"] == "confirmada" for t in s["tentativas"])
    ref = cobertura(fila, a, [])
    cobertura(fila, b, manuais)
    r = fila.comparar_rodadas(*PAR, 1, 2, pedido_referencia=a["pedido"], pedido_candidata=b["pedido"])
    assert r["mesma_base"] and r["resumo"]["altas_referencia"] == 101
    assert r["resumo"]["altas_ausentes"] == r["resumo"]["recuperaveis"] == 101 - len(manuais)
    dados = [a, ref, b["tentativas"], [x for x in b["achados"] if x["etapa"] != "supervisor"]]
    for nome, total in zip(PAR, (10, 110)):
        s = fila.ver(nome)
        assert (s["estado"], s["leituras"], s["consolidacoes"]) == ("concluida", total, 1)
        dados.extend((s["pedido"], s["resultados"]))
    return sha256(json.dumps(dados, sort_keys=True).encode()).hexdigest()


def rejeitar_invalidas(sup, fase, b, atual):
    # O item impróprio no final da lista não pode deixar os demais registrados.
    if fase == 0:
        invalidas = [
            ([], ValueError), (CEM + UM, ValueError),
            (CEM[:-1] + [COMUNS[0]], PermissionError),  # Já alertado.
            (CEM[:-1] + ["SKU-010"], PermissionError),  # Sem mudança.
            (CEM[:-1] + ["SKU-999"], ValueError),       # Fora dos relatórios.
            (CEM[:-1] + CEM[:1], ValueError),           # Repetido.
        ]
    else:
        invalidas = [(UM + CEM[:1], PermissionError)]   # Uma nova e outra já incluída.
    for selecao, erro in invalidas:
        recusar(sup.analise, *PAR, "incluir-lote", pedido=b["pedido"], itens=selecao, erro=erro)
        assert banco(sup, fase) == atual and sup.analise(*PAR) == b


def executar(fase):
    assert os.geteuid() == 65534 and set(os.listdir("/sys/class/net")) == {"lo"}
    sys.path.insert(0, "/app/WOLF.pyzw")
    from extensions.local import triagem
    from wolf_engine import LocalConnector
    from packages.core import VERSAO
    from packages.providers import acp
    from packages.agents import analise
    from packages.orchestration.fila import Fila

    assert VERSAO == "0.22.0"
    entrada = json.load(sys.stdin)
    etapa = fase // 2
    agora = 0

    def abrir():
        return Fila("/tmp/estado", "sintetico", "alpha", relogio=lambda: agora)

    if fase == 0:
        op, sup = abrir(), abrir()
        preparar(abrir(), op, sup, entrada["contas"])
    agora = 20 + 2 * fase

    with (patch.object(LocalConnector, "call", side_effect=AssertionError("Releitura")) as fonte,
          patch("packages.orchestration.fila.importar", side_effect=AssertionError("Nova importação")) as arquivo,
          patch.object(analise, "despachar", side_effect=AssertionError("Novo parecer")) as local,
          patch.object(acp, "despachar", side_effect=AssertionError("Novo despacho ACP")) as remoto,
          patch.object(triagem, "classificar", side_effect=AssertionError("Nova triagem")) as modelo):
        def sem_chamadas():
            for observador in (fonte, arquivo, local, remoto, modelo):
                observador.assert_not_called()

        if fase:
            op, sup = abrir(), abrir()
            recusar(sup.cobertura, *PAR, 2)
            recusar(op.analise, *PAR)
            op.entrar("operador", entrada["contas"]["operador"])
            sup.entrar("supervisor", entrada["contas"]["supervisor"])
        a, b = (sup.analise(*PAR, rodada=i) for i in (1, 2))
        atual = banco(sup, fase)
        assert (atual["referencia"], atual["candidata"]) == (a["pedido"], b["pedido"])
        prova = conferir(sup, a, b, etapa)
        if fase:
            assert atual == entrada["banco"] and prova == entrada["prova"]
            anterior = entrada["pedido"]
            assert (anterior == b["pedido"]) == bool(fase % 2)
            if not fase % 2:
                acao, itens = ACOES[etapa - 1]
                recusar(sup.analise, *PAR, acao, pedido=anterior, itens=itens)
                recusar(sup.cobertura, *PAR, 2, pedido=anterior)
                recusar(sup.comparar_rodadas, *PAR, 1, 2, pedido_candidata=anterior)
        if etapa in (1, 2, 3):
            recusar(sup.analise, *PAR, "aprovar", pedido=b["pedido"])
        if fase in (0, 2):
            rejeitar_invalidas(sup, fase, b, atual)
        if fase < CORTES:
            acao, itens = ACOES[etapa]
            selecao = itens and itens[::-1]
            recusar(op.analise, *PAR, acao, pedido=b["pedido"], itens=selecao)
            agora += 1
            vistos = []

            def interromper(ponto, nome):
                assert nome == "supervisor"
                vistos.append(ponto)
                assert vistos == PONTOS[:len(vistos)]
                if ponto == PONTOS[fase % 2]:
                    registro = banco(sup, fase + 1)
                    sem_chamadas()
                    print(json.dumps(dict(fase=fase, acao=acao, ponto=ponto, pedido=b["pedido"],
                                          prova=prova, banco=registro)), flush=True)
                    os.kill(os.getpid(), signal.SIGKILL)

            sup.analise(*PAR, acao, pedido=b["pedido"], itens=selecao, corte=interromper)
            raise AssertionError("Barreira não atingida.")
        recusar(sup.analise, *PAR, "aprovar", pedido=b["pedido"])
        recusar(sup.analise, *PAR, "incluir-lote", pedido=b["pedido"], itens=SEM_ALERTA)
        assert op.analise(*PAR, rodada=1) == a and op.analise(*PAR) == b
        for s in (a, b):
            for t in s["tentativas"]:
                for campo in ("reserva", "recibo"):
                    r = op.conferir_tentativa(*PAR, s["rodada"], t[campo])
                    assert (r["tipo"], r["desfecho"]) == (campo, "confirmada")
        assert banco(sup, fase) == atual
        sem_chamadas()
        print(json.dumps(dict(wolf=VERSAO, python=sys.version.split()[0], sqlite=sqlite3.sqlite_version,
                              conclusoes=atual["concluidas"], inclusoes=atual["inclusoes"],
                              leituras=120, recibos=4, releituras=0)))


def testar():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from ensaios.cortes_analise import CSV
    from ensaios.disputa_executor import volume
    from scripts.empacotar import ROOT, aplicativo
    from ensaios.hermes_acp.ponte import docker, _parar
    from ensaios.validar import IMAGE

    app = aplicativo()
    print("WOLF.pyzw", sha256(app).hexdigest(), flush=True)
    with TemporaryDirectory(prefix="wolf-cobertura-") as tmp:
        pasta = Path(tmp) / "app"
        pasta.mkdir()
        (pasta / "WOLF.pyzw").write_bytes(app)
        (pasta / "cortar.py").write_bytes(Path(__file__).read_bytes())
        for nome, esperado in CSV.items():
            arquivo = ROOT / "fixtures" / f"catalogo-{nome}.csv"
            bruto = arquivo.read_bytes().replace(b"\r\n", b"\n")
            assert sha256(bruto).hexdigest() == esperado
            if nome == "revisao":
                bruto = bruto.rstrip(b"\n") + b"\n" + "".join(f"{item};1\n" for item in CEM).encode()
                print("CSV ampliado", sha256(bruto).hexdigest(), flush=True)
            (pasta / arquivo.name).write_bytes(bruto)
        comando, env = docker(tmp)

        def cliente(*args, dados=None):
            return subprocess.run([*comando, *args], env=env, capture_output=True, timeout=120,
                                  input=dados, stdin=subprocess.DEVNULL if dados is None else None)

        with volume(cliente) as nome:
            dados = dict(contas={p: token_urlsafe(24) for p in ("operador", "supervisor")})
            for fase in range(CORTES + 1):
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
                if r.returncode != (137 if fase < CORTES else 0):
                    erro = r.stderr.decode(errors="replace")
                    linhas = re.findall(r'File "(?:.*/)?([a-z_]+\.py)", line (\d+)', erro)
                    tipos = re.findall(r'^(\w+(?:Error|Exception))', erro, flags=re.MULTILINE)
                    raise RuntimeError((fase, r.returncode, linhas, tipos))
                resultado = json.loads(r.stdout)
                if fase < CORTES:
                    acao, itens = ACOES[fase // 2]
                    assert (resultado["fase"], resultado["acao"], resultado["ponto"]) == (fase, acao, PONTOS[fase % 2])
                    dados.update(resultado)
                    print(fase, acao, len(itens or ()), PONTOS[fase % 2], 137, "inclusoes",
                          resultado["banco"]["inclusoes"], "conclusoes", resultado["banco"]["concluidas"], flush=True)
                else:
                    print(fase, r.returncode, resultado)
    print("OK. Volume descartado.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Habilite as verificações do Python.")
    if Path(__file__).resolve() == Path("/app/cortar.py"):
        executar(int(sys.argv[1]))
    elif sys.argv[1:]:
        raise SystemExit("Use cortes_cobertura.py sem argumentos.")
    else:
        try:
            testar()
        except (OSError, subprocess.SubprocessError):
            raise SystemExit("Falha de acesso ao ambiente local ou prazo esgotado.") from None
