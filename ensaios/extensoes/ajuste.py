"""Aprovação e recibo atômico sobre uma cópia de estoque exclusivamente sintética."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import time


def _hash(*valores):
    return sha256(json.dumps(valores, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _exigir(ok):
    if not ok:
        raise ValueError("Ajuste vencido, alterado ou indisponível.")


def simular(pasta, projeto, lote, linhas, pedido, *, agora=None):
    """O catálogo e os saldos vêm da extensão. O navegador envia apenas o identificador da proposta."""
    _exigir(projeto in ("alpha", "beta"))
    acao = pedido.get("acao")
    _exigir(acao in ("estado", "autorizar", "aplicar", "revogar"))
    if acao != "estado":
        _exigir(pedido.keys() == {"acao", "projeto", "chave"} and pedido["projeto"] == projeto
                and type(pedido["chave"]) is str and len(pedido["chave"]) == 64)
    arquivo = Path(pasta) / "ajustes.sqlite"
    for sufixo in ("", "-wal", "-shm", "-journal"):
        alvo = arquivo.with_name(arquivo.name + sufixo)
        _exigir(not alvo.is_symlink() and (not alvo.exists() or alvo.is_file() and alvo.stat().st_nlink == 1))
    with closing(sqlite3.connect(arquivo)) as db, db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("BEGIN IMMEDIATE")
        t = int(time.time()) if agora is None else agora
        db.execute("""CREATE TABLE IF NOT EXISTS ajustes(
            alvo TEXT PRIMARY KEY, operacao TEXT NOT NULL, revisao INTEGER NOT NULL,
            validade INTEGER NOT NULL, recibo TEXT, saldo INTEGER, instante INTEGER) STRICT""")
        encontrou = False
        for item in linhas:
            if item["qualidade"] != "known" or not item["diferenca"]:
                continue
            alvo = _hash(projeto, lote, item["sku"], item["variante"])
            operacao = _hash("simulador-v1", "definir-saldo", alvo, item["canal"], item["mestre"])
            db.execute("INSERT OR IGNORE INTO ajustes VALUES(?,?,0,0,NULL,NULL,NULL)", (alvo, operacao))
            anterior, revisao, validade, recibo, saldo, instante = db.execute(
                "SELECT operacao,revisao,validade,recibo,saldo,instante FROM ajustes WHERE alvo=?", (alvo,)
            ).fetchone()
            if anterior != operacao:
                _exigir(recibo is None)
                revisao, validade = revisao + 1, 0
            if recibo:
                _exigir(saldo == item["mestre"] and recibo == _hash(operacao, revisao, validade, saldo, instante))
            chave = _hash(operacao, revisao, validade)
            if acao != "estado" and pedido["chave"] == chave:
                _exigir(not encontrou and recibo is None)
                encontrou = True
                if acao == "autorizar":
                    _exigir(t >= validade)
                    revisao, validade = revisao + 1, t + 300
                else:
                    _exigir(validade - 300 <= t < validade)
                    if acao == "revogar":
                        revisao, validade = revisao + 1, 0
                    else:
                        saldo, instante = item["mestre"], t
                        recibo = _hash(operacao, revisao, validade, saldo, instante)
            db.execute("UPDATE ajustes SET operacao=?,revisao=?,validade=?,recibo=?,saldo=?,instante=? WHERE alvo=?",
                       (operacao, revisao, validade, recibo, saldo, instante, alvo))
            item["ajuste"] = dict(chave=_hash(operacao, revisao, validade), validade=validade,
                                  autorizado=validade - 300 <= t < validade and not recibo,
                                  recibo=recibo, saldo=saldo, instante=instante)
        _exigir(acao == "estado" or encontrou)
