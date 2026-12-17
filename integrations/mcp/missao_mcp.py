"""Missão sintética do Estúdio. A única capacidade externa ao controlador é read_item."""
from contextlib import closing, contextmanager
from math import ceil
from pathlib import Path
import sqlite3
import time

from integrations.mcp.conector import Conector, FalhaMCP
from packages.missions.cenarios import carregar
from wolf_engine import SCOPE, WorkerBusy, open_state, run_job


_CAMPOS = {
    "estado": set(), "politica": {"versao", "modo"}, "autorizar": {"versao"},
    "executar": {"versao"}, "decidir": {"versao", "decisao"},
    "atribuir": {"versao", "agente", "ferramenta", "modo"},
}
_ESCOLHAS = ("aprovar", "rejeitar", "ajustar")
_MODOS = ("negar", "leitura", "aprovacao")
_NEGADO = "Leitura sem permissão ou aprovação vigente."
_RECARREGAR = "Missão alterada. Atualize os dados antes de continuar."
_MINUTOS = 15
_POLITICA = """CREATE TABLE IF NOT EXISTS politica_mcp(
    id INTEGER PRIMARY KEY CHECK(id=1), projeto TEXT NOT NULL, resumo TEXT NOT NULL,
    versao INTEGER NOT NULL DEFAULT 0, modo TEXT NOT NULL DEFAULT 'negar',
    ate INTEGER NOT NULL DEFAULT 0, decisao TEXT NOT NULL DEFAULT '',
    ajustes INTEGER NOT NULL DEFAULT 0, esperar REAL NOT NULL DEFAULT 0) STRICT"""
_EVENTOS = """CREATE TABLE IF NOT EXISTS eventos_mcp(
    versao INTEGER PRIMARY KEY, instante INTEGER NOT NULL,
    acao TEXT NOT NULL, escolha TEXT NOT NULL) STRICT"""


def _exigir(ok, mensagem="Pedido de missão inválido."):
    if not ok:
        raise ValueError(mensagem)


def _validar(d):
    _exigir(type(d) is dict and type(d.get("acao")) is str and d["acao"] in _CAMPOS
            and d.get("projeto") in ("alpha", "beta")
            and d.keys() == {"acao", "projeto"} | _CAMPOS[d["acao"]])
    if d["acao"] != "estado":
        _exigir(type(d["versao"]) is int and 0 <= d["versao"] < 2**63-1)
    if "modo" in d:
        _exigir(d["modo"] in _MODOS)
    if d["acao"] == "atribuir":
        _exigir(d["ferramenta"] == "read_item" and type(d["agente"]) is str)
    if "decisao" in d:
        _exigir(d["decisao"] in _ESCOLHAS)


def _caminho(pasta, projeto):
    raiz = Path(pasta)
    _exigir(raiz.is_dir() and not raiz.is_symlink() and not raiz.is_junction())
    caminho = raiz.resolve() / f"missao-mcp-{projeto}.sqlite"
    for base in ("", ".runner.sqlite"):
        for ext in ("", "-wal", "-shm", "-journal"):
            p = caminho.with_name(caminho.name + base + ext)
            _exigir(not p.is_symlink() and (not p.exists() or p.is_file() and p.stat().st_nlink == 1))
    return caminho


@contextmanager
def _transacao(db):
    with db:
        db.execute("BEGIN IMMEDIATE")
        yield


def _politica(db, job):
    p = db.execute("SELECT * FROM politica_mcp WHERE id=1").fetchone()
    _exigir(p and p["projeto"] == job.scope[0] and p["resumo"] == job.digest()
            and p["modo"] in _MODOS and p["decisao"] in ("", *_ESCOLHAS), _RECARREGAR)
    return p


def _permitido(p):
    return p["modo"] == "leitura" or (p["modo"] == "aprovacao" and p["ate"] > time.time())


def _contrato(job, agente="Coletor"):
    return dict(versao=1, organizacao="laboratorio", projeto=job.scope[0], tarefa=job.scope[1],
                fonte=job.scope[2], agente=agente, ferramenta="read_item", limite=job.limit,
                prazo_resposta=15)


def _solicitar(job, item, tentativa, agente="Coletor"):
    """O perfil identificado não fornece instruções para o transporte."""
    return {**_contrato(job, agente), "argumentos": dict(item=item, tentativa=tentativa)}


def _aceitar(pedido, job, item, tentativa, agente="Coletor"):
    esperado = _contrato(job, agente)
    _exigir(type(pedido) is dict and pedido.keys() == esperado.keys() | {"argumentos"}
            and all(type(pedido[k]) is type(v) and pedido[k] == v for k, v in esperado.items()))
    args = pedido["argumentos"]
    _exigir(type(args) is dict and args.keys() == {"item", "tentativa"}
            and type(args["item"]) is str and args["item"] == item
            and type(args["tentativa"]) is int and args["tentativa"] == tentativa)


