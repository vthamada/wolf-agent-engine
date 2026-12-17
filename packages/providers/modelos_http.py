"""Clientes de texto do WOLF. Uma única geração por chamada já reservada."""

from contextlib import closing
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from ipaddress import ip_address
import json
import re
import socket
import ssl
from threading import Event, Thread
from time import monotonic
from urllib.parse import urlsplit

from packages.providers.assinaturas import _ESQUEMA, _unicos
from packages.providers.config_modelos import LOCAIS as _LOCAIS, URLS


_FALHA = "Não foi possível confirmar o resultado do provedor."
_ERROS = (HTTPException, OSError, AttributeError, IndexError, KeyError, RecursionError,
          TypeError, ValueError, OverflowError)
_LIMITE = 4 * 1024 * 1024
_FORMATO = ("Responda somente com um objeto JSON contendo texto (string com a resposta) "
            "e proximo (inteiro, 0 ao encerrar). Não use ferramentas.\n")


def _exigir(ok):
    if not ok:
        raise ValueError(_FALHA)


def id_valido(modelo):
    return (type(modelo) is str
            and bool(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_./:@+-]{0,99}", modelo))
            and ".." not in modelo and "//" not in modelo)


def validar_url(provedor, url):
    """Confere a URL base sem tocar na rede. A conexão valida também o DNS."""
    _exigir(type(url) is str and len(url) <= 512)
    if provedor in ("openai-api", "anthropic-api", "gemini-api"):
        _exigir(url == URLS[provedor])
    elif provedor in _LOCAIS:
        sufixo = "" if provedor == "ollama" else "/v1"
        _exigir(re.fullmatch(r"http://127\.0\.0\.1:[1-9][0-9]{0,4}" + sufixo, url))
        _exigir(1 <= urlsplit(url).port <= 65535)
    else:
        # Destino corporativo compatível. Sem usuário, IP literal, query ou fragmento.
        _exigir(provedor == "compatible-api" and re.fullmatch(
            r"https://(?:[A-Za-z0-9][A-Za-z0-9-]{0,62}\.)+[a-zA-Z]{2,63}"
            r"(?::[1-9][0-9]{0,4})?(?:/[a-zA-Z0-9_.-]+)*", url))
        base = urlsplit(url)
        _exigir(base.port is None or 1 <= base.port <= 65535)
        _exigir(not set(base.path.split("/")).intersection((".", "..")))
        _exigir(not base.hostname.endswith((".localhost", ".local", ".internal")))


class _Publica(HTTPSConnection):
    def connect(self):
        # Conectar ao IP efetivamente verificado. O nome original continua no TLS e no Host.
        enderecos = socket.getaddrinfo(self.host, self.port, type=socket.SOCK_STREAM)
        for *_, destino in enderecos:
            ip = ip_address(destino[0])
            _exigir(ip.is_global and not ip.is_multicast and not ip.is_reserved
                    and not getattr(ip, "ipv4_mapped", None))
        for familia, tipo, protocolo, _, destino in enderecos:
            bruto = socket.socket(familia, tipo, protocolo)
            bruto.settimeout(self.timeout)
            try:
                bruto.connect(destino)
            except OSError:
                bruto.close()
                continue
            with bruto:
                self.sock = ssl.create_default_context().wrap_socket(bruto, server_hostname=self.host)
            return
        raise OSError


