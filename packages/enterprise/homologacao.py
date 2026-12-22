"""Homologação por organização e projeto. Decisão registrada sem ativar serviços."""
import argparse
from contextlib import closing
import getpass
from hashlib import sha256
from datetime import datetime
import json
from pathlib import Path
import re
import sqlite3
import sys

from integrations.olist.conferir_avaliacao import Linhas, conferir
from integrations.olist.triagem_olist import ensaiar
from packages.security import acesso
from packages.core.caminhos import caminho_local
from packages.orchestration.fila import Fila
from packages.core.identidade import chave_registro, validar_identificador


_PERMISSOES = {"estado": "ler", "preparar": "configurar", "iniciar": "operar",
               "passo": "operar", "prever": "auditar",
               "concluir": "operar", "conferir": "auditar", "auditar": "auditar",
               "decidir": "decidir", "incidente": "ler", "resolver": "auditar",
               "suspender": "decidir"}
_CAUSAS = ("rede", "disco", "indisponibilidade", "acesso", "divergencia", "custo", "outro")
_PERCURSOS = ("responsavel", "fonte", "tentativa", "retomada", "decisao")
_PROVAS = {"auditar": ("treinamento", "carga", "rede", "disco", "restauracao", "parada", "suporte"),
           "resolver": ("recuperacao",)}


def _exigir(ok):
    if not ok:
        raise ValueError("Etapa, versão ou evidência incompatível.")


def _campos(d, *extras):
    _exigir(d.keys() == {"acao", "versao", *extras})


def _numero(x, minimo=0, maximo=10**9):
    _exigir(type(x) is int and minimo <= x <= maximo)
    return x


def _soma(s):
    _exigir(type(s) is str and re.fullmatch("[a-f0-9]{64}", s))
    return s


def _unicos(pares):
    d = dict(pares)
    _exigir(len(d) == len(pares))
    return d


def _arquivo(p, teto):
    alvo = caminho_local(p)
    _exigir(alvo.is_file() and alvo.stat().st_nlink == 1 and 0 < alvo.stat().st_size <= teto)
    with alvo.open("rb") as f:
        dados = f.read(teto + 1)
    _exigir(len(dados) <= teto)
    return dados


def _ativo(indice, nome, papel):
    linha = indice.execute("SELECT revisao,sal FROM operadores WHERE nome=? AND papel=? AND ativo=1",
                           (validar_identificador(nome), papel)).fetchone()
    if not linha:
        raise PermissionError("Responsável indisponível.")
    return chave_registro([papel, nome, linha[0], linha[1].hex()])


def _revalidar(indice, equipe):
    ativos = {chave_registro([papel, nome, rev, sal.hex()]) for nome, papel, rev, sal in
              indice.execute("SELECT nome,papel,revisao,sal FROM operadores WHERE ativo=1")}
    if not set(equipe.values()) <= ativos:
        raise PermissionError("Revisão do cadastro exige nova homologação.")


def _preparar(indice, e, d, autor):
    _campos(d, "modo", "operador", "auditor", "supervisor", "relatorio", "revisao",
            "percentual", "metas", "avaliar_regra")
    _exigir(e["estado"] in ("inicial", "suspensa", "corrigir", "interromper", "piloto"))
    _exigir(d["modo"] in ("treino", "empresarial") and type(d["avaliar_regra"]) is bool)
    _exigir(type(d["revisao"]) is str and re.fullmatch("[a-f0-9]{40}", d["revisao"]))
    anterior = e["percentual"] if e["estado"] == "piloto" else 0
    if anterior:
        _exigir(e["modo"] == d["modo"] and e["revisao"] == d["revisao"])
    percentual = _numero(d["percentual"], anterior + 1, 100 if anterior else 99)
    if not anterior and e.get("modo") == "empresarial":
        # Uma suspensão não é um atalho para ampliar o percentual.
        _exigir(percentual <= e["percentual"])
    metas = d["metas"]
    _exigir(type(metas) is dict and metas.keys() == {"disponibilidade_bp","rto_s","rpo_s","cobertura_bp","tempo_s"})
    for k in ("disponibilidade_bp", "cobertura_bp"):
        _numero(metas[k], 1, 10000)
    for k in ("rto_s", "rpo_s", "tempo_s"):
        _numero(metas[k], 0 if k == "rpo_s" else 1)
    equipe = {p: _ativo(indice, d[p], p) for p in ("operador", "auditor", "supervisor")}
    equipe["gestor"] = autor
    return dict(estado="preparada", equipe=equipe, modo=d["modo"], revisao=d["revisao"],
                percentual=percentual, percentual_anterior=anterior, metas=metas,
                relatorio=_soma(d["relatorio"]), avaliar_regra=d["avaliar_regra"])


