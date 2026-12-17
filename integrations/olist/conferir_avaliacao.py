"""Recalcula a revisão local sem imprimir saldos, identificadores ou observações."""
from argparse import ArgumentParser
from collections import Counter
from datetime import datetime
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re


class Linhas(HTMLParser):
    def __init__(self):
        super().__init__()
        self.estados = []
        self.referencias = []

    def handle_starttag(self, tag, attrs):
        if tag == "tr" and "data-e" in dict(attrs):
            self.estados.append(dict(attrs)["data-e"])

    def handle_data(self, data):
        if re.fullmatch(r"Referência SHA-256 · [0-9a-f]{64}", data):
            self.referencias.append(data[-64:])


def _exigir(ok):
    if not ok:
        raise ValueError("Avaliação incompatível com o relatório.")


def _unicos(pares):
    d = dict(pares)
    _exigir(len(d) == len(pares))
    return d


def conferir(html, dados, digest):
    _exigir(sha256(html).hexdigest() == digest)
    pagina = Linhas()
    pagina.feed(html.decode("utf8"))
    pagina.close()
    r = json.loads(dados, object_pairs_hook=_unicos)
    _exigir(type(r) is dict and r.keys() == {
        "referencia", "decisao", "metricas", "segundos", "data", "observacoes", "avaliacoes"})
    _exigir(pagina.referencias == [r["referencia"]])
    _exigir(type(r["observacoes"]) is str and len(r["observacoes"]) <= 240)
    _exigir(type(r["data"]) is str and datetime.fromisoformat(r["data"]).utcoffset() is not None)
    _exigir(r["decisao"] in ("pendente", "corrigir", "interromper", "aceitar"))
    _exigir(type(r["avaliacoes"]) is list and 1 <= len(r["avaliacoes"]) == len(pagina.estados) <= 100)
    m = dict(acertos=0, omissoes=0, falsos_positivos=0, inconclusivos=0, pendentes=0)
    faltas = Counter()
    for previsto, manual in zip(pagina.estados, r["avaliacoes"], strict=True):
        _exigir(previsto in ("igual", "divergente", "sem_identificacao", "ambiguo", "nao_localizado",
                             "indisponivel", "falha", "duplicado"))
        _exigir(manual in ("", "igual", "divergente", "incerto"))
        if not manual:
            campo = "pendentes"
        elif manual == "incerto" or previsto not in ("igual", "divergente"):
            campo = "inconclusivos"
            if manual != "incerto":
                faltas[manual] += 1
        elif manual == previsto:
            campo = "acertos"
        else:
            campo = "omissoes" if manual == "divergente" else "falsos_positivos"
        m[campo] += 1
    _exigir(r["metricas"] == m and all(type(x) is int for x in r["metricas"].values()))
    _exigir((r["segundos"] is None and m["pendentes"] == len(pagina.estados)) or
            (type(r["segundos"]) is int and r["segundos"] >= 0))
    _exigir(r["decisao"] != "aceitar" or
            (m["acertos"] and r["segundos"] and not faltas["divergente"]
             and not (m["pendentes"] or m["omissoes"] or m["falsos_positivos"])))
    return dict(decisao_informada=r["decisao"], segundos=r["segundos"], total=len(pagina.estados),
                metricas=m, sem_previsao_com_referencia=dict(faltas), custo_medido=None)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("relatorio", type=Path)
    parser.add_argument("avaliacao", type=Path)
    parser.add_argument("--sha256", required=True, help="Soma do HTML original, conferida à parte")
    a = parser.parse_args()
    try:
        _exigir(a.relatorio.stat().st_size <= 2**20 and a.avaliacao.stat().st_size <= 16384)
        print(json.dumps(conferir(a.relatorio.read_bytes(), a.avaliacao.read_bytes(), a.sha256)))
    except (OSError, ValueError, TypeError, RecursionError, OverflowError):
        parser.exit(1, "Arquivos inválidos ou incompatíveis. Preserve os originais.\n")
