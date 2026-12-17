"""Reproduz as 144 revisões sintéticas no aplicativo empacotado com SQLite em memória."""

from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
from runpy import run_path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch


ETAPAS = ("integridade", "variacao")


def _relatorios(dados):
    """Reconstrói os três relatórios sem passar o gabarito nem os IDs reais aos especialistas."""
    _, linhas, _, pares, historico, _ = dados
    atuais = {r[0]: r for r in pares + historico}
    origem = {r[0]: r[2] for r in pares}
    lotes = {nome: dict(codigo=nome, escopo=("local", "alpha", nome, "v1"), estado="concluida",
                        consolidacoes=1, fonte="arquivo", resultados=[])
             for nome in ("anterior", "atual", "base")}

    def adicionar(lote, ref, qualidade, valor):
        if qualidade != "fora":
            lotes[lote]["resultados"].append(dict(item="item-" + ref[1:], quality=qualidade,
                                                  value=valor if qualidade == "known" else None))

    for ref, qa, _, qb, _ in linhas:
        # Nos casos exclusivos de Integridade os números conhecidos são ocultos na delegação.
        adicionar("anterior", ref, qa, origem.get(ref, 1))
        adicionar("atual", ref, qb, atuais[ref][4] if ref in atuais else 2)
    for ref, _, valor, _, _ in historico:
        adicionar("base", ref, "known", valor)
    for lote in lotes.values():
        lote["pedido"] = sha256(json.dumps(lote, sort_keys=True).encode("ascii")).hexdigest()
    return lotes


def _preparar(db, configuracao):
    from packages.agents import times

    db.execute("PRAGMA foreign_keys=ON")
    db.execute("CREATE TABLE projeto(versao INTEGER, org TEXT, nome TEXT)")
    db.execute("INSERT INTO projeto VALUES(3,'local','alpha')")
    db.execute("CREATE TABLE fila(codigo TEXT PRIMARY KEY)")
    db.executemany("INSERT INTO fila VALUES(?)", [("anterior",), ("atual",), ("base",)])
    perfis = {}
    for etapa, regra, metodo in zip(ETAPAS, ("cadastro", "limiar"), configuracao, strict=True):
        perfil = dict(provedor="local", modelo=regra, timeout=15, alternativa=None)
        if metodo:
            perfil["triagem"] = metodo
        perfis[etapa] = perfil
    times.salvar(db, "dupla", perfis, 3, 0, 100)
    db.commit()


def _operar(db, lotes, acao=None, pedido=None, **opcoes):
    from packages.agents.analise import Revisao

    revisao = Revisao(db, lotes["anterior"], lotes["atual"], ler=lotes.__getitem__)
    return revisao.operar(100, acao, pedido, None, None, None, **opcoes)


def _conferir(s, configuracao, dados, prova):
    from packages.orchestration import prioridades

    indices, _, a, _, historico, b = dados
    ordem, rotulos = prova["_classificar"](configuracao, dados)
    ids = {"item-" + ref[1:]: i for ref, i in indices.items()}
    motivos = {indices[r["ref"]]: r["motivo"] for r in a["achados"] + b["achados"] + b["respostas"]
               if r["motivo"] != "sem_alerta"}
    bases = {indices[ref]: valor for ref, _, valor, _, _ in historico}
    achados = s["achados"]
    assert s["estado"] == "revisao" and s["saldo"] == 1 and s["pareceres"] == 2
    assert s["leituras"] == s["chamadas_externas"] == 0
    assert len(s["consultas"]) == 8 and all(r["estado"] == "respondida" for r in s["consultas"])
    assert len(achados) == len(set(ordem)) == 30 and [ids[r["item"]] for r in achados] == ordem
    for r in achados:
        i = ids[r["item"]]
        assert r["motivo"] == motivos[i] and r["etapa"] == ETAPAS[int(i > 12)]
        assert ("prioridade" in r) == (i in rotulos) and r.get("prioridade") == rotulos.get(i)
        assert ("base" in r) == (i in bases)
        if i in bases:
            assert r["base"] == "base" and r["valor_base"] == bases[i] and r["antes"] is None
    for t, etapa, metodo in zip(s["tentativas"], ETAPAS, configuracao, strict=True):
        assert t["etapa"] == etapa and t["estado"] == "confirmada" and t["recibo"]
        assert t.get("triagem") == metodo
        if metodo:
            assert t["estado_triagem"] == "confirmada"
            assert t["classificados"] == sum(r["etapa"] == etapa for r in achados)
            assert t["altas"] == sum(r["etapa"] == etapa and r.get("prioridade") == "alta" for r in achados)
    if any(configuracao):
        vista = prioridades.resumir(s)
        assert vista["classificados"] == len(rotulos)
        assert vista["altas"] == list(rotulos.values()).count("alta")
        esperada = sorted(ordem, key=lambda i: rotulos.get(i) != "alta")
        assert [ids[r["item"]] for r in vista["achados"]] == esperada
        assert [ids[r["item"]] for r in s["achados"]] == ordem
    if configuracao == ("regra:impacto", "regra:impacto"):
        assert {i for i, prioridade in rotulos.items() if prioridade == "alta"} == prova["gabarito"]()


