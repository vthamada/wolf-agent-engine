"""Fila persistente compartilhada pelo Estúdio e pelo trabalhador de operações locais."""
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import json
import re
import sqlite3
import stat
import time

_AGENTES = ("Nina", "Lia", "Caio", "Iris", "Atlas")
_GRUPOS = ("alpha", "beta")
# Referências fictícias de conta, modelo, modalidade e nível de complexidade suportado.
_ROTAS = {"local": ("estacao", "regras-v1", "local", 2),
          "plano": ("piloto", "analise-v1", "assinatura", 2),
          "plano-b": ("piloto-b", "analise-v2", "assinatura", 2),
          "api": ("laboratorio", "analise-v3", "api", 2)}
_FINAIS = ("concluida", "rejeitada", "cancelada", "bloqueada")
_ACOES = {"pronta": ["avancar", "pausar", "cancelar"], "pausada": ["retomar", "cancelar"],
          "aprovacao": ["aprovar", "rejeitar", "cancelar"], "espera": ["pausar", "cancelar"],
          "incerta": ["conciliar"], "executando": ["cancelar"]}
_PRAZO = 60
_MAX_TENTATIVAS = 18
_MAX_REVISOES = 2

_SQL = (
    """CREATE TABLE controle(org TEXT, projeto TEXT, instante INTEGER, teto INTEGER) STRICT""",
    """CREATE TABLE limites(escopo TEXT, chave TEXT, periodo TEXT, teto INTEGER,
       PRIMARY KEY(escopo,chave,periodo)) STRICT""",
    """CREATE TABLE perfis(agente TEXT PRIMARY KEY, principal TEXT, alternativa TEXT,
       concorrencia INTEGER) STRICT""",
    """CREATE TABLE rotas(provedor TEXT PRIMARY KEY, disponivel INTEGER, falhas INTEGER, ate INTEGER) STRICT""",
    """CREATE TABLE agenda(chave TEXT PRIMARY KEY, grupo TEXT, inicio INTEGER, intervalo INTEGER,
       fim INTEGER, limite INTEGER, ativa INTEGER) STRICT""",
    """CREATE TABLE missoes(id INTEGER PRIMARY KEY, evento TEXT UNIQUE, grupo TEXT, prioridade INTEGER,
       agenda TEXT REFERENCES agenda(chave), solo INTEGER, validade INTEGER, versao INTEGER, estado TEXT,
       alerta TEXT, plano TEXT, proxima INTEGER) STRICT""",
    """CREATE TABLE recibos(seq INTEGER PRIMARY KEY, missao INTEGER REFERENCES missoes(id), etapa TEXT,
       agente TEXT, instante INTEGER, estado TEXT, provedor TEXT, conta TEXT, modelo TEXT, modalidade TEXT,
       prazo INTEGER, entrada INTEGER, saida INTEGER, valor INTEGER) STRICT""",
    """CREATE UNIQUE INDEX uma_entrega ON recibos(missao, etapa) WHERE estado='confirmada'""",
    """CREATE UNIQUE INDEX uma_execucao ON recibos(missao) WHERE estado IN ('reservada','enviada','incerta')""",
    """CREATE INDEX uso_por_data ON recibos(instante,estado)""",
    """CREATE TABLE eventos(seq INTEGER PRIMARY KEY, missao INTEGER REFERENCES missoes(id), instante INTEGER,
       estado TEXT, motivo TEXT) STRICT""",
)


_SERVICO = (
    """CREATE TABLE automacoes(chave TEXT PRIMARY KEY REFERENCES agenda(chave),
       tipo TEXT, responsavel TEXT, autorizado INTEGER, fuso TEXT, prioridade INTEGER,
       automatica INTEGER, revogada INTEGER, origem TEXT) STRICT""",
    """CREATE TABLE trabalhador(id INTEGER PRIMARY KEY CHECK(id=1), dono TEXT,
       ultimo INTEGER, parado INTEGER) STRICT""",
    """CREATE TABLE avaliacoes(ocorrencia TEXT PRIMARY KEY, chave TEXT REFERENCES automacoes(chave),
       instante INTEGER, resultado TEXT) STRICT""",
)


