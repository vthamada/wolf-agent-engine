"""Conhecimento local protegido. A identidade é fornecida pelo controlador, nunca pelo documento."""
from contextlib import closing
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sqlite3
import time
import unicodedata

from . import protecao_local


@dataclass(frozen=True)
class Identidade:
    empresa: str
    projeto: str
    grupo: str
    agente: str
    supervisor: bool = False


_TIPOS = ("individual", "grupo", "projeto", "empresa")
_CONCEITOS = ({"estoque", "saldo", "inventario"}, {"receita", "faturamento"},
              {"sku", "variante", "variacao"}, {"devolucao", "retorno"}, {"custo", "despesa"})


def _exigir(ok):
    if not ok:
        raise ValueError("Conhecimento indisponível ou desatualizado.")


def _termos(texto):
    limpo = unicodedata.normalize("NFD", texto.casefold())
    termos = set(re.findall("[a-z0-9]+", "".join(c for c in limpo if not unicodedata.combining(c))))
    for grupo in _CONCEITOS:
        if termos & grupo:
            termos |= grupo
    return termos


def _contexto(escopo, codigo, revisao, expira):
    return json.dumps(["conhecimento-v1", escopo, codigo, revisao, expira]).encode()


def executar(pasta, pedido, *, identidade, agora=None):
    """Busca em memória após filtro por escopo. Sem índice persistente de texto em claro."""
    i = identidade
    _exigir(isinstance(i, Identidade) and type(i.supervisor) is bool)
    chaves = [i.empresa, i.projeto, i.grupo, i.agente]
    _exigir(all(isinstance(v, str) and re.fullmatch("[a-z0-9-]{1,48}", v) for v in chaves))
    escopos = {tipo: "/".join(chaves[:n]) for tipo, n in zip(_TIPOS, (4, 3, 2, 1))}
    _exigir(type(pedido) is dict)
    acao = pedido.get("acao")
    campos = {"estado": set(), "buscar": {"consulta"}, "registrar": {"tipo", "texto", "fonte", "dias"},
              "corrigir": {"codigo", "revisao", "texto", "fonte", "dias"}, "excluir": {"codigo", "revisao"}}
    _exigir(type(acao) is str and acao in campos and pedido.keys() == campos[acao] | {"acao"})
    if acao in ("registrar", "corrigir"):
        for k, limite in (("texto", 1200), ("fonte", 120)):
            v = pedido[k]
            _exigir(type(v) is str and v.strip() and len(v) <= limite and "\0" not in v)
        _exigir(type(pedido["dias"]) is int and 1 <= pedido["dias"] <= 365)
    if acao in ("corrigir", "excluir"):
        _exigir(all(type(pedido[k]) is int and 0 < pedido[k] < 2**63 for k in ("codigo", "revisao")))
    consulta = pedido.get("consulta", "")
    _exigir(type(consulta) is str and len(consulta) <= 120)
    termos = _termos(consulta)
    _exigir(not consulta.strip() or termos)
    instante = int(time.time()) if agora is None else agora
    arquivo = Path(pasta) / "conhecimento.sqlite"
    for sufixo in ("", "-wal", "-shm", "-journal"):
        alvo = arquivo.with_name(arquivo.name + sufixo)
        _exigir(not alvo.is_symlink() and (not alvo.exists() or alvo.is_file() and alvo.stat().st_nlink == 1))
    with closing(sqlite3.connect(arquivo)) as db, db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA secure_delete=ON")
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS fatos(
            codigo INTEGER PRIMARY KEY AUTOINCREMENT, escopo TEXT NOT NULL, revisao INTEGER NOT NULL,
            expira INTEGER NOT NULL, conteudo BLOB NOT NULL) STRICT""")
        db.execute("DELETE FROM fatos WHERE expira<=? AND escopo IN (?,?,?,?)", (instante, *escopos.values()))
        if acao in ("corrigir", "excluir"):
            codigo, revisao = pedido["codigo"], pedido["revisao"]
            registro = db.execute("SELECT escopo FROM fatos WHERE codigo=? AND revisao=?", (codigo, revisao)).fetchone()
            _exigir(registro and registro[0] in escopos.values())
            escopo = registro[0]
            _exigir(i.supervisor or escopo == escopos["individual"])
            if acao == "excluir":
                db.execute("DELETE FROM fatos WHERE codigo=?", (codigo,))
        if acao in ("registrar", "corrigir"):
            expira = instante + pedido["dias"] * 86400
            if acao == "registrar":
                tipo = pedido["tipo"]
                _exigir(type(tipo) is str and tipo in escopos and (tipo == "individual" or i.supervisor))
                escopo, revisao = escopos[tipo], 0
                codigo = db.execute("INSERT INTO fatos(escopo,revisao,expira,conteudo) VALUES(?,0,?,X'')",
                                    (escopo, expira)).lastrowid
            revisao += 1
            dados = dict(texto=pedido["texto"].strip(), fonte=pedido["fonte"].strip(),
                         autor=i.agente, instante=instante)
            blob = protecao_local.selar(json.dumps(dados).encode(), _contexto(escopo, codigo, revisao, expira))
            db.execute("UPDATE fatos SET revisao=?, expira=?, conteudo=? WHERE codigo=?",
                       (revisao, expira, blob, codigo))
        tipos = {v: k for k, v in escopos.items()}
        itens = []
        for codigo, escopo, revisao, expira, blob in db.execute(
                "SELECT codigo,escopo,revisao,expira,conteudo FROM fatos WHERE escopo IN (?,?,?,?)", tuple(tipos)):
            dados = json.loads(protecao_local.abrir(blob, _contexto(escopo, codigo, revisao, expira)))
            pontos = len(termos & _termos(dados["texto"] + " " + dados["fonte"]))
            if not termos or pontos:
                itens.append(dict(dados, codigo=codigo, tipo=tipos[escopo], revisao=revisao,
                                  expira=expira, pontos=pontos))
        itens.sort(key=lambda r: (r["pontos"], r["instante"], r["codigo"]), reverse=True)
        return dict(itens=itens[:25], total=len(itens))
