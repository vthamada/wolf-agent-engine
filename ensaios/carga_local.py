"""Exercita a capacidade anunciada do CSV com uma pausa e reabertura da fila."""

from collections import Counter
import csv
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from packages.core.arquivos import exportar
from packages.orchestration.fila import Fila


def conferir_coleta(fila, quantidade):
    inicio = perf_counter()
    resumo = fila.coleta("limite")
    tempo = round((perf_counter() - inicio) * 1000, 2)
    if (resumo["total"] != 5000 or resumo["pendentes"] or resumo["incertas"]
            or any(resumo[c] != quantidade for c in ("confirmados", "reservas", "leituras"))
            or len(resumo["tentativas"]) != quantidade):
        raise RuntimeError("Contagem da coleta divergente")
    for i, linha in enumerate(resumo["tentativas"]):
        qualidade = "missing" if i % 5 == 0 else "known"
        if (linha["item"] != f"i{i+1:05}" or linha["numero"] != 1
                or linha["situacao"] != "confirmada" or linha["cota"] is not None
                or linha["resultado"] != qualidade or linha["leitura"] != qualidade):
            raise RuntimeError("Evidência de tentativa divergente")
    return resumo["tentativas"], tempo


def medir(raiz):
    entrada, saida = raiz / "entrada.csv", raiz / "saida.csv"
    with entrada.open("x", encoding="utf-8", newline="") as arq:
        gravar = csv.writer(arq, delimiter=";")
        gravar.writerow(["item", "valor"])
        for i in range(5000):
            gravar.writerow([f"t{i:04}", "" if i % 5 == 0 else i % 11])
    inicio = perf_counter()
    fila = Fila(raiz, "teste", "carga")
    m = fila.nova("limite", arquivo=entrada)
    m = fila.agir("limite", "autorizar", m["pedido"])
    chamadas = 0

    def pausa():
        nonlocal chamadas
        chamadas += 1
        # A primeira verificação ocorre antes do lote. As outras, após cada commit.
        return chamadas == 101

    m = fila.processar("limite", m["pedido"], pausa=pausa)
    if m["estado"] != "pausada" or len(m["resultados"]) != 100:
        raise RuntimeError("O ponto de pausa não corresponde aos recibos")
    entrada.unlink()
    fila = Fila(raiz, "teste", "carga")
    anteriores, parcial = conferir_coleta(fila, 100)
    m = fila.agir("limite", "retomar", m["pedido"])
    m = fila.processar("limite", m["pedido"])
    if (m["estado"] != "aprovacao" or m["leituras"] != 5000 or m["chamadas"] != 0
            or m["consolidacoes"] != 1 or len(m["resultados"]) != 5000):
        raise RuntimeError("Divergência na coleta")
    for i, r in enumerate(m["resultados"]):
        if (r["item"], r["value"]) != (f"t{i:04}", None if i % 5 == 0 else i % 11):
            raise RuntimeError("Resultado diferente da origem")
    m = fila.agir("limite", "aprovar", m["pedido"])
    finais, completo = conferir_coleta(Fila(raiz, "teste", "carga"), 5000)
    if finais[:100] != anteriores:
        raise RuntimeError("As tentativas confirmadas antes da pausa mudaram")
    exportar(saida, m)
    with saida.open(encoding="utf-8-sig", newline="") as arq:
        linhas = list(csv.DictReader(arq, delimiter=";"))
    if len(linhas) != 5000 or len({r["item"] for r in linhas}) != 5000:
        raise RuntimeError("Contagem da exportação divergente")
    return dict(segundos=round(perf_counter() - inicio, 2), leituras=m["leituras"],
                coleta_ms_100=parcial, coleta_ms_5000=completo, preservadas=len(anteriores),
                exportados=len(linhas), qualidade=Counter(r["qualidade"] for r in linhas),
                zeros=sum(r["valor"] == "0" for r in linhas))


if __name__ == "__main__":
    with TemporaryDirectory(prefix="carga-wolf-") as tmp:
        print(json.dumps(medir(Path(tmp))))