class _Leitura(Conector):
    """Revalidar a permissão no despacho e no instante do envio da reserva."""

    def __init__(self, db, job, versao, agente="Coletor", perfis=None):
        super().__init__(job, sob_demanda=True)
        self.db = db
        self.versao = versao
        self.agente = agente
        self.perfis = perfis

    def _autorizar(self):
        p = _politica(self.db, self.job)
        if not (_permitido(p) and p["versao"] == self.versao and not p["decisao"]
                and p["agente"] == self.agente and self.agente in _perfis(self.perfis)):
            raise PermissionError(_NEGADO)

    def despachar(self, scope, item, number):
        _aceitar(_solicitar(self.job, item, number, self.agente), self.job, item, number, self.agente)
        self._autorizar()
        return super().despachar(scope, item, number)

    def call(self, project, tool, item, attempt, now):
        # Serializar a revogação e o envio na mesma transação SQLite.
        with _transacao(self.db):
            self._autorizar()
            if (project != self.scope[0] or tool != "read_item" or type(item) is not str
                    or type(attempt) is not int or type(now) is not int
                    or not self.db.execute(f"""SELECT 1 FROM attempt WHERE {SCOPE} AND item=?
                        AND number=? AND started_at=? AND outcome='reserved'""",
                                           (*self.scope, item, attempt, now)).fetchone()):
                raise PermissionError(_NEGADO)
            self.db.execute("INSERT INTO autores_mcp VALUES(?,?,?,?)",
                            (item, attempt, self.agente, self.versao))
            resultado = super().call(project, tool, item, attempt, now)
            if resultado[0] == "rate_limited":
                # O relógio do executor é comum ao lote. Preservar também a espera
                # real a partir do recebimento do 429, inclusive após reinício.
                self.db.execute("UPDATE politica_mcp SET esperar=? WHERE id=1",
                                (time.time() + resultado[2] - now,))
            return resultado


def _conferir(evidencias):
    # Sem valores, texto livre, gabarito ou acesso à ferramenta pelo revisor.
    return [r["item"] for r in evidencias if r["qualidade"] in ("missing", "failed")]


def _propor(divergencias, ajustes):
    if not divergencias:
        return "Conferência sem pendências. Aprovar o relatório de leitura."
    proposta = f"Revisar {len(divergencias)} item(ns) antes de usar o relatório."
    if ajustes:
        proposta += " Conferir na origem sem substituir por zero: " + ", ".join(divergencias) + "."
    return proposta


def _perfis(provedor):
    nomes = {"Coletor": "Coletor"}
    if provedor:
        nomes.update({a["id"]: a["nome"] for a in provedor() if "ler" in a["permissoes"]})
    return nomes


def _estado(db, job, perfis=None):
    p = _politica(db, job)
    nomes = _perfis(perfis)
    modos = dict(db.execute("SELECT agente,modo FROM regras_mcp WHERE ferramenta='read_item'"))
    autorizacoes = [dict(id=k, nome=v, modo=modos.get(k, "negar")) for k, v in nomes.items()]
    autores = {(item, n): a for item, n, a in db.execute("SELECT item,tentativa,agente FROM autores_mcp")}
    linhas = db.execute(f"SELECT item,quality,value FROM result WHERE {SCOPE} ORDER BY item", job.scope)
    dados = [dict(item=r[0], qualidade=r[1], valor=r[2]) for r in linhas]
    ids = dict(job.items)
    for r in dados:
        q, valor = r["qualidade"], r["valor"]
        _exigir(r["item"] in ids and (q == "failed" and valor is None
                or q == "missing" and ids[r["item"]] is None and valor is None
                or q == "known" and type(valor) is int and valor == ids[r["item"]]), _RECARREGAR)
    tentativas = db.execute(f"""SELECT item,number,started_at,outcome,retry_at FROM attempt
                                WHERE {SCOPE} ORDER BY item,number""", job.scope).fetchall()
    recibos = [dict(item=r[0], tentativa=r[1], instante=r[2], desfecho=r[3], proximo=r[4],
                    agente=autores.get((r[0], r[1]))) for r in tentativas]
    incertas = sum(r["desfecho"] == "reserved" for r in recibos)
    falta = len(dados) != len(ids)
    prazo = max([p["esperar"]] + [r["proximo"] or 0 for r in recibos])
    espera = max(0, ceil(prazo - time.time())) if falta else 0
    if p["decisao"] in ("aprovar", "rejeitar"):
        estado = "concluida"
    elif p["decisao"] == "ajustar":
        estado = "ajuste"
    elif not falta:
        estado = "revisao"
    elif p["agente"] not in nomes:
        estado = "negada"
    elif not _permitido(p):
        estado = "negada" if p["modo"] == "negar" else "aguarda_aprovacao"
    else:
        estado = "espera" if espera else "pronta"
    divergencias = _conferir([dict(item=r["item"], qualidade=r["qualidade"]) for r in dados])
    return dict(projeto=job.scope[0], versao=p["versao"], modo=p["modo"], estado=estado, espera=espera,
                parcial=any(r["qualidade"] == "failed" for r in dados),
                consultas=len(recibos)-incertas, incertas=incertas, inferencias=0, tokens=0,
                confirmados=len(dados), total=len(ids), evidencias=dados, recibos=recibos,
                conhecidos=sum(r["qualidade"] == "known" for r in dados),
                zeros=sum(r["valor"] == 0 for r in dados),
                ausentes=sum(r["qualidade"] == "missing" for r in dados),
                falhas=sum(r["qualidade"] == "failed" for r in dados),
                origem=" / ".join(job.scope), contrato=_contrato(job, p["agente"]), divergencias=divergencias,
                catalogo=autorizacoes, agente=p["agente"],
                responsavel=nomes.get(p["agente"], "Perfil revogado") if falta else "Coordenador", revisor="Conferente",
                proposta="" if falta else _propor(divergencias, p["ajustes"]),
                decisao=p["decisao"], ajustes=p["ajustes"], aprovacao_ate=p["ate"])


