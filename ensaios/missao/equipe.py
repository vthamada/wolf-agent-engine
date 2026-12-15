"""Revisão v1 de uma missão aprovada. A equipe só troca referências sintéticas."""

from contextlib import closing
from graphlib import CycleError, TopologicalSorter
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import re
import sqlite3

from .revisao import UNIDADES, conferir


DONOS = {"falhas": "tecnico", "ausencias": "cadastro", "consolidacao": "coordenador"}
PERFIS = {
    "coordenador": {"provedor": "direto", "modelo": "sim-a"},
    "tecnico": {"provedor": "eventos", "modelo": "sim-b"},
    "cadastro": {"provedor": "direto", "modelo": "sim-b"},
    "reserva": {"provedor": "eventos", "modelo": "sim-a"},
}


def _hash(*partes):
    return sha256(json.dumps(partes, sort_keys=True).encode()).hexdigest()


def _evidencias(escopo, resultados):
    if (type(escopo) not in (tuple, list) or len(escopo) != 4
            or any(type(i) is not str or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,31}", i) for i in escopo)
            or type(resultados) is not list or not resultados):
        raise ValueError("escopo ou lote inválido")
    itens = {}
    for linha in resultados:
        if type(linha) is not dict or linha.keys() != {"item", "quality", "value"}:
            raise ValueError("campos de evidência inválidos")
        item, qualidade, valor = linha["item"], linha["quality"], linha["value"]
        numero = ((type(valor) is int and -(2**63) <= valor < 2**63)
                  or (type(valor) is float and isfinite(valor)))
        if not (qualidade == "known" and numero or qualidade in ("failed", "missing") and valor is None):
            raise ValueError("evidência incompatível")
        if type(item) is not str or item in itens:
            raise ValueError("referência inválida ou repetida")
        itens[item] = (qualidade, valor)
    conferir(tuple(itens), ())
    return _hash(1, escopo, itens), {i: q for i, (q, _) in itens.items()}


def _plano(perfis, dependencias):
    if type(perfis) is not dict or not perfis.keys() <= PERFIS.keys():
        raise ValueError("agente desconhecido")
    agentes = PERFIS | perfis
    for perfil in agentes.values():
        if (type(perfil) is not dict or perfil.keys() != {"provedor", "modelo"}
                or perfil["provedor"] not in ("direto", "eventos") or perfil["modelo"] not in ("sim-a", "sim-b")):
            raise ValueError("perfil sintético inválido")
    if type(dependencias) is not dict or not dependencias.keys() <= DONOS.keys():
        raise ValueError("etapa desconhecida")
    grafo = {"falhas": [], "ausencias": [], "consolidacao": ["falhas", "ausencias"]} | dependencias
    for deps in grafo.values():
        if (type(deps) not in (tuple, list) or any(type(d) is not str or d not in grafo for d in deps)
                or len(set(deps)) != len(deps)):
            raise ValueError("dependência inválida")
    if set(grafo["consolidacao"]) != {"falhas", "ausencias"}:
        raise ValueError("a consolidação exige os dois pareceres")
    try:
        TopologicalSorter(grafo).prepare()
    except CycleError:
        raise ValueError("ciclo de dependências") from None
    return agentes, grafo


def _eventos(ids):
    for item in ids:
        yield "item", item
    yield "fim", None


def _simular(perfil, referencias):
    # Os modelos fictícios divergem na ordem de envio. O contrato é por conjunto.
    ids = sorted(referencias, reverse=perfil["modelo"] == "sim-b")
    if perfil["provedor"] == "direto":
        return ids
    recebidos = []
    fim = False
    for tipo, item in _eventos(ids):
        if fim:
            raise ValueError("evento após o fim da resposta")
        if tipo == "item":
            recebidos.append(item)
        elif tipo == "fim" and item is None:
            fim = True
        else:
            raise ValueError("evento de revisão inválido")
    if not fim:
        raise ValueError("revisão sem evento final")
    return recebidos


