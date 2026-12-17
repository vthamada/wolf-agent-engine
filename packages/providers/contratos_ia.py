"""Sondas sintéticas de texto. Nenhuma credencial, transporte ou chamada externa."""

MODELOS = {
    "openai": ("gpt-6-luna",),
    "anthropic": ("claude-haiku-4-5-20251001",),
    "gemini": ("gemini-3.5-flash-lite",),
}
_LIMITE = 128
_ERRO = "Contrato de homologação inválido."


def _exigir(condicao):
    if not condicao:
        raise ValueError(_ERRO)


def _validar(provedor, modelo):
    _exigir(type(provedor) is str and type(modelo) is str and modelo in MODELOS.get(provedor, ()))


def requisicao(provedor, modelo, agente):
    """Representação local de um POST. Só os dois papéis definidos podem compor a sonda."""
    _validar(provedor, modelo)
    _exigir(type(agente) is str and agente in ("integridade", "variacao"))
    texto = f"Sonda sintetica de {agente}. Responda somente WOLF_OK"
    cabecalhos = {"Content-Type": "application/json"}
    if provedor == "openai":
        host, caminho = "api.openai.com", "/v1/responses"
        corpo = dict(model=modelo, input=texto, max_output_tokens=_LIMITE,
                     reasoning={"effort": "none"}, store=False, service_tier="default")
    elif provedor == "anthropic":
        host, caminho = "api.anthropic.com", "/v1/messages"
        cabecalhos["anthropic-version"] = "2026-10-21"
        corpo = dict(model=modelo, messages=[dict(role="user", content=texto)],
                     max_tokens=_LIMITE, service_tier="standard_only")
    else:
        host, caminho = "generativelanguage.googleapis.com", f"/v1beta/models/{modelo}:generateContent"
        corpo = dict(contents=[dict(role="user", parts=[dict(text=texto)])],
                     generationConfig=dict(maxOutputTokens=_LIMITE))
    return dict(host=host, caminho=caminho, corpo=corpo, cabecalhos=cabecalhos)


def _objeto(valor):
    _exigir(type(valor) is dict)
    return valor


def _unico(lista):
    _exigir(type(lista) is list and len(lista) == 1)
    return _objeto(lista[0])


def _contagem(valor):
    _exigir(type(valor) is int and 0 <= valor <= 2**31 - 1)
    return valor


def _sem_adicionais(dados):
    _exigir(all(_contagem(n) == 0 for n in _objeto(dados).values()))


def _openai(r, entrada, saida, uso):
    _exigir(r.get("object") == "response" and r.get("status") == "completed"
            and r.get("service_tier", "default") == "default")
    _exigir(_contagem(uso.get("total_tokens")) == entrada + saida)
    _sem_adicionais(uso.get("input_tokens_details", {}))
    # O total de saída de Responses já inclui os tokens de raciocínio.
    detalhes = _objeto(uso.get("output_tokens_details", {}))
    _exigir(_contagem(detalhes.get("reasoning_tokens", 0)) <= saida)
    mensagem = _unico(r.get("output"))
    _exigir(mensagem.get("type") == "message" and mensagem.get("role") == "assistant"
            and mensagem.get("status") == "completed")
    parte = _unico(mensagem.get("content"))
    _exigir(parte.get("type") == "output_text")
    return parte.get("text")


def _anthropic(r, saida, uso):
    _exigir(r.get("type") == "message" and r.get("role") == "assistant" and r.get("stop_reason") == "end_turn")
    _exigir(uso.get("service_tier", "standard") == "standard" and uso.get("speed", "standard") == "standard"
            and uso.get("inference_geo", "global") == "global")
    for campo in ("cache_creation_input_tokens", "cache_read_input_tokens"):
        _exigir(_contagem(uso.get(campo, 0)) == 0)
    for campo in ("cache_creation", "server_tool_use"):
        if uso.get(campo) is not None:
            _sem_adicionais(uso[campo])
    detalhes = _objeto(uso.get("output_tokens_details", {}))
    _exigir(_contagem(detalhes.get("thinking_tokens", 0)) <= saida)
    parte = _unico(r.get("content"))
    _exigir(parte.get("type") == "text")
    return parte.get("text")


def _gemini(r):
    uso = _objeto(r.get("usageMetadata"))
    _exigir(uso.get("serviceTier", "standard") == "standard")
    for campo in ("cachedContentTokenCount", "toolUsePromptTokenCount"):
        _exigir(_contagem(uso.get(campo, 0)) == 0)
    entrada = _contagem(uso.get("promptTokenCount"))
    # generateContent informa pensamentos à parte da resposta visível.
    saida = _contagem(uso.get("candidatesTokenCount")) + _contagem(uso.get("thoughtsTokenCount", 0))
    _exigir(_contagem(uso.get("totalTokenCount")) == entrada + saida)
    candidato = _unico(r.get("candidates"))
    _exigir(candidato.get("finishReason") == "STOP")
    mensagem = _objeto(candidato.get("content"))
    _exigir(mensagem.get("role") == "model")
    parte = _unico(mensagem.get("parts"))
    _exigir(parte.keys() <= {"text", "thoughtSignature"})
    return entrada, saida, parte.get("text")


def interpretar(provedor, modelo, resposta):
    """Distingue uso válido com saída errada de um recibo sem custo determinável."""
    _validar(provedor, modelo)
    r = _objeto(resposta)
    _exigir(r.get("error") is None)
    if provedor == "gemini":
        _exigir(r.get("modelVersion") == modelo)
        entrada, saida, texto = _gemini(r)
    else:
        _exigir(r.get("model") == modelo)
        uso = _objeto(r.get("usage"))
        entrada = _contagem(uso.get("input_tokens"))
        saida = _contagem(uso.get("output_tokens"))
        if provedor == "openai":
            texto = _openai(r, entrada, saida, uso)
        else:
            texto = _anthropic(r, saida, uso)
    _exigir(entrada > 0 and 0 < saida <= _LIMITE and type(texto) is str)
    return entrada, saida, texto == "WOLF_OK"


def simulada(provedor, modelo):
    """Contagens fictícias e iguais para comparar as três modalidades de API."""
    _validar(provedor, modelo)
    if provedor == "openai":
        return dict(model=modelo, object="response", status="completed",
                    output=[dict(type="message", role="assistant", status="completed",
                                 content=[dict(type="output_text", text="WOLF_OK")])],
                    usage=dict(input_tokens=24, output_tokens=4, total_tokens=28,
                               input_tokens_details=dict(cached_tokens=0, cache_write_tokens=0),
                               output_tokens_details=dict(reasoning_tokens=0)))
    if provedor == "anthropic":
        return dict(model=modelo, type="message", role="assistant", stop_reason="end_turn",
                    content=[dict(type="text", text="WOLF_OK")],
                    usage=dict(input_tokens=24, output_tokens=4, cache_read_input_tokens=0,
                               cache_creation_input_tokens=0))
    return dict(modelVersion=modelo, candidates=[dict(finishReason="STOP",
                content=dict(role="model", parts=[dict(text="WOLF_OK")]))],
                usageMetadata=dict(promptTokenCount=24, candidatesTokenCount=3,
                                   thoughtsTokenCount=1, totalTokenCount=28))
