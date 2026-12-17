"""Conferência determinística e avaliação em separado. Não consulta APIs nem ativa regras."""
from collections import Counter, defaultdict
from hashlib import sha256
from html.parser import HTMLParser

from integrations.olist.conferencia_estoque import avaliar


class _Historico(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rotulos = {}
        self.linha = None
        self.celula = False

    def handle_starttag(self, tag, attrs):
        if tag == "tr" and "data-e" in dict(attrs):
            self.linha = [dict(attrs)["data-e"]]
        if tag == "td" and self.linha:
            self.celula = True
            self.linha.append("")

    def handle_endtag(self, tag):
        if tag == "td":
            self.celula = False
        if tag == "tr" and self.linha:
            estado, sku, variante = self.linha[:3]
            k = (sku, variante)
            if "—" not in k:
                self.rotulos[k] = estado if k not in self.rotulos else None
            self.linha = None

    def handle_data(self, data):
        if self.celula:
            self.linha[-1] += data


def conferir(antes, digest, amostra):
    """Usa apenas um vínculo exato e único. Confere o relatório contra os dois valores brutos."""
    if sha256(antes).hexdigest() != digest:
        raise ValueError("Relatório anterior incompatível.")
    base = _Historico()
    base.feed(antes.decode("utf8"))
    base.close()
    atual = avaliar(amostra)
    rotulos = []
    vistos = Counter(r["sku"] for r in amostra)
    for fonte, r in zip(amostra, atual["linhas"], strict=True):
        if fonte["motivo"] != "comparavel" or vistos[fonte["sku"]] != 1:
            continue
        correto = "igual" if fonte["olist"] - fonte["ml"] == 0 else "divergente"
        if r["motivo"] != correto:
            raise ValueError("Revisar a comparação.")
        anterior = base.rotulos.get((r["sku"],r["variante"]))
        if anterior in ("igual", "divergente"):
            rotulos.append((anterior, correto))
    return rotulos


def ensaiar(rotulos):
    """Nenhum identificador ou valor entra no treino. Um terço dos pares fica fora dele."""
    permitidos = ("igual","divergente")
    if not all(type(x) is tuple and len(x)==2 and all(y in permitidos for y in x) for x in rotulos):
        raise ValueError("Somente classificações permitidas.")
    treino = defaultdict(Counter)
    prova = []
    for i, (anterior, referencia) in enumerate(rotulos):
        if i % 3 == 0:
            prova.append((anterior, referencia))
        else:
            treino[anterior][referencia] += 1
    def pontuar(candidata):
        m = dict(acertos=0, falsos_positivos=0, omissoes=0)
        for x,y in prova:
            previsao = x
            if candidata and treino[x]["divergente"] != treino[x]["igual"]:
                previsao = treino[x].most_common(1)[0][0]
            m["acertos" if previsao==y else "omissoes" if y=="divergente" else "falsos_positivos"] += 1
        return m
    a,b = pontuar(False),pontuar(True)
    cobertura = {y for _,y in prova} == set(permitidos)
    return dict(pares=len(rotulos), treino=len(rotulos)-len(prova), teste=len(prova),
                referencia=a, candidata=b, ambas_classes=cobertura,
                recomendar_revisao=cobertura and b["acertos"]>a["acertos"] and b["omissoes"]<=a["omissoes"],
                ativada=False)