def _passo(e, d, agora):
    _exigir(e["estado"] == "observacao")
    passos = e.setdefault("passos", [])
    etapa = _PERCURSOS[len(passos)]
    ultimo = etapa == "decisao"
    _campos(d, "etapa", "erros", "dificuldade", *(["decisao"] if ultimo else []))
    _exigir(d["etapa"] == etapa and type(d["dificuldade"]) is bool)
    segundos = agora - e["inicio"] - sum(p["segundos"] for p in passos)
    _exigir(segundos >= 0)
    passos.append(dict(etapa=etapa, segundos=segundos, erros=_numero(d["erros"]),
                       dificuldade=d["dificuldade"]))
    if ultimo:
        _exigir(agora > e["inicio"] and d["decisao"] in ("prosseguir", "corrigir", "interromper"))
        e.update(estado="observada", percurso=dict(
            segundos=agora-e["inicio"], erros=sum(p["erros"] for p in passos),
            dificuldades=[p["etapa"] for p in passos if p["dificuldade"]], indicacao=d["decisao"]))


def _conferencia(e, d, arquivos, escopo, agora):
    previa = d["acao"] == "prever"
    _campos(d, "custo_micros_usd", *(["previa"] if not previa and "previa" in d else []))
    custo = d["custo_micros_usd"]
    if custo is not None:
        _numero(custo, 0, 10**12)
    html, dados = arquivos
    _exigir(type(html) is bytes and 0 < len(html) <= 2**20)
    _exigir(type(dados) is bytes and 0 < len(dados) <= 16384)
    vinculo = chave_registro([escopo, d["versao"], e["relatorio"], sha256(dados).hexdigest(), custo])
    if "previa" in d:
        _exigir(_soma(d["previa"]) == vinculo)
    resumo = conferir(html, dados, e["relatorio"])
    resumo.pop("custo_medido")
    manual = json.loads(dados, object_pairs_hook=_unicos)
    instante = datetime.fromisoformat(manual["data"]).timestamp()
    if e["modo"] == "empresarial":
        # O relógio da fila tem resolução de segundos. O HTML usa milissegundos.
        _exigir(instante < agora + 1)
    resumo.update(custo_micros_usd=custo, avaliacao=chave_registro([manual["referencia"], instante]))
    m = resumo["metricas"]
    cobertura = (m["acertos"] + m["omissoes"] + m["falsos_positivos"]) * 10000 // resumo["total"]
    resumo.update(cobertura_bp=cobertura)
    if previa:
        resumo["previa"] = vinculo
    elif (e["avaliar_regra"] and not m["pendentes"] and manual["decisao"] in ("aceitar", "corrigir")
          and e["percurso"].get("indicacao") != "interromper" and resumo["segundos"] and cobertura):
        pagina = Linhas()
        pagina.feed(html.decode("utf8"))
        pagina.close()
        escolhas = manual["avaliacoes"]
        pares = [(x, y) for x, y in zip(pagina.estados, escolhas, strict=True)
                 if x in ("igual", "divergente") and y in ("igual", "divergente")]
        ensaio = ensaiar(pares)
        treino = {y for i, (_, y) in enumerate(pares) if i % 3}
        motivos = []
        if cobertura < e["metas"]["cobertura_bp"]:
            motivos.append("cobertura")
        if treino != {"igual", "divergente"}:
            motivos.append("classes_treino")
        if not ensaio["ambas_classes"]:
            motivos.append("classes_teste")
        if ensaio["candidata"]["acertos"] <= ensaio["referencia"]["acertos"]:
            motivos.append("ganho")
        if ensaio["candidata"]["omissoes"] > ensaio["referencia"]["omissoes"]:
            motivos.append("omissoes")
        if resumo["sem_previsao_com_referencia"].get("divergente"):
            motivos.append("divergencia_sem_previsao")
        ensaio.update(impedimentos=motivos, recomendar_revisao=ensaio["recomendar_revisao"] and not motivos)
        resumo["ensaio"] = ensaio
    return resumo


