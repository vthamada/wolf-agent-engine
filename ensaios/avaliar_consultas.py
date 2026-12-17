"""Mede a influência de histórico e coordenação em relatórios sintéticos aprovados."""

import csv
import json
from pathlib import Path
from platform import python_version, system
import sqlite3
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.core import VERSAO
from packages.memory.copia import restaurar, salvar
from packages.orchestration.fila import Fila


LOTES = ("historico", "anterior", "atual")
ESCOPO = ("sintetica", "estudo")
MODOS = ("regra2", "dupla2", "regra3", "dupla3")


def gerar(pasta):
    """Só escreve item e valor. None indica campo vazio e 'fora' omite a linha."""
    linhas = [
        (10, 10, 10), (0, 0, 0), (30, 20, 21), (100, 100, 150),
        (10, 10, 0), (5, 5, None), (7, 7, "fora"), ("fora", "fora", 4),
        (5, 5, 6), (10, 10, 5), (22, 15, 15), (8, 8, -1),
        (0, None, 0), (0, None, 4), (8, None, 0), (-10, None, 9),
        (12, None, 18), (10, None, 9), (100, None, 200), (120, None, 120),
        (13, None, 17), (None, None, 57), ("fora", None, 0), (100, None, 50),
    ]
    for pos, codigo in enumerate(LOTES):
        with (pasta / f"{codigo}.csv").open("x", encoding="utf-8", newline="") as f:
            escritor = csv.writer(f, delimiter=";")
            escritor.writerow(["item", "valor"])
            # A ordenação difere entre lotes. A junção precisa usar o identificador.
            dados = [(f"i{i:02}", r[pos]) for i, r in enumerate(linhas, 1) if r[pos] != "fora"]
            escritor.writerows(dados[pos:] + dados[:pos])


def pontuar(alertas):
    """Somente este verificador recebe os rótulos dos incidentes inseridos."""
    positivos = {f"i{i:02}" for i in (5, 6, 7, 9, 10, 12, 14, 15, 16, 17, 18, 22)}
    universo = {f"i{i:02}" for i in range(1, 25)}
    ids = set(alertas)
    if len(alertas) != len(ids) or not ids <= universo:
        raise ValueError("Alerta repetido ou fora do lote.")
    return dict(vp=len(ids & positivos), fp=len(ids - positivos),
                fn=len(positivos - ids), vn=len(universo - ids - positivos))


def preparar(pasta):
    gerar(pasta)
    agora = 0
    fila = Fila(pasta, *ESCOPO, relogio=lambda: agora)
    for agora, codigo in enumerate(LOTES, 1):
        caminho = pasta / f"{codigo}.csv"
        s = fila.nova(codigo, arquivo=caminho)
        s = fila.agir(codigo, "autorizar", s["pedido"])
        s = fila.processar(codigo, s["pedido"])
        s = fila.agir(codigo, "aprovar", s["pedido"])
        if s["estado"] != "concluida" or s["leituras"] != s["total"]:
            raise RuntimeError("Coleta inesperada.")
        caminho.unlink()
    perfis = {k: dict(provedor="local", modelo=v, timeout=15, alternativa=None)
              for k, v in (("integridade", "cadastro"), ("variacao", "limiar"))}
    fila.configurar_time("dupla", perfis, 2)
    salvar(fila, pasta / "copia")


def regra(fila, historico):
    """Controle independente com Cadastro e limiar de 50% nos inteiros do ensaio."""
    def ler(codigo):
        s = fila.ver(codigo)
        if s["estado"] != "concluida" or s["consolidacoes"] != 1:
            raise ValueError("Relatório pendente.")
        return {r["item"]: r["value"] for r in s["resultados"]}

    base = ler("historico") if historico else {}
    anterior, atual = ler("anterior"), ler("atual")
    alertas = []
    for item in sorted(anterior.keys() | atual.keys()):
        b = atual.get(item)
        if b is None or item not in anterior:
            alertas.append(item)
            continue
        a = anterior[item] if anterior[item] is not None else base.get(item)
        if a is not None and a != b and 2 * abs(b - a) >= abs(a):
            alertas.append(item)
    return alertas


def medir(fila, modo):
    historico = modo.endswith("3")
    if modo.startswith("regra"):
        inicio = perf_counter_ns()
        alertas = regra(fila, historico)
        return alertas, perf_counter_ns() - inicio

    par = LOTES[1:]
    base = "historico" if historico else None
    inicio = perf_counter_ns()
    s = fila.analise(*par, "criar", equipe="dupla", versao=1, base=base)
    s = fila.analise(*par, "processar", pedido=s["pedido"])
    alertas = sorted(r["item"] for r in s["achados"])
    tempo = perf_counter_ns() - inicio
    if (s["estado"] != "revisao" or s["pareceres"] != 2 or s["leituras"] or s["chamadas_externas"]
            or s.get("base") != base or [t["estado"] for t in s["tentativas"]] != ["confirmada"] * 2):
        raise RuntimeError("Pareceres, tentativas ou leituras divergentes.")
    consultas = s.get("consultas", [])
    ids = {r["item"] for r in consultas}
    pedidos = {f"i{i:02}" for i in range(13, 25)} if historico else set()
    if ids != pedidos or len(consultas) != len(pedidos):
        raise RuntimeError("Pedido de conferência ausente, repetido ou inesperado.")
    for r in consultas:
        esperado = "sem_base" if r["item"] in ("i22", "i23") else "respondida"
        if r["estado"] != esperado:
            raise RuntimeError("Conferência pendente ou sem respaldo numérico.")
    demais = {r["item"] for r in s["outras_mudancas"]}
    mudancas = {r["item"] for r in fila.comparar(*par)["alteracoes"]}
    if not set(alertas) <= mudancas or demais != mudancas - set(alertas):
        raise RuntimeError("A revisão ocultou ou repetiu uma mudança.")
    return alertas, tempo


def comparar(pasta, repeticoes):
    """Restaura sempre a mesma cópia e alterna a ordem de medição."""
    preparar(pasta)
    tempos = {modo: [] for modo in MODOS}
    alertas = {}
    for rodada in range(repeticoes):
        pos = rodada % len(MODOS)
        for modo in MODOS[pos:] + MODOS[:pos]:
            with TemporaryDirectory(dir=pasta) as destino:
                restaurar(pasta / "copia", Path(destino), *ESCOPO)
                fila = Fila(destino, *ESCOPO, relogio=lambda: 4)
                ids, ns = medir(fila, modo)
                if alertas.setdefault(modo, ids) != ids:
                    raise RuntimeError("Seleção instável entre repetições.")
                tempos[modo].append(ns)
    if alertas["dupla2"] != alertas["regra2"] or alertas["dupla3"] != alertas["regra3"]:
        raise RuntimeError("A dupla divergiu da regra com acesso aos mesmos lotes.")
    return {modo: dict(**pontuar(alertas[modo]), ms=[round(t / 1e6, 3) for t in serie],
                       mediana_ms=round(median(serie) / 1e6, 3)) for modo, serie in tempos.items()}


if __name__ == "__main__":
    with TemporaryDirectory() as temporario:
        resultado = comparar(Path(temporario), len(MODOS))
    print(json.dumps(dict(wolf=VERSAO, sistema=system(), python=python_version(),
                          sqlite=sqlite3.sqlite_version, resultados=resultado)))
