"""Provas sintéticas por projeto. Nenhum caminho ou identidade vem do navegador."""
from base64 import b64decode, b64encode
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import re
from secrets import token_hex
import sqlite3
from tempfile import TemporaryDirectory
import time

from packages.security import acesso, cifra
from packages.core.caminhos import caminho_local
from packages.memory import recuperacao as rec
from packages.core.identidade import chave_registro


_MAX = 6 * 1024 * 1024
_CAMPOS = {
    "estado": set(),
    "preparar": {"versao"},
    "retomar": {"versao"},
    "exportar": {"versao", "senha", "confirmacao"},
    "baixar": {"versao"},
    "restaurar": {"versao", "senha", "sha256", "pacote"},
}


def _exigir(ok):
    if not ok:
        raise ValueError("Confira a fase, a estação, o perfil, o prazo e a integridade da prova.")


def _exportar(escopo, senha):
    # Apenas os dois arquivos cifrados da CLI entram no envelope do projeto.
    with TemporaryDirectory(prefix="wolf-prova-") as tmp:
        pasta = Path(tmp) / "treino"
        dados = rec.exportar(pasta, senha)
        troca = pasta / "transferencia"
        prova = rec._ler(troca / "prova.bin")
        arquivo = caminho_local(troca / "amostra.wolf15")
        _exigir(sha256(prova).hexdigest() == dados["sha256"] and arquivo.stat().st_size <= _MAX)
        claro = b"WOLFREC1" + bytes.fromhex(escopo) + len(prova).to_bytes(4) + prova + arquivo.read_bytes()
        pacote = cifra.cifrar(claro, senha)
        _exigir(len(pacote) <= _MAX)
        return dict(dados, sha256=sha256(pacote).hexdigest()), pacote