def _auditar(e, d, provas):
    _campos(d, "janela_s", "indisponivel_s", "recuperacao_s", "perda_s")
    janela = _numero(d["janela_s"], 1)
    falta = _numero(d["indisponivel_s"], 0, janela)
    disponibilidade = (janela - falta) * 10000 // janela
    c, m = e["conferencia"], e["metas"]
    r = c["metricas"]
    cobertura = (r["acertos"] + r["omissoes"] + r["falsos_positivos"]) * 10000 // c["total"]
    passos = e.get("passos", [])
    percurso = e["percurso"]
    observado = ([p["etapa"] for p in passos] == list(_PERCURSOS)
                 and sum(p["segundos"] for p in passos) == percurso["segundos"]
                 and sum(p["erros"] for p in passos) == percurso["erros"]
                 and [p["etapa"] for p in passos if p["dificuldade"]] == percurso["dificuldades"]
                 and "indicacao" in percurso)
    condicoes = {"etapas": observado or e["modo"] == "treino",
                 "disponibilidade": disponibilidade >= m["disponibilidade_bp"],
                 "recuperacao": _numero(d["recuperacao_s"]) <= m["rto_s"],
                 "perda": _numero(d["perda_s"]) <= m["rpo_s"],
                 "tempo": e["percurso"]["segundos"] <= m["tempo_s"],
                 "percurso": not e["percurso"]["erros"] and not e["percurso"]["dificuldades"],
                 "indicacao": e["percurso"].get("indicacao", "prosseguir") == "prosseguir",
                 "cobertura": cobertura >= m["cobertura_bp"],
                 "referencia": c["decisao_informada"] == "aceitar" and not r["pendentes"]
                               and not r["omissoes"] and not r["falsos_positivos"]
                               and not c["sem_previsao_com_referencia"].get("divergente"),
                 "tempo_manual": c["segundos"] is not None and (e["modo"] == "treino" or c["segundos"] > 0),
                 "custo": c["custo_micros_usd"] is not None}
    e.update(estado="auditada", disponibilidade_bp=disponibilidade, cobertura_bp=cobertura, provas=provas,
             medicao={k:v for k,v in d.items() if k not in ("acao","versao")},
             pendencias=[k for k,v in condicoes.items() if not v])


