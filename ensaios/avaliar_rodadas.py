"""Mede o que uma referência aprovada acrescenta à conferência de outra equipe."""

from argparse import ArgumentParser
import csv
from hashlib import sha256
from inspect import getsource
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory


def entradas(pasta, deslocamento):
    # A ausência na fonte difere de uma linha sem valor. A ordem varia entre arquivos.
    pares = [
        (10, 0), (5, None), ("fora", 8), ("fora", 14), ("fora", 3),
        (100, 71), (100, 80), (1000, 910), (None, 7), (7, "fora"),
        (100, 50), (100, 102), (10, 10), (4, 4), (12, 12),
        (9, 9), (1, 1), (8, 8), (7, 7), (6, 6),
    ]
    for pos, codigo in enumerate(("anterior", "atual")):
        linhas = [(f"i{i:02}", par[pos]) for i, par in enumerate(pares, 1) if par[pos] != "fora"]
        n = deslocamento + 3 * pos
        with (pasta / f"{codigo}.csv").open("x", encoding="utf8", newline="") as arquivo:
            gravar = csv.writer(arquivo, delimiter=";")
            gravar.writerow(("item", "valor"))
            gravar.writerows(linhas[n:] + linhas[:n])


def exercicio(*, portatil=False):
    """Executado em diretório temporário. Este trecho não recebe os rótulos de avaliação."""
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
        if portatil:
            return Fila("dados", "local", "teste")
        return Fila("dados", "local", "teste", relogio=lambda: 100)

    def medir(nome, fn, *args, **kwargs):
        inicio = perf_counter_ns()
        resultado = fn(*args, **kwargs)
        tempos[nome] = round((perf_counter_ns() - inicio) / 1e6, 3)
        return resultado

    fila = abrir()
    for codigo, quantidade in zip(par, (17, 19), strict=True):
        s = fila.nova(codigo, arquivo=Path(codigo + ".csv"))
        s = fila.agir(codigo, "autorizar", s["pedido"])
        s = fila.processar(codigo, s["pedido"])
        s = fila.agir(codigo, "aprovar", s["pedido"])
        assert s["estado"] == "concluida" and s["leituras"] == quantidade
    fontes = fila.listar()

    def revisar(nome, equipe, versao, provedores, regras, anterior=None):
        perfis = {etapa: dict(provedor=p, modelo=m, alternativa=None, timeout=30)
                  for etapa, p, m in zip(("integridade", "variacao"), provedores, regras, strict=True)}
        fila.configurar_time(equipe, perfis, 3, versao=versao - 1)
        acao = "criar" if anterior is None else "reiniciar"
        pedido = anterior["pedido"] if anterior is not None else None
        s = fila.analise(*par, acao, pedido=pedido, equipe=equipe, versao=versao)
        if portatil and nome == "candidata":
            # A validade da supervisão começa quando o usuário consolida os pareceres.
            for _ in range(2):
                s = fila.analise(*par, "passo", pedido=s["pedido"])
            assert s["estado"] == "pronta" and s["validade"] is None and s["etapas"]["consolidacao"] == "pronta"
        else:
            s = medir(nome, fila.analise, *par, "processar", pedido=s["pedido"])
            assert s["estado"] == "revisao"
        assert s["saldo"] == 1 and s["pareceres"] == 2
        assert tuple(t["provedor"] for t in s["tentativas"]) == provedores
        assert all(t["estado"] == "confirmada" and t["recibo"] for t in s["tentativas"])
        return s

    def comparar(a, b):
        return fila.comparar_rodadas(*par, a["rodada"], b["rodada"],
                                     pedido_referencia=a["pedido"], pedido_candidata=b["pedido"])

    regras = ("cadastro", "limiar")
    mistos = ("acp", "processo")
    with ExitStack() as bloqueios:
        def negar(objeto, nome):
            bloqueios.enter_context(patch.object(objeto, nome, side_effect=AssertionError(nome)))

        negar(LocalConnector, "call")
        a = revisar("referencia", "origem", 1, ("local", "local"), regras)
        # Marcas de supervisão fictícias, deliberadamente falíveis.
        for acao, itens in (("marcar-alta", ["i01", "i02", "i03", "i04"]),
                            ("marcar-normal", ["i05", "i10", "i11"])):
            a = fila.analise(*par, acao, itens=itens, pedido=a["pedido"])
        a = fila.analise(*par, "aprovar", pedido=a["pedido"])
        b = revisar("controle", "mista", 1, mistos, regras, a)
        b = fila.analise(*par, "aprovar", pedido=b["pedido"])
        c = revisar("candidata", "mista", 2, mistos, ("cobertura", "robusto"), b)
        referencias = fila.revisoes()
        for objeto, nome in ((analise.Revisao, "_parecer"), (analistas, "analisar"),
                             (triagem, "classificar"), (subprocess, "Popen")):
            negar(objeto, nome)
        fila = abrir()
        controle = comparar(a, b)
        assert controle["mesma_base"] and controle["resumo"]["divergentes"] == 0
        assert controle["referencia"]["provedores"] == dict(integridade="local", variacao="local")
        assert controle["candidata"]["provedores"] == dict(integridade="acp", variacao="processo")
        if portatil:
            assert c == fila.analise(*par) and fila.listar() == fontes
            assert a["estado"] == b["estado"] == "concluida" and c["rodada"] == 3
            return
        visto = medir("comparacao", comparar, a, c)
        assert visto["mesma_base"] and fila.revisoes() == referencias
        for papel, estado in (("referencia", a), ("candidata", c)):
            resumo = visto[papel]
            assert resumo["tentativas"] == 2 and resumo["saldo"] == 1
            assert resumo["duracao_ms"] == sum(t["duracao_ms"] for t in estado["tentativas"])
            assert resumo["sem_tempo"] == 0 and resumo["manuais"] == 0
        linhas = visto["linhas"]
        por_id = {r["item"]: r for r in linhas}
        assert len(por_id) == len(linhas)
        assert por_id["i01"]["qualidade_depois"] == "known" and por_id["i01"]["depois"] == 0
        assert por_id["i02"]["qualidade_depois"] == "missing" and por_id["i02"]["depois"] is None
        assert {r["item"] for r in linhas if r["situacao"] == "diferente"} == {"i11"}
        assert {r["item"] for r in linhas if r["referencia"]} == {r["item"] for r in a["achados"]}
        assert {r["item"] for r in linhas if r["candidata"]} == {r["item"] for r in c["achados"]}
        assert {r["item"] for r in linhas if r["incluivel"]} == {"i03", "i04", "i05"}
        assert {r["item"] for r in c["outras_mudancas"]} == {"i03", "i04", "i05", "i08", "i09", "i12"}
        altas = [r["item"] for r in linhas if r["alta_ausente"]]
        assert set(altas) == {"i03", "i04"} == {r["item"] for r in linhas[:2]}
        assert all(r["incluivel"] for r in linhas[:2])
        # Decisão simulada após conferir as duas altas. i04 era uma entrada programada.
        d = medir("inclusao", fila.analise, *par, "incluir", item="i03", pedido=visto["candidata"]["pedido"])
        fila = abrir()
        depois = comparar(a, d)
        assert d["estado"] == "revisao" and d["tentativas"] == c["tentativas"] and d["saldo"] == c["saldo"]
        assert d["pedido"] != c["pedido"] and {"i08", "i09"} <= {r["item"] for r in d["outras_mudancas"]}
        assert d == fila.analise(*par) and a == fila.analise(*par, rodada=1) and b == fila.analise(*par, rodada=2)
        assert depois["resumo"]["altas_ausentes"] == 1 and depois["candidata"]["manuais"] == 1
        assert fila.listar() == fontes
        inclusao, = [r for r in d["achados"] if r["etapa"] == "supervisor"]
        assert inclusao["item"] == "i03" and "prioridade_humana" not in inclusao
    return dict(wolf=VERSAO, python=platform.python_version(), sqlite=sqlite3.sqlite_version, ms=tempos,
                referencia=[r["item"] for r in a["achados"]], candidata=[r["item"] for r in c["achados"]],
                revisada=[r["item"] for r in d["achados"]], altas=altas, resumo=visto["resumo"],
                mudancas=len(fila.comparar(*par)["alteracoes"]), outras_mudancas=len(c["outras_mudancas"]),
                tentativas=sum(len(s["tentativas"]) for s in (a, b, c)))


