"""Duas instâncias locais disputam o mesmo par durante um turno com preparação simulada."""

from contextlib import closing, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
from secrets import token_urlsafe
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Timer
from time import monotonic
from unittest.mock import patch


PAR = ("exemplo", "revisao")
OUTRO = ("base", "revisao")
FONTES = ("base", *PAR)
PERFIS = {
    "integridade": dict(provedor="local", modelo="cobertura", alternativa=None, timeout=15, triagem="bayes:padrao"),
    "variacao": dict(provedor="hermes", modelo="robusto", alternativa="local", timeout=60, triagem="vizinhos:k3"),
}
COMANDO = [sys.executable, "-I", "-B", "-S", "prova.py"]


def recusar(erro, acao, *args, **opcoes):
    try:
        acao(*args, **opcoes)
    except erro:
        return
    raise AssertionError("Operação indevida aceita.")


class Transporte:
    def __init__(self, ponto=None):
        self.ponto = ponto
        self.preparos = self.envios = 0
        self.reservas = 0

    def barreira(self, ponto):
        if ponto == self.ponto:
            from wolf_engine import LocalConnector
            from packages.agents import analise
            from packages.orchestration import fila
            LocalConnector.call.assert_not_called()
            fila.importar.assert_not_called()
            analise.despachar.assert_not_called()
            print(json.dumps([ponto, self.preparos, self.reservas, self.envios]), flush=True)
            assert sys.stdin.readline() == "continuar\n"

    def transportar(self, etapa, modelo, linhas, fim, *, consulta=None, antes_de_enviar=None):
        if "wolf_local" in sys.modules:
            from ensaios.extensoes.analistas import analisar
        else:
            from extensions.local.analistas import analisar
        assert (etapa, modelo) == ("variacao", "robusto") and callable(antes_de_enviar)
        assert consulta == [["r00006", "known", 8, "known", 2]]
        assert all(ref.startswith("r") and qa == qb == "known" for ref, qa, _, qb, _ in linhas)
        self.preparos += 1
        self.barreira("preparo")
        assert monotonic() < fim
        antes_de_enviar()
        self.barreira("reserva")
        self.envios += 1
        self.barreira("resposta")
        return analisar(etapa, modelo, linhas, consulta=consulta)

    def corte(self, limite, etapa):
        assert etapa == "variacao"
        if limite == "apos_reserva":
            self.reservas += 1
        if limite == "apos_commit" and self.envios:
            self.barreira("confirmacao")


def abrir(canal, projeto="alpha"):
    if "wolf_local" in sys.modules:
        from wolf_local.execucao import CanalPreparavel
        from wolf_local.fila import Fila
    else:
        from packages.core.execucao import CanalPreparavel
        from packages.orchestration.fila import Fila
    return Fila("dados", "sintetico", projeto, relogio=lambda: 100,
                hermes=CanalPreparavel(canal.transportar) if canal else None)


@contextmanager
def vigiar():
    from wolf_engine import LocalConnector
    from packages.agents import analise
    with (patch.object(LocalConnector, "call", side_effect=AssertionError("Releitura")) as fonte,
          patch("packages.orchestration.fila.importar", side_effect=AssertionError("Reimportação")) as csv,
          patch.object(analise, "despachar", wraps=analise.despachar) as local):
        yield local
        fonte.assert_not_called()
        csv.assert_not_called()


def dono(ponto):
    canal = Transporte(ponto)
    with vigiar() as local:
        fila = abrir(canal)
        fila.entrar("primeiro", sys.stdin.readline().strip())
        s = fila.analise(*PAR)
        # Só retornam da barreira os dois ensaios de sessão revogada.
        recusar(PermissionError, fila.analise, *PAR, "passo", pedido=s["pedido"], corte=canal.corte)
        recusar(PermissionError, fila.analise, *PAR)
        local.assert_not_called()
        print(json.dumps([canal.preparos, canal.reservas, canal.envios]), flush=True)


def preparar(fila):
    for codigo in FONTES:
        s = fila.nova(codigo, arquivo=Path(codigo + ".csv"))
        s = fila.agir(codigo, "autorizar", s["pedido"])
        s = fila.processar(codigo, s["pedido"])
        assert s["leituras"] == 10
        fila.agir(codigo, "aprovar", s["pedido"])
    fila.configurar_time("dupla", PERFIS, 3)
    s = fila.analise(*PAR, "criar", equipe="dupla", versao=1, base="base")
    s = fila.analise(*PAR, "passo", pedido=s["pedido"])
    assert (s["estado"], s["pareceres"], s["saldo"], s["proximo_provedor"]) == ("pronta", 1, 2, "hermes")
    assert s["consultas"][0]["estado"] == "pendente"
    t, = s["tentativas"]
    assert t["provedor"] == "local" and t["estado"] == t["estado_triagem"] == "confirmada"
    return s


