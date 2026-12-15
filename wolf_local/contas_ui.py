"""Contas empresariais. A sessão decide escopo e papel, a interface nunca fornece a sonda."""
import re

from . import acesso, assinaturas, claude
from .consumo import Rota, _exigir, _nome, _numero
from .contas import Contas, _Livro, _digest, _identidade
from .despacho import Despacho

_AGENTE = {"grupo", "agente"}
_TURNO = _AGENTE | {"missao", "chave"}
_VINCULO = _AGENTE | {"versao"}
_ACOES = {
    "estado": _AGENTE,
    "verificar": _VINCULO | {"confirmar"},
    "modelos": {"provedor", "confirmar"},
    "propor": _VINCULO | {"provedor", "modelo", "conta", "capacidade", "qualidade", "dias", "confirmar"},
    "atestar": _VINCULO | {"evidencia", "confirmar"},
    "revogar": _VINCULO | {"confirmar"},
    "consumo": {"filtro"},
    "limitar": {"filtro", "periodo", "turnos", "tokens", "micros", "confirmar"},
    "enviar": _TURNO | {"versao", "dispositivo", "complexidade", "qualidade", "teto", "texto",
                        "confirmar", "sem_excedente", "mostrar"},
    "consultar": _TURNO | {"versao", "mostrar"},
    "recibo": _TURNO,
    "conciliar": _TURNO | {"versao", "provedor", "conta", "referencia", "micros", "tokens", "confirmar"},
}
_PROVEDORES = ("codex", "claude-code")


def _modelos(fila, provedor):
    with fila._conexao("operar", "conta_catalogo") as db:
        _exigir(acesso.protegido(db) and fila._sessao is not None)
        modelos = assinaturas.modelos_chatgpt() if provedor == "codex" else claude.modelos()
        validos = [m for m in modelos if type(m) is str and re.fullmatch("[a-z0-9][a-z0-9._-]{0,79}", m)]
        _exigir(validos)
        return dict(provedor=provedor, modelos=validos[:100])


def _estado(fila, contas, pedido):
    # A CLI trata vínculo inexistente como falha. Só ofereça a primeira proposta
    # quando a ausência for comprovada, sem converter falhas em uma revisão zero.
    with fila._conexao("ler", "conta_localizar") as db:
        _exigir(acesso.protegido(db) and fila._sessao is not None)
        livro = _Livro(fila, db, None)
        escopo = livro._escopo((fila.escopo[1], pedido["grupo"], pedido["agente"]))
        with livro._db() as (base, _):
            if not base.execute("SELECT 1 FROM politicas WHERE escopo=?", (escopo,)).fetchone():
                return dict(estado="livre", versao=0)
    return contas.executar(pedido)


def _recibo(fila, pedido):
    # O auditor não abre a resposta e pode conferir um turno mesmo após revogação.
    with fila._conexao("auditar", "conta_recibo") as db:
        _exigir(acesso.protegido(db) and fila._sessao and fila._sessao.papel == "auditor")
        livro = _Livro(fila, db, None)
        escopo = (fila.escopo[1], pedido["grupo"], pedido["agente"])
        return livro.consultar(escopo, pedido["missao"], pedido["chave"])


def _verificar(fila, pedido, contas):
    with fila._conexao("operar", "conta_verificar") as indice:
        _exigir(acesso.protegido(indice) and fila._sessao is not None)
        livro = _Livro(fila, indice, contas.verificar)
        chave = livro._escopo((fila.escopo[1], pedido["grupo"], pedido["agente"]))

        def vinculo():
            with livro._db() as (db, agora):
                _exigir(db.execute("PRAGMA user_version").fetchone()[0] == 2)
                p = db.execute("SELECT * FROM politicas WHERE escopo=? AND validade>?", (chave, agora)).fetchone()
                v = db.execute("SELECT * FROM vinculos WHERE escopo=?", (chave,)).fetchone()
                _exigir(v and p and p["revisao"] == pedido["versao"])
                rota = livro._titular(v, p)
                _exigir(rota["modalidade"] == "assinatura" and rota["provedor"] in _PROVEDORES)
                return rota, v["identidade"]

        rota, identidade = vinculo()
        if rota["provedor"] == "codex":
            email, modelos, saldos = assinaturas.modelos_chatgpt(medir=True)
            _exigir(_identidade(fila.escopo, rota, email) == identidade and rota["modelo"] in modelos)
        else:
            prova = contas.verificar(rota)
            _exigir(prova["identidade"] == identidade and prova["disponivel"] and prova["modalidade_validada"])
            saldos = None
        _exigir((rota, identidade) == vinculo())
        return dict(verificada=True, percentuais_livres=saldos, instante=int(fila.relogio()))


def executar(fila, pedido):
    _exigir(type(pedido) is dict and type(pedido.get("acao")) is str)
    op = pedido["acao"]
    _exigir(op in _ACOES and pedido.keys() == _ACOES[op] | {"acao"})
    p = dict(pedido)
    if "confirmar" in p:
        _exigir(p["confirmar"] is True)
        if op != "conciliar":
            del p["confirmar"]
    if "versao" in p:
        _numero(p["versao"], 0 if op == "propor" else 1)
    for k in _TURNO.intersection(p):
        _nome(p[k])
    if "provedor" in p:
        _exigir(p["provedor"] in _PROVEDORES)
    if "conta" in p:
        _exigir(type(p["conta"]) is str and re.fullmatch("ref-[0-9a-f]{16}", p["conta"]))
    if op == "modelos":
        return _modelos(fila, p["provedor"])
    if op == "recibo":
        return _recibo(fila, p)
    if op in ("enviar", "consultar"):
        mostrar = p.pop("mostrar")
        _exigir(type(mostrar) is bool)
        if op == "enviar":
            p.update(dados="publicos", autorizar=True)
        resultado = Despacho(fila).executar(p)
        if not mostrar:
            resultado.pop("texto", None)
        return resultado
    contas = Contas.assinaturas(fila)
    if op == "verificar":
        return _verificar(fila, p, contas)
    if op == "estado":
        return _estado(fila, contas, p)
    if op == "propor":
        rota = Rota(p.pop("provedor"), p.pop("modelo"), p.pop("conta"), "assinatura",
                    p.pop("capacidade"), p.pop("qualidade"), "publicos")
        validade = int(fila.relogio()) + _numero(p.pop("dias"), 1, 31) * 86400
        p.update(rota=vars(rota), validade=validade, consultar_cliente=True)
    elif op == "atestar":
        _digest(p["evidencia"])
        p["consultar_cliente"] = True
    elif op in ("consumo", "limitar"):
        # A CLI administrativa pode filtrar outros projetos. Aqui o gestor entra
        # no próprio projeto para operar e usa o administrativo só para o total.
        filtro = p["filtro"]
        _exigir(type(filtro) is dict and filtro.keys() <= {"grupo", "agente", "missao", "dispositivo"})
        _exigir(fila.escopo[1] != "administracao" or not filtro)
    return contas.executar(p)