def pontuar(dados):
    # Só o verificador conhece os incidentes inseridos e calcula os erros de cada seleção.
    incidentes = {"i01", "i02", "i03", "i05", "i06", "i08", "i09", "i11"}
    universo = {f"i{i:02}" for i in range(1, 21)}

    def contar(ids):
        assert ids <= universo
        return dict(vp=len(ids & incidentes), fp=len(ids - incidentes),
                    fn=len(incidentes - ids), vn=len(universo - ids - incidentes))

    a, c, d = (set(dados[k]) for k in ("referencia", "candidata", "revisada"))
    assert dados["mudancas"] == 12 and dados["outras_mudancas"] == 6
    assert a == {"i01", "i02", "i03", "i04", "i05", "i10", "i11"}
    assert c == {"i01", "i02", "i06", "i07", "i10", "i11"}
    assert d == c | {"i03"} and incidentes - (a | c) == {"i08", "i09"}
    assert dados["resumo"] == dict(itens=len(universo), uniao=len(a | c), comuns=len(a & c),
                                   so_referencia=len(a - c), so_candidata=len(c - a),
                                   divergentes=len(a ^ c) + 1, altas_referencia=4,
                                   altas_ausentes=2, recuperaveis=3, sem_achado=len(universo - a - c))
    return dict(referencia=contar(a), candidata=contar(c), uniao=contar(a | c),
                copiando_altas=contar(c | set(dados["altas"])), revisada=contar(d))