def _trocar(provedor, cfg, rota, dados=None, cancelar=None):
    """Não usa proxies, redirecionamento, descompressão ou repetição automática."""
    validar_url(provedor, cfg["url"])
    base = urlsplit(cfg["url"])
    cabecalhos = {"Accept": "application/json", "Connection": "close"}
    chave = cfg["chave"]
    _exigir(type(chave) is str and (not chave if provedor in _LOCAIS else chave))
    if chave:
        _exigir(re.fullmatch(r"[!-~]{1,4096}", chave))
        if provedor == "anthropic-api":
            cabecalhos.update({"x-api-key": chave, "anthropic-version": "2023-06-01"})
        elif provedor == "gemini-api":
            cabecalhos["x-goog-api-key"] = chave
        else:
            cabecalhos["Authorization"] = "Bearer " + chave
    corpo = None
    if dados is not None:
        corpo = json.dumps(dados, ensure_ascii=False, allow_nan=False).encode()
        _exigir(len(corpo) <= _LIMITE)
        cabecalhos["Content-Type"] = "application/json"

    # O prazo total cobre também DNS e servidores que pingam bytes indefinidamente.
    geracao = 420 if provedor in _LOCAIS else 180
    prazo = monotonic() + (geracao if cancelar is not None else 12)
    finalizado, parar = Event(), Event()
    saida = []
    cliente = HTTPConnection if provedor in _LOCAIS else _Publica
    conexao = cliente(base.hostname, base.port, timeout=8)

    def interrompido():
        return parar.is_set() or monotonic() >= prazo or (cancelar is not None and cancelar.is_set())

    def requisitar():
        try:
            with closing(conexao):
                conexao.connect()
                _exigir(not interrompido())
                conexao.sock.settimeout(prazo - monotonic())
                conexao.request("POST" if corpo else "GET", base.path + rota, corpo, cabecalhos)
                with conexao.getresponse() as resposta:
                    _exigir(resposta.status == 200 and not resposta.getheader("Content-Encoding"))
                    _exigir(resposta.length is None or 0 <= resposta.length <= _LIMITE)
                    bruto = resposta.read(_LIMITE + 1)
                    _exigir(len(bruto) <= _LIMITE and resposta.length in (0, None))
                    resultado = json.loads(bruto.decode(), object_pairs_hook=_unicos)
                    _exigir(type(resultado) is dict and not resultado.get("error"))
                    saida.append(resultado)
        except _ERROS:
            pass
        finally:
            finalizado.set()

    _exigir(not interrompido())
    Thread(target=requisitar, daemon=True).start()
    while not finalizado.wait(.1):
        if interrompido():
            parar.set()
            try:
                sock = conexao.sock
                if sock:
                    sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            raise ValueError(_FALHA)
    _exigir(saida)
    return saida[0]


def _config(provedor, conexao):
    if conexao is None:
        from packages.providers.config_modelos import configuracao
        conexao = configuracao(provedor)
    validar_url(provedor, conexao["url"])
    _exigir(all(id_valido(m) for m in conexao["modelos"]))
    return conexao


def _local(item):
    return (not item.get("remote_model") and not item.get("remote_host")
            and "completion" in item.get("capabilities", ["completion"])
            and bool(item.get("details", {}).get("format")))


def _nome_local(nome):
    return id_valido(nome) and not nome.lower().endswith((":cloud", "-cloud", ":local"))


def _gemini(nome):
    return id_valido(nome) and bool(re.fullmatch(r"[a-zA-Z0-9_.-]+", nome))


def modelos(provedor, *, conexao=None):
    """Descoberta sem inferência. A lista explícita online evita consultar o catálogo."""
    try:
        cfg = _config(provedor, conexao)
        permitidos = cfg["modelos"]
        if provedor == "ollama":
            itens = _trocar(provedor, cfg, "/api/tags")["models"]
            nomes = [m["name"] for m in itens if _nome_local(m["name"]) and _local(m)]
        elif permitidos and provedor not in _LOCAIS:
            nomes = permitidos
        elif provedor == "gemini-api":
            itens = _trocar(provedor, cfg, "/models?pageSize=1000")["models"]
            nomes = [m["name"].removeprefix("models/") for m in itens
                     if "generateContent" in m.get("supportedGenerationMethods", ())]
        else:
            rota = "/models?limit=1000" if provedor == "anthropic-api" else "/models"
            nomes = [m["id"] for m in _trocar(provedor, cfg, rota)["data"]]
        valido = _gemini if provedor == "gemini-api" else id_valido
        lista = sorted({m for m in nomes if valido(m) and (not permitidos or m in permitidos)})
        _exigir(lista)
        return lista[:1000]
    except _ERROS:
        raise ValueError("Confira a conexão e o catálogo de modelos do provedor.") from None


def _pedido(provedor, modelo, prompt, limite):
    # O modelo não pode inventar um encaminhamento. O controlador envia os destinos por etapa.
    dados = json.loads(prompt.rsplit("\n", 1)[-1])
    opcoes = [0, *(d["numero"] for d in dados["destinos"])]
    _exigir(all(type(n) is int and 0 <= n <= 8 for n in opcoes))
    esquema = dict(_ESQUEMA, properties=dict(_ESQUEMA["properties"],
                                            proximo={"type": "integer", "enum": opcoes}))
    mensagem = dict(role="user", content=_FORMATO + prompt)
    if provedor == "ollama":
        return "/api/chat", dict(model=modelo + ":local", messages=[mensagem], stream=False,
                                 think=False, format=esquema, options=dict(num_predict=limite, temperature=0.2))
    if provedor == "gemini-api":
        _exigir(_gemini(modelo))
        return "/models/" + modelo + ":generateContent", dict(
            contents=[dict(role="user", parts=[dict(text=mensagem["content"])])],
            generationConfig=dict(maxOutputTokens=limite, responseMimeType="application/json",
                                  responseJsonSchema=esquema))
    if provedor == "anthropic-api":
        return "/messages", dict(model=modelo, messages=[mensagem], max_tokens=limite,
                                 output_config=dict(format=dict(type="json_schema", schema=esquema)))
    formato = dict(type="json_schema", json_schema=dict(name="wolf", strict=True, schema=esquema))
    dados = dict(model=modelo, messages=[mensagem], response_format=formato, stream=False)
    if provedor == "openai-api":
        dados.update(max_completion_tokens=limite, store=False)
    else:
        dados["max_tokens"] = limite
    return "/chat/completions", dados


