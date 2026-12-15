"""Verifica prioridades de revisão em casos sintéticos separados dos exemplos de treino."""

import json
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ensaios.extensoes.analistas import analisar


# Congelados antes de avaliar os classificadores. A posição é usada apenas pelo verificador.
TRANSICOES = (
    ("fora", "known"), ("missing", "missing"), ("known", "failed"),
    ("failed", "fora"), ("failed", "missing"), ("known", "missing"),
    ("missing", "fora"), ("fora", "failed"), ("fora", "missing"),
    ("known", "fora"), ("missing", "failed"), ("failed", "failed"),
)
PARES = (
    (2030, 3045), (3170, 952), (3170, 951), (-631, -233),
    (174, 0), (0, -451), (-940, -1598), (-940, -1597),
    (89, -11), (-31, 22), (3170, 950), (1220, 610),
)
BASE = (
    (771, 3084), (230, 69), (230, 70), (-278, 0),
    (0, 781), (-202, 12), (0, 0), (9300, 4651),
)
ORDEM = ((1, 0), (31, 31), (13, 5), (7, 17))
TOPO = 10


def gabarito():
    """Apenas o verificador conhece a classe e os itens que não geram achado."""
    return frozenset((3, 6, 8, 10, 11, 12, 15, 17, 19, 21, 22, 23, 26, 28, 30))


def preparar(multiplicador, deslocamento):
    """Renomeia as referências e executa as regras originais antes de qualquer triagem."""
    indices = {f"r{1 + ((i - 1) * multiplicador + deslocamento) % 32:05d}": i for i in range(1, 33)}
    if len(indices) != 32:
        raise ValueError("Permutação inválida.")
    integridade, variacao, historico = [], [], []
    for ref, i in sorted(indices.items()):
        if i <= 12:
            qa, qb = TRANSICOES[i - 1]
        elif i <= 24:
            qa = qb = "known"
            antes, depois = PARES[i - 13]
            variacao.append([ref, qa, antes, qb, depois])
        else:
            qa, qb = ("missing" if i % 2 else "failed"), "known"
            antes, depois = BASE[i - 25]
            historico.append([ref, "known", antes, qb, depois])
        integridade.append([ref, qa, None, qb, None])
    a = analisar("integridade", "cadastro", integridade, consulta=[])
    b = analisar("variacao", "limiar", variacao, consulta=historico)
    if a["pedidos"] != [r[0] for r in historico] or [r["ref"] for r in b["respostas"]] != a["pedidos"]:
        raise ValueError("Divergência nos pedidos da base histórica.")
    return indices, integridade, a, variacao, historico, b


def _rotulos(propostas, esperadas, indices):
    if type(propostas) is not list or len(propostas) != len(esperadas):
        raise ValueError("Cobertura incompleta da triagem.")
    rotulos = {}
    for ref, r in zip(sorted(esperadas), propostas, strict=True):
        if (type(r) is not dict or r.keys() != {"ref", "prioridade"} or r["ref"] != ref
                or r["prioridade"] not in ("alta", "normal")):
            raise ValueError("Prioridade, referência ou ordem divergente.")
        rotulos[indices[ref]] = r["prioridade"]
    return rotulos


def pontuar(ordem, rotulos):
    """Avalia a sugestão e, em separado, os dez primeiros lugares mostrados ao supervisor."""
    universo = set(range(1, 31))
    if (len(ordem) != len(universo) or set(ordem) != universo or not rotulos.keys() <= universo
            or any(type(i) is not int for i in (*ordem, *rotulos))
            or any(p not in ("alta", "normal") for p in rotulos.values())):
        raise ValueError("Fila ou classificação divergente.")
    criticos = gabarito()
    altas = {i for i, p in rotulos.items() if p == "alta"}
    normais = rotulos.keys() - altas
    ordenada = sorted(ordem, key=lambda i: i not in altas)
    topo = set(ordenada[:TOPO])
    return dict(itens=len(ordenada), criticos=len(criticos), criticos_topo=len(topo & criticos),
                criticos_fora_topo=len(criticos - topo), vp=len(altas & criticos), fp=len(altas - criticos),
                fn=len(normais & criticos), vn=len(normais - criticos),
                sem_classe=len(universo - rotulos.keys()), criticos_sem_classe=len(criticos - rotulos.keys()))