def registro(fila, ponto):
    """Leitor independente, inclusive durante a confirmação sob a trava do projeto."""
    with closing(sqlite3.connect(fila.indice.as_uri() + "?mode=ro", uri=True, timeout=0)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        dados, pedido = db.execute("SELECT dados,resumo FROM analises WHERE anterior=? AND atual=?", PAR).fetchone()
    eventos = json.loads(dados)["eventos"]
    esperados = [("criar", "supervisor"), ("reservar", "integridade"), ("confirmar", "integridade")]
    if ponto != "preparo":
        esperados.append(("reservar", "variacao"))
        assert eventos[3]["provedor"] == "hermes" and eventos[3]["usuario"] == "primeiro"
    if ponto == "confirmacao":
        esperados.append(("confirmar", "variacao"))
    assert [(e["acao"], e["etapa"]) for e in eventos] == esperados
    return pedido, sha256(dados.encode()).hexdigest()


def fontes(fila):
    estados = [fila.ver(c) for c in FONTES]
    assert all((s["estado"], s["leituras"], s["consolidacoes"]) == ("concluida", 10, 1) for s in estados)
    return [(s["pedido"], s["resultados"]) for s in estados]


def disputar(op, sup, inicial, ponto, beta, referencia):
    from wolf_engine import WorkerBusy
    durante = op.analise(*PAR, rodada=1)
    esperado = "preparando" if ponto == "preparo" else "executando"
    assert durante["estado"] == durante["etapas"]["variacao"] == esperado
    assert op.revisoes()[0]["estado"] == esperado and not durante.get("alternativa_disponivel")
    assert durante["saldo"] == (2 if ponto == "preparo" else 1)
    assert (durante["pedido"] == inicial["pedido"]) == (ponto == "preparo")
    assert durante["tentativas"][0] == inicial["tentativas"][0] and durante["consultas"] == inicial["consultas"]
    if ponto != "preparo":
        reserva = durante["tentativas"][1]
        assert reserva["estado"] == "reservada" and reserva["recibo"] is None
        assert not sup.conferir_tentativa(*PAR, 1, reserva["reserva"])["tem_recibo"]
    for fila, acao in ((op, "passo"), (op, "processar"), (sup, "resolver"), (sup, "cancelar")):
        recusar(WorkerBusy, fila.analise, *PAR, acao, pedido=durante["pedido"])
    recusar(WorkerBusy, sup.analise, *PAR, "redirecionar", rodada=1, item="variacao", pedido=durante["pedido"])
    # Enquanto o par está ocupado, os demais pares mantêm sua própria posse.
    outro = op.analise(*OUTRO, "criar", equipe="dupla", versao=1, base="exemplo")
    assert outro["estado"] == "pronta" and op.analise(*PAR) == durante
    assert beta.analise(*PAR) == referencia
    recusar(PermissionError, beta.analise, *PAR, "passo", pedido=durante["pedido"])
    return durante



def interromper(ponto, revogar, senha, gestor, op, sup, inicial, beta, referencia):
    durante = None
    with subprocess.Popen([*COMANDO, "dono", ponto], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True) as filho:
        limite = Timer(90, filho.kill)
        limite.start()
        try:
            filho.stdin.write(senha + "\n")
            filho.stdin.flush()
            sinal = json.loads(filho.stdout.readline())
            assert sinal == [ponto, 1, int(ponto != "preparo"), int(ponto in ("confirmacao", "resposta"))]
            duravel = registro(gestor, ponto)
            if ponto != "confirmacao":
                durante = disputar(op, sup, inicial, ponto, beta, referencia)
                assert durante["pedido"] == duravel[0]
            assert filho.poll() is None
            if revogar:
                gestor.operador("suspender", "primeiro")
                gestor.operador("reativar", "primeiro")
                saida, _ = filho.communicate("continuar\n", timeout=20)
                assert filho.returncode == 0 and json.loads(saida) == sinal[1:]
            else:
                filho.kill()
                assert filho.wait(15) != 0
        finally:
            limite.cancel()
            limite.join()
            if filho.poll() is None:
                filho.kill()
    assert registro(gestor, ponto) == duravel
    trilha = [e["resultado"] for e in reversed(gestor.auditoria())
              if e["usuario"] == "primeiro" and e["acao"] == "analise_passo"]
    esperada = ["iniciada"]
    if revogar:
        esperada.append("negada")
    elif ponto == "confirmacao":
        esperada.append("concluida")
    assert trilha == esperada
    marcos = [e["acao"] for e in reversed(gestor.auditoria())
              if e["usuario"] == "primeiro" and e["acao"] not in ("entrar", "analise_passo", "ler")]
    esperados = [] if ponto == "preparo" else ["reserva_variacao"]
    if ponto == "confirmacao":
        esperados.append("parecer_variacao")
    assert marcos == esperados
    return sinal, duravel[0], durante


def observar(ponto, revogar):
    canal = Transporte()
    gestor, beta = abrir(canal), abrir(canal, "beta")
    inicial, referencia = gestor.analise(*PAR), beta.analise(*PAR)
    assert inicial["pedido"] != referencia["pedido"]
    gestor.proteger("gestor", token_urlsafe(24))
    senhas = {nome: token_urlsafe(24) for nome in ("primeiro", "segundo", "supervisao")}
    for nome, senha in senhas.items():
        gestor.operador("criar", nome, "supervisor" if nome == "supervisao" else "operador", senha)
    op, sup = abrir(canal), abrir(None)
    op.entrar("segundo", senhas["segundo"])
    sup.entrar("supervisao", senhas["supervisao"])
    antes = fontes(gestor), fontes(beta)
    with vigiar() as local:
        recusar(PermissionError, op.analise, *PAR, "passo", pedido=referencia["pedido"])
        recusar(ValueError, beta.conferir_tentativa, *PAR, 1, inicial["tentativas"][0]["recibo"])
        sinal, pedido, durante = interromper(ponto, revogar, senhas["primeiro"], gestor, op, sup,
                                            inicial, beta, referencia)
        op = abrir(canal)
        op.entrar("segundo", senhas["segundo"])
        novo = op.analise(*PAR, rodada=1)
        assert novo == sup.analise(*PAR) and novo["pedido"] == pedido
        assert novo["tentativas"][0] == inicial["tentativas"][0] and novo["perfis"] == PERFIS
        if ponto != "preparo":
            recusar(PermissionError, op.analise, *PAR, "passo", pedido=inicial["pedido"])
        incerta = ponto in ("reserva", "resposta")
        s = novo
        if incerta:
            assert (s["estado"], s["saldo"], s["pareceres"]) == ("incerta", 1, 1)
            assert s["tentativas"] == durante["tentativas"]
            recusar(PermissionError, op.analise, *PAR, "processar", pedido=pedido)
            recusar(PermissionError, op.analise, *PAR, "resolver", pedido=pedido)
            s = sup.analise(*PAR, "resolver", pedido=pedido)
            assert s["saldo"] == 1 and s["tentativas"][1]["estado"] == "incerta"
            assert s["proximo_provedor"] == "local"
            recusar(PermissionError, sup.analise, *PAR, "resolver", pedido=pedido)
        else:
            recusar(PermissionError, sup.analise, *PAR, "resolver", pedido=pedido)
            if ponto == "preparo":
                assert novo == inicial
            else:
                assert (s["estado"], s["saldo"], s["pareceres"]) == ("pronta", 1, 2)
                assert s["etapas"]["consolidacao"] == "pronta"
        assert canal.preparos == canal.envios == local.call_count == 0
        # Um novo comando explícito, após a reabertura. Com dois pareceres só a consolidação pode correr.
        revisao = op.analise(*PAR, "processar", pedido=s["pedido"])
        assert revisao["estado"] == "revisao" and len(revisao["achados"]) == 5
        consulta, = revisao["consultas"]
        assert (consulta["estado"], consulta["motivo"]) == ("respondida", "queda")
        fim = sup.analise(*PAR, "aprovar", pedido=revisao["pedido"])
        assert fim == op.analise(*PAR) and fim["estado"] == "concluida"
        assert fim["leituras"] == fim["chamadas_externas"] == 0
        assert fim["pareceres"] == 2 and fim["saldo"] == 1 - incerta
        tentativas = fim["tentativas"]
        assert len(tentativas) == 2 + incerta and tentativas[0] == inicial["tentativas"][0]
        if ponto == "confirmacao":
            assert tentativas == novo["tentativas"]
        if incerta:
            assert tentativas[1]["reserva"] == novo["tentativas"][1]["reserva"]
            assert tentativas[1]["recibo"] is None
        assert tentativas[-1]["executor"] == ("wolf-local" if incerta else "hermes-acp")
        assert tentativas[-1]["usuario"] == ("primeiro" if ponto == "confirmacao" else "segundo")
        for t in tentativas:
            r = sup.conferir_tentativa(*PAR, 1, t["recibo"] or t["reserva"])
            confirmado = not (t["numero"] == 2 and incerta)
            assert r["tem_recibo"] == confirmado
            assert r["desfecho"] == ("confirmada" if confirmado else "incerta")
        assert beta.analise(*PAR) == referencia and (fontes(gestor), fontes(beta)) == antes
        assert canal.preparos == canal.envios == int(ponto == "preparo")
        assert [c.args[:2] for c in local.call_args_list] == ([("local", "variacao")] if incerta else [])
    print(json.dumps(dict(ponto=ponto, revogacao=revogar, reservas=sinal[2], envios=sinal[3],
                          reabertura=novo["estado"], saldo=novo["saldo"], retomada_hermes=canal.envios,
                          retomada_local=local.call_count, saldo_final=fim["saldo"], releituras=0)))


def executar(pasta, modo, ponto):
    env = dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR"), str(pasta))
    if os.name == "nt":
        env["SystemRoot"] = os.environ["SystemRoot"]
    subprocess.run([*COMANDO, modo, ponto], cwd=pasta, env=env, stdin=subprocess.DEVNULL,
                   timeout=140, check=True)


def main():
    if not __debug__:
        raise RuntimeError("Execute com verificações habilitadas.")
    if len(sys.argv) > 1:
        app = Path("WOLF.pyzw").resolve()
        sys.path.insert(0, str(app))
        from packages.core import VERSAO
        from packages.agents import analise
        assert VERSAO == "0.22.0" and Path(analise.__file__).is_relative_to(app)
        modo, ponto = sys.argv[1:]
        if modo == "montar":
            canal = Transporte()
            for projeto in ("alpha", "beta"):
                preparar(abrir(canal, projeto))
            assert canal.preparos == canal.envios == 0
        elif modo == "dono":
            dono(ponto)
        else:
            observar(ponto, modo == "revogar")
        return
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import ROOT, aplicativo
    from ensaios.cortes_analise import CSV
    programa = aplicativo()
    print(sha256(programa).hexdigest(), sys.version.split()[0], sqlite3.sqlite_version, flush=True)
    arquivos = dict(CSV, base="d8877f4b093dc2ffed248413535cab22c6c1cb961a9c3eb2c180d06bcf8eb8a2")
    with TemporaryDirectory(prefix="wolf-sintetico-") as tmp:
        origem = Path(tmp)
        (origem / "WOLF.pyzw").write_bytes(programa)
        shutil.copyfile(__file__, origem / "prova.py")
        for codigo, digest in arquivos.items():
            dados = (ROOT / "fixtures" / f"catalogo-{codigo}.csv").read_bytes().replace(b"\r\n", b"\n")
            assert sha256(dados).hexdigest() == digest
            (origem / (codigo + ".csv")).write_bytes(dados)
        executar(origem, "montar", "relatorios")
        # O gerador já terminou e fechou suas conexões. Cada caso recebe os mesmos bancos, sem os CSV.
        for modo, ponto in (("corte", "preparo"), ("corte", "reserva"), ("corte", "confirmacao"),
                            ("revogar", "preparo"), ("revogar", "resposta")):
            with TemporaryDirectory(prefix="wolf-preparo-") as destino:
                pasta = Path(destino)
                for nome in ("WOLF.pyzw", "prova.py"):
                    shutil.copyfile(origem / nome, pasta / nome)
                shutil.copytree(origem / "dados", pasta / "dados")
                executar(pasta, modo, ponto)


if __name__ == "__main__":
    try:
        main()
    except Exception as erro:
        trace = erro.__traceback__
        linhas = []
        while trace:
            arquivo = Path(trace.tb_frame.f_code.co_filename).name
            if arquivo.endswith(".py"):
                linhas.append((arquivo, trace.tb_lineno))
            trace = trace.tb_next
        raise SystemExit(f"Falha na disputa ({type(erro).__name__}, linhas {linhas}).") from None
