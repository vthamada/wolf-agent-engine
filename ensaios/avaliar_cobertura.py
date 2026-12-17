"""Avalia as mudanças fora dos achados das três rodadas, com validação externa."""

from argparse import ArgumentParser
from hashlib import sha256
from inspect import getsource
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory


def conferir():
    """Executado no projeto sintético recém-criado. Recebe apenas os dados da revisão."""
    from contextlib import ExitStack
    from pathlib import Path
    import platform
    import sqlite3
    import subprocess
    import sys
    from time import perf_counter_ns
    from unittest.mock import patch

    app = Path("WOLF.pyzw").resolve()
    sys.path.insert(0, str(app))
    from extensions.local import analistas, triagem
    from wolf_engine import LocalConnector
    from packages.core import VERSAO
    from packages.agents import analise
    from packages.orchestration.fila import Fila

    assert Path(analise.__file__).is_relative_to(app)
    par = ("anterior", "atual")
    tempos = {}

    def abrir():
        return Fila("dados", "local", "teste")

    def medir(nome, fn, *args, **kwargs):
        inicio = perf_counter_ns()
        valor = fn(*args, **kwargs)
        tempos[nome] = round((perf_counter_ns() - inicio) / 1e6, 3)
        return valor

    def cobertura(estado):
        return fila.cobertura(*par, estado["rodada"], pedido=estado["pedido"])

    def incluir(itens, corte=None, *, estado=None):
        pedido = (c if estado is None else estado)["pedido"]
        return fila.analise(*par, "incluir-lote", pedido=pedido, itens=itens, corte=corte)

    class Interrupcao(Exception):
        pass

    def interromper(fase, etapa):
        assert (fase, etapa) == ("antes_commit", "supervisor")
        raise Interrupcao

    def recusar(itens, erro, corte=None, *, estado=None):
        try:
            incluir(itens, corte, estado=estado)
        except erro:
            return
        raise AssertionError("Lote aceito indevidamente")

    with ExitStack() as bloqueios:
        for alvo, nome in ((LocalConnector, "call"), (analise.Revisao, "_parecer"), (analise, "despachar"),
                           (analistas, "analisar"), (triagem, "classificar"), (subprocess, "Popen")):
            bloqueios.enter_context(patch.object(alvo, nome, side_effect=AssertionError(nome)))
        fila = abrir()
        fontes = fila.listar()
        assert sorted(s["leituras"] for s in fontes) == [17, 19]
        a, b, pronta = [fila.analise(*par, rodada=n) for n in (1, 2, 3)]
        assert pronta["etapas"]["consolidacao"] == "pronta" and pronta["pareceres"] == 2
        c = fila.analise(*par, "processar", pedido=pronta["pedido"])
        assert c["tentativas"] == pronta["tentativas"] and c["estado"] == "revisao"
        rodadas = (a, b, c)
        selecoes = []
        for s, canais in zip(rodadas, (("local", "local"), ("acp", "processo"), ("acp", "processo")), strict=True):
            assert tuple(t["provedor"] for t in s["tentativas"]) == canais
            assert all(t["recibo"] and t["estado"] == "confirmada" for t in s["tentativas"])
            assert s["saldo"] == 1 and s["pareceres"] == 2 and not s["inclusoes"]
            selecoes.append(sorted(r["item"] for r in s["achados"]))

        comparacao = fila.comparar(*par)
        mudancas = {r["item"]: r for r in comparacao["alteracoes"]}
        assert comparacao["total"] == 20 and comparacao["iguais"] == 8 and len(mudancas) == 12
        vistas = [cobertura(a), cobertura(b), medir("cobertura", cobertura, c)]
        for n, vista in enumerate(vistas, 1):
            assert vista["rodadas"] == list(range(1, n + 1))
            assert vista["pedido"] == rodadas[n - 1]["pedido"]
            assert len(vista["linhas"]) == len(mudancas) and {r["item"] for r in vista["linhas"]} == mudancas.keys()
            for linha in vista["linhas"]:
                item = linha["item"]
                assert linha["motivo"] == mudancas[item]["tipo"]
                assert all(linha[k] == mudancas[item][k] for k in ("antes", "depois"))
                assert [h["rodada"] for h in linha["historico"]] == [
                    i for i, ids in enumerate(selecoes[:n], 1) if item in ids]
                assert linha["incluivel"] == (n == 3 and item not in selecoes[2])

        vista = vistas[-1]
        assert vista["resumo"] == dict(itens=20, mudancas=12, estaveis=8, automaticas=6,
                                       manuais=0, anteriores=3, sem_alerta=3, disponiveis=6)
        sem = [r for r in vista["linhas"] if r["situacao"] == "sem_alerta"]
        assert sem == vista["linhas"][:3] and all(not r["historico"] and r["incluivel"] for r in sem)
        # Hipótese de supervisão definida por tipo de mudança, sem consultar rótulos.
        lote = [r["item"] for r in sem if r["motivo"] in ("diminuiu", "recuperado")]
        assert len(lote) == 2
        recusar(lote + [selecoes[2][0]], PermissionError)
        fila = abrir()
        assert c == fila.analise(*par) and cobertura(c) == vista
        recusar(lote, Interrupcao, interromper)
        fila = abrir()
        assert c == fila.analise(*par) and cobertura(c) == vista
        fases = []
        d = medir("inclusao", incluir, lote, lambda fase, etapa: fases.append((fase, etapa)))
        assert fases == [("antes_commit", "supervisor"), ("apos_commit", "supervisor")]
        fila = abrir()
        assert d == fila.analise(*par) and d["pedido"] != c["pedido"] and d["estado"] == "revisao"
        assert d["inclusoes"] == 2 and d["tentativas"] == c["tentativas"] and d["saldo"] == c["saldo"]
        assert d["historico"][:-2] == c["historico"]
        eventos = d["historico"][-2:]
        assert all(e["acao"] == "incluir" and e["etapa"] == "supervisor" for e in eventos)
        assert len({e["referencia"] for e in eventos}) == 2 and eventos[0]["instante"] == eventos[1]["instante"]
        manuais = [r for r in d["achados"] if r["etapa"] == "supervisor"]
        assert sorted(r["item"] for r in manuais) == sorted(lote)
        assert all("prioridade_humana" not in r for r in manuais)
        # Um pedido antigo não deve conseguir incluir nem mesmo um item ainda livre.
        livres = [r["item"] for r in sem if r["item"] not in lote]
        recusar(livres, PermissionError)
        recusar(livres + lote[:1], PermissionError, estado=d)
        fila = abrir()
        depois = cobertura(d)
        assert depois["resumo"] == dict(vista["resumo"], manuais=2, sem_alerta=1, disponiveis=4)
        assert [r["item"] for r in depois["linhas"] if r["situacao"] == "sem_alerta"] == livres
        assert sorted(r["item"] for r in depois["linhas"] if r["situacao"] == "manual") == sorted(lote)
        assert fila.listar() == fontes and fila.analise(*par) == d
        assert [fila.analise(*par, rodada=n) for n in (1, 2)] == [a, b]
        assert [cobertura(a), cobertura(b)] == vistas[:2]
    return dict(wolf=VERSAO, python=platform.python_version(), sqlite=sqlite3.sqlite_version, ms=tempos,
                selecoes=selecoes, revisada=sorted(r["item"] for r in d["achados"]), mudancas=sorted(mudancas),
                sem=[[r[k] for k in ("item", "motivo", "variacao", "qualidade_antes", "qualidade_depois")] for r in sem],
                leituras=sum(s["leituras"] for s in fontes), tentativas=sum(len(s["tentativas"]) for s in rodadas))


