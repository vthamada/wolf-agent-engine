"""Mede o treino por projeto em catálogos disjuntos. Todos os dados são sintéticos."""

from argparse import ArgumentParser
import csv
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.core import VERSAO
from packages.orchestration.fila import Fila


# Nove altas, nove quedas, seis transições de sinal/zero por lote.
# As duas últimas linhas são provas novas, uma em cada ordem de IDs.
LOTES = (
    ("origem", 13, 2, (51, 59, 65, 75, 81, 85, 90, 92, 114), (53, 58, 62, 65, 71, 77, 80, 85, 95)),
    ("prova-a", 7, 5, (50, 70, 79, 80, 82, 94, 99, 101, 230), (50, 55, 69, 70, 72, 73, 82, 90, 99)),
    ("prova-b", 29, 11, (54, 61, 68, 76, 77, 78, 87, 89, 98), (51, 56, 60, 64, 66, 67, 74, 76, 97)),
)
ETAPAS = ("integridade", "variacao")
TOPO = 10
FORA = object()


def catalogo(nome, passo, escala, aumentos, quedas):
    """Só o verificador mantém os dois gabaritos. CSV recebe identificador e valor."""
    codigos = tuple(nome + "-" + sufixo for sufixo in ("base", "anterior", "atual"))
    entradas = {codigo: {} for codigo in codigos}
    gabaritos = dict(expansao=set(), impacto=set())
    esperados = {}
    ids = set()

    def incluir(antes, depois, etapa, expansao, impacto, *, historico=False):
        item = f"{nome}-{1 + len(ids) * passo % 45:02d}"
        assert item not in ids
        ids.add(item)
        linha = (antes, None, depois) if historico else (FORA, antes, depois)
        for coluna, valor in zip(codigos, linha, strict=True):
            if valor is not FORA:
                entradas[coluna][item] = valor
        if etapa:
            esperados[item] = (etapa, historico)
            if expansao:
                gabaritos["expansao"].add(item)
            if impacto:
                gabaritos["impacto"].add(item)

    for i in range(1, 4):
        x = escala * (71 + i)
        incluir(FORA, x, "integridade", True, False)
        incluir(FORA, None, "integridade", True, False)
        incluir(x, FORA, "integridade", False, True)
        incluir(x, None, "integridade", False, True)
        incluir(None, None, "integridade", False, False)
        incluir(None, FORA, "integridade", False, False)

    a = 100 * escala
    pares = [(a, a + d * escala) for d in aumentos] + [(a, a - d * escala) for d in quedas]
    pares.extend(((a, 0), (-a, 0), (0, a), (0, -a), (-a, a), (a, -a)))
    for i, (antes, depois) in enumerate(pares):
        expansao = depois > 0 and (antes <= 0 or 5 * depois >= 9 * antes)
        impacto = antes != 0 and (depois == 0 or antes * depois < 0 or 10 * (antes - depois) >= 7 * abs(antes))
        incluir(antes, depois, "variacao", expansao, impacto, historico=i % 4 == 1)

    # Um par estável e duas variações pequenas, inclusive uma consulta sem alerta.
    incluir(0, 0, None, False, False)
    incluir(a, a + 1, None, False, False)
    incluir(a, a - 1, None, False, False, historico=True)
    assert len(ids) == 45 and len(esperados) == 42
    return entradas, esperados, gabaritos


def importar(fila, pasta, entradas):
    for nome, linhas in entradas.items():
        arquivo = pasta / (nome + ".csv")
        with arquivo.open("x", encoding="ascii", newline="") as destino:
            csv.writer(destino).writerows([("item", "valor"), *linhas.items()])
        s = fila.nova(nome, arquivo=arquivo)
        s = fila.agir(nome, "autorizar", s["pedido"])
        s = fila.processar(nome, s["pedido"])
        assert s["estado"] == "aprovacao" and s["leituras"] == len(linhas)
        assert fila.agir(nome, "aprovar", s["pedido"])["estado"] == "concluida"


