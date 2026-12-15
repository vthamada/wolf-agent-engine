"""Fronteira da interface local. A conversa por assinatura tem contrato separado."""

import re
import sqlite3

from wolf_engine import WorkerBusy
from . import acesso
from .fila import Fila
from .grupos_ui import Catalogo, ErroCatalogo
from .ia import ErroIA, Homologacao


class ErroMesa(ValueError):
    """Somente mensagens fixas destinadas à interface."""


_EQUIPE = "piloto"
_ESCOPO = ("local", "piloto")
_FONTES = ("nenhuma", "transitoria", "permanente")
_AGENTES = ("integridade", "variacao")
_ASSINATURAS = ("codex", "claude-code", "antigravity")
_ETAPAS = ("autorizar", "avancar", "processar", "pausar", "retomar", "transferir",
           "aprovar", "renovar", "cancelar", "expirar", "reconciliar", "reconciliar_cota")
_CAMPOS = {
    "catalogo": ({"acao"},),
    "exemplo": ({"acao", "versao"},),
    "equipe_livre": ({"acao", "versao"},),
    "equipe_mista": ({"acao", "versao"},),
    "conversa": ({"acao", "canal", "id"},),
    "mensagem": ({"acao", "canal", "id", "versao", "destino", "tarefa", "origem"},),
    "historico_grupo": ({"acao", "grupo"},),
    "agente": ({"acao", "versao", "dados"},),
    "grupo": ({"acao", "versao", "dados"},),
    "avancar_grupo": ({"acao", "versao", "grupo"},),
    "reiniciar_grupo": ({"acao", "versao", "grupo"},),
    "estado": ({"acao"}, {"acao", "codigo"}),
    "rodada": ({"acao", "revisao"},),
    "nova": ({"acao", "codigo", "fonte", "prioridade"},),
    "agir": ({"acao", "codigo", "etapa", "pedido"},),
    "cooperar": ({"acao", "agente", "versao", "revisao"},),
    "configurar": ({"acao", "versao", "revisao", "topo", "perfis"},),
}
_DETALHE = ("codigo", "estado", "pedido", "acoes", "leituras", "proximo", "relogio", "resultados",
            "total", "fonte", "prazo", "propostas", "prioridade")
_EVENTO = ("item", "attempt", "outcome", "time", "acao")
_ACESSO = "Use apenas o projeto piloto sem proteção, com os exemplos sintéticos."
_FORMATO = "Confira os campos da operação."
_ATUALIZAR = "A etapa mudou ou está indisponível. Atualize a missão antes de continuar."


class _FilaPiloto(Fila):
    def _conferir(self, db):
        # Executado sob a trava do próprio índice em cada acesso, inclusive no meio de processar().
        super()._conferir(db)
        if acesso.protegido(db) or db.execute("""
            SELECT 1 FROM fila WHERE json_type(entrada,'$.linhas') IS NOT 'null'
               OR coalesce(json_extract(entrada,'$.fonte'),'') NOT IN (?,?,?) LIMIT 1
        """, _FONTES).fetchone():
            raise ErroMesa(_ACESSO)


def _validar(d):
    if (type(d) is not dict or type(d.get("acao")) is not str
            or d.keys() not in _CAMPOS.get(d["acao"], ())):
        raise ErroMesa(_FORMATO)
    if "codigo" in d and (type(d["codigo"]) is not str or not re.fullmatch("[a-z0-9][a-z0-9-]{0,31}", d["codigo"])):
        raise ErroMesa("Use até 32 letras minúsculas, números e hífens. Comece por uma letra ou número.")
    if d["acao"] == "rodada":
        if type(d["revisao"]) is not int or not 1 <= d["revisao"] <= 2**63 - 1:
            raise ErroMesa(_FORMATO)
    elif d["acao"] == "nova":
        if d["fonte"] not in _FONTES or type(d["prioridade"]) is not int or d["prioridade"] not in (1, 2, 3):
            raise ErroMesa("Selecione um cenário de teste e uma prioridade.")
    elif d["acao"] == "agir":
        if (d["etapa"] not in _ETAPAS or type(d["pedido"]) is not str
                or not re.fullmatch("[a-f0-9]{64}", d["pedido"])):
            raise ErroMesa(_ATUALIZAR)
    elif d["acao"] in ("configurar", "cooperar"):
        if any(type(d[k]) is not int or d[k] < 1 for k in ("versao", "revisao")):
            raise ErroMesa(_FORMATO)
        if d["acao"] == "cooperar":
            if d["agente"] not in _AGENTES:
                raise ErroMesa("Selecione um especialista da equipe.")
            return
        if (type(d["topo"]) is not int or d["topo"] < 1
                or type(d["perfis"]) is not dict or d["perfis"].keys() != set(_AGENTES)):
            raise ErroMesa(_FORMATO)
        for perfil in d["perfis"].values():
            if (type(perfil) is not dict or perfil.keys() != {"provedor", "teto"}
                    or perfil["provedor"] not in _ASSINATURAS
                    or type(perfil["teto"]) is not int or not 0 <= perfil["teto"] <= 1000):
                raise ErroMesa("Escolha perfis de assinatura e limites inteiros de 0 a 1.000 turnos simulados.")