def _alterar(db, d, estado):
    acao, fase = d["acao"], estado["estado"]
    agora = int(time.time())
    if acao in ("politica", "atribuir"):
        agente = d.get("agente", "Coletor")
        _exigir(agente in {a["id"] for a in estado["catalogo"]})
        db.execute("INSERT OR REPLACE INTO regras_mcp VALUES(?, 'read_item', ?)", (agente, d["modo"]))
        db.execute("UPDATE politica_mcp SET modo=?,agente=?,ate=0 WHERE id=1", (d["modo"], agente))
    elif acao == "autorizar":
        _exigir(fase == "aguarda_aprovacao")
        db.execute("UPDATE politica_mcp SET ate=? WHERE id=1", (agora + 60*_MINUTOS,))
    elif acao == "decidir":
        _exigir(fase == "revisao", "Decisão indisponível.")
        db.execute("UPDATE politica_mcp SET decisao=?, ajustes=ajustes+? WHERE id=1",
                   (d["decisao"], int(d["decisao"] == "ajustar")))
    elif fase == "ajuste":
        db.execute("UPDATE politica_mcp SET decisao='' WHERE id=1")
    else:
        _exigir(fase == "pronta", _NEGADO)
    db.execute("UPDATE politica_mcp SET versao=versao+1 WHERE id=1")
    db.execute("INSERT INTO eventos_mcp VALUES(?,?,?,?)",
               (estado["versao"]+1, agora, acao, d.get("modo", d.get("decisao", ""))))


def executar(pasta, d, *, perfis=None):
    """O chamador fornece a pasta local fixa. A entrada do operador nunca escolhe um caminho."""
    _validar(d)
    projeto = d["projeto"]
    try:
        job = carregar(projeto)
        caminho = _caminho(pasta, projeto)
        with closing(open_state(caminho)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA trusted_schema=OFF")
            with _transacao(db):
                db.execute(_POLITICA)
                db.execute(_EVENTOS)
                if "agente" not in {r[1] for r in db.execute("PRAGMA table_info(politica_mcp)")}:
                    db.execute("ALTER TABLE politica_mcp ADD agente TEXT NOT NULL DEFAULT 'Coletor'")
                db.execute("""CREATE TABLE IF NOT EXISTS regras_mcp(agente TEXT, ferramenta TEXT,
                    modo TEXT, PRIMARY KEY(agente,ferramenta)) STRICT""")
                db.execute("""CREATE TABLE IF NOT EXISTS autores_mcp(item TEXT,tentativa INTEGER,
                    agente TEXT,versao INTEGER,PRIMARY KEY(item,tentativa)) STRICT""")
                db.execute("INSERT OR IGNORE INTO politica_mcp(id,projeto,resumo) VALUES(1,?,?)",
                           (projeto, job.digest()))
                db.execute("INSERT OR IGNORE INTO regras_mcp SELECT agente,'read_item',modo FROM politica_mcp")
                estado = _estado(db, job, perfis)
                if d["acao"] == "estado":
                    return estado
                _exigir(d["versao"] == estado["versao"], _RECARREGAR)
                if d["acao"] == "executar" and estado["estado"] in ("espera", "revisao", "concluida"):
                    return estado
                _alterar(db, d, estado)
            if d["acao"] == "executar" and estado["estado"] == "pronta":
                with _Leitura(db, job, estado["versao"]+1, estado["agente"], perfis) as leitor:
                    run_job(caminho, job, int(time.time()), connector=leitor, dispatch=leitor.despachar)
            with _transacao(db):
                return _estado(db, job, perfis)
    except PermissionError:
        raise ValueError(_NEGADO) from None
    except (WorkerBusy, FalhaMCP, sqlite3.Error, OSError, KeyError, TypeError):
        raise ValueError("Consulta MCP interrompida. Confira os recibos antes de continuar.") from None
