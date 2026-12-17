"""Subconjunto local de MCP por stdio. Um pedido completo por linha, execução serial."""

import json
import math
import re
import sys


PROTOCOLO = "2026-07-28"
MAX_LINHA = 16 * 1024
PREFIXO = "io.modelcontextprotocol/"
_ERROS = {-32700: "Parse error", -32600: "Invalid request", -32601: "Method not found",
          -32602: "Invalid params", -32603: "Internal error", -32022: "Unsupported protocol version"}


class ErroFerramenta(Exception):
    """Somente dados públicos definidos pelo adaptador, nunca texto recebido."""

    def __init__(self, dados):
        super().__init__()
        self.dados = dados


def _objeto(pares):
    dados = dict(pares)
    if len(dados) != len(pares):
        raise ValueError("Chave repetida.")
    return dados


def _validar(valor, nivel=0):
    if nivel > 32 or (type(valor) is float and not math.isfinite(valor)):
        raise ValueError("Valor inválido.")
    if isinstance(valor, str):
        valor.encode("utf8")
    elif isinstance(valor, dict):
        for chave, campo in valor.items():
            _validar(chave, nivel + 1)
            _validar(campo, nivel + 1)
    elif isinstance(valor, list):
        for campo in valor:
            _validar(campo, nivel + 1)


def ler(raw):
    if len(raw) > MAX_LINHA:
        raise ValueError("Mensagem muito grande.")
    try:
        obj = json.loads(raw.decode("utf8"), object_pairs_hook=_objeto)
        _validar(obj)
        return obj
    except (ValueError, OverflowError, RecursionError):
        raise ValueError("JSON inválido.") from None


def codificar(obj):
    return json.dumps(obj, allow_nan=False, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("ascii")


def _erro(ident, codigo, dados=None):
    e = {"code": codigo, "message": _ERROS[codigo]}
    if dados is not None:
        e["data"] = dados
    return {"jsonrpc": "2.0", "id": ident, "error": e}


def responder(pedido, ferramentas, chamar, *, nome="wolf", versao="0.17.0"):
    if (not isinstance(pedido, dict) or pedido.get("jsonrpc") != "2.0"
            or not isinstance(pedido.get("method"), str)):
        return _erro(None, -32600)
    if "id" not in pedido:
        return None  # Jamais invocar uma ferramenta por notificação.
    ident = pedido["id"]
    if not ((type(ident) is int and abs(ident) < 2**53)
            or (type(ident) is str and len(ident) <= 128)):
        return _erro(None, -32600)
    if pedido.keys() - {"id", "method", "params", "jsonrpc"}:
        return _erro(ident, -32600)
    metodo = pedido["method"]
    if metodo not in ("server/discover", "tools/list", "tools/call"):
        return _erro(ident, -32601)
    params = pedido.get("params")
    meta = params.get("_meta") if isinstance(params, dict) else None
    if not isinstance(meta, dict) or not isinstance(meta.get(PREFIXO + "clientCapabilities"), dict):
        return _erro(ident, -32602)
    protocolo = meta.get(PREFIXO + "protocolVersion")
    if type(protocolo) is not str or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", protocolo):
        return _erro(ident, -32602)
    if protocolo != PROTOCOLO:
        return _erro(ident, -32022, {"requested": protocolo, "supported": [PROTOCOLO]})
    info = meta.get(PREFIXO + "clientInfo", {"name": "", "version": ""})
    if not isinstance(info, dict) or not all(type(info.get(k)) is str for k in ("name", "version")):
        return _erro(ident, -32602)

    resultado = {"resultType": "complete", "_meta": {PREFIXO + "serverInfo": {"name": nome, "version": versao}}}
    if metodo != "tools/call":
        if params.keys() != {"_meta"}:
            return _erro(ident, -32602)
        resultado.update(ttlMs=0, cacheScope="private")
        if metodo == "server/discover":
            resultado.update(supportedVersions=[PROTOCOLO], capabilities={"tools": {}})
        else:
            resultado.update(tools=ferramentas)
    else:
        ferramenta = params.get("name")
        argumentos = params.get("arguments", {})
        if (params.keys() - {"_meta", "name", "arguments"} or not isinstance(argumentos, dict)
                or not any(ferramenta == f["name"] for f in ferramentas)):
            return _erro(ident, -32602)
        falha = True
        try:
            dados = chamar(ferramenta, argumentos)
            falha = False
        except ErroFerramenta as erro:
            dados = erro.dados
        except PermissionError:
            dados = {"erro": "indisponivel"}
        except ValueError:
            return _erro(ident, -32602)
        if not isinstance(dados, dict):
            return _erro(ident, -32603)
        resultado.update(content=[{"type": "text", "text": codificar(dados).decode("ascii")}],
                         structuredContent=dados, isError=falha)
    return {"jsonrpc": "2.0", "id": ident, "result": resultado}


def servir(ferramentas, chamar, *, nome="wolf", versao="0.17.0", entrada=None, saida=None, limite=128):
    entrada = sys.stdin.buffer if entrada is None else entrada
    saida = sys.stdout.buffer if saida is None else saida
    for _ in range(limite):
        raw = entrada.readline(MAX_LINHA + 1)
        if not raw:
            return
        fechar = len(raw) > MAX_LINHA or not raw.endswith(b"\n")
        try:
            pedido = ler(raw) if not fechar else None
        except ValueError:
            envio = codificar(_erro(None, -32700))
        else:
            try:
                resposta = _erro(None, -32700) if fechar else responder(
                    pedido, ferramentas, chamar, nome=nome, versao=versao)
                if resposta is None:
                    continue
                envio = codificar(resposta)
                if len(envio) >= MAX_LINHA:
                    envio = codificar(_erro(resposta["id"], -32603))
            except Exception:
                # Falhar fechado, sem repassar detalhes da exceção ou tentar novamente.
                envio = codificar(_erro(None, -32603))
                fechar = True
        saida.write(envio + b"\n")
        saida.flush()
        if fechar:
            return
