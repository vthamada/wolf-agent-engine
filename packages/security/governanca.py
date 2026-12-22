"""Homologação por projeto. A única fonte de escrita é uma cópia sintética local."""
from contextlib import closing
from hashlib import sha256
import json
import re
import sqlite3

from packages.security import acesso

# Permissões são revalidadas aqui mesmo em chamada direta, sem aceitar ator do pedido.
_PERMISSOES = {"estado":"ler", "preparar":"configurar", "validar":"auditar",
               "liberar":"decidir", "suspender":"decidir", "propor":"operar",
               "aprovar":"decidir", "aplicar":"operar", "conferir":"auditar",
               "reverter":"operar", "recusar":"decidir"}
_BASE = {"estoque": 12, "preco_centavos": 10000, "publicado": 0}


def _exigir(ok):
    if not ok:
        raise PermissionError("Ação, versão, escopo ou aprovação indisponível.")


def _esquema(db, escopo):
    db.execute("""CREATE TABLE IF NOT EXISTS piloto(
        id INTEGER PRIMARY KEY CHECK(id=1), escopo TEXT, estado TEXT, versao INTEGER,
        gestor TEXT, auditor TEXT, supervisor TEXT, instante INTEGER) STRICT""")
    db.execute("""CREATE TABLE IF NOT EXISTS copia(
        campo TEXT PRIMARY KEY, valor INTEGER, revisao INTEGER) STRICT""")
    db.execute("""CREATE TABLE IF NOT EXISTS propostas(
        codigo TEXT PRIMARY KEY, campo TEXT, anterior INTEGER, novo INTEGER, revisao INTEGER,
        versao INTEGER, autor TEXT, aprovador TEXT, validade INTEGER, estado TEXT, origem TEXT UNIQUE,
        recibo TEXT UNIQUE, autor_rev INTEGER, aprovador_rev INTEGER) STRICT""")
    chave = sha256(json.dumps(escopo).encode()).hexdigest()
    if not db.execute("SELECT 1 FROM piloto").fetchone():
        db.execute("INSERT INTO piloto VALUES(1,?,'desativado',0,NULL,NULL,NULL,0)", (chave,))
        db.executemany("INSERT INTO copia VALUES(?,?,0)", _BASE.items())
    _exigir(db.execute("SELECT escopo FROM piloto").fetchone()[0] == chave)


def _conta(indice, nome, papel):
    r = indice.execute("SELECT revisao FROM operadores WHERE nome=? AND ativo=1 AND papel=?",
                       (nome, papel)).fetchone()
    _exigir(r)
    return r[0]