def _transicao(indice, e, d, s, agora, arquivos, escopo):
    a = d["acao"]
    autor = _ativo(indice, s.nome, s.papel)
    if a in _PROVAS:
        _exigir(type(arquivos) is dict and arquivos.keys() == set(_PROVAS[a]))
        _exigir(all(type(b) is bytes and 0 < len(b) <= 2**20 and b.strip() for b in arquivos.values()))
        provas = {k: sha256(b).hexdigest() for k, b in arquivos.items()}
    if a == "preparar":
        _exigir(e.get("modo") != "empresarial" or d.get("modo") == "empresarial")
        return _preparar(indice, e, d, autor)
    _exigir(e["estado"] != "inicial")
    if a in ("incidente", "suspender"):
        _campos(d, "motivo")
        _exigir(d["motivo"] in _CAUSAS and e["estado"] not in ("incidente","suspensa","interromper"))
        e.update(estado="incidente" if a == "incidente" else "suspensa",
                 alerta=d["motivo"], parada=agora)
        return e
    if a == "resolver":
        _campos(d, "perda_s")
        _exigir(e["estado"] == "incidente" and s.papel == "auditor")
        segundos = agora - e["parada"]
        perda = _numero(d["perda_s"])
        e.update(estado="suspensa", resolucao=provas["recuperacao"], perda_s=perda, recuperacao_s=segundos,
                 dentro_das_metas=segundos <= e["metas"]["rto_s"] and perda <= e["metas"]["rpo_s"])
        return e
    if e["equipe"].get(s.papel) != autor or (a in ("prever","conferir","auditar") and s.papel != "auditor"):
        raise PermissionError("Atribuição incompatível.")
    _revalidar(indice, e["equipe"])
    if a == "iniciar":
        _campos(d)
        _exigir(e["estado"] == "preparada")
        e.update(estado="observacao", inicio=agora)
    elif a == "passo":
        _passo(e, d, agora)
    elif a == "concluir":
        _campos(d, "erros", "dificuldades")
        _exigir(e["modo"] == "treino" and e["estado"] == "observacao" and agora > e["inicio"] and not e.get("passos"))
        lista = d["dificuldades"]
        _exigir(type(lista) is list and len(lista) <= len(_PERCURSOS)
                and all(x in _PERCURSOS for x in lista) and len(set(lista)) == len(lista))
        e.update(estado="observada", percurso=dict(segundos=agora-e["inicio"], erros=_numero(d["erros"]),
                                                 dificuldades=lista))
    elif a in ("conferir", "prever"):
        _exigir(e["estado"] == "observada" and arquivos is not None)
        e.update(estado="conferida", conferencia=_conferencia(e, d, arquivos, escopo, agora))
    elif a == "auditar":
        _exigir(e["estado"] == "conferida")
        _auditar(e, d, provas)
    elif a == "decidir":
        _campos(d, "decisao", "confirmar")
        _exigir(e["estado"] == "auditada" and d["confirmar"] is True
                and d["decisao"] in ("aceitar", "corrigir", "interromper"))
        if d["decisao"] == "aceitar":
            _exigir(not e["pendencias"])
            e["estado"] = "piloto" if e["percentual"] < 100 else "concluida"
        else:
            e["estado"] = d["decisao"]
        e["decisao"] = d["decisao"]
    return e


