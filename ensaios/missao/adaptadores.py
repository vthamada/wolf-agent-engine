"""Contrato v1 da prova local. Não há protocolo ou modelo remoto."""

from dataclasses import dataclass
from hashlib import sha256
import json

ADAPTADORES = ("direto", "eventos")


@dataclass(frozen=True)
class Passo:
    organizacao: str
    escopo: tuple[str, str, str]
    item: str
    tentativa: int
    responsavel: str
    revisao: int
    versao: int = 1

    @property
    def chave(self):
        fields = (self.versao, self.organizacao, self.escopo, self.item,
                  self.tentativa, self.responsavel, self.revisao)
        return sha256(json.dumps(fields).encode()).hexdigest()


@dataclass(frozen=True)
class Pedido:
    chave: str
    projeto: str
    item: str
    ferramenta: str = "read_item"
    versao: int = 1


def direto(passo):
    return Pedido(passo.chave, passo.escopo[0], passo.item)


def eventos(passo):
    """Simula um transporte que repete o evento terminal ao reconectar."""
    yield (passo.chave, 1, "inicio", None)
    yield (passo.chave, 2, "progresso", None)
    fim = (passo.chave, 3, "fim", direto(passo))
    yield fim
    yield fim


def receber(passo, fluxo):
    """Valida o fluxo completo antes de admitir um único pedido de ferramenta."""
    recebido = None
    sequencia = ("inicio", "progresso", "fim")
    proximo = 1
    repetidos = 0
    for chave, numero, tipo, dados in fluxo:
        if chave != passo.chave or type(numero) is not int:
            raise ValueError("entrega de outro passo")
        if tipo == "fim" and (type(dados) is not Pedido or type(dados.versao) is not int):
            raise ValueError("esquema terminal inválido")
        if recebido is not None and (numero, tipo, dados) == (3, "fim", recebido):
            repetidos += 1
            continue
        if numero != proximo or numero > 3 or tipo != sequencia[numero - 1]:
            raise ValueError("sequência inválida")
        if numero < 3 and dados is not None:
            raise ValueError("conteúdo prematuro")
        proximo += 1
        if numero == 3:
            recebido = dados
    if recebido is None:
        raise ValueError("fluxo incompleto")
    return recebido, repetidos


class Despacho:
    """Uma sessão descartável por avanço. Não recebe fonte, valores ou gabarito."""

    def __init__(self, nome, organizacao, responsavel, revisao):
        if nome not in ADAPTADORES:
            raise ValueError("adaptador indisponível")
        self.nome = nome
        self.organizacao = organizacao
        self.responsavel = responsavel
        self.revisao = revisao
        self.repetidos = 0

    def __call__(self, escopo, item, tentativa):
        passo = Passo(self.organizacao, escopo, item, tentativa, self.responsavel, self.revisao)
        if self.nome == "direto":
            pedido = direto(passo)
        else:
            pedido, repetidos = receber(passo, eventos(passo))
            self.repetidos += repetidos
        if (type(pedido) is not Pedido or type(pedido.versao) is not int
                or pedido != Pedido(passo.chave, escopo[0], item)):
            raise PermissionError("esquema, etapa ou ferramenta sem autorização")
        return pedido.projeto, pedido.ferramenta, pedido.item
