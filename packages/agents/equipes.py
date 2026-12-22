"""Controlador durável de missões. O chamador autentica o ator e entrega os recibos externos."""
from contextlib import closing, contextmanager
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import time

from packages.core.estado import exigir_copia_em_memoria
from packages.security import protecao_local


def _exigir(ok):
    if not ok:
        raise ValueError("Operação da equipe indisponível, vencida ou sem autorização.")


def _id(valor):
    _exigir(type(valor) is str and re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,47}", valor))
    return valor


def _texto(valor):
    _exigir(type(valor) is str and valor.strip() and len(valor) <= 2000 and "\0" not in valor)
    return valor.strip()


def _limite(valor, teto):
    _exigir(type(valor) is int and 1 <= valor <= teto)
    return valor


def _bytes(valor):
    return json.dumps(valor, sort_keys=True, separators=(",", ":")).encode()


def _campos(d, nomes):
    _exigir(type(d) is dict and d.keys() == set(nomes.split()))


_CAMPOS = {
    "criar": "objetivo coordenador auditor especialistas etapas canais prazo teto rodadas",
    "mensagem": "destino texto", "atribuir": "etapa destino versao", "liberar": "etapa versao",
    "consultar": "destino texto", "iniciar_consulta": "consulta versao",
    "responder_consulta": "consulta tentativa desfecho texto",
    "conciliar_consulta": "consulta tentativa desfecho texto",
    "iniciar": "etapa versao", "responder": "etapa tentativa desfecho texto divergencia",
    "conciliar": "etapa tentativa desfecho texto divergencia",
    "corrigir": "etapa texto versao", "consolidar": "texto versao", "auditar": "favoravel texto versao",
    "decidir": "aprovar texto versao", "cancelar": "",
}
_FINAIS = ("aprovada", "rejeitada", "cancelada", "expirada")
_ABERTAS = ("pendente", "executando", "incerta")


def _validar_dependencias(dependencias):
    # Ordenação topológica também aceita dependências declaradas depois dos consumidores.
    niveis = {}
    while len(niveis) < len(dependencias):
        faltam = len(dependencias) - len(niveis)
        for k, deps in dependencias.items():
            if k not in niveis and all(dep in niveis for dep in deps):
                niveis[k] = 1 + max((niveis[dep] for dep in deps), default=0)
                _exigir(niveis[k] <= 8)
        _exigir(len(dependencias) - len(niveis) < faltam)


def _nova(d, operador, agora):
    pessoas = d["especialistas"]
    _exigir(type(pessoas) is list and 1 <= len(pessoas) <= 12)
    papeis = {operador: "operador", _id(d["coordenador"]): "coordenador", _id(d["auditor"]): "auditor"}
    papeis.update({_id(p): "especialista" for p in pessoas})
    _exigir(len(papeis) == 3 + len(pessoas))
    canais = d["canais"]
    _exigir(type(canais) is list and len(canais) <= 64)
    for par in canais:
        _exigir(type(par) is list and len(par) == 2 and par[0] != par[1] and
                all(papeis.get(_id(x)) in ("coordenador", "especialista") for x in par))
    _exigir(type(d["etapas"]) is list and 1 <= len(d["etapas"]) <= 32)
    etapas = {}
    for item in d["etapas"]:
        _campos(item, "id criterio responsavel deps risco")
        nome = _id(item["id"])
        deps = item["deps"]
        _exigir(nome not in etapas and type(item["risco"]) is bool and type(deps) is list
                and len(deps) <= 12 and all(_id(k) for k in deps) and len(set(deps)) == len(deps)
                and item["responsavel"] in pessoas)
        etapas[nome] = dict(item, criterio=_texto(item["criterio"]), estado="pendente", liberada=False,
                            tentativas=[], correcoes=[])
    _validar_dependencias({k: v["deps"] for k, v in etapas.items()})
    return dict(objetivo=_texto(d["objetivo"]), papeis=papeis, etapas=etapas, canais=canais,
                expira=agora+_limite(d["prazo"], 86400*7), teto=_limite(d["teto"], 128),
                rodadas=_limite(d["rodadas"], 6), turnos=0, estado="ativa", mensagens=[],
                versao=0, consolidacao=None, auditoria=None, decisao=None, historico=[], consultas={})


