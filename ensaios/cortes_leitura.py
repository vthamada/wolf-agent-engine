"""Cortes reais entre a resposta da fonte, o registro da decisão e a retomada da coleta."""

from hashlib import sha256
from inspect import getsource
from io import BytesIO
import json
from pathlib import Path
import re
from secrets import token_urlsafe
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZipFile


def filho():
    from contextlib import closing, contextmanager
    from hashlib import sha256
    import json
    import os
    from pathlib import Path
    import re
    from secrets import token_urlsafe
    import signal
    import sqlite3
    import sys
    from unittest.mock import patch

    assert os.geteuid() == 65534 and set(os.listdir("/sys/class/net")) == {"lo"}
    sys.path.insert(0, "/app/WOLF.pyzw")
    from wolf_engine import LocalConnector
    from packages.core import VERSAO
    from packages.orchestration.fila import Fila

    assert VERSAO == "0.22.0"
    caso, fonte, alvo, ponto, indice = sys.argv[1:]
    dados = json.load(sys.stdin)
    codigo = "batch-01"
    acao = "recuperar_leitura"
    fase = int(indice)
    decisoes, passo = divmod(fase, 3)
    # A decisão é confirmada dois segundos depois da leitura. Verificar a espera
    # ainda nesse instante antes de saltar para o próximo envio autorizado.
    agora = fase - int(decisoes > 0 and passo == 0)
    chamadas = []

    def abrir():
        return Fila(Path("/tmp") / caso, "sintetico", "alpha", relogio=lambda: agora)

    def negar(funcao, *args):
        try:
            funcao(*args)
        except PermissionError:
            return
        raise AssertionError("Pedido indevido aceito.")

    def resumo(objeto):
        return sha256(json.dumps(objeto, sort_keys=True).encode()).hexdigest()

    @contextmanager
    def ler(arquivo):
        with closing(sqlite3.connect(arquivo.as_uri() + "?mode=ro", uri=True, timeout=0)) as db:
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            assert not db.execute("PRAGMA foreign_key_check").fetchall()
            yield db

    def banco(total, corte=None):
        """Outro leitor confere separadamente o índice, a missão e a cota."""
        with ler(op.indice) as db:
            cota, = db.execute("SELECT cotas FROM projeto").fetchone()
            auditoria = db.execute("""SELECT instante,usuario,resultado FROM auditoria
                                     WHERE acao=? AND alvo=? ORDER BY seq""", (acao, codigo)).fetchall()
        with ler(op.pasta / cota) as db:
            reservas = db.execute("""SELECT inicio,fim,desfecho,retry_at,unidades FROM reserva ORDER BY rowid""").fetchall()
        arquivo, = op.pasta.rglob("missao.sqlite")
        with ler(arquivo) as db:
            fluxo, = db.execute("SELECT dados FROM fluxo WHERE id=1").fetchone()
            trilha = [json.loads(r[0]) for r in db.execute("SELECT evento FROM trilha ORDER BY seq")]
            tentativas = db.execute("SELECT item,number,started_at,outcome,retry_at FROM attempt ORDER BY item,number").fetchall()
            resultados = db.execute("SELECT item,quality,value FROM result ORDER BY item").fetchall()

        atos = [e for e in trilha if e.get("acao") == acao]
        instantes = [3 * n + 2 for n in range(total)]
        assert [(e["time"], e["autor"], e["usuario"]) for e in atos] == [
            (t, "supervisor", "decisao") for t in instantes]
        assert [(t, u) for t, u, r in auditoria if r == "concluida"] == [(t, "decisao") for t in instantes]
        for e in atos:
            assert (e["item"], e["attempt"], e["time"] - 2, e["outcome"], e["retry_at"]) in tentativas
        if corte and corte[0] in ("antes_commit", "apos_commit"):
            assert (3 * decisoes + 1, "execucao", "negada") in auditoria
        assert len(tentativas) == len(reservas) and all(r[-1] == 1 for r in reservas)
        leituras = [(e["item"], e["attempt"], e["time"], e["outcome"]) for e in trilha if "tool" in e]
        if corte:
            limite, item, numero, desfecho, prazo = corte
            gravado = limite == "apos_commit"
            inicio = (numero - 1) * 3
            assert tentativas[-1] == (item, numero, inicio, desfecho if gravado else "reserved",
                                      prazo if gravado else None)
            if limite == "before_call":
                assert reservas[-1] == (inicio, None, None, None, 1) and len(leituras) == len(reservas) - 1
            else:
                assert reservas[-1] == (inicio, inicio, "429" if prazo else "ok", prazo, 1)
                assert len(leituras) == len(reservas) and leituras[-1] == (item, numero, inicio, desfecho)
            if limite in ("antes_commit", "apos_commit"):
                assert auditoria[-1] == (agora, "decisao", "concluida" if gravado else "iniciada")
            final = gravado and (not prazo or numero == 3)
            assert len(resultados) == int(item[1:]) - 1 + int(final)
            if final:
                assert resultados[-1][:2] == (item, "failed" if prazo else desfecho)
            elif resultados:
                assert resultados[-1][0] < item
        return dict(assinatura=resumo([fluxo, trilha, auditoria, reservas, tentativas, resultados]),
                    decisoes=total, leituras=len(leituras), confirmados=len(resultados), reservas=len(reservas))

    conector = LocalConnector.call

    def observar(self, projeto, ferramenta, item, numero, instante):
        assert self.scope == ("alpha", codigo, "v1") and (projeto, ferramenta, instante) == ("alpha", "read_item", agora)
        chamadas.append([item, numero, instante])
        return conector(self, projeto, ferramenta, item, numero, instante)

    def cortar(limite, item, numero, desfecho, prazo):
        if item != alvo or limite != ponto:
            return
        assert numero == decisoes + 1
        corte = [limite, item, numero, desfecho, prazo]
        if passo:
            assert corte[1:] == dados["corte"][1:] and not chamadas
        visivel = banco(decisoes + int(limite == "apos_commit"), corte)
        print(json.dumps(dict(corte=corte, visivel=visivel, envio=envio, chamadas=chamadas)), flush=True)
        os.kill(os.getpid(), signal.SIGKILL)

    with patch.object(LocalConnector, "call", observar):
        op, sup = abrir(), abrir()
        if fase == 0:
            gestor = abrir()
            gestor.proteger("gestor", token_urlsafe(24))
            gestor.operador("criar", "execucao", "operador", dados["op"])
            gestor.operador("criar", "decisao", "supervisor", dados["sup"])
            gestor.sair()
        negar(op.coleta, codigo)
        op.entrar("execucao", dados["op"])
        sup.entrar("decisao", dados["sup"])
        if fase == 0:
            nova = op.nova(codigo, fonte=fonte)
            sup.agir(codigo, "autorizar", nova["pedido"])
            envio = None
        else:
            registro = banco(decisoes)
            assert registro == dados["visivel"]
            s = op.ver(codigo)
            c = sup.coleta(codigo)
            assert c["pedido"] == s["pedido"] and s["intervencoes"] == 1 + decisoes
            assert all(c[k] == registro[k] for k in ("leituras", "reservas", "confirmados"))
            assert op.cota()["gasto"] == c["reservas"] and not chamadas
            r = c.get("recuperavel")
            assert bool(s.get("leitura_recuperavel")) == bool(r)
            if caso == "pendente":
                assert r is None and c["pendentes"] == 1 and sup.ver(codigo)["acoes"] == ["reconciliar_cota"]
                negar(sup.recuperar_leitura, codigo, c["pedido"], "0" * 64)
                negar(op.processar, codigo, c["pedido"])
                assert sup.coleta(codigo) == c and not chamadas
                assert banco(0)["decisoes"] == 0
                print(json.dumps(dict(chamadas=[], pendentes=1, leituras=c["leituras"], confirmados=c["confirmados"])))
                return
            if passo:
                _, item, numero, desfecho, prazo = dados["corte"]
                assert (r["item"], r["numero"], r["leitura"], r["proximo"]) == (item, numero, desfecho, prazo)
                comprovante = r["comprovante"]
                assert re.fullmatch("[0-9a-f]{64}", comprovante)
                envio = [c["pedido"], comprovante]
                if passo == 1:
                    negar(op.recuperar_leitura, codigo, *envio)
                    adulterado = ("1" if comprovante[0] != "1" else "0") + comprovante[1:]
                    negar(sup.recuperar_leitura, codigo, c["pedido"], adulterado)
                    if decisoes:
                        # Há uma nova leitura válida. Recusar também as combinações cruzadas.
                        antigo, anterior = dados["envio"]
                        assert antigo != c["pedido"] and anterior != comprovante
                        negar(sup.recuperar_leitura, codigo, antigo, comprovante)
                        negar(sup.recuperar_leitura, codigo, c["pedido"], anterior)
                    assert sup.coleta(codigo) == c
                else:
                    assert envio == dados["envio"]
                sup.recuperar_leitura(codigo, *envio, corte=cortar)
                raise AssertionError("A decisão não atingiu a barreira.")

            assert r is None and c["incertas"] == 0 and c["pendentes"] == 0
            envio = dados["envio"]
            assert c["pedido"] != envio[0]
            negar(sup.recuperar_leitura, codigo, *envio)
            negar(sup.recuperar_leitura, codigo, c["pedido"], envio[1])
            negar(op.processar, codigo, envio[0])
            if fonte != "nenhuma":
                assert (s["estado"], s["proximo"], c["proximo"]) == ("espera", fase, fase)
                assert agora == fase - 1 and op.cota()["bloqueio"] == fase
                assert "avancar" not in s["acoes"]
                negar(op.processar, codigo, c["pedido"])
                assert op.rodada() == [] and sup.coleta(codigo) == c
                agora = fase
            assert not chamadas

        s = op.ver(codigo)
        assert "avancar" in s["acoes"]
        if ponto != "fim":
            op.agir(codigo, "avancar", s["pedido"], corte=cortar)
            raise AssertionError("A coleta não atingiu a barreira.")
        negar(op.processar, codigo, envio[0])
        final = op.processar(codigo, s["pedido"])
        assert final["estado"] == "aprovacao" and final["consolidacoes"] == 1
        assert final["resultados"][:len(s["resultados"])] == s["resultados"]
        final = sup.agir(codigo, "aprovar", final["pedido"])
        assert final["estado"] == "concluida" and final["chamadas"] == 0
        assert op.nova(codigo, fonte=fonte) == op.ver(codigo)
        c = sup.coleta(codigo)
        assert c.get("recuperavel") is None and c["incertas"] == c["pendentes"] == 0
        assert c["leituras"] == c["reservas"] == op.cota()["gasto"]
        assert len(set(r["item"] for r in final["resultados"])) == c["confirmados"] == 10
        registros = banco(decisoes)
        assert registros["leituras"] == registros["reservas"] == c["leituras"]
        assert registros["confirmados"] == 10
        trilha = [[e["item"], e["attempt"], e["time"]] for e in final["trilha"] if "tool" in e]
        print(json.dumps(dict(chamadas=chamadas, trilha=trilha, coleta=final["coleta"], decisoes=decisoes,
                              resultados=resumo(final["resultados"]), leituras=c["leituras"], retomada=agora,
                              python=sys.version.split()[0], sqlite=sqlite3.sqlite_version, wolf=VERSAO)))