def _detalhe(estado):
    dados = {k: estado[k] for k in _DETALHE}
    dados["trilha"] = [{k: e[k] for k in _EVENTO if k in e} for e in estado["trilha"]]
    dados["acoes"] = [] if estado.get("leitura_recuperavel") else [a for a in estado["acoes"] if a in _ETAPAS]
    return dados


class Mesa:
    def __init__(self, fila):
        if not isinstance(fila, Fila) or fila.escopo != _ESCOPO or fila.hermes_disponivel:
            raise ErroMesa(_ACESSO)
        try:
            # Abrir sem importar sessões autenticadas ou canais de outro controlador.
            self._fila = _FilaPiloto(fila.pasta.parent, *_ESCOPO, relogio=fila.relogio, existente=True)
        except (ValueError, RuntimeError, OSError, sqlite3.Error):
            raise ErroMesa(_ACESSO) from None
        self._h = Homologacao(self._fila)
        self._catalogo = Catalogo(self._fila)
        from .livre import ConversaLivre
        self.livre = ConversaLivre(self._catalogo, self._h)

    def executar(self, dados):
        _validar(dados)
        try:
            return self._executar(dados)
        except ErroMesa:
            raise
        except (ErroIA, ErroCatalogo) as erro:
            # ErroIA tem contrato restrito a mensagens fixas para o operador.
            raise ErroMesa(str(erro)) from None
        except WorkerBusy:
            raise ErroMesa("Outra operação está em andamento. Aguarde e atualize.") from None
        except PermissionError:
            raise ErroMesa(_ATUALIZAR) from None
        except (ValueError, RuntimeError, OSError, sqlite3.Error, KeyError, TypeError, IndexError, OverflowError):
            raise ErroMesa("Não foi possível atualizar a demonstração. Confira o projeto e o histórico.") from None

    def _executar(self, d):
        f, h = self._fila, self._h
        acao, codigo = d["acao"], d.get("codigo")
        if acao in ("catalogo", "historico_grupo", "agente", "grupo", "avancar_grupo", "reiniciar_grupo",
                    "exemplo", "equipe_livre", "equipe_mista", "conversa", "mensagem"):
            return self._catalogo.executar(d)
        painel = h.painel(_EQUIPE)
        if not painel["revisao"] or any(p["provedor"] not in _ASSINATURAS for p in painel["perfis"].values()):
            raise ErroMesa("Configure os dois perfis de assinatura no piloto antes de abrir o painel.")
        if acao == "rodada":
            # A consulta histórica fica separada do estado que autoriza a próxima etapa.
            if d["revisao"] > painel["revisao"]:
                raise ErroMesa("Rodada indisponível.")
            rodada = h.dialogo(_EQUIPE, d["revisao"])
            for passo in rodada["passos"].values():
                recibo = passo["recibo"]
                if recibo["provedor"] not in _ASSINATURAS or recibo["real"]:
                    raise ErroMesa(_ACESSO)
                passo["recibo"] = {k: recibo[k] for k in ("provedor", "estado", "instante")}
            return rodada
        if acao == "nova":
            try:
                f.nova(codigo, fonte=d["fonte"], prioridade=d["prioridade"])
            except ValueError as erro:
                if isinstance(erro, ErroMesa):
                    raise
                raise ErroMesa("Não foi possível criar a missão. Confira se o código já está em uso.") from None
        elif acao == "agir":
            estado = f.ver(codigo)
            if estado.get("leitura_recuperavel"):
                raise ErroMesa("Confira o recibo da leitura interrompida na central local antes de prosseguir.")
            if d["etapa"] == "processar":
                f.processar(codigo, d["pedido"])
            else:
                f.agir(codigo, d["etapa"], d["pedido"])
        elif acao == "cooperar":
            h.cooperar(_EQUIPE, d["versao"], d["revisao"], d["agente"])
        elif acao == "configurar":
            if any(p["externo"]["teto"] for p in painel["perfis"].values()):
                raise ErroMesa("Há limites reais configurados. Revise os perfis na central local.")
            h.salvar(_EQUIPE, d["versao"], d["revisao"], painel["teto"], d["perfis"], topo=d["topo"])
        if acao in ("cooperar", "configurar"):
            painel = h.painel(_EQUIPE)
        return dict(equipe=_EQUIPE, painel=painel, dialogo=h.dialogo(_EQUIPE, painel["revisao"]),
                    historico=h.historico(_EQUIPE), consumo=h.consumo(_EQUIPE), missoes=f.listar(),
                    detalhe=_detalhe(f.ver(codigo)) if codigo is not None else None)