def _caso(configuracao, dados, prova):
    from extensions.local import triagem
    from packages.agents import analise

    lotes = _relatorios(dados)
    with closing(sqlite3.connect(":memory:")) as db, closing(sqlite3.connect(":memory:")) as copia:
        _preparar(db, configuracao)
        inicial = _operar(db, lotes, "criar", equipe="dupla", versao=1, base="base")
        with patch.object(triagem, "classificar", wraps=triagem.classificar) as classificar, \
                patch.object(analise, "despachar", wraps=analise.despachar) as despachar:
            s = _operar(db, lotes, "processar", inicial["pedido"])
            assert [c.args[1] for c in despachar.call_args_list] == list(ETAPAS)
            assert [c.args[:2] for c in classificar.call_args_list] == [
                (m, e) for m, e in zip(configuracao, ETAPAS, strict=True) if m]
        _conferir(s, configuracao, dados, prova)
        db.backup(copia)
        assert copia.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert not copia.execute("PRAGMA foreign_key_check").fetchall()
        with patch.object(triagem, "classificar", side_effect=AssertionError("reinferência")) as classificar, \
                patch.object(analise, "despachar", side_effect=AssertionError("reenvio")) as despachar:
            assert s == _operar(copia, lotes)
            classificar.assert_not_called()
            despachar.assert_not_called()


def _executar(resumo):
    pacote = Path("WOLF.pyzw").resolve()
    assert sha256(pacote.read_bytes()).hexdigest() == resumo
    sys.path.insert(0, str(pacote))
    from extensions.local import triagem
    from packages.core import VERSAO
    from packages.agents import analise

    assert all(Path(m.__file__).is_relative_to(pacote) for m in (triagem, analise))
    prova = run_path("avaliar_triagem.py")
    metodos = (None, *triagem.METODOS)
    assert len(set(metodos)) == len(metodos) == 6
    total = 0
    for permutacao in prova["ORDEM"]:
        for configuracao in product(metodos, repeat=2):
            _caso(configuracao, prova["preparar"](*permutacao), prova)
            total += 1
    assert total == 144 and sha256(pacote.read_bytes()).hexdigest() == resumo
    print(json.dumps(dict(wolf=VERSAO, sha256=resumo, sqlite=sqlite3.sqlite_version, revisoes=total,
                          combinacoes=len(metodos)**2, ordens=len(prova["ORDEM"]), achados_por_revisao=30,
                          reenvios=0, reinferencias=0)))


def verificar(esperado=None):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import aplicativo

    dados = aplicativo()
    resumo = sha256(dados).hexdigest()
    if esperado is not None and resumo != esperado.lower():
        raise ValueError("O programa gerado diverge do SHA-256 solicitado.")
    with TemporaryDirectory(prefix="wolf-triagem-") as tmp:
        pasta = Path(tmp)
        (pasta / "WOLF.pyzw").write_bytes(dados)
        (pasta / "ensaio.py").write_bytes(Path(__file__).read_bytes())
        (pasta / "avaliar_triagem.py").write_bytes(Path(__file__).with_name("avaliar_triagem.py").read_bytes())
        ambiente = {k: tmp for k in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR")}
        if os.name == "nt":
            ambiente["SystemRoot"] = os.environ["SystemRoot"]
        comando = "import runpy, sys; runpy.run_path('ensaio.py')['_executar'](sys.argv[1])"
        r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", comando, resumo], cwd=pasta, env=ambiente,
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=180)
        if r.returncode:
            raise RuntimeError("Falha na verificação integrada da triagem.")
        resultado = json.loads(r.stdout)
        assert resultado["sha256"] == resumo and resultado["revisoes"] == 144
        print(json.dumps(resultado))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Habilite as verificações.")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--sha256", help="Exige o SHA-256 esperado do WOLF.pyzw.")
    try:
        verificar(parser.parse_args().sha256)
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as erro:
        raise SystemExit(str(erro) if isinstance(erro, (RuntimeError, ValueError)) else "Falha no ambiente.") from None
