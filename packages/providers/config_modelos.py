"""Conexões HTTP individuais. Credenciais protegidas fora do projeto e do pacote."""
from contextlib import closing, contextmanager
import json
import hmac
import re
import os
from pathlib import Path
import secrets
import sqlite3
import time

from packages.providers.consumo import _inicio

from packages.security import protecao_local

LOCAIS = ("ollama", "lmstudio", "llamacpp")
APIS = ("openai-api", "anthropic-api", "gemini-api", "compatible-api")
HTTP = LOCAIS + APIS
URLS = {
    "ollama": "http://127.0.0.1:11434",
    "lmstudio": "http://127.0.0.1:1234/v1",
    "llamacpp": "http://127.0.0.1:8080/v1",
    "openai-api": "https://api.openai.com/v1",
    "anthropic-api": "https://api.anthropic.com/v1",
    "gemini-api": "https://generativelanguage.googleapis.com/v1beta",
    "compatible-api": "",
}
_CAMPOS = {"acao", "provedor", "url", "chave", "max_saida", "modelos", "limite"}


def _exigir(ok):
    if not ok:
        raise ValueError("Conexão inválida ou limite atingido.")


@contextmanager
def _banco():
    pasta = Path(os.environ["LOCALAPPDATA"]) / "WOLF" / "Conexoes"
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = pasta / "modelos.sqlite"
    for suf in ("", "-wal", "-journal", "-shm"):
        p = caminho.with_name(caminho.name + suf)
        _exigir(not p.is_symlink() and (not p.exists() or (p.is_file() and p.stat().st_nlink == 1)))
    with closing(sqlite3.connect(caminho)) as db, db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA secure_delete=ON")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS conexoes(
            provedor TEXT PRIMARY KEY, dados BLOB, usados INTEGER NOT NULL CHECK(usados>=0)) STRICT""")
        db.execute("""CREATE TABLE IF NOT EXISTS reservas(
            recibo TEXT PRIMARY KEY, provedor TEXT NOT NULL, revisao TEXT NOT NULL) STRICT""")
        # A tabela original continua legível. Recibos sem data não liberam cota por decurso de prazo.
        db.execute("""CREATE TABLE IF NOT EXISTS datas_api(
            recibo TEXT PRIMARY KEY, instante INTEGER NOT NULL) STRICT""")
        db.execute("CREATE INDEX IF NOT EXISTS provedor_api ON reservas(provedor)")
        yield db


def referencia(provedor, email):
    """Referência opaca por perfil Windows. Nunca guarda o identificador original."""
    _exigir(provedor in ("codex", "claude-code", "antigravity"))
    _exigir(type(email) is str and re.fullmatch(r"[^@\s]{1,128}@[^@\s]{1,128}", email))
    contexto = b"wolf-titular-v1"
    with _banco() as db:
        db.execute("CREATE TABLE IF NOT EXISTS titular(id INTEGER PRIMARY KEY CHECK(id=1), segredo BLOB NOT NULL) STRICT")
        linha = db.execute("SELECT segredo FROM titular WHERE id=1").fetchone()
        if linha:
            chave = protecao_local.abrir(linha[0], contexto)
        else:
            chave = secrets.token_bytes(32)
            db.execute("INSERT INTO titular VALUES(1,?)", (protecao_local.selar(chave, contexto),))
        return hmac.digest(chave, (provedor + ":" + email.strip().casefold()).encode(), "sha256").hex()[:32]


def conferir_conta(provedor, esperado, email):
    _exigir(hmac.compare_digest(referencia(provedor, email), esperado))


def catalogo_assinatura(provedor, *, medir=False):
    from tempfile import TemporaryDirectory
    from packages.providers import assinaturas, antigravity, claude
    saldos = None
    if provedor == "codex":
        email, modelos, saldos = assinaturas.modelos_chatgpt(medir=True)
    elif provedor == "claude-code":
        with TemporaryDirectory(prefix="wolf-conta-") as local:
            email = claude._conta(claude._cliente(), local, claude._ambiente())
            modelos = list(claude._ALIASES)
    else:
        _exigir(provedor == "antigravity")
        emails, saldos = [], []
        with TemporaryDirectory(prefix="wolf-conta-") as local:
            modelos = antigravity._preparar(local, conferir=emails.append, medir=saldos)[2]
        email, = emails
    titular = referencia(provedor, email)
    if medir:
        if saldos is not None:
            _exigir(1 <= len(saldos) <= 2 and all(type(n) is int and 0 <= n <= 100 for n in saldos))
        return modelos, titular, saldos
    return modelos, titular


def _contexto(provedor):
    return b"wolf-conexao-v1:" + provedor.encode("ascii")


def _ler(db, provedor, agora=None):
    _exigir(provedor in HTTP)
    linha = db.execute("SELECT dados,usados FROM conexoes WHERE provedor=?", (provedor,)).fetchone()
    blob, usados = linha or (None, 0)
    if blob:
        c = json.loads(protecao_local.abrir(blob, _contexto(provedor)))
    else:
        c = dict(url=URLS[provedor], chave="", max_saida=2048, modelos=[], limite=0, revisao="padrao")
    if provedor in APIS:
        limites = c.setdefault("periodos", {})
        c["restantes"] = max(0, c["limite"] - usados)
        c["uso_periodos"] = {}
        ultimo = db.execute("SELECT max(instante) FROM reservas JOIN datas_api USING(recibo) WHERE provedor=?", (provedor,)).fetchone()[0]
        if agora is None:
            agora = int(time.time())
        if ultimo is not None and ultimo > agora:
            c["restantes"] = 0
        for periodo, teto in limites.items():
            n, = db.execute("""SELECT count(*) FROM reservas LEFT JOIN datas_api USING(recibo)
                WHERE provedor=? AND (instante IS NULL OR instante>=?)""",
                (provedor, _inicio(agora, periodo))).fetchone()
            c["uso_periodos"][periodo] = n
            c["restantes"] = max(0, min(c["restantes"], teto - n))
    return dict(c, usados=usados, configurado=provedor in LOCAIS or bool(c["chave"]))


def _salvar(db, d):
    from packages.providers.modelos_http import validar_url, id_valido
    p = d["provedor"]
    _exigir(p in HTTP and d.keys() in (_CAMPOS, _CAMPOS | {"periodos"}) and type(d["url"]) is str)
    _exigir("periodos" not in d or p in APIS)
    url, chave = d["url"].rstrip("/"), d["chave"]
    _exigir(1 <= len(url) <= 500 and type(chave) is str and len(chave) <= 2048)
    validar_url(p, url)
    if p in APIS and p != "compatible-api":
        _exigir(url == URLS[p])
    modelos, saida, limite = d["modelos"], d["max_saida"], d["limite"]
    _exigir(type(modelos) is list and len(modelos) <= 64 and
            all(type(m) is str and len(m) <= 100 and id_valido(m) for m in modelos)
            and len(set(modelos)) == len(modelos))
    _exigir(type(saida) is int and 128 <= saida <= 8192 and type(limite) is int)
    if p in APIS:
        anterior = _ler(db, p)
        if not chave:
            _exigir(url == anterior["url"])
            chave = anterior["chave"]
        _exigir(chave and all(33 <= ord(c) <= 126 for c in chave) and 1 <= limite <= 10000)
    else:
        _exigir(not chave and limite == 0)
    c = dict(url=url, chave=chave, modelos=modelos, max_saida=saida, limite=limite,
             revisao=secrets.token_hex(16))
    if p in APIS:
        periodos = d.get("periodos", anterior["periodos"])
        _exigir(type(periodos) is dict and periodos.keys() <= {"dia", "semana", "mes"}
                and all(type(n) is int and 0 <= n <= 10000 for n in periodos.values()))
        c["periodos"] = periodos
    blob = protecao_local.selar(json.dumps(c).encode(), _contexto(p))
    db.execute("""INSERT INTO conexoes VALUES(?,?,0)
                  ON CONFLICT(provedor) DO UPDATE SET dados=excluded.dados""", (p, blob))


def administrar(d):
    with _banco() as db:
        if d.get("acao") == "configurar_conexao":
            _salvar(db, d)
        elif d.get("acao") == "remover_conexao":
            _exigir(d.keys() == {"acao", "provedor"} and d["provedor"] in HTTP)
            # Revogar a chave não restitui uma cota que pode ter sido consumida.
            db.execute("UPDATE conexoes SET dados=NULL WHERE provedor=?", (d["provedor"],))
        else:
            _exigir(d == {"acao": "conexoes"})
        return {p: {k: v for k, v in _ler(db, p).items() if k != "chave"} for p in HTTP}


def configuracao(provedor, *, revisao=None, reservar=False, recibo=None):
    """O débito é conservador. Nunca há estorno automático após falha ou interrupção."""
    with _banco() as db:
        agora = int(time.time())
        c = _ler(db, provedor, agora)
        _exigir(c["configurado"] and (revisao is None or revisao == c["revisao"]))
        if reservar:
            _exigir(revisao is not None)
            if provedor in APIS:
                _exigir(type(recibo) is str and len(recibo) == 64)
                # Uma queda entre o débito e o commit do catálogo preserva a mesma reserva.
                anterior = db.execute("SELECT provedor,revisao FROM reservas WHERE recibo=?", (recibo,)).fetchone()
                if anterior is None:
                    _exigir(c["restantes"] > 0)
                    db.execute("INSERT INTO reservas VALUES (?,?,?)", (recibo, provedor, revisao))
                    db.execute("INSERT INTO datas_api VALUES (?,?)", (recibo, agora))
                    db.execute("UPDATE conexoes SET usados=usados+1 WHERE provedor=?", (provedor,))
                    c = _ler(db, provedor, agora)
                else:
                    _exigir(anterior == (provedor, revisao))
                c["reservado"] = True
        return c
