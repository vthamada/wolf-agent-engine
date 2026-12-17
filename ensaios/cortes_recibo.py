"""Prova de queda após o recibo da fonte e antes de encerrar a cota compartilhada."""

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
    a, b = "batch-01", "outra"
    fase = int(indice)
    decisoes, passo = divmod(fase, 3)
    # Verificar a disputa um segundo antes do prazo original em cada reabertura pós-commit.
    agora = fase - int(decisoes > 0 and not passo)
    chamadas = []
    envio = dados.get("envio")

    def abrir():
        return Fila(Path("/tmp") / caso, "sintetico", "alpha", relogio=lambda: agora)

    def negar(funcao, *args):
        try:
            funcao(*args)
        except PermissionError:
            return
        raise AssertionError("Pedido indevido aceito.")

    def resumo(dados):
        return sha256(json.dumps(dados, sort_keys=True).encode()).hexdigest()

    @contextmanager
    def ler(arquivo):
        with closing(sqlite3.connect(arquivo.as_uri() + "?mode=ro", uri=True, timeout=0)) as db:
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            assert not db.execute("PRAGMA foreign_key_check").fetchall()
            yield db

    def conferir(corte):
        """Mesmo estado visível a leitores independentes no corte e na reabertura."""
        limite, item, n, desfecho, prazo = corte
        gravado = limite == "apos_commit"
        quantidade = n - 1 + int(gravado)
        inicio = (n - 1) * 3
        with ler(op.indice) as db:
            cota, = db.execute("SELECT cotas FROM projeto").fetchone()
            pastas = dict(db.execute("SELECT codigo,pronta FROM fila"))
            auditoria = db.execute("""SELECT instante,usuario,resultado FROM auditoria
                                      WHERE acao='recuperar_leitura' AND alvo=? ORDER BY seq""", (a,)).fetchall()
        with ler(op.pasta / cota) as db:
            bloqueio, = db.execute("SELECT bloqueio FROM regra").fetchone()
            reservas = db.execute("SELECT inicio,fim,desfecho,retry_at,unidades FROM reserva ORDER BY rowid").fetchall()
        arquivo, = op.pasta.glob("*/" + pastas[a] + "/missao.sqlite")
        with ler(arquivo) as db:
            plano, dados_fluxo = db.execute("SELECT plano,dados FROM fluxo").fetchone()
            fluxo = json.loads(dados_fluxo)
            trilha = [json.loads(r[0]) for r in db.execute("SELECT evento FROM trilha ORDER BY seq")]
            tentativas = db.execute("SELECT item,number,started_at,outcome,retry_at FROM attempt ORDER BY rowid").fetchall()
            resultados = db.execute("SELECT item,quality,value FROM result ORDER BY item").fetchall()
        outra, = op.pasta.glob("*/" + pastas[b] + "/missao.sqlite")
        with ler(outra) as db:
            assert not db.execute("SELECT 1 FROM attempt").fetchall() and not db.execute("SELECT 1 FROM result").fetchall()

        atos = [e for e in trilha if e.get("acao") == "recuperar_leitura"]
        leituras = [e for e in trilha if "tool" in e]
        assert all("value" not in e and "valor" not in e for e in trilha)
        assert len(tentativas) == len(leituras) == len(reservas) == int(item[1:]) + n - 1
        assert (leituras[-1]["item"], leituras[-1]["attempt"], leituras[-1]["outcome"]) == (item, n, desfecho)
        assert [(e["time"], e["autor"], e["usuario"], e["item"], e["attempt"]) for e in atos] == [
            (3 * i + 2, "supervisor", "decisao", item, i + 1) for i in range(quantidade)]
        assert [(t, u) for t, u, r in auditoria if r == "concluida"] == [
            (3 * i + 2, "decisao") for i in range(quantidade)]
        if limite in ("antes_commit", "apos_commit"):
            assert (inicio + 1, "execucao", "negada") in auditoria
            assert auditoria[-1] == (inicio + (2 if gravado else 1), "decisao", "concluida" if gravado else "iniciada")
        assert bloqueio == (3 * quantidade if quantidade and prazo else None)
        assert all(r[-1] == 1 and r[1] is not None for r in reservas[:-1])
        if gravado:
            assert reservas[-1] == (inicio, inicio, "429" if prazo else "ok", prazo, 1)
            assert tentativas[-1] == (item, n, inicio, desfecho, prazo)
            assert not fluxo.get("_recibo_leitura")
        else:
            assert reservas[-1] == (inicio, None, None, None, 1)
            assert tentativas[-1] == (item, n, inicio, "reserved", None)
            if limite in ("after_receipt", "antes_commit"):
                assert fluxo["_recibo_leitura"] == resumo(["resposta-validada-v1", plano, leituras[-1], prazo])
            else:
                # Um recibo anterior também não pode sobreviver à observação do item seguinte.
                assert "_recibo_leitura" not in fluxo
        final = gravado and (not prazo or n == 3)
        assert len(resultados) == int(item[1:]) - 1 + int(final)
        if final:
            assert resultados[-1][:2] == (item, "failed" if prazo else "known")
        return dict(assinatura=resumo([auditoria, bloqueio, reservas, fluxo, trilha, tentativas, resultados]),
                    decisoes=quantidade, leituras=len(leituras), confirmados=len(resultados), pendentes=int(not gravado))

    def cortar(limite, item, numero, desfecho, prazo):
        if limite == ponto and item == alvo:
            corte = [limite, item, numero, desfecho, prazo]
            if passo:
                assert corte[1:] == dados["corte"][1:] and not chamadas
            registro = conferir(corte)
            print(json.dumps(dict(corte=corte, banco=registro, envio=envio, chamadas=chamadas)), flush=True)
            os.kill(os.getpid(), signal.SIGKILL)

    original = LocalConnector.call

    def observar(self, projeto, ferramenta, item, numero, instante):
        assert (projeto, ferramenta, instante) == ("alpha", "read_item", agora)
        codigo = self.scope[1]
        assert codigo in (a, b) and self.scope == ("alpha", codigo, "v1")
        chamadas.append([codigo, item, numero, instante])
        resposta = original(self, projeto, ferramenta, item, numero, instante)
        # Controle negativo. A observação da chamada já existe, mas o executor
        # ainda não recebeu a resposta para validá-la e persistir o recibo.
        if ponto == "sem_recibo":
            cortar("sem_recibo", item, numero, resposta[0], resposta[2])
        return resposta

    with patch.object(LocalConnector, "call", observar):
        op, sup = abrir(), abrir()
        if fase == 0:
            gestor = abrir()
            gestor.proteger("gestor", token_urlsafe(24))
            gestor.operador("criar", "execucao", "operador", dados["op"])
            gestor.operador("criar", "decisao", "supervisor", dados["sup"])
            gestor.sair()
        negar(op.coleta, a)
        op.entrar("execucao", dados["op"])
        sup.entrar("decisao", dados["sup"])
        if fase == 0:
            for codigo, modo in ((a, fonte), (b, "nenhuma")):
                nova = op.nova(codigo, fonte=modo)
                sup.agir(codigo, "autorizar", nova["pedido"])
        else:
            assert conferir(dados["corte"]) == dados["banco"]
            s, c = op.ver(a), sup.coleta(a)
            assert s["pedido"] == c["pedido"] and s["intervencoes"] == 1 + decisoes
            assert all(c[k] == dados["banco"][k] for k in ("leituras", "confirmados", "pendentes"))
            assert op.cota()["gasto"] == c["reservas"] == c["leituras"] and not chamadas
            assert "_recibo_leitura" not in s and not op.coleta(b)["reservas"]
            r = c.get("recuperavel")
            if passo:
                assert c["pendentes"] == op.cota()["pendentes"] == 1
                assert c["tentativas"][-1]["situacao"] == "pendente"
                negar(op.processar, a, c["pedido"])
                negar(op.processar, b, op.ver(b)["pedido"])
                assert not any(m["elegivel"] for m in op.planejar_lote())
                negar(op.executar_lote, {a: c["pedido"]})
                assert not op.rodada() and not chamadas
                if caso in ("sem_recibo", "before_receipt"):
                    assert not r and sup.ver(a)["acoes"] == ["reconciliar_cota"]
                    negar(sup.recuperar_leitura, a, c["pedido"], "0" * 64)
                    assert not chamadas and sup.coleta(a) == c
                    print(json.dumps(dict(chamadas=[], pendentes=c["pendentes"], confirmados=c["confirmados"])))
                    return
                assert s.get("leitura_recuperavel") and not s["acoes"] and not sup.ver(a)["acoes"]
                assert r["origem"] == "antes_cota"
                assert [r[k] for k in ("item", "numero", "leitura", "proximo")] == dados["corte"][1:]
                atual = [c["pedido"], r["comprovante"]]
                assert re.fullmatch("[0-9a-f]{64}", atual[1])
                if passo == 1:
                    negar(op.recuperar_leitura, a, *atual)
                    negar(sup.agir, a, "reconciliar_cota", c["pedido"])
                    negar(sup.recuperar_leitura, b, op.ver(b)["pedido"], atual[1])
                    if envio:
                        negar(sup.recuperar_leitura, a, envio[0], atual[1])
                        negar(sup.recuperar_leitura, a, atual[0], envio[1])
                else:
                    assert envio == atual
                envio = atual
                assert sup.coleta(a) == c
                sup.recuperar_leitura(a, *atual, corte=cortar)
                raise AssertionError("Decisão sem corte.")

            assert not r and op.cota()["pendentes"] == 0 and c["pedido"] != envio[0]
            negar(sup.recuperar_leitura, a, *envio)
            if fonte != "nenhuma":
                assert agora == fase - 1 and c["proximo"] == op.cota()["bloqueio"] == fase
                negar(op.processar, a, c["pedido"])
                concorrente = op.processar(b, op.ver(b)["pedido"])
                assert (concorrente["estado"], concorrente["proximo"], concorrente["leituras"]) == ("espera", fase, 0)
                assert not op.rodada() and not op.coleta(b)["reservas"]
                assert op.cota()["gasto"] == c["reservas"]
                agora = fase
            negar(op.processar, a, envio[0])
            assert not chamadas

        s = op.ver(a)
        assert "avancar" in s["acoes"]
        if ponto != "fim":
            op.agir(a, "avancar", s["pedido"], corte=cortar)
            raise AssertionError("Coleta sem corte.")

        # Liberada a fonte, a concorrente executa primeiro no mesmo segundo lógico.
        resultados, leituras, estados = {}, [], {}
        for codigo, modo in ((b, "nenhuma"), (a, fonte)):
            pronto = op.ver(codigo)
            assert "avancar" in pronto["acoes"]
            final = op.processar(codigo, pronto["pedido"])
            assert final["estado"] == "aprovacao" and final["consolidacoes"] == 1
            assert final["resultados"][:len(pronto["resultados"])] == pronto["resultados"]
            final = sup.agir(codigo, "aprovar", final["pedido"])
            assert final["estado"] == "concluida" and final["chamadas"] == 0
            assert op.nova(codigo, fonte=modo) == op.ver(codigo)
            c = sup.coleta(codigo)
            assert c["incertas"] == c["pendentes"] == 0 and not c.get("recuperavel")
            assert len(set(r["item"] for r in final["resultados"])) == c["confirmados"] == 10
            assert c["leituras"] == c["reservas"]
            leituras.extend([codigo, e["item"], e["attempt"], e["time"]] for e in final["trilha"] if "tool" in e)
            resultados[codigo] = resumo(final["resultados"])
            estados[codigo] = final["coleta"]
        saldo = op.cota()
        assert saldo["gasto"] == len(leituras) and not saldo["pendentes"] and saldo["circuito"] == "fechado"
        print(json.dumps(dict(chamadas=chamadas, trilha=leituras, estados=estados, resultados=resultados,
                              retomada=agora, saldo=saldo["saldo"], python=sys.version.split()[0],
                              sqlite=sqlite3.sqlite_version, wolf=VERSAO)))