def _projecao(m, ator):
    papel = m["papeis"][ator]
    etapas = m["etapas"]
    saida = {k: m[k] for k in ("objetivo", "estado", "expira", "teto", "turnos", "versao")}
    saida["mensagens"] = [x for x in m["mensagens"] if ator in (x["autor"], x["destino"])]
    saida["consultas"] = {}
    for chave, item in m["consultas"].items():
        if ator in (item["autor"], item["destino"]):
            saida["consultas"][chave] = item
        elif papel != "especialista":
            saida["consultas"][chave] = {k: v for k, v in item.items()
                                         if k not in ("pergunta", "resposta", "motivo_incerteza")}
    saida["consultas_pendentes"] = [k for k, v in saida["consultas"].items() if v["estado"] in _ABERTAS]
    if papel == "especialista":
        minhas = {k: v for k, v in etapas.items() if v["responsavel"] == ator}
        saida["etapas"] = minhas
        saida["insumos"] = {dep: etapas[dep]["tentativas"][-1]["texto"]
                            for item in minhas.values() for dep in item["deps"]
                            if etapas[dep]["estado"] == "entregue"}
        return saida
    saida.update({k: m[k] for k in ("etapas", "historico", "consolidacao", "auditoria", "decisao")})
    saida["ausentes"] = [k for k, v in etapas.items() if v["estado"] != "entregue"]
    saida["divergencias"] = {k: v["tentativas"][-1]["divergencia"] for k, v in etapas.items()
                              if v["estado"] == "entregue" and v["tentativas"][-1]["divergencia"]}
    saida["intervencoes"] = [k for k, v in etapas.items() if v["estado"] == "incerta" or
                            (v["risco"] and not v["liberada"] and v["estado"] == "pendente")]
    return saida


def _corrigir(m, etapa, texto):
    etapas = m["etapas"]
    alvo = etapas[etapa]
    _exigir(alvo["estado"] == "entregue" and len(alvo["correcoes"]) < m["rodadas"])
    invalidar = {etapa}
    for _ in range(8):
        invalidar.update(k for k, v in etapas.items() if invalidar.intersection(v["deps"]))
    for k in invalidar:
        _exigir(etapas[k]["estado"] not in ("executando", "incerta"))
        etapas[k]["liberada"] = False
        if etapas[k]["estado"] == "entregue":
            etapas[k]["estado"] = "pendente"
    alvo["correcoes"].append(_texto(texto))
    m.update(estado="ativa", consolidacao=None, auditoria=None)


def _reservar(db, mid, chave, ator, m, limite):
    _exigir(m["turnos"] < m["teto"])
    _exigir(db.execute("SELECT count(*) FROM ocupacoes WHERE agente=?", (ator,)).fetchone()[0] < limite)
    db.execute("INSERT INTO ocupacoes VALUES(?,?,?)", (mid, chave, ator))
    m["turnos"] += 1
    return m["turnos"]


def _desocupar(db, mid, chave, ator):
    n = db.execute("DELETE FROM ocupacoes WHERE missao=? AND etapa=? AND agente=?",
                   (mid, chave, ator)).rowcount
    _exigir(n == 1)


def _consultar(m, d, ator, agora):
    destino = _id(d["destino"])
    consultas = m["consultas"]
    _exigir(m["papeis"].get(destino) == "especialista" and [ator, destino] in m["canais"]
            and [destino, ator] in m["canais"] and len(consultas) + len(m["mensagens"]) < 64
            and m["turnos"] < m["teto"])
    consultas[d["evento"]] = dict(autor=ator, destino=destino, pergunta=_texto(d["texto"]),
                                  instante=agora, estado="pendente")
    # As consultas ainda abertas são arestas de espera, inclusive durante a conciliação.
    esperas = {k: set() for k in m["papeis"]}
    for item in consultas.values():
        if item["estado"] in _ABERTAS:
            esperas[item["autor"]].add(item["destino"])
    _validar_dependencias(esperas)


def _atender_consulta(db, mid, d, m, ator, papel, agora, limite):
    chave = _id(d["consulta"])
    item = m["consultas"].get(chave)
    _exigir(item)
    vaga = "consulta:" + chave  # Dois pontos são proibidos nos identificadores de etapa.
    if d["acao"] == "iniciar_consulta":
        _exigir(m["estado"] == "ativa" and ator == item["destino"] and item["estado"] == "pendente")
        tentativa = _reservar(db, mid, vaga, ator, m, limite)
        item.update(estado="executando", tentativa=tentativa, inicio=agora)
        return
    resultado = d["desfecho"]
    _exigir(_limite(d["tentativa"], 128) == item.get("tentativa"))
    if d["acao"] == "conciliar_consulta":
        _exigir(papel == "operador" and item["estado"] == "incerta" and resultado in ("entregue", "falha"))
        item["conciliada_por"] = ator
    else:
        _exigir(ator == item["destino"] and item["estado"] == "executando"
                and resultado in ("entregue", "falha", "incerta"))
    item["estado"] = resultado
    if resultado == "incerta":
        item["motivo_incerteza"] = _texto(d["texto"])
    else:
        item.update(fim=agora, resposta=_texto(d["texto"]))
        _desocupar(db, mid, vaga, item["destino"])


