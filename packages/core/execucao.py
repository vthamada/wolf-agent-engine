"""Identidade do executor e evidência das tentativas. Nenhum dado seleciona código."""

from hashlib import sha256
import json

from packages.core import VERSAO_EXECUTOR


class TurnoCancelado(RuntimeError):
    """O executor confirmou o cancelamento do turno."""


class TurnoInterrompido(RuntimeError):
    """O processo ou fluxo terminou sem confirmação íntegra."""


class RespostaOmitida(RuntimeError):
    """Uma entrega vinculada ao pedido omitiu parte do resultado."""


class PreparoIndisponivel(RuntimeError):
    """A sessão não chegou à reserva. Nunca reproduzir texto do transporte."""

    _FASES = {
        "ambiente": "conferir o ambiente do Hermes",
        "inicio": "iniciar o Hermes",
        "sessao": "abrir a sessão do Hermes",
        "reserva": "preparar o envio ao Hermes",
    }

    def __init__(self, fase):
        self.fase = fase if type(fase) is str and fase in self._FASES else "ambiente"
        super().__init__(f"Não foi possível {self._FASES[self.fase]}. "
                         "Nenhuma tentativa foi gasta nesta etapa. Atualize a rodada e tente novamente "
                         "ou use a alternativa publicada, se disponível.")


class CanalPreparavel:
    """Adaptador local que aceita uma autorização síncrona antes do primeiro envio."""

    def __init__(self, transportar):
        if not callable(transportar):
            raise TypeError("Transporte inválido.")
        self._transportar = transportar

    def __call__(self, etapa, modelo, linhas, fim, *, consulta=None, antes_de_enviar=None):
        return self._transportar(etapa, modelo, linhas, fim, consulta=consulta,
                                 antes_de_enviar=antes_de_enviar)


# As identidades reconhecidas na leitura não habilitam adaptadores.
_LOCAIS = {"local": "wolf-local", "processo": "wolf-processo", "acp": "wolf-acp"}
_VERSOES = frozenset({"0.7.0", "0.8.0", "0.9.0", "0.10.0", "0.11.0", "0.12.0", "0.13.0"})
VERSOES_TRIAGEM = _VERSOES - {"0.7.0"}
_HERMES = ("hermes-acp", "750c82d8c6ea29fe0d431cd71d4baef86692eb64", "custom:synthetic")
CAMPOS = ("executor", "revisao_executor", "modelo_ia")
FALHAS = ("tempo", "rejeitada", "turno_cancelado", "interrompida", "omitida")


def identidade(provedor):
    if provedor == "hermes":
        return dict(zip(CAMPOS, _HERMES, strict=True))
    return dict(executor=_LOCAIS[provedor], revisao_executor=VERSAO_EXECUTOR, modelo_ia=None)


def _exigir(condicao):
    if not condicao:
        raise ValueError("Evidência de execução incompatível com a tentativa.")


def _identificar(evento, formato):
    from extensions.local.triagem import OPCOES

    _exigir(all(k in evento for k in CAMPOS))
    nome, versao, modelo = (evento[k] for k in CAMPOS)
    provedor = evento.get("provedor")
    # 29–32 acrescentam a decisão de rota, mantendo o contrato dos executores 25–28.
    if 29 <= formato <= 32:
        formato -= 4
    _exigir(type(provedor) is str and type(nome) is str and type(versao) is str
            and (modelo is None or type(modelo) is str))
    if versao == "0.13.0":
        _exigir(25 <= formato <= 28)
    # 25–28 preservam o contrato de 19–22 e impedem que a 0.12 grave sobre recibos novos.
    if 25 <= formato <= 28:
        formato -= 6
    if versao == "0.8.0":
        _exigir(formato >= 9)
    if versao == "0.9.0":
        _exigir(formato in (11, 12) or 15 <= formato <= 22)
    if versao == "0.10.0" or provedor == "hermes":
        _exigir(15 <= formato <= 22)
    if versao == "0.11.0":
        _exigir(17 <= formato <= 22)
    if versao == "0.12.0":
        _exigir(19 <= formato <= 22)
    if "treino" in evento or "resumo_treino" in evento:
        _exigir(formato in (21, 22) and (versao in ("0.12.0", "0.13.0") or provedor == "hermes"))
    _exigir((_LOCAIS.get(provedor) == nome and versao in _VERSOES
             and (modelo is None or (versao in VERSOES_TRIAGEM and modelo in OPCOES)))
            # A primeira série de laboratório ainda usava o rótulo de transporte "acp".
            or (provedor in ("acp", "hermes") and (nome, versao, modelo) == _HERMES))


