"""Seis interrupções do aplicativo no mesmo volume, com duas trocas de provedor e aprovação."""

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
FONTES = (*PAR, "base")
ETAPAS = ("integridade", "variacao")
DECISOES = [("redirecionar", e) for e in ETAPAS] + [("aprovar", "supervisor")]
PONTOS = ("antes_commit", "apos_commit")
CORTES = [(a, e, p) for a, e in DECISOES for p in PONTOS]
PERFIS = {
    "integridade": dict(provedor="acp", alternativa="processo", modelo="cobertura", timeout=30, triagem="bayes:padrao"),
    "variacao": dict(provedor="local", alternativa="acp", modelo="limiar", timeout=30, triagem="vizinhos:k3"),
}


def negar(acao, *args, **opcoes):
    try:
        acao(*args, **opcoes)
    except PermissionError:
        return
    raise AssertionError("Operação indevida aceita.")


def preparar(gestor, contas):
    for codigo in FONTES:
        s = gestor.nova(codigo, arquivo=Path("/app") / f"catalogo-{codigo}.csv")
        s = gestor.agir(codigo, "autorizar", s["pedido"])
        s = gestor.processar(codigo, s["pedido"])
        assert (s["estado"], s["leituras"]) == ("aprovacao", 10)
        gestor.agir(codigo, "aprovar", s["pedido"])
    gestor.proteger("gestor", contas["gestor"])
    for papel in ("operador", "supervisor"):
        gestor.operador("criar", papel, papel, contas[papel])
    gestor.configurar_time("dupla", PERFIS, 3)


