"""Interrompe Processar em cada fronteira de commit da revisão protegida."""

from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
from secrets import token_urlsafe
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Timer

sys.path.insert(0, str(Path(__file__).resolve().parent))
from disputa_preparo import (COMANDO, FONTES, PAR, PERFIS, Transporte, abrir,
                             executar, fontes, recusar, vigiar)


ETAPAS = ("integridade", "variacao")
EVENTOS = [(acao, etapa) for etapa in ETAPAS for acao in ("reservar", "confirmar")]
EVENTOS.append(("confirmar", "consolidacao"))
MARCOS = ["reserva_integridade", "parecer_integridade", "reserva_variacao",
          "parecer_variacao", "consolidacao"]
PONTOS = ("antes_commit", "apos_commit")


def preparar():
    canal = Transporte()
    fila = abrir(canal)
    for codigo in FONTES:
        s = fila.nova(codigo, arquivo=Path(codigo + ".csv"))
        s = fila.agir(codigo, "autorizar", s["pedido"])
        s = fila.processar(codigo, s["pedido"])
        fila.agir(codigo, "aprovar", s["pedido"])
    fila.configurar_time("dupla", PERFIS, 3)
    s = fila.analise(*PAR, "criar", equipe="dupla", versao=1, base="base")
    assert s["estado"] == "pronta" and s["pareceres"] == 0
    assert canal.envios == canal.preparos == 0