def _agir(db, indice, s, d, agora):
    a = d["acao"]
    p = db.execute("SELECT * FROM piloto").fetchone()
    _exigir(p["instante"] <= agora)
    db.execute("UPDATE piloto SET instante=?", (agora,))
    if a == "estado":
        _exigir(d.keys() == {"acao"})
    elif a in ("preparar", "validar", "liberar", "suspender"):
        _exigir(d.keys() == {"acao","versao","confirmar"} and d["confirmar"] is True)
        _exigir(type(d["versao"]) is int and d["versao"] == p["versao"])
        if a == "preparar":
            _exigir(p["estado"] in ("desativado","suspenso"))
            db.execute("UPDATE piloto SET estado='treinamento',gestor=?,auditor=NULL,supervisor=NULL", (s.nome,))
        elif a == "validar":
            _exigir(p["estado"] == "treinamento" and s.papel == "auditor" and s.nome != p["gestor"])
            db.execute("UPDATE piloto SET estado='revisado',auditor=?", (s.nome,))
        elif a == "liberar":
            _exigir(p["estado"] == "revisado" and s.nome not in (p["gestor"],p["auditor"]))
            _conta(indice, p["gestor"], "gestor")
            _conta(indice, p["auditor"], "auditor")
            db.execute("UPDATE piloto SET estado='simulacao',supervisor=?", (s.nome,))
        else:
            _exigir(p["estado"] not in ("suspenso","desativado"))
            db.execute("UPDATE piloto SET estado='suspenso'")
            db.execute("UPDATE propostas SET estado='cancelada',origem=NULL WHERE estado IN ('proposta','aprovada')")
        db.execute("UPDATE piloto SET versao=versao+1")
    else:
        _exigir(p["estado"] == "simulacao" or a == "conferir")
        codigo = d.get("codigo")
        _exigir(type(codigo) is str and re.fullmatch("[a-z][a-z0-9-]{0,47}", codigo))
        r = db.execute("SELECT * FROM propostas WHERE codigo=?", (codigo,)).fetchone()
        if a in ("propor","reverter"):
            _exigir(not r)
            if a == "propor":
                _exigir(d.keys() == {"acao","codigo","campo","novo"})
                campo, novo, origem = d["campo"], d["novo"], None
                _exigir(type(campo) is str and campo in _BASE and type(novo) is int)
                _exigir(0 <= novo <= (1 if campo == "publicado" else 1000000))
                _exigir(campo != "preco_centavos" or novo > 0)
            else:
                _exigir(d.keys() == {"acao","codigo","origem"} and type(d["origem"]) is str)
                origem = db.execute("SELECT * FROM propostas WHERE codigo=?", (d["origem"],)).fetchone()
                _exigir(origem and origem["estado"] == "conferida" and not origem["origem"])
                campo, novo = origem["campo"], origem["anterior"]
            valor, rev = db.execute("SELECT valor,revisao FROM copia WHERE campo=?", (campo,)).fetchone()
            _exigir(novo != valor and (not origem or origem["revisao"]+1 == rev))
            if origem:
                _exigir(not db.execute("SELECT 1 FROM propostas WHERE origem=?", (origem["codigo"],)).fetchone())
            db.execute("""INSERT INTO propostas VALUES(?,?,?,?,?,?,?,NULL,NULL,'proposta',?,NULL,?,NULL)""",
                       (codigo,campo,valor,novo,rev,p["versao"],s.nome,d.get("origem"),_conta(indice,s.nome,"operador")))
        else:
            _exigir(r and d.keys() == {"acao","codigo","campo","anterior","novo","revisao","versao"})
            _exigir(all(type(d[k]) is type(r[k]) and d[k] == r[k]
                        for k in ("campo","anterior","novo","revisao","versao")))
            campo = r["campo"]
            valor, rev = db.execute("SELECT valor,revisao FROM copia WHERE campo=?", (campo,)).fetchone()
            if a == "conferir":
                _exigir(s.papel == "auditor" and r["estado"] == "aplicada" and r["recibo"]
                        and (valor,rev) == (r["novo"],r["revisao"]+1))
                db.execute("UPDATE propostas SET estado='conferida' WHERE codigo=?", (codigo,))
            elif a == "recusar":
                _exigir(r["estado"] in ("proposta","aprovada"))
                db.execute("UPDATE propostas SET estado='recusada',origem=NULL WHERE codigo=?", (codigo,))
            else:
                _exigir(r["versao"] == p["versao"] and (valor,rev) == (r["anterior"],r["revisao"]))
                _exigir(_conta(indice,r["autor"],"operador") == r["autor_rev"])
                if a == "aprovar":
                    _exigir(r["estado"] == "proposta" and s.nome != r["autor"])
                    db.execute("""UPDATE propostas SET estado='aprovada',aprovador=?,aprovador_rev=?,
                               validade=? WHERE codigo=?""",
                               (s.nome,_conta(indice,s.nome,"supervisor"),agora+300,codigo))
                else:
                    _exigir(a == "aplicar" and r["autor"] == s.nome and r["estado"] == "aprovada"
                            and agora < r["validade"] and _conta(indice,r["aprovador"],"supervisor") == r["aprovador_rev"])
                    _exigir(not db.execute("SELECT 1 FROM propostas WHERE campo=? AND estado='aplicada'",(campo,)).fetchone())
                    recibo = sha256(json.dumps([p["escopo"], codigo, campo, valor, r["novo"], rev, agora]).encode()).hexdigest()
                    db.execute("UPDATE copia SET valor=?,revisao=revisao+1 WHERE campo=?", (r["novo"],campo))
                    db.execute("UPDATE propostas SET estado='aplicada',recibo=? WHERE codigo=?", (recibo,codigo))
    estado, versao = db.execute("SELECT estado,versao FROM piloto").fetchone()
    return dict(estado=estado, versao=versao, simulacao=True,
                copia=dict(db.execute("SELECT campo,valor FROM copia")),
                propostas=[dict(r) for r in db.execute("""SELECT codigo,campo,anterior,novo,revisao,versao,
                    estado,validade,recibo FROM propostas ORDER BY rowid DESC LIMIT 100""")])


def executar(fila, pedido):
    _exigir(type(pedido) is dict and type(pedido.get("acao")) is str and pedido["acao"] in _PERMISSOES)
    a = pedido["acao"]
    with fila._conexao(_PERMISSOES[a], "piloto_"+a) as indice:
        _exigir(acesso.protegido(indice))
        agora = fila.atualizar_instante(indice)
        acesso.exigir(indice, fila._sessao, agora, _PERMISSOES[a])
        arquivo = fila.pasta / "governanca.sqlite"
        for sufixo in ("","-wal","-shm","-journal"):
            alvo = arquivo.with_name(arquivo.name+sufixo)
            _exigir(not alvo.is_symlink() and (not alvo.exists() or alvo.is_file() and alvo.stat().st_nlink == 1))
        with closing(sqlite3.connect(arquivo)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            _esquema(db, fila.escopo)
            return _agir(db, indice, fila._sessao, pedido, agora)