def executar(fila, pedido, *, arquivos=None):
    """Registra um evento em versão exata. A leitura do relatório não ativa IA ou controles externos."""
    _exigir(type(pedido) is dict and type(pedido.get("acao")) is str and pedido["acao"] in _PERMISSOES)
    a = pedido["acao"]
    _exigir((a in ("conferir", "prever") or a in _PROVAS) == (arquivos is not None))
    with fila._conexao(_PERMISSOES[a], "homologacao_"+a) as indice:
        _exigir(acesso.protegido(indice))
        agora = fila.atualizar_instante(indice)
        s = fila._sessao
        acesso.exigir(indice, s, agora, _PERMISSOES[a])
        chave = chave_registro(fila.escopo)
        arquivo = fila.pasta.parent / ("homologacao-"+chave+".sqlite")
        for sufixo in ("", "-wal", "-shm", "-journal"):
            alvo = caminho_local(arquivo.with_name(arquivo.name+sufixo))
            _exigir(not alvo.exists() or alvo.is_file() and alvo.stat().st_nlink == 1)
        marco = indice.execute("""SELECT alvo FROM auditoria WHERE acao='exigir_aceite'
                                  ORDER BY seq DESC LIMIT 1""").fetchone()
        if marco and not arquivo.exists():
            raise PermissionError("Restaure o diário antes de continuar.")
        with closing(sqlite3.connect(arquivo)) as db, db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS eventos(versao INTEGER PRIMARY KEY, escopo TEXT,
                       instante INTEGER, papel TEXT, acao TEXT, estado TEXT, avaliacao TEXT UNIQUE) STRICT""")
            linha = db.execute("SELECT versao,escopo,instante,estado FROM eventos ORDER BY versao DESC LIMIT 1").fetchone()
            _exigir(not linha or (linha[1] == chave and agora >= linha[2]))
            v, e = (linha[0], json.loads(linha[3])) if linha else (0, {"estado":"inicial"})
            if marco and marco[0] != chave_registro([v, e]):
                raise PermissionError("O diário diverge da última avaliação. Confira a cópia.")
            if a == "estado":
                _exigir(pedido.keys() <= {"acao","evento"})
                if "evento" in pedido:
                    v = _numero(pedido["evento"], 1, v)
                    registro = db.execute("SELECT instante,papel,acao,estado FROM eventos WHERE versao=? AND escopo=?",
                                          (v,chave)).fetchone()
                    _exigir(registro)
                    e = json.loads(registro[3])
                    e["evento"] = dict(instante=registro[0], papel=registro[1], acao=registro[2])
            else:
                _exigir(_numero(pedido["versao"]) == v)
                from packages.enterprise import implantacao
                anterior = e
                e = _transicao(indice, e, pedido, s, agora, arquivos, chave)
                if e["modo"] == "empresarial":
                    if a == "preparar":
                        e["instalacao"] = implantacao.instalacao()
                        if e["percentual_anterior"]:
                            e["observacao_anterior"] = implantacao.observar_etapa(
                                fila, indice, db, linha, anterior, agora)
                    elif a not in ("incidente", "suspender", "resolver"):
                        _exigir(e.get("instalacao") == implantacao.instalacao())
                digest = e["conferencia"]["avaliacao"] if a in ("conferir", "prever") else None
                if digest:
                    _exigir(not db.execute("SELECT 1 FROM eventos WHERE avaliacao=?", (digest,)).fetchone())
                if a == "prever":
                    resumo = e["conferencia"]
                    resumo.pop("avaliacao")
                    return dict(versao=v, escopo=chave, estado="observada", conferencia=resumo,
                                implantado=False, aceite_registrado=False)
                implantacao.registrar(indice, e, agora, s, v+1)
                v += 1
                db.execute("INSERT INTO eventos VALUES(?,?,?,?,?,?,?)",
                           (v, chave, agora, s.papel, a, json.dumps(e,sort_keys=True), digest))
            e.pop("equipe", None)
            e.pop("publico", None)
            return dict(e, versao=v, escopo=chave, implantado=False,
                        aceite_registrado=e.get("modo")=="empresarial" and e["estado"] in ("piloto","concluida"))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raiz",type=Path)
    for campo in ("organizacao", "projeto", "usuario"):
        p.add_argument(campo)
    p.add_argument("pedido",type=Path)
    p.add_argument("--relatorio",type=Path)
    p.add_argument("--avaliacao",type=Path)
    p.add_argument("--provas",type=Path)
    a = p.parse_args(argv)
    if not sys.stdin.isatty():
        p.error("Use um terminal interativo.")
    try:
        f = Fila(a.raiz,a.organizacao,a.projeto,existente=True)
        f.entrar(a.usuario,getpass.getpass("Senha da sessão: "))
        try:
            d = json.loads(_arquivo(a.pedido,8192),object_pairs_hook=_unicos)
            _exigir(type(d) is dict and type(d.get("acao")) is str)
            _exigir(bool(a.relatorio)==bool(a.avaliacao))
            _exigir(bool(a.relatorio) == (d["acao"] in ("conferir", "prever")))
            _exigir(bool(a.provas) == (d["acao"] in _PROVAS))
            arquivos = None
            if a.relatorio:
                _exigir(f._sessao.papel == "auditor")
                arquivos = (_arquivo(a.relatorio,2**20),_arquivo(a.avaliacao,16384))
            if a.provas:
                _exigir(f._sessao.papel == "auditor")
                arquivos = {k: _arquivo(a.provas/(k+".txt"), 2**20) for k in _PROVAS[d["acao"]]}
            print(json.dumps(executar(f,d,arquivos=arquivos),indent=2))
        finally:
            f.sair()
    except (ValueError, PermissionError, KeyError, TypeError, OSError, OverflowError, sqlite3.Error, RecursionError):
        p.error("Operação recusada. Confira identidade, estado, versão e evidências.")