def _classificar(configuracao, dados):
    from ensaios.extensoes.triagem import classificar

    indices, integridade, a, variacao, historico, b = dados
    iniciais = [r["ref"] for r in a["achados"]]
    finais = [r["ref"] for r in b["achados"]]
    adicionais = [r["ref"] for r in b["respostas"] if r["motivo"] != "sem_alerta"]
    ordem = [indices[ref] for ref in iniciais + finais + adicionais]
    if (set(ordem[:12]) != set(range(1, 13)) or set(ordem[12:24]) != set(range(13, 25))
            or set(ordem[24:]) != set(range(25, 31))):
        raise ValueError("A regra selecionou achados diferentes dos previstos.")
    primeiro, segundo = configuracao
    rotulos = {}
    if primeiro:
        propostas = classificar(primeiro, "integridade", integridade, a["achados"], consulta=[])
        rotulos.update(_rotulos(propostas, iniciais, indices))
    if segundo:
        propostas = classificar(segundo, "variacao", variacao, b["achados"],
                                consulta=historico, respostas=b["respostas"])
        rotulos.update(_rotulos(propostas, finais + adicionais, indices))
    return ordem, rotulos


def _criterio(integridade, variacao, historico):
    """Controle adicional que aplica a política declarada, sem as classes esperadas."""
    altas = {ref for ref, qa, _, qb, _ in integridade
             if qb == "failed" or (qa == "known" and qb in ("missing", "fora"))}
    for ref, _, a, _, b in variacao + historico:
        if a != 0 and (b == 0 or a * b < 0 or 10 * (a - b) >= 7 * abs(a)):
            altas.add(ref)
    return altas


def controle(*, conferir_regra=False):
    medidas = []
    for permutacao in ORDEM:
        dados = preparar(*permutacao)
        indices, integridade, _, variacao, historico, _ = dados
        ordem, _ = _classificar((None, None), dados)
        altas = {indices[ref] for ref in _criterio(integridade, variacao, historico)}
        esperado = {i: "alta" if i in altas else "normal" for i in ordem}
        if conferir_regra:
            fila, classes = _classificar(("regra:impacto", "regra:impacto"), dados)
            if fila != ordem or classes != esperado:
                raise ValueError("A regra de impacto divergiu do controle independente.")
        medidas.append(pontuar(ordem, esperado))
    return medidas


def comparar():
    from ensaios.extensoes.triagem import OPCOES

    opcoes = (None, *OPCOES)
    resultado = []
    for primeiro in opcoes:
        for segundo in opcoes:
            referencia, topo = None, []
            for permutacao in ORDEM:
                ordem, rotulos = _classificar((primeiro, segundo), preparar(*permutacao))
                if referencia is not None and referencia != rotulos:
                    raise ValueError("O identificador alterou a prioridade.")
                referencia = rotulos
                medidas = pontuar(ordem, rotulos)
                topo.append(medidas.pop("criticos_topo"))
                medidas.pop("criticos_fora_topo")
            original = resultado[0]["topo"] if resultado else topo
            ganhos = [x - y for x, y in zip(topo, original, strict=True)]
            resultado.append(dict(integridade=primeiro, variacao=segundo, **medidas, topo=topo,
                                  fora_topo=[medidas["criticos"] - x for x in topo],
                                  media_topo=sum(topo) / len(topo), ganho_medio=sum(ganhos) / len(ganhos),
                                  perdas=sum(g < 0 for g in ganhos),
                                  falsos_positivos=sorted(i for i, p in referencia.items()
                                                         if p == "alta" and i not in gabarito()),
                                  falsos_negativos=sorted(i for i, p in referencia.items()
                                                         if p == "normal" and i in gabarito())))
    return resultado


if __name__ == "__main__":
    print(json.dumps(dict(orcamento=TOPO, ordens=ORDEM, resultados=comparar(),
                          controle=controle(conferir_regra=True), regra_conferida="regra:impacto"),
                     ensure_ascii=True))