def _registrar(s, nome, acao, anterior=None, resposta=None):
    etapa = s["etapas"][nome]
    s["historico"].append(dict(etapa=nome, acao=acao, anterior=anterior,
                               dono=etapa["dono"], revisao=etapa["revisao"]))
    if nome == "consolidacao":
        return
    origem, destino = "coordenador", etapa["dono"]
    referencias = etapa["referencias"]
    if acao == "resposta":
        origem, destino = destino, origem
        referencias = sorted(resposta)
    elif acao == "cancelamento":
        referencias = []
    s["mensagens"].append(dict(tipo=acao, de=origem, para=destino, etapa=nome,
                               revisao=etapa["revisao"], referencias=referencias))


def _liberar(s):
    for nome, etapa in s["etapas"].items():
        if (etapa["estado"] == "bloqueada"
                and all(s["etapas"][d]["estado"] == "concluida" for d in etapa["dependencias"])):
            etapa.update(estado="pronta", revisao=etapa["revisao"] + 1)
            _registrar(s, nome, "delegacao" if nome != "consolidacao" else "liberacao")


def _pedido(s, nome):
    etapa = s["etapas"][nome]
    return _hash(s["plano"], nome, etapa["dono"], etapa["revisao"])


class Equipe:
    """O controlador confiável fornece identidade, escopo e um lote já aprovado."""

    def __init__(self, pasta, escopo, resultados, *, perfis=None, dependencias=None):
        self.resumo, qualidades = _evidencias(escopo, resultados)
        self.referencia = {
            "falhas": sorted(i for i, q in qualidades.items() if q == "failed"),
            "ausencias": sorted(i for i, q in qualidades.items() if q == "missing"),
        }
        self.chave = _hash(escopo)
        self.banco = Path(pasta) / f"equipe-{self.chave}.sqlite"
        self.banco.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.banco)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS equipes (chave TEXT PRIMARY KEY, resumo TEXT, dados TEXT)")
            if db.execute("SELECT 1 FROM equipes WHERE chave=?", (self.chave,)).fetchone():
                s = self._ler(db)
                antigos = {k: v["dependencias"] for k, v in s["etapas"].items()}
                agentes, grafo = _plano(s["perfis"] if perfis is None else perfis,
                                        antigos if dependencias is None else dependencias)
                if _hash(self.resumo, agentes, grafo) != s["plano"]:
                    raise ValueError("perfil ou dependências alterados para a mesma missão")
                return
            if db.execute("SELECT 1 FROM equipes LIMIT 1").fetchone():
                raise ValueError("o banco de equipe pertence a outra missão")
            agentes, grafo = _plano({} if perfis is None else perfis,
                                    {} if dependencias is None else dependencias)
            refs = {"falhas": [], "ausencias": [], "consolidacao": []}
            for item, q in sorted(qualidades.items()):
                if q != "known":
                    refs["falhas" if q == "failed" else "ausencias"].append(item)
                    refs["consolidacao"].append(item)
            etapas = {nome: dict(dono=dono, estado="bloqueada", dependencias=grafo[nome],
                                 revisao=0, referencias=refs[nome]) for nome, dono in DONOS.items()}
            s = dict(plano=_hash(self.resumo, agentes, grafo), escopo=list(escopo), estado="ativa",
                     perfis=agentes, etapas=etapas, mensagens=[], historico=[], achados=None,
                     metricas=dict(leituras=0, unidades=0, chamadas_simuladas=0, consolidacoes=0,
                                   igual_deterministico=None))
            _liberar(s)
            db.execute("INSERT INTO equipes VALUES (?,?,?)", (self.chave, self.resumo, json.dumps(s)))

    def _ler(self, db):
        resumo, dados = db.execute("SELECT resumo, dados FROM equipes WHERE chave=?", (self.chave,)).fetchone()
        if self.resumo != resumo:
            raise ValueError("resultados alterados sob a mesma identidade")
        return json.loads(dados)

    def ver(self):
        """Visão completa do supervisor. Só as referências de cada pedido seguem ao agente."""
        with closing(sqlite3.connect(self.banco)) as db:
            s = self._ler(db)
        s["metricas"]["mensagens"] = len(s["mensagens"])
        for nome, etapa in s["etapas"].items():
            etapa["pedido"] = _pedido(s, nome) if etapa["estado"] in ("pronta", "bloqueada") else None
        del s["plano"]
        return s

    def agir(self, acao, etapa, ator, pedido, *, destino=None, referencias=None):
        with closing(sqlite3.connect(self.banco)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            s = self._ler(db)
            if type(etapa) is not str or etapa not in DONOS or pedido != _pedido(s, etapa):
                raise PermissionError("pedido obsoleto ou de outro escopo")
            passo = s["etapas"][etapa]
            if ((destino is not None and acao != "transferir")
                    or (referencias is not None and acao != "concluir")):
                raise ValueError("campos incompatíveis com a ação")
            if acao == "concluir" and passo["estado"] == "concluida":
                self._validar_resposta(passo, ator, referencias)
                # A mesma entrega confirmada não gera outra mensagem ou consolidação.
            elif s["estado"] != "ativa" or passo["estado"] in ("concluida", "cancelada"):
                raise PermissionError("etapa encerrada")
            elif acao == "cancelar" and ator == "coordenador":
                # Ambas as revisões são obrigatórias. A perda de uma encerra a fila pendente.
                for nome, pendente in s["etapas"].items():
                    if pendente["estado"] != "concluida":
                        pendente["estado"] = "cancelada"
                        pendente["revisao"] += 1
                        _registrar(s, nome, "cancelamento")
                s["estado"] = "cancelada"
            elif passo["estado"] != "pronta":
                raise PermissionError("dependência pendente")
            elif acao == "transferir" and ator == "coordenador":
                anterior = passo["dono"]
                if etapa == "consolidacao" or destino not in (DONOS[etapa], "reserva") or destino == anterior:
                    raise PermissionError("destino indisponível")
                passo.update(dono=destino, revisao=passo["revisao"] + 1)
                _registrar(s, etapa, "transferencia", anterior)
            elif acao == "concluir":
                self._concluir(s, etapa, ator, referencias)
            else:
                raise PermissionError("ação indisponível")
            db.execute("UPDATE equipes SET dados=? WHERE chave=?", (json.dumps(s), self.chave))
        return self.ver()

    @staticmethod
    def _validar_resposta(passo, ator, referencias):
        if ator != passo["dono"]:
            raise PermissionError("responsável inválido")
        if referencias is not None and (type(referencias) not in (list, tuple)
                                        or conferir(tuple(passo["referencias"]), tuple(referencias))):
            raise ValueError("referências incompletas")

    def _concluir(self, s, nome, ator, referencias):
        passo = s["etapas"][nome]
        self._validar_resposta(passo, ator, referencias)
        if referencias is None:
            perfil = s["perfis"][ator]
            referencias = _simular(perfil, passo["referencias"])
            self._validar_resposta(passo, ator, referencias)
            s["metricas"]["chamadas_simuladas"] += 1
            s["metricas"]["unidades"] += UNIDADES[perfil["provedor"]]
        passo["estado"] = "concluida"
        _registrar(s, nome, "resposta", resposta=referencias)
        if nome == "consolidacao":
            achados = {m["etapa"]: m["referencias"] for m in s["mensagens"] if m["tipo"] == "resposta"}
            if achados != self.referencia:
                raise ValueError("pareceres divergentes")
            s.update(estado="concluida", achados=achados)
            s["metricas"].update(consolidacoes=1, igual_deterministico=True)
        _liberar(s)

    def executar(self):
        s = self.ver()
        while s["estado"] == "ativa":
            nome, passo = next((n, p) for n, p in s["etapas"].items() if p["estado"] == "pronta")
            s = self.agir("concluir", nome, passo["dono"], passo["pedido"])
        return s