def _interromper_consultas(m, agora):
    alterada = False
    for item in m["consultas"].values():
        if item["estado"] == "pendente" and m["estado"] in _FINAIS:
            item.update(estado="cancelada", fim=agora)
            alterada = True
        elif item["estado"] == "executando" and (agora >= item["inicio"] + 300 or m["estado"] in _FINAIS):
            item["estado"] = "incerta"
            alterada = True
    return alterada


def _responder(db, mid, d, m, etapa, ator, papel, agora):
    conciliar = d["acao"] == "conciliar"
    if conciliar:
        _exigir(papel == "operador" and etapa["estado"] == "incerta")
    else:
        _exigir(papel == "especialista" and ator == etapa["responsavel"] and etapa["estado"] == "executando")
    tentativa = etapa["tentativas"][-1]
    resultado = d["desfecho"]
    _exigir(_limite(d["tentativa"], 128) == tentativa["id"] and resultado in ("entregue", "falha", "incerta"))
    _exigir(not conciliar or resultado != "incerta")
    _exigir(d["divergencia"] == "" or (resultado == "entregue" and _texto(d["divergencia"])))
    if conciliar:
        tentativa["conciliada_por"] = ator
        tentativa["motivo_incerteza"] = tentativa.get("texto", "Sem confirmação no prazo")
    tentativa.update(desfecho=resultado, texto=_texto(d["texto"]), divergencia=d["divergencia"], fim=agora)
    etapa.update(estado=resultado, liberada=False)
    if resultado != "incerta":
        _desocupar(db, mid, d["etapa"], etapa["responsavel"])


def _mudar(db, mid, d, m, ator, papel, agora, limite):
    acao = d["acao"]
    if acao in ("iniciar_consulta", "responder_consulta", "conciliar_consulta"):
        _atender_consulta(db, mid, d, m, ator, papel, agora, limite)
        return
    etapa = m["etapas"].get(_id(d["etapa"])) if "etapa" in d else None
    _exigir("etapa" not in d or etapa)
    if acao in ("responder", "conciliar"):
        _responder(db, mid, d, m, etapa, ator, papel, agora)
        return
    _exigir(m["estado"] not in _FINAIS)
    if acao == "cancelar":
        _exigir(papel == "operador")
        m["estado"] = "cancelada"
        _interromper_consultas(m, agora)
        for v in m["etapas"].values():
            if v["estado"] == "executando":
                v["estado"] = v["tentativas"][-1]["desfecho"] = "incerta"
    elif acao == "mensagem":
        _exigir([ator, d["destino"]] in m["canais"] and len(m["mensagens"]) + len(m["consultas"]) < 64)
        m["mensagens"].append(dict(autor=ator, destino=d["destino"], texto=_texto(d["texto"]), instante=agora))
    elif acao == "corrigir":
        _exigir(papel == "coordenador" and m["estado"] in ("ativa", "revisao"))
        _corrigir(m, d["etapa"], d["texto"])
    elif acao == "auditar":
        _exigir(m["estado"] == "auditoria" and papel == "auditor" and type(d["favoravel"]) is bool)
        m.update(auditoria=_texto(d["texto"]), estado="decisao" if d["favoravel"] else "revisao")
    elif acao == "decidir":
        _exigir(papel == "operador" and m["estado"] == "decisao" and type(d["aprovar"]) is bool)
        m.update(estado="aprovada" if d["aprovar"] else "rejeitada", decisao=_texto(d["texto"]))
    else:
        _exigir(m["estado"] == "ativa")
        if acao == "consultar":
            _consultar(m, d, ator, agora)
        elif acao == "consolidar":
            _exigir(papel == "coordenador" and all(v["estado"] == "entregue" for v in m["etapas"].values())
                    and not any(v["estado"] in _ABERTAS for v in m["consultas"].values()))
            m.update(consolidacao=_texto(d["texto"]), estado="auditoria")
        elif acao == "atribuir":
            _exigir(papel == "coordenador" and etapa["estado"] in ("pendente", "falha")
                    and m["papeis"].get(_id(d["destino"])) == "especialista")
            etapa.update(responsavel=d["destino"], estado="pendente", liberada=False)
        elif acao == "liberar":
            _exigir(papel == "operador" and etapa["risco"] and etapa["estado"] == "pendente")
            etapa["liberada"] = True
        elif acao == "iniciar":
            _exigir(ator == etapa["responsavel"] and etapa["estado"] == "pendente"
                    and all(m["etapas"][dep]["estado"] == "entregue" for dep in etapa["deps"])
                    and (not etapa["risco"] or etapa["liberada"]))
            tentativa = _reservar(db, mid, d["etapa"], ator, m, limite)
            etapa["tentativas"].append(dict(id=tentativa, autor=ator, inicio=agora, desfecho="executando"))
            etapa["estado"] = "executando"
        else:
            raise ValueError("Ação indisponível.")


