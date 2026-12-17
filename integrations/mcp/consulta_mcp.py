"""Duas ferramentas locais para uma revisão sintética escolhida pelo operador."""

from collections import Counter
import re
import sqlite3
import time

from packages.core import VERSAO
from packages.security import acesso
from packages.orchestration import coleta
from integrations.mcp import mcp


STATUS = "wolf_mission_status"
ITEM = "wolf_confirmed_item"
PADRAO = "^i(0[1-9]|10)$"
ESTADOS = ("autorizacao", "pronta", "pausada", "espera", "revisao", "incerta", "coletada",
           "delegada", "conferida", "aprovacao", "concluida")
CONTADORES = ("total", "confirmados", "reservas", "leituras", "pendentes", "incertas", "limite")


def _ferramenta(nome, descricao, **campos):
    return dict(name=nome, description=descricao,
                inputSchema=dict(type="object", properties=campos, required=list(campos), additionalProperties=False),
                annotations=dict(readOnlyHint=True, destructiveHint=False, openWorldHint=False))


FERRAMENTAS = [
    _ferramenta(STATUS, "Consulta o estado e os totais de coleta do exemplo selecionado."),
    _ferramenta(ITEM, "Consulta um resultado confirmado. A qualidade diferencia ausência, zero e falha.",
                item=dict(type="string", pattern=PADRAO)),
]


def _projetar(missao, agora, pedido, item):
    s, c = coleta.conferir_estado(missao, agora)
    if (s["pedido"] != pedido or s["estado"] not in ESTADOS or type(s["prazo"]) is not int
            or s["prazo"] != missao.plano.prazo or agora >= s["prazo"]
            or s["proximo"] is not None and (type(s["proximo"]) is not int or not 0 <= s["proximo"] < 2**63)):
        raise PermissionError
    valores = dict(missao.job.items)
    totais = Counter()
    confirmado = None
    for r in s["resultados"]:
        chave, qualidade, valor = r["item"], r["quality"], r["value"]
        esperado = valores[chave]
        if qualidade == "failed":
            if valor is not None or not missao.job.fault or chave != missao.job.fault.item:
                raise PermissionError
        elif (qualidade != ("missing" if esperado is None else "known")
              or type(valor) is not type(esperado) or valor != esperado):
            raise PermissionError
        totais[qualidade] += 1
        if chave == item:
            confirmado = dict(item=chave, quality=qualidade, value=valor)
    if item is not None:
        if confirmado is None:
            raise PermissionError
        return confirmado
    return dict(estado=s["estado"], proximo=c["proximo"], known=totais["known"], missing=totais["missing"],
                failed=totais["failed"], **{campo: c[campo] for campo in CONTADORES})


def _consultar(fila, codigo, pedido, item=None):
    with fila._banco() as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        if acesso.protegido(db):
            raise PermissionError
        agora = int(fila.relogio())
        if agora < db.execute("SELECT instante FROM projeto").fetchone()[0]:
            raise PermissionError
        missao, _ = fila._abrir(db, codigo, consulta_exemplo=True)
        return _projetar(missao, agora, pedido, item)


def executar(fila, codigo, pedido, *, entrada=None, saida=None):
    """A fila pode mudar entre mensagens. Nenhuma trava fica aberta esperando pelo cliente."""
    if not isinstance(pedido, str) or not re.fullmatch("[0-9a-f]{64}", pedido):
        raise PermissionError
    ate = time.monotonic() + 300
    _consultar(fila, codigo, pedido)

    def chamar(nome, argumentos):
        item = argumentos.get("item")
        if nome == ITEM:
            if argumentos.keys() != {"item"} or type(item) is not str or not re.fullmatch(PADRAO, item):
                raise mcp.ErroFerramenta({"erro": "argumentos"})
        elif nome != STATUS or argumentos:
            raise mcp.ErroFerramenta({"erro": "argumentos"})
        if time.monotonic() >= ate:
            raise PermissionError
        try:
            resultado = _consultar(fila, codigo, pedido, item)
        except (ValueError, RuntimeError, OSError, sqlite3.Error, KeyError, IndexError, TypeError, OverflowError):
            raise PermissionError from None
        if time.monotonic() >= ate:
            raise PermissionError
        return resultado

    mcp.servir(FERRAMENTAS, chamar, versao=VERSAO, entrada=entrada, saida=saida)