def comparar(rodar, fixture, caso, fonte, alvo):
    """Apenas o verificador recebe o gabarito dos dois lotes."""
    a, b = "batch-01", "outra"
    permanente = fonte == "permanente"
    rodadas = 3 if permanente else 1
    controle = caso in ("sem_recibo", "before_receipt")
    cortes = [caso] if controle else ["after_receipt", "antes_commit", "apos_commit"] * rodadas
    dados = dict(op=token_urlsafe(24), sup=token_urlsafe(24))
    chamadas = []
    for fase, ponto in enumerate(cortes + ["fim"]):
        saida = rodar(caso, fonte, alvo, ponto, fase, dados)
        chamadas.extend(saida.pop("chamadas"))
        if ponto != "fim":
            numero = fase // 3 + 1
            prazo = None if fonte == "nenhuma" else numero * 3
            assert saida["corte"] == [ponto, alvo, numero, "rate_limited" if prazo else "known", prazo]
            banco = saida["banco"]
            assert len(chamadas) == banco["leituras"]
            dados.update(saida)
            print(caso, numero, ponto, 137, "leituras", banco["leituras"], "resultados", banco["confirmados"],
                  "pendentes", banco["pendentes"], "decisoes", banco["decisoes"], flush=True)

    itens = fixture["project_a"]["items"]
    ids = [i["id"] for i in itens]
    inicio = ids.index(alvo) + 1
    esperadas = [[a, i, 1, 0] for i in ids[:inicio]]
    if controle:
        assert chamadas == esperadas and saida == dict(pendentes=1, confirmados=4)
    else:
        hora = 2 if fonte == "nenhuma" else 3 * rodadas
        if permanente:
            esperadas.extend([[a, alvo, 2, 3], [a, alvo, 3, 6]])
        esperadas.extend([b, i, 1, hora] for i in ids)
        if fonte == "transitoria":
            esperadas.append([a, alvo, 2, hora])
        esperadas.extend([a, i, 1, hora] for i in ids[inicio:])
        assert chamadas == esperadas and sorted(chamadas) == sorted(saida.pop("trilha"))
        assert saida["saldo"] == 30 - len(chamadas) and saida["retomada"] == hora
        assert saida["estados"] == {a: "partial" if permanente else "complete", b: "complete"}
        assinaturas = saida.pop("resultados")
        for codigo in (a, b):
            base = fixture["permanent_fault_case"] if codigo == a and permanente else fixture
            gabarito = base["expected"]["project_a"]
            n = gabarito["read_calls"] if codigo == a and fonte != "nenhuma" else len(ids)
            assert sum(l[0] == codigo for l in chamadas) == n
            esperados = []
            for r in itens:
                item = r["id"]
                categoria = "failed" if item in gabarito["failed"] else "missing" if item in gabarito["missing"] else "known"
                esperados.append(dict(item=item, quality=categoria, value=r["value"] if categoria == "known" else None))
            assert sha256(json.dumps(esperados, sort_keys=True).encode()).hexdigest() == assinaturas[codigo]
    print(caso, 0, "leituras", len(chamadas), saida, flush=True)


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
    with TemporaryDirectory(prefix="wolf-recibo-") as tmp:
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

            for caso, fonte, alvo in (("transitorio", "transitoria", "i05"), ("permanente", "permanente", "i05"),
                                     ("zero", "nenhuma", "i02"), ("sem_recibo", "transitoria", "i05"),
                                     ("before_receipt", "transitoria", "i05")):
                comparar(rodar, fixture, caso, fonte, alvo)
    print("OK. Volume descartado.")


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:]:
        raise SystemExit("Use cortes_recibo.py sem argumentos nem otimização.")
    try:
        testar()
    except (OSError, subprocess.SubprocessError):
        raise SystemExit("Falha de acesso ao ambiente local ou prazo esgotado.") from None