class Equipes:
    """Um banco por projeto. Credenciais e identidade não pertencem ao pedido."""

    def __init__(self, pasta, empresa, projeto, *, concorrencia=1, relogio=time.time):
        self.raiz = Path(pasta)
        self.escopo = (_id(empresa), _id(projeto))
        self.arquivo = self.raiz / nome_banco(self.escopo)
        self.relogio = relogio
        self.limite = _limite(concorrencia, 8)

    @staticmethod
    def _abrir(escopo, mid, rev, dados):
        contexto = _bytes(("equipes-v1", escopo, mid, rev))
        m = json.loads(protecao_local.abrir(dados, contexto))
        _exigir(m["versao"] == rev)
        m.setdefault("consultas", {})
        return m

    def _salvar(self, db, mid, m):
        contexto = _bytes(("equipes-v1", self.escopo, mid, m["versao"]))
        db.execute("INSERT OR REPLACE INTO missoes VALUES(?,?,?)",
                   (mid, m["versao"], protecao_local.selar(_bytes(m), contexto)))

    def conversas(self, vinculos, pedido):
        from packages.orchestration.entregas import Vinculos
        _exigir(type(vinculos) is Vinculos and vinculos.sessao.papel == "operador")
        vinculos.validar(self.raiz, self.escopo)
        alvo = None
        if pedido["acao"] == "reiniciar":
            alvo = _id(pedido["missao"])
            _exigir(type(pedido["geracao"]) is int)
        conversas = []
        with self._banco() as (db, _):
            for mid, rev, blob in db.execute("SELECT id,rev,dados FROM missoes ORDER BY id"):
                m = self._abrir(self.escopo, mid, rev, blob)
                canal = vinculos.projetar(mid, m, pedido["geracao"] if alvo == mid else None)
                if canal:
                    conversas.append(canal)
                    if alvo == mid:
                        alterada = m
            if alvo:
                _exigir(any(c["missao"] == alvo for c in conversas))
                self._salvar(db, alvo, alterada)
            vinculos.validar(self.raiz, self.escopo)
        return dict(conversas=conversas)

    def executar(self, pedido, *, ator, papel, vinculos=None):
        _id(ator)
        _exigir(papel in ("participante", "coordenador", "especialista", "operador", "auditor"))
        _exigir(type(pedido) is dict and type(pedido.get("acao")) is str)
        acao = pedido["acao"]
        consulta = acao == "estado"
        _exigir(consulta or acao in _CAMPOS)
        _campos(pedido, "acao missao" if consulta else "acao missao evento " + _CAMPOS[acao])
        mid = _id(pedido["missao"])
        if not consulta:
            _id(pedido["evento"])
        if vinculos is not None:
            from packages.orchestration.entregas import Vinculos
            _exigir(type(vinculos) is Vinculos)
            vinculos.validar(self.raiz, self.escopo)
            sessao = vinculos.sessao
            _exigir((acao == "criar" and sessao.papel == "gestor") or
                    (acao != "criar" and ator == sessao.nome and
                     (sessao.papel, papel) in (("operador", "participante"), ("supervisor", "operador"),
                                               ("auditor", "auditor"))))
        with self._banco() as (db, agora):
            return self._aplicar(db, agora, mid, pedido, ator, papel, vinculos)

    @contextmanager
    def _banco(self):
        _exigir(self.raiz.is_dir() and not self.raiz.is_symlink() and not self.raiz.is_junction())
        for fim in ("", "-journal", "-wal", "-shm"):
            alvo = self.arquivo.with_name(self.arquivo.name + fim)
            _exigir(not alvo.is_symlink() and (not alvo.exists() or alvo.is_file() and alvo.stat().st_nlink == 1))
        with closing(sqlite3.connect(self.arquivo, timeout=8)) as db, db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS projeto(escopo BLOB, limite INTEGER, instante INTEGER) STRICT")
            db.execute("CREATE TABLE IF NOT EXISTS missoes(id TEXT PRIMARY KEY, rev INTEGER, dados BLOB) STRICT")
            db.execute("""CREATE TABLE IF NOT EXISTS ocupacoes(missao TEXT, etapa TEXT, agente TEXT,
                        PRIMARY KEY(missao,etapa)) STRICT""")
            controle = db.execute("SELECT * FROM projeto").fetchall()
            agora = int(self.relogio())
            if not controle:
                db.execute("INSERT INTO projeto VALUES(?,?,?)", (_bytes(self.escopo), self.limite, agora))
            else:
                (escopo, limite, instante), = controle
                _exigir(escopo == _bytes(self.escopo) and self.limite == limite)
                agora = max(agora, instante)
                db.execute("UPDATE projeto SET instante=?", (agora,))
            yield db, agora

    def _aplicar(self, db, agora, mid, pedido, ator, papel, vinculos):
        acao = pedido["acao"]
        consulta = acao == "estado"
        row = db.execute("SELECT rev,dados FROM missoes WHERE id=?", (mid,)).fetchone()
        if row:
            m = self._abrir(self.escopo, mid, *row)
            _exigir("retornos" not in m or vinculos is not None)
            atribuido = m["papeis"].get(ator)
            if papel == "participante":
                _exigir(atribuido in ("coordenador", "especialista"))
                papel = atribuido
            _exigir(atribuido == papel)
        else:
            _exigir(acao == "criar" and papel == "operador")
            m = _nova(pedido, ator, agora)
        alterada = False
        if agora >= m["expira"] and m["estado"] not in _FINAIS:
            m["estado"] = "expirada"
            alterada = True
        if _interromper_consultas(m, agora):
            alterada = True
        for etapa in m["etapas"].values():
            if etapa["estado"] == "executando" and (agora >= etapa["tentativas"][-1]["inicio"]+300
                                                   or m["estado"] in _FINAIS):
                etapa["estado"] = etapa["tentativas"][-1]["desfecho"] = "incerta"
                alterada = True
        repetido = False
        if not consulta:
            evento = pedido["evento"]
            digest = sha256(_bytes((ator, papel, pedido))).hexdigest()
            recibo = next((h for h in m["historico"] if h["evento"] == evento), None)
            repetido = recibo is not None
            if repetido:
                _exigir(recibo["resumo"] == digest)
            else:
                _exigir(len(m["historico"]) < 1024 or acao in (
                    "responder", "conciliar", "cancelar", "responder_consulta", "conciliar_consulta"))
                if "versao" in pedido:
                    _exigir(type(pedido["versao"]) is int and pedido["versao"] == m["versao"] and not alterada)
                if row:
                    _exigir(acao != "criar")
                    _mudar(db, mid, pedido, m, ator, papel, agora, self.limite)
                if vinculos is not None:
                    vinculos.registrar(mid, m, pedido, ator, agora)
                m["historico"].append(dict(evento=evento, acao=acao, autor=ator, instante=agora,
                                           etapa=pedido.get("etapa"), resumo=digest))
                if "consulta" in pedido:
                    m["historico"][-1]["consulta"] = pedido["consulta"]
                alterada = True
        if alterada:
            m["versao"] += 1
            self._salvar(db, mid, m)
        return dict(_projecao(m, ator), repetido=repetido)


def nome_banco(escopo):
    return "equipes-" + sha256(_bytes(escopo)).hexdigest() + ".sqlite"


def transferir_copia(db, escopo, *, restaurando):
    """Converte somente uma cópia em memória, com o formato nativo do módulo."""
    exigir_copia_em_memoria(db)
    converter = protecao_local.selar if restaurando else protecao_local.abrir
    _exigir(db.execute("SELECT escopo FROM projeto").fetchall() == [(_bytes(escopo),)])
    _exigir(not db.execute("SELECT 1 FROM ocupacoes LIMIT 1").fetchone())
    for mid, rev, blob in db.execute("SELECT * FROM missoes").fetchall():
        dados = converter(blob, _bytes(("equipes-v1", escopo, mid, rev)))
        db.execute("UPDATE missoes SET dados=? WHERE id=?", (dados, mid))