def perfis(metodos=(None, None), treinos=(None, None)):
    resultado = {}
    for etapa, modelo, metodo, treino in zip(ETAPAS, ("cadastro", "limiar"), metodos, treinos, strict=True):
        perfil = dict(provedor="local", modelo=modelo, timeout=30, alternativa=None)
        if metodo:
            perfil["triagem"] = metodo
        if treino is not None:
            perfil["treino"] = treino
        resultado[etapa] = perfil
    return resultado


def opcoes(treino):
    yield "ordem", perfis()
    yield "impacto", perfis(("regra:impacto",) * 2)
    for metodo in ("bayes:padrao", "bayes:cauteloso", "vizinhos:k3", "vizinhos:k5"):
        yield metodo, perfis((metodo,) * 2)
        if treino is not None:
            yield metodo + "-treinado", perfis((metodo,) * 2, (treino,) * 2)
    dupla = ("bayes:padrao", "vizinhos:k3")
    yield "dupla", perfis(dupla)
    if treino is not None:
        yield "dupla-integridade", perfis(dupla, (treino, None))
        yield "dupla-variacao", perfis(dupla, (None, treino))
        yield "dupla-treinada", perfis(dupla, (treino, treino))


def processar(fila, entradas, equipe, numero, config, esperados, anterior=None):
    base, *par = entradas
    fila.configurar_time(equipe, config, 2, versao=numero - 1)
    acao = "criar" if anterior is None else "reiniciar"
    s = fila.analise(*par, acao, pedido=anterior, equipe=equipe, versao=numero, base=base)
    s = fila.analise(*par, "processar", pedido=s["pedido"])
    assert s["estado"] == "revisao" and s["rodada"] == numero and s["perfis"] == config
    assert s["leituras"] == s["chamadas_externas"] == s["saldo"] == 0
    for etapa, t in zip(ETAPAS, s["tentativas"], strict=True):
        assert t["etapa"] == etapa and t["estado"] == "confirmada" and t["recibo"]
        if "triagem" in config[etapa]:
            assert t["estado_triagem"] == "confirmada" and t["triagem"] == config[etapa]["triagem"]
            assert t.get("treino") == config[etapa].get("treino")
    assert len(s["consultas"]) == 7 and sum(c["motivo"] == "sem_alerta" for c in s["consultas"]) == 1
    assert len(s["achados"]) == len(esperados)
    assert {a["item"]: (a["etapa"], "base" in a) for a in s["achados"]} == esperados
    return s


def formar(fila, origem):
    entradas, esperados, gabaritos = origem
    _, *par = entradas
    s = processar(fila, entradas, "origem", 1, perfis(), esperados)
    assert all("prioridade" not in a for a in s["achados"])
    altas = gabaritos["expansao"]
    for acao, itens in (("marcar-alta", altas), ("marcar-normal", esperados.keys() - altas)):
        s = fila.analise(*par, acao, pedido=s["pedido"], itens=sorted(itens))
    s = fila.analise(*par, "aprovar", pedido=s["pedido"])
    assert s["estado"] == "concluida" and s["conferencia"]["pendentes"] == 0
    resumo = fila.treinar(*par, s["rodada"], pedido=s["pedido"])
    for etapa in ETAPAS:
        itens = {i for i, (e, _) in esperados.items() if etapa == e}
        assert resumo["etapas"][etapa] == dict(altas=len(altas & itens), normais=len(itens - altas))
    return resumo


def medir(ordem, classes, altas):
    """A ausência de sugestão não representa um voto normal."""
    criticos = altas.intersection(ordem)
    marcados = {i for i in ordem if classes[i] == "alta"}
    normais = {i for i in ordem if classes[i] == "normal"}
    topo = sorted(ordem, key=lambda i: i not in marcados)[:TOPO]
    return dict(altas=len(criticos), acertos=len(marcados & criticos) + len(normais - criticos),
                vp=len(marcados & criticos), vn=len(normais - criticos),
                fp=len(marcados - criticos), fn=len(normais & criticos),
                sem_classe=len(ordem) - len(marcados) - len(normais), topo=len(criticos.intersection(topo)))


