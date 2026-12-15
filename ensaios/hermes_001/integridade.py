"""Consistência de uma leitura do histórico BR da Issue #1. Apenas dados em memória."""


def _exigir(condicao, codigo):
    if not condicao:
        # O conteúdo recebido não entra no diagnóstico.
        raise ValueError(codigo)


def _natural(n):
    return type(n) is int and n >= 0


def _registros(linhas, campos, maximo, codigo):
    _exigir(type(linhas) is list and len(linhas) <= maximo, codigo)
    for linha in linhas:
        _exigir(type(linha) is dict and linha.keys() == campos, codigo)


def _desfecho(job, item, tentativa, valor):
    falha = job.fault
    if falha and item == falha.item and falha.only_attempt in (None, tentativa):
        return "rate_limited"
    return "missing" if valor is None else "known"


def _chamadas(job, eventos):
    campos = {"project", "task", "snapshot", "item", "attempt", "time", "tool", "version", "outcome"}
    for e in eventos:
        _exigir(type(e) is dict and (e.keys() == campos or e.keys() == campos | {"kind"}), "chamada")
        _exigir(e.get("kind", "connector") == "connector" and e["tool"] == "read_item"
                and type(e["version"]) is int and e["version"] == 1
                and (e["project"], e["task"], e["snapshot"]) == job.scope
                and _natural(e["attempt"]) and _natural(e["time"]), "chamada")
        yield e["item"], e["attempt"], e["time"], e["outcome"]


def _prazo(job, agendamento, instante, desfecho, agora):
    ate, recuperada = agendamento["due"], agendamento["recovered"]
    _exigir(_natural(ate) and type(recuperada) is bool, "agendamento")
    if recuperada:
        espera = job.recovery_seconds
        _exigir(espera and instante <= ate - espera and (agora is None or ate - espera <= agora),
                "recuperacao")
    else:
        _exigir(desfecho == "rate_limited" and ate == instante + job.fault.retry_seconds, "espera")
    return ate


def verificar(job, reservations, history, scheduled, *, now=None, calls=None, status=None, retry_at=None):
    """Confere listas cronológicas do cartão BR, sem consultar ou chamar o Hermes.

    job é o Job.from_source validado da prova. scheduled contém o motivo decodificado
    de cada agendamento. calls, quando presente, é a trilha externa completa das
    consultas permitidas. A ausência de erro não autentica nem autoriza o próximo passo.
    """
    _exigir(now is None or _natural(now), "relogio")
    _registros(reservations, {"item", "attempt", "at"}, len(job.items) * job.limit, "reservas")
    _registros(history, {"item", "quality", "value"}, len(job.items), "recibos")
    _registros(scheduled, {"item", "attempt", "due", "recovered"}, len(reservations), "agendamentos")
    if calls is not None:
        _exigir(type(calls) is list and len(calls) <= len(reservations), "chamadas")
    eventos = _chamadas(job, calls if calls is not None else ())
    chamada = next(eventos, None)
    confirmados = agendas = tentativa = instante = 0
    prazo = None
    for i, reserva in enumerate(reservations):
        _exigir(confirmados < len(job.items), "apos-fim")
        item, valor = job.items[confirmados]
        tentativa += 1
        _exigir(reserva["item"] == item, "ordem")
        _exigir(_natural(reserva["attempt"]) and reserva["attempt"] == tentativa <= job.limit, "tentativa")
        _exigir(_natural(reserva["at"]) and reserva["at"] >= instante
                and (now is None or reserva["at"] <= now), "relogio")
        instante = reserva["at"]
        _exigir(prazo is None or instante >= prazo, "antecipada")
        prazo = None
        desfecho = _desfecho(job, item, tentativa, valor)
        observada = chamada == (item, tentativa, instante, desfecho)
        if observada:
            chamada = next(eventos, None)

        if agendas < len(scheduled):
            evento = scheduled[agendas]
            if (evento["item"], evento["attempt"]) == (item, tentativa):
                _exigir(_natural(evento["attempt"]) and tentativa < job.limit, "agendamento")
                prazo = _prazo(job, evento, instante, desfecho, now)
                _exigir(calls is None or observada or evento["recovered"], "chamada-ausente")
                agendas += 1
        if i + 1 < len(reservations) and reservations[i + 1]["item"] == item:
            # Sem falha configurada e com recuperação imediata, BR pode repetir
            # uma reserva interrompida sem gravar um agendamento intermediário.
            _exigir(prazo is not None or job.recovery_seconds == 0, "sem-agendamento")
            continue
        if confirmados >= len(history):
            _exigir(i + 1 == len(reservations), "lacuna")
            break

        recibo = history[confirmados]
        _exigir(recibo["item"] == item and prazo is None, "recibo")
        if recibo["quality"] == "failed":
            # O último envio pode não ter ocorrido se a reserva foi interrompida.
            _exigir(tentativa == job.limit and recibo["value"] is None, "falha")
        else:
            _exigir(desfecho != "rate_limited" and recibo["quality"] == desfecho
                    and type(recibo["value"]) is type(valor) and recibo["value"] == valor, "resultado")
            _exigir(calls is None or observada, "chamada-ausente")
        confirmados += 1
        tentativa = 0

    _exigir(agendas == len(scheduled), "agendamento-sem-reserva")
    _exigir(confirmados == len(history), "recibo-sem-reserva")
    _exigir(chamada is None, "chamada-divergente")
    pendente = job.items[confirmados][0] if confirmados < len(job.items) else None
    _exigir(status in (None, "ready", "running", "scheduled", "blocked", "done"), "cartao")
    _exigir(status != "done" or pendente is None, "incompleta")
    if status == "scheduled":
        _exigir(_natural(retry_at) and retry_at == prazo, "prazo")
    else:
        _exigir(retry_at is None, "prazo")
        if status in ("ready", "running") and now is not None and prazo is not None:
            _exigir(now >= prazo, "antecipada")
    return dict(confirmados=confirmados, reservas=len(reservations), agendamentos=agendas,
                pendente=pendente, incerta=tentativa > 0 and prazo is None, prazo=prazo)
