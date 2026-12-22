"""Compara quatro tratamentos dos mesmos relatórios sintéticos, com rótulos externos."""

from contextlib import closing
import json
from pathlib import Path
from random import Random
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from packages.agents.analise import Revisao
from packages.orchestration.comparacao import comparar
from packages.core.identidade import chave_registro


def gerar(nome, numero):
    """As marcações representam eventos inseridos pelo verificador, sem usar os analistas."""
    rng = Random(4010 + numero)
    linhas = []
    for i in range(160):
        base = rng.randrange(1, 50)
        if nome == "estavel":
            d = rng.randint(-3, 3)
        elif nome == "coletivo":
            d = rng.randint(57, 63)
        elif nome == "misto":
            d = rng.randint(-3, 3) + 60 * (i % 2)
        else:
            d = rng.randint(-40, 40)
        linhas.append((base * 100, base * (100 + d), False))
    # Um movimento inserido pode coincidir com um movimento habitual. O
    # verificador mede a perda de informação também nesse cenário ambíguo.
    for d in [-85, -60, -45, -28, -15, 15, 28, 45, 60, 85] * 2:
        base = rng.randrange(1, 50)
        linhas.append((base * 100, base * (100 + d), True))
    linhas += [(100, "fora", True), (100, None, True), (100, 0, True), ("fora", 100, True)] * 5
    rng.shuffle(linhas)
    esperado = {f"a{i:04}" for i, (_, _, sinal) in enumerate(linhas) if sinal}

    def relatorio(posicao):
        dados = [dict(item=f"a{i:04}", quality="missing" if r[posicao] is None else "known", value=r[posicao])
                 for i, r in enumerate(linhas) if r[posicao] != "fora"]
        codigo = ("inicial", "atual")[posicao]
        return dict(estado="concluida", consolidacoes=1, resultados=dados, fonte="arquivo",
                    codigo=codigo, escopo=["sintetica", nome, codigo, "v1"], pedido=chave_registro(dados))

    return relatorio(0), relatorio(1), esperado


def revisar(a, b, modo, modelo):
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("CREATE TABLE fila (codigo TEXT PRIMARY KEY)")
        db.executemany("INSERT INTO fila VALUES (?)", [(a["codigo"],), (b["codigo"],)])
        r = Revisao(db, a, b)
        perfis = {"integridade": dict(provedor="local", modelo="cadastro"),
                  "variacao": dict(provedor=modo, modelo=modelo)}
        inicio = r.operar(0, "criar", None, perfis, None, None)
        fim = r.operar(1, "processar", inicio["pedido"], None, None, None)
        if fim["estado"] != "revisao" or fim["pareceres"] != 2 or fim["leituras"]:
            raise RuntimeError("Fluxo de revisão divergente")
        todos = {r["item"] for r in comparar(a, b)["alteracoes"]}
        achados = {r["item"] for r in fim["achados"]}
        outros = {r["item"] for r in fim["outras_mudancas"]}
        if outros != todos - achados:
            raise RuntimeError("Uma mudança ficou invisível ou repetida na revisão.")
        return fim["achados"]


def avaliar():
    resultado = {}
    for numero, nome in enumerate(("estavel", "coletivo", "disperso", "misto")):
        a, b, esperado = gerar(nome, numero)
        metodos = {"todas": comparar(a, b)["alteracoes"], "limiar": revisar(a, b, "local", "limiar"),
                   "robusto": revisar(a, b, "local", "robusto")}
        if revisar(a, b, "processo", "robusto") != metodos["robusto"]:
            raise RuntimeError("Divergência entre o aplicativo e o processo separado.")
        resultado[nome] = {}
        for metodo, dados in metodos.items():
            selecionados = {d["item"] for d in dados}
            if len(esperado) != 40 or len(selecionados) != len(dados):
                raise RuntimeError("Contagem ou duplicidade inesperada.")
            resultado[nome][metodo] = [len(esperado & selecionados), len(selecionados - esperado),
                                       len(esperado - selecionados)]
    return resultado


if __name__ == "__main__":
    print(json.dumps(avaliar()))
