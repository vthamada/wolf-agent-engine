"""Biblioteca de competências declarativas. O conteúdo importado nunca é código Python."""
from contextlib import closing, contextmanager
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from time import time


_MODELOS = {
    "margem": ("Análise de margem", "Revisar margem abaixo do mínimo percentual.",
               ["receita_centavos", "custo_centavos"], 20),
    "catalogo": ("Revisão de catálogo", "Revisar diferença absoluta a partir do limite em unidades.",
                 ["mestre", "canal"], 5),
}
_AMOSTRA = {"margem": {"receita_centavos": 10000, "custo_centavos": 8300},
            "catalogo": {"mestre": 23, "canal": 15}}
_DETALHE = "mostrar-indicador"
_MUDANCAS = {"propor", "editar", "importar", "testar", "aprovar", "instalar", "rejeitar",
             "desativar", "reverter", "executar"}


def _exigir(ok):
    if not ok:
        raise ValueError("Competência, permissão ou versão indisponível.")


def _identificador(codigo):
    _exigir(type(codigo) is str and re.fullmatch(r"[a-z][a-z0-9-]{0,47}", codigo))
    return codigo


def _json(valor):
    return json.dumps(valor, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _hash(*valores):
    return sha256(_json(valores).encode("ascii")).hexdigest()


def manifesto(nome, versao, autor, limite, *, detalhar=False):
    """Formato de intercâmbio WOLF 1. Autor identifica um papel técnico, sem dados pessoais."""
    _exigir(type(nome) is str and nome in _MODELOS and type(versao) is int and 1 <= versao < 2**31)
    _exigir(type(limite) is int and 1 <= limite <= 100 and type(detalhar) is bool)
    _, descricao, campos, _ = _MODELOS[nome]
    return dict(formato="wolf-skill-1", nome=nome, descricao=descricao, entradas=list(campos),
                saidas=["qualidade", "revisar"] + (["indicador"] if detalhar else []),
                versao=versao, autor=_identificador(autor), licenca="LicenseRef-WOLF-Interna",
                dependencias=[], permissoes=[_DETALHE] if detalhar else [], limite=limite)


def _validar(m, nome, numero):
    _exigir(type(m) is dict and type(m.get("versao")) is int)
    esperado = manifesto(nome, numero, m.get("autor"), m.get("limite"),
                         detalhar=m.get("permissoes") == [_DETALHE])
    _exigir(m == esperado)
    return esperado


def _aplicar(m, entrada):
    """Duas operações escalares puras. Campos ausentes nunca viram zeros."""
    a, b = m["entradas"]
    _exigir(type(entrada) is dict and entrada.keys() == {a, b})
    x, y = entrada[a], entrada[b]
    _exigir(all(v is None or (type(v) is int and 0 <= v <= 10**12) for v in (x, y)))
    qualidade, revisar, indicador = "known", None, None
    if x is None or y is None:
        qualidade = "missing"
    elif m["nome"] == "margem":
        if x == 0:
            qualidade = "indefinida"
        else:
            # O corte é exato mesmo quando a apresentação arredonda o percentual.
            revisar = (x - y) * 100 < m["limite"] * x
            indicador = f"{(x - y) * 100 / x:.2f}%"
    else:
        indicador = abs(x - y)
        revisar = indicador >= m["limite"]
    saida = dict(qualidade=qualidade, revisar=revisar)
    if _DETALHE in m["permissoes"]:
        saida["indicador"] = indicador
    return saida


def _testar(m):
    # Só valores fixos em memória. Sem argumentos de usuário, arquivo ou ferramenta.
    limite = m["limite"]
    if m["nome"] == "margem":
        casos = [(100, 100 - limite, False), (100, 101 - limite, True), (0, 0, None)]
    else:
        casos = [(limite, 0, True), (0, limite, True), (limite - 1, 0, False)]
    casos.extend([(None, 0, None), (0, None, None)])
    for x, y, referencia in casos:
        r = _aplicar(m, dict(zip(m["entradas"], (x, y))))
        _exigir(r["revisar"] is referencia and set(r) == set(m["saidas"]))
    return f"{len(casos)}/{len(casos)} casos de fronteira passaram."


def _aprender(nome, exemplos):
    """Aprende apenas o limiar. Preserva o valor de referência quando ocorre empate."""
    _exigir(type(exemplos) is list and 2 <= len(exemplos) <= 100)
    for e in exemplos:
        _exigir(type(e) is dict and e.keys() == {"entrada", "revisar"} and type(e["revisar"]) is bool)
    _exigir(len({e["revisar"] for e in exemplos}) == 2)

    def perda(limite):
        m = manifesto(nome, 1, "gerador", limite)
        erros = 0
        for e in exemplos:
            r = _aplicar(m, e["entrada"])
            _exigir(r["qualidade"] == "known")
            erros += r["revisar"] != e["revisar"]
        return erros, abs(_MODELOS[nome][3] - limite)
    return min(range(1, 101), key=perda)


def nome_banco(escopo):
    return f"biblioteca-{_hash(*escopo)}.sqlite"


def conferir_escopo(db, escopo):
    _exigir(db.execute("SELECT escopo FROM controle").fetchall() == [(_hash(*escopo),)])


@contextmanager
def _abrir(pasta, chave):
    raiz = Path(pasta)
    _exigir(raiz.is_dir() and not raiz.is_symlink() and not raiz.is_junction())
    banco = raiz / f"biblioteca-{chave}.sqlite"
    for sufixo in ("", "-wal", "-shm", "-journal"):
        p = banco.with_name(banco.name + sufixo)
        _exigir(not p.is_symlink() and (not p.exists() or p.is_file() and p.stat().st_nlink == 1))
    with closing(sqlite3.connect(banco)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS versoes(
            nome TEXT, numero INTEGER, manifesto TEXT, resumo TEXT, fase TEXT, revisor TEXT,
            PRIMARY KEY(nome,numero)) STRICT""")
        db.execute("""CREATE TABLE IF NOT EXISTS eventos(
            seq INTEGER PRIMARY KEY, acao TEXT, nome TEXT, versao INTEGER, resumo TEXT,
            autor TEXT, instante INTEGER) STRICT""")
        db.execute("""CREATE TABLE IF NOT EXISTS controle(
            id INTEGER PRIMARY KEY CHECK(id=1), escopo TEXT NOT NULL) STRICT""")
        db.execute("INSERT OR IGNORE INTO controle VALUES(1,?)", (chave,))
        _exigir(db.execute("SELECT escopo FROM controle").fetchone()[0] == chave)
        yield db


def _obter(db, chave, nome, numero):
    r = db.execute("SELECT * FROM versoes WHERE nome=? AND numero=?", (nome, numero)).fetchone()
    _exigir(r is not None)
    m = _validar(json.loads(r["manifesto"]), nome, numero)
    _exigir(r["resumo"] == _hash(chave, m))
    if r["fase"] in ("aprovada", "ativa", "anterior", "desativada"):
        _exigir(r["revisor"] and r["revisor"] != m["autor"] and db.execute(
            """SELECT 1 FROM eventos WHERE acao='aprovar' AND nome=? AND versao=? AND resumo=? AND autor=?""",
            (nome, numero, r["resumo"], r["revisor"])).fetchone())
    return m


def _item(db, chave, nome, supervisor, ator):
    registros = db.execute("""SELECT fase,numero FROM versoes WHERE nome=?
                              AND fase NOT IN ('arquivada','rejeitada','desativada')""", (nome,)).fetchall()
    fases = {r["fase"]: r["numero"] for r in registros}
    _exigir(len(fases) == len(registros) and not fases.keys() - {
        "ativa", "anterior", "proposta", "testada", "aprovada"})
    _exigir(len(fases.keys() & {"proposta", "testada", "aprovada"}) <= 1)
    ativa, anterior = fases.get("ativa"), fases.get("anterior")
    estado = next((k for k in ("proposta", "testada", "aprovada") if k in fases), None)
    candidata = fases.get(estado)
    atual = _obter(db, chave, nome, ativa) if ativa else None
    proposta = _obter(db, chave, nome, candidata) if candidata else None
    reserva = _obter(db, chave, nome, anterior) if anterior else None
    acoes = []
    if not proposta:
        acoes.append("propor")
    elif estado == "proposta":
        acoes.append("testar")
    elif supervisor and estado == "testada" and proposta["autor"] != ator:
        acoes.append("aprovar")
    elif supervisor and estado == "aprovada":
        acoes.append("instalar")
    if supervisor and proposta:
        acoes.append("rejeitar")
    if atual:
        acoes.append("executar")
        if supervisor:
            acoes.append("desativar")
    if supervisor and anterior:
        acoes.append("reverter")
    modelo = proposta or atual
    return dict(nome=nome, titulo=_MODELOS[nome][0], ativa=ativa, anterior=anterior,
                candidata=candidata, estado=estado or ("ativa" if ativa else "desativada"),
                limite=modelo["limite"] if modelo else _MODELOS[nome][3],
                limite_ativo=atual["limite"] if atual else None, acoes=acoes,
                permissoes=proposta["permissoes"] if proposta else [], manifesto=modelo,
                permissoes_anteriores=reserva["permissoes"] if reserva else [])


def _resumo(db, chave, supervisor, ator):
    historico = [dict(r) for r in db.execute("SELECT * FROM eventos ORDER BY seq DESC LIMIT 20")]
    return dict(versao=historico[0]["seq"] if historico else 0, historico=historico,
                itens=[_item(db, chave, nome, supervisor, ator) for nome in _MODELOS])


def executar(pasta, d, *, escopo=("local", "piloto"), supervisor=False, ator="agente"):
    """Escopo, identidade técnica e autoridade vêm do controlador autenticado, nunca do manifesto."""
    _exigir(type(escopo) is tuple and len(escopo) == 2 and type(supervisor) is bool)
    chave = _hash(*map(_identificador, escopo))
    _identificador(ator)
    _exigir(type(d) is dict and type(d.get("acao")) is str)
    acao = d["acao"]
    with _abrir(pasta, chave) as db:
        s = _resumo(db, chave, supervisor, ator)
        if d == {"acao": "estado"}:
            return s
        nome = d.get("nome")
        _exigir(type(nome) is str and nome in _MODELOS)
        if acao == "exportar":
            _exigir(d.keys() == {"acao", "nome", "numero"} and type(d["numero"]) is int
                    and 1 <= d["numero"] < 2**31)
            return _obter(db, chave, nome, d["numero"])
        base = {"acao", "nome", "versao"}
        opcionais = {"propor": {"limite", "exemplos"}, "importar": {"manifesto"},
                     "editar": {"limite"}, "aprovar": {"permissoes"}, "reverter": {"permissoes"},
                     "executar": {"entrada"}}
        _exigir(acao in _MUDANCAS and base <= d.keys() <= base | opcionais.get(acao, set()))
        _exigir(type(d["versao"]) is int and d["versao"] == s["versao"])
        item = next(i for i in s["itens"] if i["nome"] == nome)
        ativa, anterior, candidata = item["ativa"], item["anterior"], item["candidata"]
        _exigir(acao in item["acoes"] or (acao in ("importar", "editar") and not candidata))
        extras = {}
        if acao in ("propor", "importar", "editar"):
            ultimo = db.execute("SELECT coalesce(max(numero),0) FROM versoes WHERE nome=?", (nome,)).fetchone()[0]
            numero = ultimo + 1
            if acao == "importar":
                # Uma importação não traz os privilégios ou a aprovação de outro projeto.
                pacote = d.get("manifesto")
                _exigir(type(pacote) is dict and type(pacote.get("versao")) is int)
                numero = pacote["versao"]
                _exigir(ultimo < numero)
                m = _validar(pacote, nome, numero)
            else:
                detalhar = False
                if acao == "editar":
                    _exigir(ativa and "limite" in d)
                    detalhar = bool(item["manifesto"]["permissoes"])
                limite = d.get("limite", _MODELOS[nome][3])
                if "exemplos" in d:
                    _exigir("limite" not in d)
                    limite = _aprender(nome, d["exemplos"])
                m = manifesto(nome, numero, "gerador" if supervisor and acao == "propor" else ator,
                              limite, detalhar=detalhar)
            db.execute("INSERT INTO versoes VALUES(?,?,?,?,'proposta',NULL)",
                       (nome, numero, _json(m), _hash(chave, m)))
        else:
            numero = {"executar": ativa, "desativar": ativa, "reverter": anterior}.get(acao, candidata)
            m = _obter(db, chave, nome, numero)
            fase = None
            if acao == "testar":
                extras["resultado"] = _testar(m)
                fase = "testada"
            elif acao == "aprovar":
                _exigir(d.get("permissoes", []) == m["permissoes"])
                _exigir(db.execute("""SELECT 1 FROM eventos WHERE acao='testar' AND nome=?
                                      AND versao=? AND resumo=?""", (nome, numero, _hash(chave, m))).fetchone())
                db.execute("UPDATE versoes SET revisor=? WHERE nome=? AND numero=?", (ator, nome, numero))
                fase = "aprovada"
            elif acao in ("instalar", "reverter"):
                if acao == "instalar":
                    db.execute("UPDATE versoes SET fase='arquivada' WHERE nome=? AND fase='anterior'", (nome,))
                else:
                    _exigir(d.get("permissoes", []) == m["permissoes"])
                db.execute("UPDATE versoes SET fase=? WHERE nome=? AND fase='ativa'",
                           ("anterior" if acao == "instalar" else "arquivada", nome))
                fase = "ativa"
            elif acao in ("rejeitar", "desativar"):
                fase = "rejeitada" if acao == "rejeitar" else "desativada"
            elif acao == "executar":
                r = _aplicar(m, d.get("entrada", _AMOSTRA[nome]))
                texto = {True: "Revisar", False: "Regular", None: "Sem conclusão"}[r["revisar"]]
                if "entrada" not in d:
                    texto += " · Amostra"
                extras.update(saida=r, resultado=f"v{numero} · {texto}")
            if fase:
                db.execute("UPDATE versoes SET fase=? WHERE nome=? AND numero=?", (fase, nome, numero))
        db.execute("""INSERT INTO eventos(acao,nome,versao,resumo,autor,instante) VALUES(?,?,?,?,?,?)""",
                   (acao, nome, numero, _hash(chave, m), ator, int(time())))
        return {**_resumo(db, chave, supervisor, ator), **extras}