def comparar(rodar, fixture, caso, fonte, alvo):
    """O verificador externo recebe o gabarito e compara chamadas, trilha e resultados."""
    pendente = caso == "pendente"
    permanente = fonte == "permanente"
    limite = 3 if permanente else 1
    cortes = ["before_call"] if pendente else ["before_commit", "antes_commit", "apos_commit"] * limite
    dados = dict(op=token_urlsafe(24), sup=token_urlsafe(24))
    chamadas = []
    for fase, ponto in enumerate(cortes + ["fim"]):
        saida = rodar(caso, fonte, alvo, ponto, fase, dados)
        chamadas.extend(saida.pop("chamadas"))
        if ponto != "fim":
            numero = fase // 3 + 1
            leitura = "reserved" if pendente else "missing" if caso == "ausente" else "known"
            prazo = None
            if fonte != "nenhuma":
                leitura, prazo = "rate_limited", numero * 3
            assert saida["corte"] == [ponto, alvo, numero, leitura, prazo]
            assert len(chamadas) == saida["visivel"]["leituras"]
            dados.update(saida)
            print(caso, numero, ponto, 137, "leituras", len(chamadas), "resultados", saida["visivel"]["confirmados"],
                  "decisoes", saida["visivel"]["decisoes"], flush=True)
    itens = fixture["project_a"]["items"]
    ids = [r["id"] for r in itens]
    posicao = ids.index(alvo)
    esperadas = [[i, 1, 0] for i in ids[:posicao + int(not pendente)]]
    if pendente:
        assert chamadas == esperadas and saida == dict(pendentes=1, leituras=4, confirmados=4)
    else:
        retomada = 2 if fonte == "nenhuma" else limite * 3
        if fonte == "transitoria":
            esperadas.append([alvo, 2, 3])
        if permanente:
            esperadas.extend([[alvo, 2, 3], [alvo, 3, 6]])
        esperadas.extend([i, 1, retomada] for i in ids[posicao + 1:])
        assert chamadas == esperadas == saida.pop("trilha")
        assert saida["decisoes"] == limite and saida["retomada"] == retomada
        assert saida["coleta"] == ("partial" if permanente else "complete")
        gabarito = (fixture["permanent_fault_case"] if permanente else fixture)["expected"]["project_a"]
        assert len(chamadas) == saida["leituras"] == (10 if fonte == "nenhuma" else gabarito["read_calls"])
        resultados = []
        for r in itens:
            item = r["id"]
            qualidade = "failed" if item in gabarito["failed"] else "missing" if item in gabarito["missing"] else "known"
            resultados.append(dict(item=item, quality=qualidade, value=r["value"] if qualidade == "known" else None))
        assert sha256(json.dumps(resultados, sort_keys=True).encode()).hexdigest() == saida.pop("resultados")
    print(caso, 0, saida, flush=True)