def avaliar(fila, lote, treino):
    entradas, esperados, gabaritos = lote
    base, *par = entradas
    pedido, ordem = None, None
    propostas = {}
    # As classes de prova ficam fora da fila, inclusive nas rodadas seguintes.
    for numero, (nome, config) in enumerate(opcoes(treino), 1):
        s = processar(fila, entradas, base, numero, config, esperados, pedido)
        atual = {a["item"]: a.get("prioridade") for a in s["achados"]}
        if ordem is None:
            ordem = list(atual)
        assert list(atual) == ordem
        assert all(v is None if nome == "ordem" else v in ("alta", "normal") for v in atual.values())
        propostas[nome] = atual
        pedido = fila.analise(*par, "cancelar", pedido=s["pedido"])["pedido"]

    assert {i for i, v in propostas["impacto"].items() if v == "alta"} == gabaritos["impacto"]
    if treino is not None:
        for i, (etapa, _) in esperados.items():
            for e in ETAPAS:
                referencia = "dupla-treinada" if e == etapa else "dupla"
                assert propostas["dupla-" + e][i] == propostas[referencia][i]

    escopos = {"total": ordem}
    for etapa in ETAPAS:
        escopos[etapa] = [i for i in ordem if esperados[i][0] == etapa]
    return {criterio: {nome: {e: medir(ids, classes, altas) for e, ids in escopos.items()}
                       for nome, classes in propostas.items()} for criterio, altas in gabaritos.items()}


def executar(controle=False):
    if not __debug__:
        raise RuntimeError("Ative as verificações do Python.")
    lotes = [catalogo(*p) for p in LOTES]
    relatorios, ids = set(), set()
    for entradas, _, _ in lotes:
        usados = set().union(*entradas.values())
        assert not relatorios.intersection(entradas) and not ids.intersection(usados)
        relatorios.update(entradas)
        ids.update(usados)
    with TemporaryDirectory(prefix="wolf-aprender-") as tmp:
        pasta = Path(tmp)

        def abrir():
            return Fila(pasta / "dados", "sintetica", "prova", relogio=lambda: 100)

        fila = abrir()
        treino = None
        origem, *provas = lotes
        if not controle:
            importar(fila, pasta, origem[0])
            resumo = formar(fila, origem)
            fila = abrir()
            assert fila.treinos() == [resumo]
            treino = resumo["treino"]
        resultados = []
        for lote in provas:
            importar(fila, pasta, lote[0])
            resultados.append(avaliar(fila, lote, treino))
            fila = abrir()
            if treino is not None:
                assert fila.treinos() == [resumo]
            base, *par = lote[0]
            for n, (_, config) in enumerate(opcoes(treino), 1):
                revisao = fila.analise(*par, rodada=n)
                assert revisao["estado"] == "cancelada" and revisao["perfis"] == config
                assert len(revisao["tentativas"]) == 2 and all(t["recibo"] for t in revisao["tentativas"])
            for codigo, linhas in lote[0].items():
                assert fila.ver(codigo)["leituras"] == len(linhas)
        return dict(wolf=VERSAO, python=sys.version.split()[0], sqlite=sqlite3.sqlite_version,
                    roteiro=sha256(Path(__file__).read_bytes()).hexdigest(), controle=controle, topo=TOPO,
                    lotes=resultados)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--controle", action="store_true", help="Somente a série sem treino por projeto.")
    try:
        print(json.dumps(executar(parser.parse_args().controle), ensure_ascii=True))
    except Exception as falha:
        t = falha.__traceback__
        linhas = []
        while t:
            if t.tb_frame.f_code.co_filename == __file__:
                linhas.append(t.tb_lineno)
            t = t.tb_next
        raise SystemExit(f"Falha na avaliação ({type(falha).__name__}, linhas {linhas}).") from None
