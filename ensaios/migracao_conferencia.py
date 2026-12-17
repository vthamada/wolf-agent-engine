"""Primeira conferência de uma rodada já consolidada pelo WOLF 0.8.0, sem nova reserva."""

from argparse import ArgumentParser
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
from secrets import token_urlsafe
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from migracao_consultas import LOTES, _indice
from migracao_times import PAR, PERFIS, _negar, _resumo


ANTERIOR = "319365dde61df74b68a5a7c431176ac8040890bc90b1de9423dbaa5896c151e3"
METODOS = {"integridade": "bayes:padrao", "variacao": "vizinhos:k3"}
LOTE = ["SKU-006", "SKU-007"]
RESTANTES = ["SKU-003", "SKU-005", "SKU-009"]
CORTES = {"antes_commit": 73, "apos_commit": 74}


def _abrir(agora, senhas=None, papel="supervisor"):
    if "wolf_local" in sys.modules:
        from wolf_local.fila import Fila
    else:
        from packages.orchestration.fila import Fila

    fila = Fila("estado", "local", "alpha", relogio=lambda: agora)
    if senhas:
        fila.entrar(papel, senhas[papel])
        assert fila.identidade()["papel"] == papel
    return fila


def _evidencias(fila, s):
    # O relógio de consulta avança. Confrontar todo o restante dos três relatórios.
    origens = {}
    for nome in LOTES:
        lote = fila.ver(nome)
        lote.pop("relogio")
        assert lote["estado"] == "concluida" and lote["leituras"] == len(lote["resultados"]) == 10
        assert len({r["item"] for r in lote["resultados"]}) == 10
        origens[nome] = _resumo(lote)
    assert (s["pareceres"], s["saldo"], s["rodada"], s["base"]) == (2, 1, 1, "base")
    assert len(s["tentativas"]) == 2 and len(s["achados"]) == 5
    assert s["consultas"] == [dict(item="SKU-006", estado="respondida", motivo="queda",
                                   origem="missing", qualidade_base="known", valor_base=8, depois=2)]
    assert all(a["prioridade"] in ("alta", "normal") for a in s["achados"])
    for t in s["tentativas"]:
        r = fila.conferir_tentativa(*PAR, 1, t["recibo"])
        assert r["tipo"] == "recibo" and r["desfecho"] == r["estado_triagem"] == "confirmada"
        assert r["revisao_executor"] == "0.8.0" and r["modelo_ia"] == METODOS[t["etapa"]]
    sem_marcas = [{k: v for k, v in a.items() if k not in ("prioridade_humana", "conferido_em", "conferido_por")}
                  for a in s["achados"]]
    return _resumo([origens, fila.times(), s["tentativas"], s["consultas"], s["historico"][:6], sem_marcas])


def _preparar(senhas):
    gestor = _abrir(100)
    gestor.proteger("gestor", senhas["gestor"])
    for papel in ("operador", "supervisor"):
        gestor.operador("criar", papel, papel, senhas[papel])
    perfis = {k: dict(p, triagem=METODOS[k]) for k, p in PERFIS.items()}
    gestor.configurar_time("dupla", perfis, 3)
    op, sup = _abrir(100, senhas, "operador"), _abrir(100, senhas)
    for nome in LOTES:
        s = op.nova(nome, arquivo=Path(nome + ".csv"))
        s = sup.agir(nome, "autorizar", s["pedido"])
        s = op.processar(nome, s["pedido"])
        sup.agir(nome, "aprovar", s["pedido"])
    s = op.analise(*PAR, "criar", equipe="dupla", versao=1, base="base")
    s = op.analise(*PAR, "processar", pedido=s["pedido"])
    _indice(sup, 10)
    assert s["estado"] == "revisao" and s["validade"] == 400 and not s["expirou"]
    assert "conferencia" not in s and len(s["historico"]) == 6
    return dict(rodada=_resumo(s), pedido=s["pedido"], evidencias=_evidencias(sup, s))


def _recusar():
    try:
        _abrir(399)
    except ValueError as erro:
        assert str(erro) == "Projeto ou versão incompatível."
        return True
    raise AssertionError("O WOLF 0.8.0 aceitou o índice com conferência.")