def banco(fila, cortes):
    """Visibilidade de outra conexão durante um corte e depois da reabertura."""
    with closing(sqlite3.connect(fila.indice.as_uri() + "?mode=ro", uri=True, timeout=0)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        formato, = db.execute("SELECT versao FROM projeto").fetchone()
        assert formato == (10 if cortes < 2 else 30)
        (rodada, dados, pedido), = db.execute("SELECT rodada,dados,resumo FROM analises").fetchall()
        assert rodada == 1
        eventos = json.loads(dados)["eventos"]
        trilha = db.execute("""SELECT instante,acao,resultado FROM auditoria WHERE alvo='exemplo/revisao'
              AND usuario='supervisor' AND acao IN ('analise_redirecionar','analise_aprovar')
              AND (instante%2=1 OR resultado='concluida') ORDER BY seq""").fetchall()
        restritas = db.execute("""SELECT instante,usuario,acao,resultado FROM auditoria WHERE alvo='exemplo/revisao'
              AND usuario IN ('operador','gestor') AND acao IN ('analise_redirecionar','analise_aprovar')
              ORDER BY seq""").fetchall()

    # Cada operação destinada ao corte tem instante ímpar exclusivo. Recusas e passos são pares.
    esperada = []
    for i, (acao, _, ponto) in enumerate(CORTES[:cortes]):
        esperada.append((21 + 2 * i, "analise_" + acao, "iniciada"))
        if ponto == "apos_commit":
            esperada.append((21 + 2 * i, "analise_" + acao, "concluida"))
    assert trilha == esperada
    assert restritas == [(20 + 2 * i, papel, "analise_" + acao, "negada")
                         for i, (acao, _, _) in enumerate(CORTES[:cortes]) for papel in ("operador", "gestor")]
    sequencia = [("criar", "supervisor", "operador", 0)]
    for i, etapa in enumerate(ETAPAS):
        if cortes >= 2 + 2 * i:
            sequencia.append(("redirecionar", etapa, "supervisor", 23 + 4 * i))
        if cortes >= 3 + 2 * i:
            sequencia.extend((acao, etapa, "operador", 24 + 4 * i) for acao in ("reservar", "confirmar"))
    if cortes >= 5:
        sequencia.append(("confirmar", "consolidacao", "operador", 28))
    if cortes == 6:
        sequencia.append(("aprovar", "supervisor", "supervisor", 31))
    assert [(e["acao"], e["etapa"], e["usuario"], e["instante"]) for e in eventos] == sequencia
    if cortes >= 2:
        assert all(re.fullmatch("[a-f0-9]{64}", e["selo"]) for e in eventos[1:])
    return dict(pedido=pedido, formato=formato, rotas=sum(e["acao"] == "redirecionar" for e in eventos),
                reservas=sum(e["acao"] == "reservar" for e in eventos),
                conclusoes=sum(t[2] == "concluida" for t in trilha), recusas_papel=len(restritas))


def conferir(fila, s, decisoes, pareceres):
    assert (s["rodada"], s["equipe"], s["versao"], s["perfis"], s["base"]) == (1, "dupla", 1, PERFIS, "base")
    assert (s["teto"], s["saldo"], s["pareceres"], len(s["tentativas"])) == (3, 3 - pareceres, pareceres, pareceres)
    assert s["leituras"] == s["chamadas_externas"] == 0
    trocas = []
    for i, etapa in enumerate(ETAPAS[:decisoes]):
        p = PERFIS[etapa]
        trocas.append(dict(etapa=etapa, de=p["provedor"], para=p["alternativa"],
                           instante=23 + 4 * i, usuario="supervisor"))
    assert s.get("redirecionamentos", []) == trocas
    disponivel = None
    if pareceres < 2:
        etapa = ETAPAS[pareceres]
        p = PERFIS[etapa]
        assert s["estado"] == "pronta"
        assert s["proximo_provedor"] == (p["provedor"] if decisoes == pareceres else p["alternativa"])
        if decisoes == pareceres:
            disponivel = dict(etapa=etapa, de=p["provedor"], para=p["alternativa"],
                              modelo=p["modelo"], timeout=p["timeout"])
    else:
        assert s["estado"] == ("concluida" if decisoes == 3 else "revisao")
        assert s["proximo_provedor"] is None
        assert sorted(a["item"] for a in s["achados"]) == ["SKU-003", "SKU-005", "SKU-006", "SKU-007", "SKU-009"]
    assert s.get("alternativa_disponivel") == disponivel
    consultas = [] if not pareceres else [dict(item="SKU-006", origem="missing", qualidade_base="known",
                                              valor_base=8, depois=2, motivo=None if pareceres == 1 else "queda",
                                              estado="pendente" if pareceres == 1 else "respondida")]
    assert s["consultas"] == consultas
    for i, t in enumerate(s["tentativas"]):
        etapa = ETAPAS[i]
        p = PERFIS[etapa]
        assert (t["numero"], t["usuario"], t["etapa"], t["provedor"]) == (i + 1, "operador", etapa, p["alternativa"])
        assert (t["executor"], t["modelo"], t["triagem"]) == ("wolf-" + p["alternativa"], p["modelo"], p["triagem"])
        assert t["estado"] == t["estado_triagem"] == "confirmada" and t["reserva"] != t["recibo"]
        for campo in ("reserva", "recibo"):
            r = fila.conferir_tentativa(*PAR, 1, t[campo])
            assert (r["tipo"], r["desfecho"], r["provedor"]) == (campo, "confirmada", p["alternativa"])
    nova, = fila.times()
    assert (nova["versao"], nova["teto"]) == (2, 4) and nova["perfis"] != PERFIS
    prova = [s["tentativas"], s["achados"], s["consultas"], nova]
    for codigo in FONTES:
        fonte = fila.ver(codigo)
        assert (fonte["estado"], fonte["leituras"], fonte["consolidacoes"]) == ("concluida", 10, 1)
        prova.extend([fonte["pedido"], fonte["resultados"]])
    return sha256(json.dumps(prova, sort_keys=True).encode()).hexdigest()


def enviar(fila, acao, etapa, pedido, corte=None):
    opcoes = dict(rodada=1, item=etapa) if acao == "redirecionar" else {}
    return fila.analise(*PAR, acao, pedido=pedido, corte=corte, **opcoes)



def executar(fase):
    assert os.geteuid() == 65534 and set(os.listdir("/sys/class/net")) == {"lo"}
    sys.path.insert(0, "/app/WOLF.pyzw")
    from extensions.local import triagem
    from wolf_engine import LocalConnector
    from packages.core import VERSAO
    from packages.providers import acp
    from packages.agents import analise
    from packages.orchestration.fila import Fila
    from packages.agents.roteamento import consumo

    assert VERSAO == "0.22.0"
    entrada = json.load(sys.stdin)
    contas = entrada["contas"]
    decisoes = fase // 2
    agora = 0

    def abrir():
        return Fila("/tmp/estado", "sintetico", "alpha", relogio=lambda: agora)

    if fase == 0:
        gestor = abrir()
        preparar(gestor, contas)
    else:
        agora = 20 + 2 * fase

    with (patch.object(LocalConnector, "call", side_effect=AssertionError("Releitura")) as fonte,
          patch("packages.orchestration.fila.importar", side_effect=AssertionError("Nova importação")) as arquivo,
          patch.object(analise, "despachar", wraps=analise.despachar) as local,
          patch.object(acp, "despachar", wraps=acp.despachar) as remoto,
          patch.object(triagem, "classificar", wraps=triagem.classificar) as modelo):
        def observar():
            fonte.assert_not_called()
            arquivo.assert_not_called()
            assert [c.args[:2] for c in local.call_args_list] == ([("processo", "integridade")] if fase == 2 else [])
            assert [c.args[0] for c in remoto.call_args_list] == (["variacao"] if fase == 4 else [])
            esperado = []
            if fase == 2:
                assert local.call_args.kwargs["consulta"] == []
                esperado = [("bayes:padrao", "integridade")]
            if fase == 4:
                assert remoto.call_args.kwargs["consulta"] == [["r00006", "known", 8, "known", 2]]
                esperado = [("vizinhos:k3", "variacao")]
            assert [c.args[:2] for c in modelo.call_args_list] == esperado

        op, sup = abrir(), abrir()
        if fase:
            gestor = abrir()
            negar(gestor.listar)
            gestor.entrar("gestor", contas["gestor"])
        negar(op.analise, *PAR)
        negar(sup.analise, *PAR)
        op.entrar("operador", contas["operador"])
        sup.entrar("supervisor", contas["supervisor"])
        if fase == 0:
            op.analise(*PAR, "criar", equipe="dupla", versao=1, base="base")
            novos = {e: dict(p, alternativa=None) for e, p in PERFIS.items()}
            gestor.configurar_time("dupla", novos, 4, versao=1)
            agora = 20

        atual = banco(sup, fase)
        s = op.analise(*PAR, rodada=1)
        assert s["pedido"] == atual["pedido"]
        prova = conferir(sup, s, decisoes, atual["reservas"])
        if fase:
            assert atual == entrada["banco"] and prova == entrada["prova"]
            anterior = entrada["pedido"]
            assert (anterior == s["pedido"]) == bool(fase % 2)
            if not fase % 2:
                acao, etapa, _ = CORTES[fase - 1]
                negar(enviar, sup, acao, etapa, anterior)
                negar(op.analise, *PAR, "passo", pedido=anterior)
                negar(enviar, sup, acao, etapa, s["pedido"])

        # Somente o operador com o pedido atualizado pode despachar, uma etapa por vez.
        for observador in (local, remoto, modelo):
            observador.assert_not_called()
        if fase in (2, 4):
            anteriores = s["tentativas"]
            comando = "passo" if fase == 2 else "processar"
            s = op.analise(*PAR, comando, pedido=s["pedido"])
            assert s["tentativas"][:len(anteriores)] == anteriores
            prova = conferir(sup, s, decisoes, decisoes)

        if fase < len(CORTES):
            acao, etapa, ponto = CORTES[fase]
            for fila in (op, gestor):
                negar(enviar, fila, acao, etapa, s["pedido"])
            if acao == "redirecionar":
                negar(enviar, sup, acao, ETAPAS[1 - decisoes], s["pedido"])
                negar(sup.analise, *PAR, acao, item=etapa, rodada=2, pedido=s["pedido"])
            assert op.analise(*PAR) == s
            agora += 1
            vistos = []

            def interromper(limite, nome):
                assert nome == etapa
                vistos.append(limite)
                assert tuple(vistos) == PONTOS[:len(vistos)]
                if limite == ponto:
                    registro = banco(sup, fase + 1)
                    observar()
                    print(json.dumps(dict(corte=CORTES[fase], banco=registro, prova=prova, pedido=s["pedido"])),
                          flush=True)
                    os.kill(os.getpid(), signal.SIGKILL)

            enviar(sup, acao, etapa, s["pedido"], corte=interromper)
            raise AssertionError("Barreira não atingida.")

        for etapa in ETAPAS:
            negar(enviar, sup, "redirecionar", etapa, s["pedido"])
        assert s == op.analise(*PAR) == sup.analise(*PAR, rodada=1)
        gasto = consumo(op.revisoes())
        assert [g["etapa"] for g in gasto] == list(ETAPAS)
        for g in gasto:
            assert (g["versao"], g["provedor"]) == (1, PERFIS[g["etapa"]]["alternativa"])
            assert (g["reservas"], g["confirmadas"], g["sem_recibo"], g["falhas"]) == (1, 1, 0, 0)
        assert banco(sup, fase) == atual
        observar()
        print(json.dumps(dict(wolf=VERSAO, python=sys.version.split()[0], sqlite=sqlite3.sqlite_version,
                              conclusoes=atual["conclusoes"], rotas=atual["rotas"], saldo=s["saldo"],
                              recusas_papel=atual["recusas_papel"], leituras=30,
                              recibos=len(s["tentativas"]), releituras=0)))


def testar():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from ensaios.cortes_analise import CSV
    from ensaios.disputa_executor import volume
    from scripts.empacotar import ROOT, aplicativo
    from ensaios.hermes_acp.ponte import docker, _parar
    from ensaios.validar import IMAGE

    app = aplicativo()
    print("WOLF.pyzw", sha256(app).hexdigest(), flush=True)
    with TemporaryDirectory(prefix="wolf-rotas-") as tmp:
        pasta = Path(tmp) / "app"
        pasta.mkdir()
        (pasta / "WOLF.pyzw").write_bytes(app)
        (pasta / "cortar.py").write_bytes(Path(__file__).read_bytes())
        arquivos = dict(CSV, base="d8877f4b093dc2ffed248413535cab22c6c1cb961a9c3eb2c180d06bcf8eb8a2")
        for nome, esperado in arquivos.items():
            arquivo = ROOT / "fixtures" / f"catalogo-{nome}.csv"
            bruto = arquivo.read_bytes().replace(b"\r\n", b"\n")
            assert sha256(bruto).hexdigest() == esperado
            (pasta / arquivo.name).write_bytes(bruto)
        comando, env = docker(tmp)

        def cliente(*args, dados=None):
            return subprocess.run([*comando, *args], env=env, capture_output=True, timeout=120,
                                  input=dados, stdin=subprocess.DEVNULL if dados is None else None)

        with volume(cliente) as nome:
            dados = dict(contas={p: token_urlsafe(24) for p in ("gestor", "operador", "supervisor")})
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
                    raise SystemExit(f"Falha na fase {fase}. Saída {r.returncode}. {linhas!r} {tipos!r}")
                resultado = json.loads(r.stdout)
                if fase < len(CORTES):
                    assert tuple(resultado["corte"]) == CORTES[fase]
                    dados.update(resultado)
                    registro = resultado["banco"]
                    print(fase, *CORTES[fase], 137, "formato", registro["formato"], "rotas", registro["rotas"],
                          "reservas", registro["reservas"], "conclusoes", registro["conclusoes"], flush=True)
                else:
                    print(fase, r.returncode, resultado)
    print("OK. Volume descartado.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Habilite as verificações do Python.")
    if Path(__file__).resolve() == Path("/app/cortar.py"):
        executar(int(sys.argv[1]))
    elif sys.argv[1:]:
        raise SystemExit("Use cortes_rotas.py sem argumentos.")
    else:
        try:
            testar()
        except (OSError, subprocess.SubprocessError):
            raise SystemExit("Falha de acesso ao ambiente local ou prazo esgotado.") from None