def pontuar(dados):
    """O programa já terminou. Somente este controlador conhece os rótulos."""
    universo = {f"i{i:02}" for i in range(1, 21)}
    mudancas = set(dados["mudancas"])
    a, b, c = map(set, dados["selecoes"])
    d = set(dados["revisada"])
    uniao = a | b | c
    assert a == b == {"i01", "i02", "i03", "i04", "i05", "i10", "i11"}
    assert c == {"i01", "i02", "i06", "i07", "i10", "i11"}
    assert mudancas - uniao == {"i08", "i09", "i12"} and d == c | {"i08", "i09"}
    assert dados["sem"] == [["i09", "recuperado", None, "missing", "known"],
                            ["i08", "diminuiu", -90, "known", "known"],
                            ["i12", "aumentou", 2, "known", "known"]]
    selecoes = dict(referencia=a, controle=b, candidata=c, uniao=uniao, revisada=d,
                    uniao_revisada=uniao | d, todas_mudancas=mudancas)
    padrao = {"i01", "i02", "i03", "i05", "i06", "i08", "i09", "i11"}
    rotulos = dict(original=padrao, troca=padrao ^ {"i08", "i12"},
                   estavel=padrao ^ {"i08", "i09", "i12", "i13"})
    assert uniao <= mudancas <= universo and padrao <= mudancas
    assert rotulos["estavel"] - mudancas == {"i13"}
    assert all(len(ids) == 8 and ids <= universo for ids in rotulos.values())
    return {cenario: {nome: dict(itens=len(ids), vp=len(ids & positivos), fp=len(ids - positivos),
                                 fn=len(positivos - ids), vn=len(universo - positivos - ids))
                      for nome, ids in selecoes.items()} for cenario, positivos in rotulos.items()}