def _conferir(s, completa):
    marcas = dict.fromkeys(LOTE, "normal")
    if completa:
        marcas.update(dict.fromkeys(RESTANTES, "alta"))
    assert {a["item"]: a["prioridade_humana"] for a in s["achados"] if "prioridade_humana" in a} == marcas
    for a in s["achados"]:
        if a["item"] in marcas:
            assert a["conferido_por"] == "supervisor"
            assert a["conferido_em"] == (399 if a["item"] in LOTE else 400)
    c = s["conferencia"]
    assert (c["conferidos"], c["pendentes"], c["altas"], c["normais"]) == (
        (5, 0, 3, 2) if completa else (2, 3, 0, 2))
    assert c["divergencias"] == sum(a["prioridade"] != marcas[a["item"]] for a in s["achados"]
                                     if a["item"] in marcas)


def _concluir(dados):
    senhas = dados["senhas"]
    sup = _abrir(399, senhas)
    _indice(sup, 12)
    s = sup.analise(*PAR)
    assert s["estado"] == "revisao" and s["validade"] == 400 and not s["expirou"]
    assert s["pedido"] != dados["pedido"] and _evidencias(sup, s) == dados["evidencias"]
    _conferir(s, False)
    _negar(sup.analise, *PAR, "marcar-normal", itens=LOTE, pedido=dados["pedido"])
    _negar(sup.analise, *PAR, "aprovar", pedido=s["pedido"])

    # A atualização do formato não pode renovar o prazo da rodada.
    sup = _abrir(400, senhas)
    assert sup.analise(*PAR) == dict(s, expirou=True)
    _negar(sup.analise, *PAR, "marcar-alta", itens=RESTANTES, pedido=s["pedido"])
    s = sup.analise(*PAR, "renovar", pedido=s["pedido"])
    assert s["validade"] == 700
    _conferir(s, False)
    s = sup.analise(*PAR, "marcar-alta", itens=RESTANTES, pedido=s["pedido"])
    final = sup.analise(*PAR, "aprovar", pedido=s["pedido"])
    op = _abrir(401, senhas, "operador")
    assert final["estado"] == "concluida" and op.analise(*PAR, rodada=1) == final
    assert [e["acao"] for e in final["historico"][6:]] == ["marcar-normal", "renovar", "marcar-alta", "aprovar"]
    assert len(op.revisoes()) == 1 and _evidencias(op, final) == dados["evidencias"]
    _conferir(final, True)
    _indice(op, 12)
    return final["conferencia"]


def _executar():
    fase, dados = json.load(sys.stdin)
    antigo = fase in ("preparar", "rollback", "recusar")
    programa = Path("antigo.pyzw" if antigo else "novo.pyzw").resolve()
    assert sha256(programa.read_bytes()).hexdigest() == (ANTERIOR if antigo else dados["novo"])
    sys.path.insert(0, str(programa))
    from zipfile import ZipFile
    with ZipFile(programa) as app:
        legado = "wolf_local/__init__.py" in app.namelist()
    if legado:
        import wolf_local
    else:
        import packages.core as wolf_local

    assert Path(wolf_local.__file__).is_relative_to(programa)
    assert wolf_local.VERSAO == ("0.8.0" if antigo else "0.22.0")
    if fase == "preparar":
        return _preparar(dados["senhas"])
    with ExitStack() as stack:
        proibidos = [stack.enter_context(patch(alvo, side_effect=AssertionError("Nova consulta ou análise")))
                     for alvo in ("wolf_engine.LocalConnector.call", "wolf_local.fila.importar" if legado else "packages.orchestration.fila.importar",
                                  "wolf_local.analise.despachar" if legado else "packages.agents.analise.despachar", "wolf_local.acp.despachar" if legado else "packages.providers.acp.despachar",
                                  "ensaios.extensoes.triagem.classificar" if legado else "extensions.local.triagem.classificar")]

        def conferir_chamadas():
            for funcao in proibidos:
                funcao.assert_not_called()

        if fase == "recusar":
            resultado = _recusar()
        else:
            _negar(_abrir(399).analise, *PAR)
            if fase == "concluir":
                resultado = _concluir(dados)
            else:
                sup = _abrir(399, dados["senhas"])
                _indice(sup, 10)
                s = sup.analise(*PAR)
                assert _resumo(s) == dados["rodada"] and _evidencias(sup, s) == dados["evidencias"]
                if fase in CORTES:
                    def parar(ponto, etapa):
                        if ponto == fase:
                            assert etapa == "supervisor"
                            conferir_chamadas()
                            os._exit(CORTES[fase])

                    sup.analise(*PAR, "marcar-normal", pedido=s["pedido"], itens=LOTE, corte=parar)
                    raise AssertionError("Corte não alcançado.")
                assert fase == "rollback"
                resultado = True
        conferir_chamadas()
        return resultado