def _resumo(dados):
    return sha256(json.dumps(dados, sort_keys=True, separators=(",", ":"),
                             allow_nan=False).encode("ascii")).hexdigest()


def _origem(escopo, registro):
    return _resumo(["execucao-v1", escopo, {k: v for k, v in registro.items() if k != "eventos"}])


def _elo(anterior, evento):
    return _resumo([anterior, {k: v for k, v in evento.items() if k != "selo"}])


def vincular(escopo, registro, evento):
    """O primeiro despacho ou a primeira marca vincula também a sequência legada."""
    from packages.orchestration.conferencia import ACOES
    anteriores = registro["eventos"]
    if "inicio_execucao" in registro:
        anterior = anteriores[-1]["selo"]
    elif evento["acao"] in ("reservar", "redirecionar") or evento["acao"] in ACOES:
        registro["inicio_execucao"] = len(anteriores)
        anterior = _origem(escopo, registro)
        for e in anteriores:
            anterior = _elo(anterior, e)
    else:
        return
    evento["selo"] = _elo(anterior, evento)


def conferir(escopo, registro, versao):
    """Verifica a ligação ao projeto, equipe, rodada e eventos sem repetir o despacho."""
    from packages.security.acesso import _nome
    from packages.orchestration.conferencia import ACOES
    eventos = registro["eventos"]
    _exigir(type(eventos) is list and all(type(e) is dict for e in eventos))
    inicio = registro.get("inicio_execucao", len(eventos))
    legado = "inicio_execucao" not in registro
    if not legado:
        _exigir(type(inicio) is int and 0 < inicio < len(eventos))
        primeira = eventos[inicio].get("acao")
        _exigir(((7 <= versao <= 12 or 15 <= versao <= 22 or 25 <= versao <= 32)
                 and "equipe" in registro and primeira in ("reservar", "redirecionar"))
                or (versao >= 11 and primeira in ACOES))
        elo = _origem(escopo, registro)
    for i, evento in enumerate(eventos):
        if "usuario" in evento:
            _exigir(_nome(evento["usuario"]))
        if evento.get("acao") == "redirecionar":
            _exigir(i >= inicio and 29 <= versao <= 32 and "equipe" in registro)
            _exigir(evento.keys() - {"usuario"} == {"acao", "etapa", "instante", "de", "para", "selo"})
        else:
            _exigir("de" not in evento and "para" not in evento)
        if evento.get("acao") in ACOES:
            _exigir(i >= inicio and versao >= 11)
        else:
            _exigir("refs" not in evento)
        if not legado:
            elo = _elo(elo, evento)
        if i < inicio:
            _exigir("selo" not in evento)
            if evento.get("acao") == "falhar":
                _exigir(evento.get("motivo") in ("tempo", "rejeitada"))
        else:
            _exigir(evento.get("selo") == elo)
        if i >= inicio and evento.get("acao") == "reservar":
            _identificar(evento, versao)
        else:
            _exigir(not any(k in evento for k in (*CAMPOS, "treino", "resumo_treino")))
        if "triagem" in evento:
            _exigir(i >= inicio and versao >= 9 and evento.get("acao") == "confirmar"
                    and evento.get("etapa") in ("integridade", "variacao"))