def testar():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from ensaios.cortes_lote import carregar_fixture
    from ensaios.disputa_executor import volume
    from scripts.empacotar import ROOT, aplicativo
    from ensaios.hermes_acp.ponte import docker, _parar
    from ensaios.validar import IMAGE

    fixture = carregar_fixture((ROOT / "fixtures/estudo-001.json").read_bytes())
    app = aplicativo()
    with ZipFile(BytesIO(app)) as z:
        assert b'"expected"' not in z.read("fixtures/estudo-001.json")
    print("WOLF.pyzw", sha256(app).hexdigest(), flush=True)
    with TemporaryDirectory(prefix="wolf-leitura-") as tmp:
        pasta = Path(tmp) / "app"
        pasta.mkdir()
        (pasta / "WOLF.pyzw").write_bytes(app)
        (pasta / "sonda.py").write_text(getsource(filho) + "\nfilho()\n", encoding="utf8")
        comando, env = docker(tmp)

        def cliente(*args, dados=None):
            return subprocess.run([*comando, *args], env=env, capture_output=True, timeout=120,
                                  input=dados, stdin=subprocess.DEVNULL if dados is None else None)

        with volume(cliente) as nome:
            def rodar(caso, fonte, alvo, ponto, fase, dados):
                cid = Path(tmp) / (uuid4().hex + ".cid")
                try:
                    r = cliente("run", "--rm", "-i", "--pull=never", "--init", "--read-only", "--network=none",
                                "--cidfile", str(cid), "--log-driver=none", "--cap-drop=ALL",
                                "--security-opt=no-new-privileges", "--cpus=1", "--memory=128m",
                                "--pids-limit=32", "--user=65534:65534", "-e", "HOME=/tmp",
                                "--mount", f"type=bind,source={pasta},target=/app,readonly",
                                "--mount", f"type=volume,source={nome},target=/tmp", IMAGE, "timeout", "-k", "2",
                                "100", "python", "-I", "-B", "-S", "/app/sonda.py", caso, fonte, alvo, ponto, str(fase),
                                dados=json.dumps(dados).encode())
                except (subprocess.TimeoutExpired, KeyboardInterrupt):
                    _parar(comando, env, cid)
                    raise
                if r.returncode != (0 if ponto == "fim" else 137):
                    erro = r.stderr.decode(errors="replace")
                    linhas = re.findall(r'File "(?:.*/)?([a-z_]+\.py)", line (\d+)', erro)
                    tipos = re.findall(r'^(\w+(?:Error|Exception))', erro, flags=re.MULTILINE)
                    raise SystemExit(f"Falha em {caso} na fase {fase}. Saída {r.returncode}. {linhas!r} {tipos!r}")
                return json.loads(r.stdout)

            for caso, fonte, alvo in (("conhecido", "nenhuma", "i05"), ("transitorio", "transitoria", "i05"),
                                     ("permanente", "permanente", "i05"), ("pendente", "nenhuma", "i05"),
                                     ("zero", "nenhuma", "i02"), ("ausente", "nenhuma", "i06")):
                comparar(rodar, fixture, caso, fonte, alvo)
    print("OK. Volume descartado.")


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:]:
        raise SystemExit("Use cortes_leitura.py sem argumentos nem otimização.")
    try:
        testar()
    except (OSError, subprocess.SubprocessError):
        raise SystemExit("Falha de acesso ao ambiente local ou prazo esgotado.") from None