def processar(alvo):
    from wolf_engine import LocalConnector
    from packages.orchestration import fila

    canal = Transporte()
    with vigiar() as local:
        op = abrir(canal)
        op.entrar("primeiro", sys.stdin.readline().strip())
        s = op.analise(*PAR)
        indice = 0

        def barreira(ponto, etapa):
            nonlocal indice
            if ponto not in PONTOS:
                return
            assert (ponto, etapa) == (PONTOS[indice % 2], EVENTOS[indice // 2][1])
            if indice == alvo:
                LocalConnector.call.assert_not_called()
                fila.importar.assert_not_called()
                print(json.dumps([indice, local.call_count, canal.envios]), flush=True)
                sys.stdin.readline()
                raise AssertionError("A barreira não deveria retornar.")
            indice += 1

        op.analise(*PAR, "processar", pedido=s["pedido"], corte=barreira)
        raise AssertionError("Não atingiu o corte.")


def conferir_trilha(db, usuario, marcos, final):
    linhas = db.execute("""SELECT seq, instante, acao, alvo, resultado FROM auditoria
                        WHERE usuario=? AND acao!='entrar' ORDER BY seq""", (usuario,)).fetchall()
    seq = linhas[0][0]
    comando = (100, "analise_processar", f"exemplo/revisao@{seq}")
    esperada = [(*comando, "iniciada")]
    esperada.extend((100, marco, f"exemplo/revisao#1@{seq}", "concluida") for marco in marcos)
    if final:
        esperada.append((*comando, "concluida"))
    assert [linha[1:] for linha in linhas] == esperada


def duravel(indice, n, retomado=False):
    """Confere o par e a trilha de outra conexão, inclusive antes da morte do escritor."""
    with closing(sqlite3.connect(indice.as_uri() + "?mode=ro", uri=True, timeout=0)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        (dados, pedido), = db.execute("SELECT dados,resumo FROM analises WHERE rodada=1").fetchall()
        conferir_trilha(db, "primeiro", MARCOS[:n], n == 5)
        esperados = [("criar", "supervisor")] + EVENTOS[:n]
        if retomado:
            inicio = n
            if n in (1, 3):
                esperados.append(("resolver", EVENTOS[n][1]))
                inicio -= 1
            if n < 5:
                conferir_trilha(db, "segundo", MARCOS[inicio:], True)
            esperados.extend(EVENTOS[inicio:])
        eventos = json.loads(dados)["eventos"]
        assert [(e["acao"], e["etapa"]) for e in eventos] == esperados
        assert all(e["usuario"] == "primeiro" for e in eventos[1:n + 1])
        return pedido, sha256(dados.encode()).hexdigest()


def interromper(alvo, senha, indice, n):
    with subprocess.Popen([*COMANDO, "dono", str(alvo)], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True) as filho:
        limite = Timer(90, filho.kill)
        limite.start()
        try:
            filho.stdin.write(senha + "\n")
            filho.stdin.flush()
            sinal = json.loads(filho.stdout.readline())
            assert sinal == [alvo, int(alvo >= 2), int(alvo >= 6)]
            antes = duravel(indice, n)
            assert filho.poll() is None
            filho.kill()
            assert filho.wait(timeout=15) != 0
            return antes, sum(sinal[1:])
        finally:
            limite.cancel()
            limite.join()
            if filho.poll() is None:
                filho.kill()


def recuperar(gestor, canal):
    from packages.security.cofre import restaurar_cifrada, salvar_cifrada
    from packages.core.execucao import CanalPreparavel
    from packages.orchestration.fila import Fila

    senha = token_urlsafe(24)
    arquivo, raiz = Path("ponto.wolf"), Path("restaurada")
    info = salvar_cifrada(gestor, arquivo, senha)
    assert restaurar_cifrada(arquivo, raiz, *gestor.escopo, senha) == info
    op = Fila(raiz, *gestor.escopo, relogio=lambda: 100, hermes=CanalPreparavel(canal.transportar))
    sup = Fila(raiz, *gestor.escopo, relogio=lambda: 100)
    assert op.identidade()["nome"] is None and sup.identidade()["nome"] is None
    recusar(PermissionError, op.analise, *PAR)
    return op, sup


def observar(alvo, copia=False):
    n = (alvo + 1) // 2
    incerta = n in (1, 3)
    gestor = abrir(None)
    gestor.proteger("gestor", token_urlsafe(24))
    senhas = {nome: token_urlsafe(24) for nome in ("primeiro", "segundo", "supervisor")}
    for nome, senha in senhas.items():
        gestor.operador("criar", nome, "supervisor" if nome == "supervisor" else "operador", senha)
    inicio = fontes(gestor)
    antes, envios = interromper(alvo, senhas["primeiro"], gestor.indice, n)
    canal = Transporte()
    with vigiar() as local:
        # Abrir em modo de escrita permite ao SQLite desfazer a transação interrompida.
        op, sup = abrir(canal), abrir(None)
        assert duravel(op.indice, n) == antes
        if copia:
            op, sup = recuperar(gestor, canal)
            assert op.indice != gestor.indice and duravel(op.indice, n) == antes
        op.entrar("segundo", senhas["segundo"])
        sup.entrar("supervisor", senhas["supervisor"])
        novo = op.analise(*PAR)
        estado = "incerta" if incerta else "revisao" if n == 5 else "pronta"
        assert (novo["pedido"], novo["estado"], novo["pareceres"]) == (antes[0], estado, n // 2)
        assert novo["saldo"] == 3 - len(novo["tentativas"]) == 3 - (min(n, 4) + 1) // 2
        s = novo
        if incerta:
            recusar(PermissionError, sup.analise, *PAR, "processar", pedido=s["pedido"])
            s = sup.analise(*PAR, "resolver", pedido=s["pedido"])
            assert s["saldo"] == novo["saldo"] and s["tentativas"][-1]["estado"] == "incerta"
        assert local.call_count == canal.envios == 0
        if n < 5:
            s = op.analise(*PAR, "processar", pedido=s["pedido"])
        assert (s["estado"], s["pareceres"], len(s["achados"])) == ("revisao", 2, 5)
        assert duravel(op.indice, n, retomado=True)[0] == s["pedido"]
        assert s["saldo"] == 1 - incerta and len(s["tentativas"]) == 2 + incerta
        confirmadas = [t for t in s["tentativas"] if t["recibo"]]
        assert [t["etapa"] for t in confirmadas] == list(ETAPAS)
        assert confirmadas[:n // 2] == novo["tentativas"][:n // 2]
        assert len({t["recibo"] for t in confirmadas}) == 2
        recusar(PermissionError, op.analise, *PAR, "processar", pedido=s["pedido"])
        fim = sup.analise(*PAR, "aprovar", pedido=s["pedido"])
        assert fim == op.analise(*PAR) and fim["estado"] == "concluida"
        assert fim["leituras"] == fim["chamadas_externas"] == 0 and fontes(op) == inicio
        if copia:
            assert duravel(gestor.indice, n) == antes and fontes(gestor) == inicio
        assert canal.envios == canal.preparos == int(n < 3)
        esperadas = ["integridade"] if n < 2 else ["variacao"] if n == 3 else []
        assert [c.args[1] for c in local.call_args_list] == esperadas
        retomadas = local.call_count + canal.envios
        assert envios + retomadas == 2 + int(alvo in (2, 6))
    print(json.dumps(dict(marco=MARCOS[alvo // 2], corte=PONTOS[alvo % 2], gravados=n,
                          comando_concluido=n == 5, reabertura=estado, envios=envios,
                          retomadas=retomadas, saldo=fim["saldo"], releituras=0, copia=copia)), flush=True)


def main():
    if not __debug__:
        raise RuntimeError("Execute com verificações habilitadas.")
    copia = sys.argv[1:] == ["--copia"]
    if copia and sys.platform != "win32":
        raise SystemExit("A cópia cifrada exige Windows CNG.")
    if len(sys.argv) > 1 and not copia:
        app = Path("WOLF.pyzw").resolve()
        sys.path.insert(0, str(app))
        from packages.core import VERSAO
        from packages.agents import analise
        assert VERSAO == "0.22.0" and Path(analise.__file__).is_relative_to(app)
        modo, alvo = sys.argv[1:]
        if modo == "montar":
            preparar()
        elif modo == "dono":
            processar(int(alvo))
        else:
            assert modo in ("corte", "copia")
            observar(int(alvo), modo == "copia")
        return
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from ensaios.cortes_analise import CSV
    from scripts.empacotar import ROOT, aplicativo
    app = aplicativo()
    print(sha256(app).hexdigest(), sys.version.split()[0], sqlite3.sqlite_version, flush=True)
    with TemporaryDirectory(prefix="wolf-auditoria-") as tmp:
        origem = Path(tmp)
        (origem / "WOLF.pyzw").write_bytes(app)
        shutil.copyfile(__file__, origem / "prova.py")
        shutil.copyfile(Path(__file__).with_name("disputa_preparo.py"), origem / "disputa_preparo.py")
        for codigo, digest in dict(CSV, base="d8877f4b093dc2ffed248413535cab22c6c1cb961a9c3eb2c180d06bcf8eb8a2").items():
            dados = (ROOT / "fixtures" / f"catalogo-{codigo}.csv").read_bytes().replace(b"\r\n", b"\n")
            assert sha256(dados).hexdigest() == digest
            (origem / (codigo + ".csv")).write_bytes(dados)
        executar(origem, "montar", "0")
        for alvo in ((3, 6, 9) if copia else range(2 * len(EVENTOS))):
            # A prova padrão mantém o volume. --copia testa restauração em outra pasta.
            with TemporaryDirectory(prefix="wolf-corte-") as destino:
                pasta = Path(destino)
                for nome in ("WOLF.pyzw", "prova.py", "disputa_preparo.py"):
                    shutil.copyfile(origem / nome, pasta / nome)
                shutil.copytree(origem / "dados", pasta / "dados")
                executar(pasta, "copia" if copia else "corte", str(alvo))


if __name__ == "__main__":
    try:
        main()
    except Exception as erro:
        trace = erro.__traceback__
        linhas = []
        while trace:
            linhas.append((Path(trace.tb_frame.f_code.co_filename).name, trace.tb_lineno))
            trace = trace.tb_next
        raise SystemExit(f"Falha no corte ({type(erro).__name__}, linhas {linhas}).") from None
