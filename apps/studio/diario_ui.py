"""Fronteira do diário no Estúdio. Recebe bytes escolhidos pelo operador local."""
from base64 import b64decode, b64encode

from packages.enterprise import homologacao


_CONFERENCIA = {"relatorio": 1 << 20, "avaliacao": 16384}
_CONFIRMACAO = {"preparar", "prever", "conferir", "auditar", "incidente", "suspender", "resolver"}


def _exigir(ok):
    if not ok:
        raise ValueError("Confira a etapa, a confirmação e os arquivos selecionados.")


def _conteudo(valor, limite):
    _exigir(type(valor) is str and 0 < len(valor) <= 4 * ((limite + 2) // 3))
    dados = b64decode(valor, validate=True)
    _exigir(0 < len(dados) <= limite and b64encode(dados).decode("ascii") == valor)
    return dados


def _arquivos(acao, campos):
    limites = (_CONFERENCIA if acao in ("prever", "conferir") else
               {nome: 1 << 20 for nome in homologacao._PROVAS[acao]})
    _exigir(type(campos) is dict and campos.keys() == limites.keys())
    lidos = {nome: _conteudo(campos[nome], limite) for nome, limite in limites.items()}
    if acao in ("prever", "conferir"):
        return lidos["relatorio"], lidos["avaliacao"]
    return lidos


def executar(fila, pedido):
    """O navegador não escolhe pasta, sessão ou papel. O núcleo revalida sob a trava."""
    _exigir(type(pedido) is dict and type(pedido.get("acao")) is str)
    d = pedido.copy()
    acao = d["acao"]
    if acao in _CONFIRMACAO:
        _exigir(d.pop("confirmar", None) is True)
    arquivos = None
    if acao in ("prever", "conferir") or acao in homologacao._PROVAS:
        identidade = fila.identidade()
        if not identidade["protegido"] or identidade["papel"] != "auditor":
            raise PermissionError("Apenas o auditor pode apresentar evidências.")
        arquivos = _arquivos(acao, d.pop("arquivos", None))
    else:
        _exigir("arquivos" not in d)
    resposta = homologacao.executar(fila, d, arquivos=arquivos)
    resposta.pop("escopo")
    for campo in ("provas", "resolucao"):
        resposta.pop(campo, None)
    if "conferencia" in resposta:
        resposta["conferencia"].pop("avaliacao", None)
    if (acao == "estado" and "evento" not in d
            and resposta["estado"] in ("inicial", "suspensa", "corrigir", "interromper", "piloto")
            and fila.identidade()["papel"] == "gestor"):
        resposta["responsaveis"] = [p for p in fila.operadores() if p["ativo"] and p["papel"] != "gestor"]
    return resposta