def verificar(antigo):
    from cortes_analise import CSV
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import ROOT, aplicativo

    anterior = antigo.read_bytes()
    if sha256(anterior).hexdigest() != ANTERIOR:
        raise ValueError("Use o WOLF.pyzw da distribuição 0.8.0 verificada.")
    novo = aplicativo()
    dados = dict(novo=sha256(novo).hexdigest(),
                 senhas={papel: token_urlsafe(24) for papel in ("gestor", "operador", "supervisor")})
    with TemporaryDirectory(prefix="wolf-conferencia-") as tmp:
        pasta = Path(tmp)
        (pasta / "antigo.pyzw").write_bytes(anterior)
        (pasta / "novo.pyzw").write_bytes(novo)
        (pasta / "ensaio.py").write_bytes(Path(__file__).read_bytes())
        for nome in ("migracao_consultas.py", "migracao_times.py"):
            (pasta / nome).write_bytes(Path(__file__).with_name(nome).read_bytes())
        for nome, digest in dict(CSV, base="d8877f4b093dc2ffed248413535cab22c6c1cb961a9c3eb2c180d06bcf8eb8a2").items():
            csv = (ROOT / "fixtures" / f"catalogo-{nome}.csv").read_bytes().replace(b"\r\n", b"\n")
            assert sha256(csv).hexdigest() == digest
            (pasta / (nome + ".csv")).write_bytes(csv)
        ambiente = {k: tmp for k in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR")}
        if os.name == "nt":
            ambiente["SystemRoot"] = os.environ["SystemRoot"]

        def chamar(fase):
            comando = "import runpy, json; print(json.dumps(runpy.run_path('ensaio.py')['_executar']()))"
            r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", comando], capture_output=True,
                               input=json.dumps([fase, dados]).encode(), cwd=pasta, env=ambiente, timeout=150)
            if r.returncode != CORTES.get(fase, 0):
                raise RuntimeError(f"Falha na migração durante {fase}.")
            if fase not in CORTES:
                return json.loads(r.stdout)

        dados.update(chamar("preparar"))
        indice, = (pasta / "estado").glob("*/indice.sqlite")
        chamar("antes_commit")
        assert chamar("rollback")
        chamar("apos_commit")
        antes = indice.read_bytes()
        assert chamar("recusar") and indice.read_bytes() == antes
        resumo = chamar("concluir")
        for arquivo in pasta.rglob("*.sqlite"):
            bruto = arquivo.read_bytes()
            assert all(s.encode() not in bruto for s in dados["senhas"].values())
    print("0.8.0 -> 0.22.0 | 2 cortes | 0.8 abriu 10 apos rollback e recusou 12 apos commit | SQLite OK")
    print("30 confirmados | 0 releituras | 2 pareceres 0.8 | 0 reenvios | 0 reclassificacoes | prazo 400 -> 700")
    print("Python", sys.version.split()[0], "SQLite", sqlite3.sqlite_version, resumo)
    print("WOLF.pyzw", dados["novo"])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ative as verificações.")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("antigo", type=Path)
    try:
        verificar(parser.parse_args().antigo)
    except (OSError, subprocess.SubprocessError):
        raise SystemExit("Falha de acesso ou prazo na migração sintética.") from None
    except (RuntimeError, ValueError) as erro:
        raise SystemExit(str(erro)) from None
