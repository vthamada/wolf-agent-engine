"""Cliente ACP restrito a uma sessão nova e um turno sintético do Hermes."""

from hashlib import sha256
import json
from os import fspath
from pathlib import PurePosixPath
import re
from secrets import token_hex

from extensions.local.analistas import analisar
from packages.core import VERSAO


_LINHA = 2 * 1024 * 1024
_TOTAL = 4 * _LINHA
_MENSAGENS = 128
_PEDIDO = 65536
_UUID = re.compile(r"[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}")


class RespostasOmitidas(ValueError):
    """O resultado confere com o pedido exceto pela lista vazia de respostas."""


class TurnoIncompleto(ValueError):
    """O fluxo fechou no meio do turno, após o texto e antes do encerramento."""


def _exigir(condicao):
    if not condicao:
        raise ValueError()


def _objeto(pares):
    resultado = dict(pares)
    _exigir(len(resultado) == len(pares))
    return resultado


def _json(dados):
    return json.dumps(dados, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def _ler(texto):
    dados = json.loads(texto, object_pairs_hook=_objeto)
    _exigir(type(dados) is dict)
    _json(dados)  # Recusa NaN, Infinity e estouro numérico inclusive em metadados.
    return dados


def _resposta(mensagem, numero):
    _exigir(mensagem.keys() == {"jsonrpc", "id", "result"})
    _exigir(type(mensagem["id"]) is int and mensagem["id"] == numero)
    resultado = mensagem["result"]
    _exigir(type(resultado) is dict)
    return resultado


def _metadados(evento):
    # O servidor do ensaio desabilita até o anúncio de comandos.
    tipo = evento["sessionUpdate"]
    if tipo == "usage_update":
        _exigir(evento.keys() <= {"sessionUpdate", "size", "used"})
        _exigir(all(type(evento[k]) is int and evento[k] >= 0 for k in ("size", "used")))
    else:
        _exigir(tipo == "session_info_update")
        _exigir(evento.keys() <= {"sessionUpdate", "title", "updatedAt", "_meta"})
        _exigir(type(evento["updatedAt"]) is str and type(evento.get("title", "")) is str)


def _turno(receber, sessao, cancelar, metricas):
    partes = []
    mensagem_id = None
    tamanho = 0
    while True:
        mensagem = receber(apos_texto=bool(partes))
        if "method" not in mensagem:
            fim = _resposta(mensagem, 3)
            _exigir(fim.keys() <= {"stopReason", "usage"})
            _exigir(fim["stopReason"] == ("cancelled" if cancelar else "end_turn"))
            if "usage" in fim:
                uso = fim["usage"]
                _exigir(type(uso) is dict and {"inputTokens", "outputTokens", "totalTokens"} <= uso.keys() <= {
                    "inputTokens", "outputTokens", "totalTokens", "thoughtTokens", "cachedReadTokens"
                })
                _exigir(all(type(n) is int and n >= 0 for n in uso.values()))
            return None if cancelar else _ler("".join(partes))

        _exigir(mensagem.keys() == {"jsonrpc", "method", "params"})
        _exigir(mensagem["method"] == "session/update")
        parametros = mensagem["params"]
        _exigir(parametros.keys() == {"sessionId", "update"} and parametros["sessionId"] == sessao)
        evento = parametros["update"]
        if evento["sessionUpdate"] != "agent_message_chunk":
            _metadados(evento)
            metricas["metadados"] += 1
            continue

        _exigir(evento.keys() <= {"sessionUpdate", "content", "messageId"})
        atual = evento.get("messageId")
        if "messageId" in evento:
            _exigir(_UUID.fullmatch(atual))
        if partes:
            _exigir(atual == mensagem_id)
        mensagem_id = atual
        bloco = evento["content"]
        _exigir(bloco.keys() == {"type", "text"} and bloco["type"] == "text")
        texto = bloco["text"]
        _exigir(type(texto) is str and texto)
        tamanho += len(texto.encode("utf-8"))
        _exigir(tamanho <= _LINHA)
        partes.append(texto)
        metricas["fragmentos"] += 1


def executar(entrada, saida, cwd, etapa, modelo, linhas, *, consulta=None, cancelar=False):
    """O chamador controla isolamento, prazo global, encerramento e saída excedente."""
    metricas = dict(enviadas=0, recebidas=0, fragmentos=0, metadados=0, bytes_enviados=0, bytes_recebidos=0)

    def enviar(numero, metodo, **parametros):
        mensagem = dict(jsonrpc="2.0", method=metodo, params=parametros)
        if numero is not None:
            mensagem["id"] = numero
        linha = _json(mensagem).encode("ascii") + b"\n"
        _exigir(len(linha) <= _LINHA and saida.write(linha) == len(linha))
        saida.flush()
        metricas["enviadas"] += 1
        metricas["bytes_enviados"] += len(linha)

    def receber(*, apos_texto=False):
        _exigir(metricas["recebidas"] < _MENSAGENS)
        linha = entrada.readline(_LINHA + 1)
        if apos_texto and linha == b"":
            raise TurnoIncompleto("Fluxo interrompido antes da confirmação.")
        _exigir(len(linha) <= _LINHA and linha.endswith(b"\n") and b"\r" not in linha)
        metricas["recebidas"] += 1
        metricas["bytes_recebidos"] += len(linha)
        _exigir(metricas["bytes_recebidos"] <= _TOTAL)
        mensagem = _ler(linha.decode("utf-8"))
        _exigir(mensagem["jsonrpc"] == "2.0")
        return mensagem

    try:
        pasta = fspath(cwd)
        caminho = PurePosixPath(pasta)
        _exigir(caminho.is_absolute() and ".." not in caminho.parts and "\0" not in pasta)
        _exigir(type(cancelar) is bool)
        esperado = analisar(etapa, modelo, linhas, consulta=consulta)
        pedido = _json(dict(versao=2, pedido=token_hex(16), etapa=etapa, modelo=modelo,
                            linhas=linhas, consulta=consulta))
        _exigir(len(pedido) < _PEDIDO)
        resumo = sha256(pedido.encode("utf-8")).hexdigest()

        enviar(1, "initialize", protocolVersion=1, clientCapabilities={},
               clientInfo=dict(name="wolf-local", version=VERSAO))
        inicio = _resposta(receber(), 1)
        _exigir(inicio.keys() <= {"protocolVersion", "agentInfo", "agentCapabilities", "authMethods"})
        _exigir(type(inicio["protocolVersion"]) is int and inicio["protocolVersion"] == 1)
        _exigir(inicio["agentInfo"]["name"] == "hermes-agent")
        versao = inicio["agentInfo"]["version"]
        _exigir(type(versao) is str and 0 < len(versao) <= 64)
        _exigir(type(inicio["agentCapabilities"]) is dict)
        metodos = inicio.get("authMethods", [])
        _exigir(type(metodos) is list and len(metodos) <= 1)
        if metodos:
            _exigir(metodos[0]["id"] == "hermes-setup" and metodos[0]["type"] == "terminal")
            _exigir(metodos[0].get("args", ["--setup"]) == ["--setup"])

        enviar(2, "session/new", cwd=pasta, mcpServers=[])
        nova = _resposta(receber(), 2)
        _exigir(nova.keys() <= {"sessionId", "models", "modes", "_meta"})
        sessao = nova["sessionId"]
        _exigir(_UUID.fullmatch(sessao))
        modelos = nova["models"]
        ativo = modelos["currentModelId"]
        _exigir(ativo in ("synthetic", "custom:synthetic"))
        if "availableModels" in modelos:
            opcoes = modelos["availableModels"]
            _exigir(type(opcoes) is list and len(opcoes) == 1 and opcoes[0]["modelId"] == ativo)

        enviar(3, "session/prompt", sessionId=sessao, prompt=[dict(type="text", text=pedido)])
        if cancelar:
            enviar(None, "session/cancel", sessionId=sessao)
        recebido = _turno(receber, sessao, cancelar, metricas)
        if cancelar:
            return None, metricas
        if (etapa == "variacao" and consulta and esperado["respostas"]
                and _json(recebido) == _json(dict(resumo=resumo, resultado=dict(esperado, respostas=[])))):
            raise RespostasOmitidas("Faltam respostas solicitadas.")
        _exigir(_json(recebido) == _json(dict(resumo=resumo, resultado=esperado)))
        return recebido["resultado"], metricas
    except (RespostasOmitidas, TurnoIncompleto):
        raise
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError, OSError, OverflowError):
        raise ValueError("Turno sintético do Hermes não confirmado.") from None