def _uso(uso, entrada, saida, *, cache=(), raciocinio=()):
    def total(campo, extras):
        valores = [uso.get(campo), *(uso.get(k, 0) for k in extras)]
        if all(type(n) is int and 0 <= n < 10**8 for n in valores):
            return sum(valores)
    if isinstance(uso, dict):
        e, s = total(entrada, cache), total(saida, raciocinio)
        if e and s:
            return e, s
    # Medição incompleta não significa consumo zero.
    return None, None


def _ler(provedor, r):
    if provedor == "ollama":
        _exigir(r["done"] is True and r.get("done_reason") == "stop"
                and not r.get("remote_model") and not r.get("remote_host"))
        mensagem = r["message"]
        uso = _uso(r, "prompt_eval_count", "eval_count")
    elif provedor == "anthropic-api":
        _exigir(r["stop_reason"] == "end_turn" and r["role"] == "assistant")
        bloco, = r["content"]
        _exigir(bloco["type"] == "text")
        return bloco["text"], _uso(r.get("usage"), "input_tokens", "output_tokens",
                                  cache=("cache_creation_input_tokens", "cache_read_input_tokens"))
    elif provedor == "gemini-api":
        candidato, = r["candidates"]
        _exigir(candidato["finishReason"] == "STOP")
        partes = candidato["content"]["parts"]
        _exigir(all(not bloco.get("functionCall") and not bloco.get("executableCode") for bloco in partes))
        conteudo = "".join(bloco["text"] for bloco in partes if not bloco.get("thought"))
        return conteudo, _uso(r.get("usageMetadata"), "promptTokenCount", "candidatesTokenCount",
                              raciocinio=("thoughtsTokenCount",))
    else:
        escolha, = r["choices"]
        _exigir(escolha["finish_reason"] == "stop")
        mensagem = escolha["message"]
        uso = _uso(r.get("usage"), "prompt_tokens", "completion_tokens")
    _exigir(mensagem["role"] == "assistant" and not mensagem.get("tool_calls")
            and not mensagem.get("function_call") and not mensagem.get("refusal"))
    return mensagem["content"], uso


def responder(provedor, prompt, modelo, cancelar, *, conferir=None, conexao=None):
    """Não identifica titular de assinatura. Nunca alterna o provedor, modelo ou chave."""
    try:
        _exigir(conferir is None and not cancelar.is_set() and id_valido(modelo)
                and type(prompt) is str and prompt.strip())
        if provedor not in _LOCAIS:
            _exigir(conexao is not None and conexao.get("reservado") is True)
        cfg = _config(provedor, conexao)
        _exigir(not cfg["modelos"] or modelo in cfg["modelos"])
        limite = cfg["max_saida"]
        _exigir(type(limite) is int and 128 <= limite <= 8192)
        if provedor == "ollama":
            _exigir(_nome_local(modelo))
            info = _trocar(provedor, cfg, "/api/show", {"model": modelo + ":local"})
            _exigir(_local(info) and "completion" in info["capabilities"])
        rota, corpo = _pedido(provedor, modelo, prompt, limite)
        resposta = _trocar(provedor, cfg, rota, corpo, cancelar)
        conteudo, uso = _ler(provedor, resposta)
        dados = json.loads(conteudo, object_pairs_hook=_unicos)
        _exigir(type(dados) is dict and dados.keys() == {"texto", "proximo"})
        texto, proximo = dados["texto"], dados["proximo"]
        _exigir(type(texto) is str and texto.strip() and len(texto) <= 12000
                and "\0" not in texto and texto.encode()
                and type(proximo) is int and 0 <= proximo <= 8)
        return texto.strip(), proximo, *uso
    except _ERROS:
        raise ValueError(_FALHA) from None