def executar(pasta, programa, deslocamento, *, portatil=False):
    """Prepara um exercício novo. Apenas a simulação entra no processo descartável."""
    pasta.mkdir(mode=0o700)
    entradas(pasta, deslocamento)
    with (pasta / "WOLF.pyzw").open("xb") as f:
        f.write(programa)
    with (pasta / "exercicio.py").open("x", encoding="utf8") as f:
        f.write(getsource(exercicio) + f"\nimport json\nprint(json.dumps(exercicio(portatil={portatil})))\n")
    env = dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TMP", "TEMP", "TMPDIR"), str(pasta))
    if os.name == "nt":
        env["SystemRoot"] = os.environ["SystemRoot"]
    r = subprocess.run([sys.executable, "-I", "-B", "-S", "exercicio.py"], cwd=pasta, env=env,
                       capture_output=True, stdin=subprocess.DEVNULL, timeout=240, check=True)
    return json.loads(r.stdout)


def verificar(esperado):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import aplicativo

    programa = aplicativo()
    soma = sha256(programa).hexdigest()
    if esperado is not None and soma != esperado.lower():
        raise ValueError("O programa gerado diverge do SHA-256 solicitado.")
    tempos = {}
    primeiro = None
    for deslocamento in (0, 5, 11):
        with TemporaryDirectory(prefix="wolf-rodadas-") as tmp:
            dados = executar(Path(tmp) / "amostra", programa, deslocamento)
            for nome, tempo in dados.pop("ms").items():
                tempos.setdefault(nome, []).append(tempo)
            if primeiro is None:
                primeiro = dados
            assert primeiro == dados
    resultado = pontuar(primeiro)
    for campo in ("referencia", "candidata", "revisada", "altas"):
        del primeiro[campo]
    print(json.dumps(dict(**primeiro, sha256=soma, resultados=resultado, ms=tempos,
                          mediana_ms={nome: median(serie) for nome, serie in tempos.items()})))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Habilite as verificações do Python.")
    p = ArgumentParser(description=__doc__)
    p.add_argument("--sha256", help="Exige o SHA-256 esperado do WOLF.pyzw.")
    try:
        verificar(p.parse_args().sha256)
    except (AssertionError, OSError, ValueError, subprocess.SubprocessError):
        raise SystemExit("Verificação de rodadas incompleta. Confira o ambiente e a versão do programa.") from None