def _exigir(ok, aviso="Confira a operação e os limites do piloto."):
    if not ok:
        raise ValueError(aviso)


def _numero(n, baixo=1, alto=10**9):
    return type(n) is int and baixo <= n <= alto


def _arquivo_local(p):
    # O journal pode desaparecer entre duas consultas durante um commit concorrente.
    try:
        info = p.lstat()
    except FileNotFoundError:
        return
    _exigir(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
            not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def _codigo(texto):
    _exigir(type(texto) is str and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:-]{0,95}", texto))
    return sha256(texto.encode()).hexdigest()


def _passo(plano, nome, agente, deps=()):
    # Só pode referenciar passos anteriores. A restrição impede arestas cíclicas.
    _exigir(agente in _AGENTES and nome not in plano and len(plano) < _MAX_TENTATIVAS)
    _exigir(all(k in plano for k in deps))
    profundidade = 1 + max((plano[k]["nivel"] for k in deps), default=0)
    _exigir(profundidade <= 9)
    plano[nome] = dict(agente=agente, deps=list(deps), nivel=profundidade, falhas=0)


def _inicial(solo):
    plano = {}
    _passo(plano, "plano", "Nina")
    _passo(plano, "saldo", "Nina" if solo else "Lia", ["plano"])
    _passo(plano, "movimento", "Nina" if solo else "Caio", ["plano"])
    _passo(plano, "revisao-0", "Nina" if solo else "Atlas", ["saldo", "movimento"])
    return plano


def _simular(etapa, agente, dados):
    """Cada especialista vê apenas as entregas das dependências declaradas."""
    if etapa == "plano":
        return 12
    if etapa == "saldo":
        return dados["plano"] + 7 - 3
    if etapa == "movimento":
        return None if agente == "Caio" else 7 - 3  # falha conhecida antes de redistribuir
    if etapa.startswith("revisao-"):
        saldo, movimento = dados.values()
        return int(saldo != 14) + 2 * int(movimento != 2)
    if etapa.startswith("ajuste-"):
        return next(iter(dados.values())) - 2
    _exigir(etapa == "sintese" and list(dados.values()) == [14, 2, 0])
    return next(iter(dados.values()))


def _expandir(plano, etapa, solo):
    if not etapa.startswith("revisao-"):
        return True
    revisao = plano[etapa]
    pendencias = revisao["valor"]
    autores = revisao["deps"][:]
    if not pendencias:
        _passo(plano, "sintese", "Nina", autores + [etapa])
        return True
    ciclo = int(etapa.split("-")[1]) + 1
    if ciclo > _MAX_REVISOES:
        return False
    for i, nome in enumerate(("saldo", "movimento")):
        if pendencias & (1 << i):
            origem, chave = autores[i], f"ajuste-{nome}-{ciclo}"
            _passo(plano, chave, plano[origem]["agente"], [origem, etapa])
            autores[i] = chave
    _passo(plano, f"revisao-{ciclo}", "Nina" if solo else "Atlas", autores)
    return True


def _pendente(plano):
    for nome, p in plano.items():
        if "valor" not in p and all("valor" in plano[d] for d in p["deps"]):
            return nome, p
    return "", {}


def _periodo(agora, periodo):
    dia = agora // 86400 * 86400
    if periodo == "dia":
        return dia
    data = datetime.fromtimestamp(agora, timezone.utc)
    if periodo == "semana":
        return dia - data.weekday() * 86400
    if periodo == "mes":
        return dia - (data.day - 1) * 86400
    return 0


class Operacao:
    """Um arquivo por projeto sintético. A interface não controla o escopo ou o relógio."""

    def __init__(self, pasta, *, relogio=time.time, teto=240, organizacao="local", projeto="piloto"):
        _exigir(_numero(teto))
        raiz = Path(pasta)
        _exigir(not raiz.is_symlink() and not raiz.is_junction())
        raiz.mkdir(parents=True, exist_ok=True)
        self.escopo = (_codigo(organizacao), _codigo(projeto))
        self.arquivo = raiz / ("operacao-" + sha256("".join(self.escopo).encode()).hexdigest() + ".sqlite")
        self.relogio = relogio
        self.teto = teto

    @contextmanager
    def _abrir(self):
        for sufixo in ("", "-wal", "-shm", "-journal", ".v1"):
            p = self.arquivo.with_name(self.arquivo.name + sufixo)
            _arquivo_local(p)
        marca = self.arquivo.with_name(self.arquivo.name + ".v1")
        _exigir(not marca.exists() or self.arquivo.is_file(), "Restaure o livro de operações do projeto.")
        with closing(sqlite3.connect(self.arquivo, timeout=8)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            esquema = sorted(r[0] for r in db.execute("SELECT sql FROM sqlite_schema WHERE sql IS NOT NULL"))
            if not esquema:
                _exigir(not marca.exists())
                for sql in _SQL:
                    db.execute(sql)
                db.execute("INSERT INTO controle VALUES(?,?,0,?)", (*self.escopo, self.teto))
                db.executemany("INSERT INTO rotas VALUES(?,1,0,0)", [(k,) for k in _ROTAS])
                db.executemany("INSERT INTO perfis VALUES(?,?,NULL,1)",
                               [(a, "plano" if a in ("Nina", "Atlas") else "local") for a in _AGENTES])
            _exigir(not esquema or esquema in (sorted(_SQL), sorted(_SQL + _SERVICO)))
            controle, = db.execute("SELECT * FROM controle").fetchall()
            _exigir(tuple(controle)[:2] == self.escopo)
            agora = max(controle["instante"], int(self.relogio()))
            _exigir(_numero(agora, 0, 10**11))
            db.execute("UPDATE controle SET instante=?", (agora,))
            self._recuperar(db, agora)
            if not marca.exists():
                marca.touch(exist_ok=False)
            yield db, agora

    def perfil(self, agente, principal, alternativa=None, concorrencia=1):
        """Configuração pelo responsável local. Nenhuma conta é acessada."""
        _exigir(agente in _AGENTES and principal in _ROTAS and _numero(concorrencia, 1, 8))
        if alternativa is not None:
            _exigir(alternativa in _ROTAS and alternativa != principal
                    and _ROTAS[alternativa][2] == _ROTAS[principal][2])
        with self._abrir() as (db, _):
            db.execute("UPDATE perfis SET principal=?,alternativa=?,concorrencia=? WHERE agente=?",
                       (principal, alternativa, concorrencia, agente))

    def disponibilidade(self, provedor, disponivel):
        _exigir(provedor in _ROTAS and type(disponivel) is bool)
        with self._abrir() as (db, _):
            db.execute("UPDATE rotas SET disponivel=? WHERE provedor=?", (disponivel, provedor))

    def limitar(self, escopo, chave, periodo, teto):
        _exigir(escopo in ("projeto", "grupo", "agente", "missao") and periodo in ("dia", "semana", "mes"))
        _exigir((escopo == "projeto" and chave == "*") or (escopo == "grupo" and chave in _GRUPOS)
                or (escopo == "agente" and chave in _AGENTES) or (escopo == "missao" and _numero(chave)))
        _exigir(_numero(teto, 0))
        with self._abrir() as (db, _):
            db.execute("INSERT OR REPLACE INTO limites VALUES(?,?,?,?)", (escopo, str(chave), periodo, teto))

    def programar(self, nome, grupo, inicio, intervalo, fim, limite):
        """Simulação UTC acionada pelo operador. Nenhum serviço é instalado."""
        _exigir(grupo in _GRUPOS and _numero(inicio, 0, 10**11) and _numero(intervalo, 1, 31*86400)
                and _numero(fim, inicio + 1, 10**11) and _numero(limite, 1, 100))
        with self._abrir() as (db, _):
            db.execute("INSERT INTO agenda VALUES(?,?,?,?,?,?,1)", (_codigo(nome), grupo, inicio, intervalo, fim, limite))

    def disparar(self, nome):
        with self._abrir() as (db, agora):
            a = db.execute("SELECT * FROM agenda WHERE chave=?", (_codigo(nome),)).fetchone()
            _exigir(a and a["ativa"] and a["inicio"] <= agora < a["fim"])
            if db.execute("SELECT 1 FROM sqlite_schema WHERE name='automacoes'").fetchone():
                _exigir(not db.execute("SELECT 1 FROM automacoes WHERE chave=?", (a["chave"],)).fetchone())
            # Horários perdidos convergem na ocorrência mais recente.
            slot = (agora - a["inicio"]) // a["intervalo"]
            chave = sha256(f'{a["chave"]}/{slot}'.encode()).hexdigest()
            if not db.execute("SELECT 1 FROM missoes WHERE evento=?", (chave,)).fetchone():
                _exigir(db.execute("SELECT count(*) FROM missoes WHERE agenda=?", (a["chave"],)).fetchone()[0] < a["limite"])
                self._criar(db, agora, chave, a["grupo"], 1, False, a["fim"], a["chave"])
            return self._estado(db, agora)

    def revogar(self, nome):
        with self._abrir() as (db, agora):
            chave = _codigo(nome)
            _exigir(db.execute("UPDATE agenda SET ativa=0 WHERE chave=?", (chave,)).rowcount)
            for m in db.execute("SELECT * FROM missoes WHERE agenda=?", (chave,)).fetchall():
                if "cancelar" in _ACOES.get(m["estado"], ()):
                    self._cancelar(db, agora, m)

    @staticmethod
    def _criar(db, agora, chave, grupo, prioridade, solo, validade, agenda=None):
        anterior = db.execute("SELECT * FROM missoes WHERE evento=?", (chave,)).fetchone()
        if anterior:
            _exigir((anterior["grupo"], anterior["prioridade"], anterior["solo"]) == (grupo, prioridade, solo),
                    "O evento já pertence a outra configuração.")
            return
        missao = db.execute("""INSERT INTO missoes(evento,grupo,prioridade,agenda,solo,validade,versao,
                             estado,alerta,plano,proxima) VALUES(?,?,?,?,?,?,1,'pronta','',?,0)""",
                            (chave, grupo, prioridade, agenda, solo, validade, json.dumps(_inicial(solo)))).lastrowid
        db.execute("INSERT INTO eventos VALUES(NULL,?,?,?,?)", (missao, agora, "pronta", "Missão criada."))

    @staticmethod
    def _alterar(db, agora, mid, estado, alerta="", plano=None, proxima=0):
        db.execute("""UPDATE missoes SET versao=versao+1,estado=?,alerta=?,plano=coalesce(?,plano),proxima=?
                      WHERE id=?""", (estado, alerta, json.dumps(plano) if plano else None, proxima, mid))
        db.execute("INSERT INTO eventos VALUES(NULL,?,?,?,?)", (mid, agora, estado, alerta))

    def _cancelar(self, db, agora, m):
        mid = m["id"]
        db.execute("UPDATE recibos SET estado='liberada' WHERE missao=? AND estado='reservada'", (mid,))
        enviada = db.execute("SELECT 1 FROM recibos WHERE missao=? AND estado='enviada'", (mid,)).fetchone()
        self._alterar(db, agora, mid, "cancelando" if enviada else "cancelada", "Novos envios suspensos.")

    def _recuperar(self, db, agora):
        for r in db.execute("""SELECT * FROM recibos WHERE estado IN ('reservada','enviada')
                               AND prazo<=?""", (agora,)).fetchall():
            incerta = r["estado"] == "enviada"
            db.execute("UPDATE recibos SET estado=? WHERE seq=?", ("incerta" if incerta else "liberada", r["seq"]))
            self._alterar(db, agora, r["missao"], "incerta" if incerta else "pronta",
                          "Confira a tentativa sem resposta." if incerta else "Reserva sem envio liberada.")
        for m in db.execute("""SELECT * FROM missoes WHERE estado IN
                           ('pronta','pausada','aprovacao','executando','espera') AND validade<=?""",
                            (agora,)).fetchall():
            self._cancelar(db, agora, m)
        for m in db.execute("SELECT id FROM missoes WHERE estado='espera' AND proxima<=?", (agora,)).fetchall():
            self._alterar(db, agora, m["id"], "pronta")

    @staticmethod
    def _rota(db, agora, agente, etapa, agenda):
        perfil = db.execute("SELECT * FROM perfis WHERE agente=?", (agente,)).fetchone()
        nivel = 2 if etapa.startswith("revisao") or etapa == "sintese" else 1
        for nome in (perfil["principal"], perfil["alternativa"]):
            if nome is None:
                continue
            _, _, modo, capacidade = _ROTAS[nome]
            if (capacidade < nivel or (agenda and modo != "local")
                    or modo != _ROTAS[perfil["principal"]][2]):
                continue
            if db.execute("SELECT 1 FROM rotas WHERE provedor=? AND disponivel=1 AND ate<=?",
                          (nome, agora)).fetchone():
                return nome
        return None

    @staticmethod
    def _saldo(db, agora, m, agente, excluir=0):
        filtros = {"grupo": m["grupo"], "agente": agente, "missao": str(m["id"]), "projeto": "*"}
        limites = [("projeto", "*", "total", db.execute("SELECT teto FROM controle").fetchone()[0]),
                   ("missao", str(m["id"]), "total", _MAX_TENTATIVAS), *db.execute("SELECT * FROM limites")]
        for escopo, chave, periodo, teto in limites:
            if filtros[escopo] != chave:
                continue
            sql = {"projeto": "", "grupo": "AND m.grupo=?", "agente": "AND r.agente=?",
                   "missao": "AND r.missao=?"}[escopo]
            n = db.execute("""SELECT count(*) FROM recibos r JOIN missoes m ON m.id=r.missao
                              WHERE r.estado!='liberada' AND r.seq!=? AND
                              (r.instante>=? OR r.estado IN ('incerta','reservada','enviada')) """ + sql,
                           (excluir, _periodo(agora, periodo), *((chave,) if sql else ()))).fetchone()[0]
            if n >= teto:
                return False
        return True

    def _reservar(self, db, agora, m):
        etapa, passo = _pendente(json.loads(m["plano"]))
        agente = passo["agente"]
        n = db.execute("""SELECT count(*) FROM recibos WHERE agente=?
                          AND estado IN ('reservada','enviada','incerta')""", (agente,)).fetchone()[0]
        limite = db.execute("SELECT concorrencia FROM perfis WHERE agente=?", (agente,)).fetchone()[0]
        if n >= limite:
            return None, "Especialista ocupado ou com tentativa incerta."
        if not self._saldo(db, agora, m, agente):
            return None, "Limite de turnos atingido."
        provedor = self._rota(db, agora, agente, etapa, m["agenda"])
        if not provedor:
            return None, "Sem provedor disponível na modalidade autorizada."
        conta, modelo, modalidade, _ = _ROTAS[provedor]
        seq = db.execute("""INSERT INTO recibos VALUES(NULL,?,?,?,?,'reservada',?,?,?,?,?,NULL,NULL,NULL)""",
                         (m["id"], etapa, agente, agora, provedor, conta, modelo, modalidade, agora+_PRAZO)).lastrowid
        self._alterar(db, agora, m["id"], "executando")
        return seq, ""

    def _iniciar(self, seq, *, validar=None):
        with self._abrir() as (db, agora):
            r = db.execute("SELECT * FROM recibos WHERE seq=? AND estado='reservada'", (seq,)).fetchone()
            if not r:
                return None
            m = db.execute("SELECT * FROM missoes WHERE id=?", (r["missao"],)).fetchone()
            etapa, agente = r["etapa"], r["agente"]
            if validar is not None and not validar(db, agora, m):
                db.execute("UPDATE recibos SET estado='liberada' WHERE seq=?", (seq,))
                self._alterar(db, agora, m["id"], "pronta", "Trabalhador interrompido antes do envio.")
                return None
            if (not self._saldo(db, agora, m, agente, seq)
                    or self._rota(db, agora, agente, etapa, m["agenda"]) != r["provedor"]):
                db.execute("UPDATE recibos SET estado='liberada' WHERE seq=?", (seq,))
                self._alterar(db, agora, m["id"], "pausada", "Confira o saldo e o perfil antes de retomar.")
                return None
            plano = json.loads(m["plano"])
            db.execute("UPDATE recibos SET estado='enviada',prazo=? WHERE seq=?", (agora+_PRAZO, seq))
            return etapa, agente, {k: plano[k]["valor"] for k in plano[etapa]["deps"]}

    def _confirmar(self, seq, valor, *, validar_recibo=None, falha_confirmada=False):
        with self._abrir() as (db, agora):
            recuperada = validar_recibo is not None
            r = db.execute("SELECT * FROM recibos WHERE seq=? AND estado=?",
                           (seq, "incerta" if recuperada else "enviada")).fetchone()
            if r is None:
                _exigir(not recuperada, "Tentativa já tratada. Atualize a missão.")
                return self._estado(db, agora)
            m = db.execute("SELECT * FROM missoes WHERE id=?", (r["missao"],)).fetchone()
            if recuperada:
                _exigir((valor is None) is falha_confirmada and validar_recibo(db, agora, m, r))
            plano = json.loads(m["plano"])
            etapa, agente, provedor = r["etapa"], r["agente"], r["provedor"]
            passo = plano[etapa]
            # Contadores determinísticos de teste, sem preço ou tokens reais.
            entrada = None if recuperada else 10 + len(passo["deps"])
            saida = None if recuperada else (0 if valor is None else 2)
            db.execute("""UPDATE recibos SET estado=?,entrada=?,saida=?,valor=? WHERE seq=?""",
                       ("confirmada" if valor is not None else "falha", entrada, saida, valor, seq))
            estado, alerta, proxima = "pronta", "Recibo recuperado." if recuperada else "", 0
            if valor is None:
                passo["falhas"] += 1
                db.execute("""UPDATE rotas SET falhas=falhas+1,
                              ate=CASE WHEN falhas>=1 THEN ? ELSE ate END WHERE provedor=?""",
                           (agora+30, provedor))
                if agente == "Caio" and not m["solo"]:
                    passo["agente"], alerta = "Iris", "Falha confirmada. Iris assume a conferência."
                elif passo["falhas"] < 3:
                    estado, proxima = "espera", agora + 2 ** passo["falhas"]
                    alerta = "Falha confirmada. Aguarde a próxima tentativa."
                else:
                    estado, alerta = "bloqueada", "Limite atingido. Entrega ausente."
            else:
                db.execute("UPDATE rotas SET falhas=0 WHERE provedor=?", (provedor,))
                passo["valor"] = valor
                if not _expandir(plano, etapa, m["solo"]):
                    estado, alerta = "bloqueada", "Persistem divergências após duas revisões."
                elif etapa == "sintese":
                    estado, alerta = "aprovacao", "Confira o saldo de 14 livros antes de decidir."
                elif etapa.startswith("revisao-") and valor:
                    alerta = "Revisão pediu correção das divergências."
            if m["estado"] == "cancelando":
                estado, alerta = "cancelada", "Resposta registrada sem novos envios."
            self._alterar(db, agora, m["id"], estado, alerta, plano, proxima)
            return self._estado(db, agora)

    def executar(self, d):
        _exigir(type(d) is dict and type(d.get("acao")) is str)
        acao = d["acao"]
        with self._abrir() as (db, agora):
            if acao == "estado":
                _exigir(d.keys() == {"acao"})
                return self._estado(db, agora)
            if acao == "criar":
                _exigir({"acao", "evento", "grupo", "prioridade"} <= d.keys()
                        <= {"acao", "evento", "grupo", "prioridade", "solo"})
                _exigir(d["grupo"] in _GRUPOS and _numero(d["prioridade"], 1, 9)
                        and type(d.get("solo", False)) is bool)
                self._criar(db, agora, _codigo(d["evento"]), d["grupo"], d["prioridade"],
                            d.get("solo", False), agora+7*86400)
                return self._estado(db, agora)
            if acao == "proxima":
                _exigir(d.keys() == {"acao"})
                opcoes = db.execute("SELECT * FROM missoes WHERE estado='pronta' ORDER BY prioridade DESC,id").fetchall()
                _exigir(opcoes, "Nenhuma missão pronta.")
            else:
                _exigir(d.keys() == {"acao", "id", "versao"} and _numero(d["id"]) and _numero(d["versao"]))
                m = db.execute("SELECT * FROM missoes WHERE id=? AND versao=?", (d["id"], d["versao"])).fetchone()
                _exigir(m and acao in _ACOES.get(m["estado"], ()), "Atualize a missão antes de continuar.")
                if acao != "avancar":
                    if acao == "cancelar":
                        self._cancelar(db, agora, m)
                    elif acao == "conciliar":
                        db.execute("UPDATE recibos SET estado='conciliada' WHERE missao=? AND estado='incerta'", (m["id"],))
                        self._alterar(db, agora, m["id"], "bloqueada", "Tentativa contabilizada sem nova chamada.")
                    elif acao == "retomar" and m["proxima"] > agora:
                        self._alterar(db, agora, m["id"], "espera", proxima=m["proxima"])
                    else:
                        estado = dict(pausar="pausada", retomar="pronta", aprovar="concluida", rejeitar="rejeitada")[acao]
                        self._alterar(db, agora, m["id"], estado, proxima=m["proxima"])
                    return self._estado(db, agora)
                opcoes = [m]
            for m in opcoes:
                seq, motivo = self._reservar(db, agora, m)
                if seq is not None:
                    break
            else:
                raise ValueError(motivo)
        # A reserva e o início têm commits separados para que um corte deixe evidência.
        chamada = self._iniciar(seq)
        if chamada is None:
            return self.executar({"acao": "estado"})
        return self._confirmar(seq, _simular(*chamada))

    def _estado(self, db, agora):
        missoes = []
        for m in db.execute("SELECT * FROM missoes ORDER BY prioridade DESC,id DESC"):
            plano = json.loads(m["plano"])
            etapa, p = _pendente(plano)
            historico = [dict(r) for r in db.execute("""SELECT etapa,agente,estado,provedor,modalidade,conta,modelo,
                         entrada,saida,valor,instante FROM recibos WHERE missao=? ORDER BY seq""", (m["id"],))]
            missoes.append(dict(id=m["id"], versao=m["versao"], grupo=m["grupo"], prioridade=m["prioridade"], solo=bool(m["solo"]),
                                  estado=m["estado"], etapa=etapa or "decisao", agente=p.get("agente", "Operador"),
                                  alerta=m["alerta"], proxima=m["proxima"], acoes=_ACOES.get(m["estado"], [])[:],
                                  entregas=sum("valor" in v for v in plano.values()),
                                  tentativas=sum(r["estado"] != "liberada" for r in historico),
                                  resultado=plano.get("sintese", {}).get("valor"), historico=historico))
        uso = dict(db.execute("""SELECT teto,
                   (SELECT count(*) FROM recibos WHERE estado IN ('reservada','enviada','incerta')) reservado,
                   (SELECT count(*) FROM recibos WHERE estado IN ('confirmada','falha','conciliada')) consumido,
                   (SELECT count(*) FROM recibos WHERE estado IN ('incerta','conciliada')
                       OR (estado IN ('confirmada','falha') AND entrada IS NULL)) sem_medicao
                   FROM controle""").fetchone())
        return dict(missoes=missoes, uso=uso, agora=agora)