def _restaurar(escopo, senha, soma, texto):
    _exigir(type(texto) is str and 0 < len(texto) <= 4 * _MAX // 3)
    pacote = b64decode(texto, validate=True)
    _exigir(sha256(pacote).hexdigest() == soma)
    claro = cifra.decifrar(pacote, senha)
    _exigir(claro.startswith(b"WOLFREC1" + bytes.fromhex(escopo)))
    n = int.from_bytes(claro[40:44])
    _exigir(0 < n <= 16384 and 44+n < len(claro))
    with TemporaryDirectory(prefix="wolf-prova-") as tmp:
        pasta = Path(tmp)
        digest = rec._gravar(pasta / "prova.bin", claro[44:44+n])
        rec._gravar(pasta / "amostra.wolf15", claro[44+n:])
        return rec.restaurar(pasta, pasta / "destino", senha, digest)


def _estado(db, escopo, agora):
    db.execute("PRAGMA trusted_schema=OFF")
    db.execute("PRAGMA secure_delete=ON")
    db.execute("PRAGMA synchronous=FULL")
    db.execute("BEGIN IMMEDIATE")
    db.execute("""CREATE TABLE IF NOT EXISTS provas(
                  versao INTEGER PRIMARY KEY, escopo TEXT, instante INTEGER,
                  estado TEXT, restaurada TEXT UNIQUE) STRICT""")
    db.execute("""CREATE TABLE IF NOT EXISTS envio(
                  id INTEGER PRIMARY KEY CHECK(id=1), validade INTEGER, pacote BLOB) STRICT""")
    linha = db.execute("SELECT * FROM provas ORDER BY versao DESC LIMIT 1").fetchone()
    if not linha:
        return dict(versao=0, reinicio=None, exportacao=None, restauracao=None)
    _exigir(linha[1] == escopo and linha[2] <= agora)
    estado = json.loads(linha[3])
    _exigir(estado["versao"] == linha[0])
    if estado["reinicio"] and estado["reinicio"]["estado"] == "aguarda_reinicio":
        if estado["reinicio"]["validade"] <= agora:
            estado["reinicio"]["estado"] = "expirada"
    if estado["exportacao"] and estado["exportacao"]["validade"] <= agora:
        db.execute("DELETE FROM envio")
        estado["exportacao"]["estado"] = "expirada"
    return estado


def executar(fila, pedido):
    _exigir(type(pedido) is dict and type(pedido.get("acao")) is str)
    acao = pedido["acao"]
    _exigir(acao in _CAMPOS)
    campos = _CAMPOS[acao] | {"acao"}
    _exigir(pedido.keys() == campos or acao == "preparar" and pedido.keys() == campos | {"dias"})
    permis = "ler" if acao == "estado" else "copiar"
    escopo = chave_registro(fila.escopo)
    with fila._conexao(permis, "recuperacao_" + acao) as indice:
        if not acesso.protegido(indice) or fila._sessao is None:
            raise PermissionError("Projeto protegido necessário.")
        pasta = caminho_local(fila.pasta.parent / ("rec-" + escopo[:32]))
        pasta.mkdir(exist_ok=True, mode=0o700)
        arquivo = pasta / "provas.sqlite"
        for sufixo in ("", "-journal", "-wal", "-shm"):
            p = caminho_local(arquivo.with_name(arquivo.name + sufixo))
            _exigir(not p.exists() or p.is_file())
        with closing(sqlite3.connect(arquivo)) as db, db:
            agora = int(time.time())
            e = _estado(db, escopo, agora)
            extra = {}
            if acao != "estado":
                _exigir(type(pedido["versao"]) is int and pedido["versao"] == e["versao"])
            if "senha" in pedido:
                senha = pedido["senha"]
                _exigir(type(senha) is str and 15 <= len(senha) <= len(senha.encode()) <= 256)
            soma = None
            if acao == "preparar":
                _exigir(not e["reinicio"] or e["reinicio"]["estado"] != "aguarda_reinicio")
                e["pasta"] = token_hex(8)
                e["reinicio"] = rec.preparar(pasta / e["pasta"], dias=pedido.get("dias", 1))
            elif acao == "retomar":
                _exigir(e["reinicio"] and e["reinicio"]["estado"] == "aguarda_reinicio")
                _exigir(re.fullmatch("[0-9a-f]{16}", e["pasta"]))
                e["reinicio"] = rec.retomar(pasta / e["pasta"])
            elif acao == "exportar":
                _exigir(senha == pedido["confirmacao"])
                _exigir(not e["exportacao"] or e["exportacao"]["estado"] == "expirada")
                e["exportacao"], pacote = _exportar(escopo, senha)
                db.execute("INSERT INTO envio VALUES(1,?,?)", (e["exportacao"]["validade"], pacote))
            elif acao == "baixar":
                r = db.execute("SELECT pacote FROM envio WHERE validade>?", (agora,)).fetchone()
                _exigir(r and 0 < len(r[0]) <= _MAX and sha256(r[0]).hexdigest() == e["exportacao"]["sha256"])
                extra["pacote"] = b64encode(r[0]).decode("ascii")
            elif acao == "restaurar":
                soma = pedido["sha256"]
                _exigir(type(soma) is str and re.fullmatch("[0-9a-fA-F]{64}", soma))
                soma = soma.lower()
                _exigir(not db.execute("SELECT 1 FROM provas WHERE restaurada=?", (soma,)).fetchone())
                e["restauracao"] = _restaurar(escopo, senha, soma, pedido["pacote"])
            if acao not in ("estado", "baixar"):
                e["versao"] += 1
                db.execute("INSERT INTO provas VALUES(?,?,?,?,?)",
                           (e["versao"], escopo, agora, json.dumps(e), soma))
            if e["reinicio"] and e["reinicio"]["estado"] == "aguarda_reinicio":
                _exigir(re.fullmatch("[0-9a-f]{16}", e["pasta"]))
                try:
                    marco = rec.situacao(pasta / e["pasta"])
                    _exigir(all(marco[k] == e["reinicio"][k] for k in ("verificar_apos", "validade")))
                    e["reinicio"]["janela"] = marco["estado"]
                except (ValueError, KeyError, TypeError, OSError):
                    e["reinicio"]["janela"] = "indisponivel"
            e.pop("pasta", None)
            return dict(e, sintetico=True, **extra)