def executar(programa, deslocamento):
    if __package__:
        from . import avaliar_rodadas
    else:
        import avaliar_rodadas

    with TemporaryDirectory(prefix="wolf-cobertura-") as tmp:
        pasta = Path(tmp) / "amostra"
        avaliar_rodadas.executar(pasta, programa, deslocamento, portatil=True)
        env = dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TMP", "TEMP", "TMPDIR"), str(pasta))
        if os.name == "nt":
            env["SystemRoot"] = os.environ["SystemRoot"]
        fonte = getsource(conferir) + "\nimport json\nprint(json.dumps(conferir()))\n"
        r = subprocess.run([sys.executable, "-I", "-B", "-S", "-"], cwd=pasta, env=env, input=fonte.encode(),
                           capture_output=True, timeout=120, check=True)
        return json.loads(r.stdout)


def verificar(esperado):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import aplicativo

    programa = aplicativo()
    soma = sha256(programa).hexdigest()
    if esperado is not None and soma != esperado.lower():
        raise ValueError("Pacote diferente da revisão solicitada.")
    tempos = {}
    primeiro = None
    for deslocamento in (0, 5, 11):
        dados = executar(programa, deslocamento)
        for nome, tempo in dados.pop("ms").items():
            tempos.setdefault(nome, []).append(tempo)
        if primeiro is None:
            primeiro = dados
        assert dados == primeiro
    resultados = pontuar(primeiro)
    resumo = {k: primeiro[k] for k in ("wolf", "python", "sqlite", "leituras", "tentativas")}
    print(json.dumps(dict(**resumo, sha256=soma, resultados=resultados, ms=tempos,
                          mediana_ms={nome: median(serie) for nome, serie in tempos.items()})))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Habilite as verificações do Python.")
    p = ArgumentParser(description=__doc__)
    p.add_argument("--sha256", help="Exige o SHA-256 esperado do WOLF.pyzw.")
    try:
        verificar(p.parse_args().sha256)
    except (AssertionError, OSError, ValueError, subprocess.SubprocessError):
        raise SystemExit("Verificação de cobertura incompleta. Confira o ambiente e o pacote.") from None
