"""Livro de reservas e recibos para um controlador confiável por organização."""
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import stat
import time

from packages.core.estado import exigir_copia_em_memoria
from packages.security import protecao_local


def _exigir(ok):
    if not ok:
        raise ValueError("Escopo, política, saldo ou recibo indisponível.")


def _nome(s):
    _exigir(type(s) is str and re.fullmatch("[a-z0-9][a-z0-9._-]{0,79}", s))
    return s


def _numero(x, minimo=0, maximo=10**12):
    _exigir(type(x) is int and minimo <= x <= maximo)
    return x


def _json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _hash(*valores):
    return sha256(_json(valores).encode("ascii")).hexdigest()


def _inicio(agora, periodo):
    _exigir(periodo in ("dia", "semana", "mes"))
    dia = agora // 86400 * 86400
    data = datetime.fromtimestamp(dia, timezone.utc)
    return dia - 86400 * {"dia": 0, "semana": data.weekday(), "mes": data.day - 1}[periodo]


def _filtro(campos):
    _exigir(campos.keys() <= {"projeto", "grupo", "agente", "missao", "conta", "provedor", "dispositivo"})
    return {k: _nome(v) for k, v in campos.items()}


@dataclass(frozen=True)
class Rota:
    provedor: str
    modelo: str
    conta: str
    modalidade: str
    capacidade: int
    qualidade: int
    dados: str
    micros: int | None = None
    disponivel: bool = True

    def __post_init__(self):
        for v in (self.provedor, self.modelo, self.conta):
            _nome(v)
        _exigir(self.modalidade in ("local", "assinatura", "api", "executor"))
        _exigir(self.dados in ("publicos", "internos") and type(self.disponivel) is bool)
        _numero(self.capacidade, 1, 5)
        _numero(self.qualidade, 0, 100)
        if self.modalidade == "api":
            _numero(self.micros, 1)
        elif self.modalidade == "local":
            _exigir(_numero(self.micros) == 0)
        else:
            _exigir(self.micros is None)


def _uso(db, agora, periodo, filtro, excluir=""):
    filtros = _filtro(filtro)
    sql = "".join(" AND " + k + "=?" for k in filtros)
    r = db.execute("""SELECT count(*) turnos,
        count(*) FILTER(WHERE estado='reservada') reservas,
        count(*) FILTER(WHERE estado='enviada') enviadas,
        count(*) FILTER(WHERE estado='incerta') incertas,
        sum(tokens) tokens_medidos, count(*) FILTER(WHERE tokens IS NULL AND estado<>'reservada') sem_medicao,
        count(*) FILTER(WHERE tokens>teto) acima_reserva,
        coalesce(sum(CASE WHEN tokens>teto THEN tokens-teto ELSE 0 END),0) tokens_excedentes,
        count(*) FILTER(WHERE pago>estimado AND modalidade='api') acima_estimativa,
        coalesce(sum(CASE WHEN pago>estimado AND modalidade='api' THEN pago-estimado ELSE 0 END),0) micros_excedentes,
        coalesce(sum(coalesce(tokens,teto)),0) tokens_comprometidos,
        sum(estimado) micros_estimados, sum(pago) micros_comprovados,
        count(*) FILTER(WHERE pago IS NULL AND estado<>'reservada') sem_extrato,
        coalesce(sum(coalesce(pago,estimado)),0) micros_orcados,
        count(*) FILTER(WHERE pago IS NULL AND estimado IS NULL) sem_preco
        FROM recibos WHERE id<>? AND estado NOT IN ('cancelada','reutilizada')
        AND (instante>=? OR estado IN ('reservada','enviada','incerta'))""" + sql,
        (excluir, _inicio(agora, periodo), *filtros.values())).fetchone()
    return dict(r)


def _saldo(db, agora, dados, excluir=""):
    global_definido = False
    for limite in db.execute("SELECT * FROM limites"):
        filtro = json.loads(limite["filtro"])
        if not all(dados[k] == v for k, v in filtro.items()):
            continue
        uso = _uso(db, agora, limite["periodo"], filtro, excluir)
        if not filtro:
            global_definido = True
        if uso["turnos"] >= limite["turnos"]:
            return False
        if limite["tokens"] is not None and uso["tokens_comprometidos"] + dados["teto"] > limite["tokens"]:
            return False
        if limite["micros"] is not None and dados["estimado"] is not None:
            if uso["micros_orcados"] + dados["estimado"] > limite["micros"]:
                return False
    if dados["modalidade"] == "api":
        return bool(db.execute("SELECT 1 FROM limites WHERE filtro='{}' AND micros IS NOT NULL").fetchone())
    return global_definido


def nome_banco(organizacao):
    return "consumo-" + _hash(organizacao) + ".sqlite"


def preparar_copia(db, organizacao, projetos):
    """Preserva recibos históricos e descarta autorizações e respostas da cópia."""
    exigir_copia_em_memoria(db)
    _exigir(db.execute("SELECT org FROM controle").fetchall() == [(_hash(organizacao),)])
    _exigir(all(p in projetos for p, in db.execute("SELECT DISTINCT projeto FROM recibos")))
    _exigir(not db.execute("SELECT 1 FROM recibos WHERE estado IN ('enviada','reservada')").fetchone())
    db.execute("UPDATE recibos SET resultado=NULL,validade=0")
    db.execute("DELETE FROM politicas")
    if db.execute("PRAGMA user_version").fetchone()[0] == 2:
        db.execute("DELETE FROM vinculos")
    for filtro, in db.execute("SELECT filtro FROM limites"):
        dados = json.loads(filtro)
        _exigir(type(dados) is dict and ("projeto" not in dados or dados["projeto"] in projetos))


class Consumo:
    """Transações centralizadas. Chamadas a provedores e contratação de planos ficam no controlador."""

    def __init__(self, pasta, organizacao, *, relogio=time.time):
        raiz = Path(pasta)
        _exigir(raiz.is_dir() and not raiz.is_symlink() and not raiz.is_junction())
        self.org = _hash(_nome(organizacao))
        self.arquivo = raiz / ("consumo-" + self.org + ".sqlite")
        self.relogio = relogio

    def conferir_restauracao(self):
        _exigir(self.arquivo.is_file() and self.arquivo.with_suffix(".sqlite.v1").is_file())
        with self._db():
            pass

    @contextmanager
    def _db(self):
        for sufixo in ("", "-journal", "-wal", "-shm", ".v1"):
            p = self.arquivo.with_name(self.arquivo.name + sufixo)
            # O SQLite pode apagar o journal ao concluir outra transação.
            # Uma única leitura sem seguir links evita disputar exists/is_file/stat.
            try:
                info = p.lstat()
            except FileNotFoundError:
                continue
            _exigir(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                    and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
        marca = self.arquivo.with_name(self.arquivo.name + ".v1")
        _exigir(not marca.exists() or self.arquivo.is_file())
        with closing(sqlite3.connect(self.arquivo, timeout=10)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            if marca.exists():
                nomes = {r[0] for r in db.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
                esquema = db.execute("PRAGMA user_version").fetchone()[0]
                _exigir(esquema in (0, 2))
                _exigir(nomes == {"controle", "limites", "politicas", "recibos"} |
                        ({"vinculos"} if esquema == 2 else set()))
            db.execute("CREATE TABLE IF NOT EXISTS controle(org TEXT PRIMARY KEY, agora INTEGER) STRICT")
            db.execute("""CREATE TABLE IF NOT EXISTS limites(filtro TEXT, periodo TEXT, turnos INTEGER,
                       tokens INTEGER, micros INTEGER, PRIMARY KEY(filtro,periodo)) STRICT""")
            db.execute("""CREATE TABLE IF NOT EXISTS politicas(escopo TEXT PRIMARY KEY, revisao INTEGER,
                       rotas TEXT, validade INTEGER, ttl INTEGER) STRICT""")
            db.execute("""CREATE TABLE IF NOT EXISTS recibos(
                       id TEXT PRIMARY KEY, projeto TEXT, grupo TEXT, agente TEXT, missao TEXT,
                       dispositivo TEXT, pista TEXT, cache TEXT, validade INTEGER, resultado BLOB,
                       politica INTEGER, provedor TEXT, modelo TEXT, conta TEXT, modalidade TEXT,
                       instante INTEGER, estado TEXT, teto INTEGER, tokens INTEGER,
                       estimado INTEGER, pago INTEGER, extrato TEXT UNIQUE, origem TEXT) STRICT""")
            db.execute("CREATE INDEX IF NOT EXISTS recente ON recibos(cache,validade)")
            if not marca.exists():
                db.execute("INSERT INTO controle SELECT ?,0 WHERE NOT EXISTS (SELECT 1 FROM controle)", (self.org,))
            anterior, = db.execute("SELECT org,agora FROM controle").fetchall()
            _exigir(anterior["org"] == self.org)
            agora = max(_numero(int(self.relogio()), 0, 10**11), anterior["agora"])
            db.execute("UPDATE controle SET agora=?", (agora,))
            db.execute("UPDATE recibos SET resultado=NULL WHERE resultado IS NOT NULL AND validade<=?", (agora,))
            db.execute("""UPDATE recibos SET estado=CASE estado WHEN 'reservada' THEN 'cancelada' ELSE 'incerta' END
                        WHERE estado IN ('reservada','enviada') AND instante+300<=?""", (agora,))
            yield db, agora
            if not marca.exists():
                marca.touch(exist_ok=False)

    def limitar(self, periodo, turnos, *, tokens=None, micros=None, **filtro):
        _inicio(0, periodo)
        valores = [_json(_filtro(filtro)), periodo, _numero(turnos),
                   None if tokens is None else _numero(tokens), None if micros is None else _numero(micros)]
        with self._db() as (db, _):
            db.execute("INSERT OR REPLACE INTO limites VALUES(?,?,?,?,?)", valores)

    @staticmethod
    def _saldos(db, agora, filtros):
        """Calcula cada limite compartilhado uma vez por leitura do livro."""
        saldos = [{"dia": {}, "semana": {}, "mes": {}} for _ in filtros]
        for limite in db.execute("SELECT * FROM limites"):
            periodo = limite["periodo"]
            alvo = json.loads(limite["filtro"])
            afetados = [s[periodo] for s, f in zip(saldos, filtros) if alvo.items() <= f.items()]
            if not afetados:
                continue
            total = _uso(db, agora, periodo, alvo)
            for campo, medida in (("turnos", "turnos"), ("tokens", "tokens_comprometidos"),
                                  ("micros", "micros_orcados")):
                if limite[campo] is not None:
                    livre = max(0, limite[campo] - total[medida])
                    for tetos in afetados:
                        tetos[campo] = min(livre, tetos.get(campo, livre))
        return saldos

    @staticmethod
    def _efetivos(saldos):
        return {campo: min((s[campo] for s in saldos.values() if campo in s), default=None)
                for campo in ("turnos", "tokens", "micros")}

    def consolidar(self, **filtro):
        """Uma transação para consultar os três períodos e todos os tetos aplicáveis."""
        filtro = _filtro(filtro)
        with self._db() as (db, agora):
            periodos = {}
            saldos, = self._saldos(db, agora, [filtro])
            for periodo in ("dia", "semana", "mes"):
                uso = _uso(db, agora, periodo, filtro)
                orcado = uso.pop("micros_orcados")
                uso["micros_comprometidos"] = None if uso["sem_preco"] else orcado
                periodos[periodo] = dict(uso, inicio_utc=_inicio(agora, periodo), saldos=saldos[periodo])
            return dict(instante=agora, periodos=periodos, disponiveis=self._efetivos(saldos),
                        franquia_externa=None)

    def resumo(self, periodo, **filtro):
        with self._db() as (db, agora):
            uso = _uso(db, agora, periodo, filtro)
            regra = db.execute("SELECT * FROM limites WHERE periodo=? AND filtro=?",
                               (periodo, _json(filtro))).fetchone()
            for campo, medida in (("turnos", "turnos"), ("micros", "micros_orcados"),
                                 ("tokens", "tokens_comprometidos")):
                uso[campo + "_disponiveis"] = (max(0, regra[campo] - uso[medida])
                                              if regra and regra[campo] is not None else None)
            reservados = uso.pop("micros_orcados")
            uso["micros_comprometidos"] = None if uso["sem_preco"] else reservados
            return uso

    def autorizar(self, escopo, principal, *, alternativas=(), validade, ttl=0):
        """Escopo é (projeto, grupo, agente). Listar alternativas significa autorizar sua seleção."""
        chave = self._escopo(escopo)
        _exigir(type(principal) is Rota and type(alternativas) is tuple and len(alternativas) <= 7)
        _exigir(all(type(r) is Rota and r.modalidade == principal.modalidade for r in alternativas))
        rotas = _json([asdict(r) for r in (principal, *alternativas)])
        _numero(ttl, 0, 86400)
        with self._db() as (db, agora):
            _numero(validade, agora + 1, 10**11)
            if db.execute("PRAGMA user_version").fetchone()[0] == 2:
                _exigir(not db.execute("SELECT 1 FROM vinculos WHERE escopo=?", (chave,)).fetchone())
            db.execute("""INSERT INTO politicas VALUES(?,1,?,?,?) ON CONFLICT(escopo) DO UPDATE SET
                       revisao=revisao+1,rotas=excluded.rotas,validade=excluded.validade,ttl=excluded.ttl""",
                       (chave, rotas, validade, ttl))

    def revogar(self, escopo):
        with self._db() as (db, _):
            self._sem_vinculo(db, escopo)
            db.execute("UPDATE politicas SET revisao=revisao+1, validade=0 WHERE escopo=?", (self._escopo(escopo),))

    def _sem_vinculo(self, db, escopo):
        if db.execute("PRAGMA user_version").fetchone()[0] == 2:
            _exigir(not db.execute("SELECT 1 FROM vinculos WHERE escopo=?", (self._escopo(escopo),)).fetchone())

    def _escopo(self, escopo):
        _exigir(type(escopo) is tuple and len(escopo) == 3)
        return _hash(self.org, *map(_nome, escopo))

    def _politica(self, db, agora, escopo):
        p = db.execute("SELECT * FROM politicas WHERE escopo=? AND validade>?",
                       (self._escopo(escopo), agora)).fetchone()
        _exigir(p)
        if db.execute("PRAGMA user_version").fetchone()[0] == 2:
            vinculo = db.execute("SELECT * FROM vinculos WHERE escopo=?", (p["escopo"],)).fetchone()
            if vinculo:
                self._verificar_vinculo(vinculo, p)
        return p

    def _verificar_vinculo(self, vinculo, politica):
        raise ValueError("Use o controlador autenticado para uma conta vinculada.")

    def _id(self, escopo, missao, chave):
        return _hash(self._escopo(escopo), _nome(missao), _nome(chave))

    @staticmethod
    def _pista(*, dispositivo, fonte, digest, dados, complexidade, qualidade, teto,
               reutilizar=False, modalidade=None):
        _nome(dispositivo)
        _nome(fonte)
        _exigir(type(digest) is str and re.fullmatch("[0-9a-f]{64}", digest))
        _exigir(type(reutilizar) is bool and dados in ("publicos", "internos"))
        _numero(teto)
        _numero(complexidade, 1, 5)
        _numero(qualidade, 0, 100)
        return _hash(fonte, digest, dados, complexidade, qualidade, teto, reutilizar, modalidade)

    def reservar(self, escopo, missao, chave, *, dispositivo, fonte, digest, dados, complexidade,
                 qualidade, teto, reutilizar=False, modalidade=None):
        """Digest cobre operação, parâmetros e versão. Uma chave nunca cria dois despachos."""
        identidade = self._id(escopo, missao, chave)
        pista = self._pista(dispositivo=dispositivo, fonte=fonte, digest=digest, dados=dados,
                            complexidade=complexidade, qualidade=qualidade, teto=teto,
                            reutilizar=reutilizar, modalidade=modalidade)
        with self._db() as (db, agora):
            politica = self._politica(db, agora, escopo)
            anterior = db.execute("SELECT * FROM recibos WHERE id=?", (identidade,)).fetchone()
            if anterior:
                _exigir(anterior["pista"] == pista)
                return self._publico(anterior)
            revisao = politica["revisao"]
            cache = _hash(self._escopo(escopo), revisao, pista)
            origem = None
            candidatas = [Rota(**r) for r in json.loads(politica["rotas"])]
            _exigir(modalidade is None or candidatas[0].modalidade == modalidade)
            _exigir(teto > 0 or candidatas[0].modalidade == "local")
            if reutilizar and politica["ttl"]:
                origem = db.execute("""SELECT * FROM recibos WHERE cache=? AND validade>? AND resultado IS NOT NULL
                                      AND estado IN ('confirmada','conciliada') ORDER BY instante DESC LIMIT 1""",
                                    (cache, agora)).fetchone()
            valores = dict(id=identidade, projeto=escopo[0], grupo=escopo[1], agente=escopo[2], missao=missao,
                           dispositivo=dispositivo, pista=pista, cache=cache, politica=revisao, instante=agora,
                           validade=min(agora + politica["ttl"], politica["validade"]) if reutilizar else 0,
                           estado="reservada", teto=teto, origem=None)
            if origem:
                valores.update(estado="reutilizada", origem=origem["id"], validade=origem["validade"],
                               provedor=origem["provedor"], modelo=origem["modelo"], conta=origem["conta"],
                               modalidade=origem["modalidade"], estimado=None)
            else:
                def criterio(r):
                    return r.micros is None, r.micros or 0, -r.qualidade

                for r in sorted(candidatas, key=criterio):
                    if not r.disponivel or r.capacidade < complexidade or r.qualidade < qualidade:
                        continue
                    if dados == "internos" and r.dados != "internos":
                        continue
                    valores.update(provedor=r.provedor, modelo=r.modelo, conta=r.conta,
                                   modalidade=r.modalidade, estimado=r.micros)
                    if _saldo(db, agora, valores):
                        break
                else:
                    raise ValueError("Nenhuma rota disponível dentro dos limites.")
            db.execute("""INSERT INTO recibos(id,projeto,grupo,agente,missao,dispositivo,pista,cache,politica,
                          instante,validade,estado,teto,origem,provedor,modelo,conta,modalidade,estimado) VALUES
                          (:id,:projeto,:grupo,:agente,:missao,:dispositivo,:pista,:cache,:politica,:instante,
                          :validade,:estado,:teto,:origem,:provedor,:modelo,:conta,:modalidade,:estimado)""", valores)
            return self._publico(db.execute("SELECT * FROM recibos WHERE id=?", (identidade,)).fetchone())

    @staticmethod
    def _publico(r):
        _exigir(r)
        return {k: r[k] for k in ("id", "estado", "provedor", "modelo", "conta", "modalidade",
                                  "politica", "instante", "estimado", "pago", "tokens", "origem")}

    def consultar(self, escopo, missao, chave):
        with self._db() as (db, _):
            return self._publico(db.execute("SELECT * FROM recibos WHERE id=?",
                                            (self._id(escopo, missao, chave),)).fetchone())

    def despachar(self, escopo, missao, chave):
        """Somente o retorno bem-sucedido desta transição autoriza uma chamada."""
        with self._db() as (db, agora):
            p = self._politica(db, agora, escopo)
            identidade = self._id(escopo, missao, chave)
            r = db.execute("SELECT * FROM recibos WHERE id=?", (identidade,)).fetchone()
            _exigir(r and r["estado"] == "reservada" and r["politica"] == p["revisao"])
            _exigir(_saldo(db, agora, r, identidade))
            db.execute("UPDATE recibos SET estado='enviada', instante=? WHERE id=?", (agora, identidade))
            return {**self._publico(r), "estado": "enviada", "instante": agora, "teto": r["teto"]}

    def finalizar(self, escopo, missao, chave, estado, *, tokens=None, valor=None):
        _exigir(estado in ("cancelada", "incerta", "confirmada"))
        if tokens is not None:
            _numero(tokens)
        if valor is not None:
            _numero(valor, -10**12)
        _exigir(estado == "confirmada" or (tokens is None and valor is None))
        with self._db() as (db, agora):
            self._sem_vinculo(db, escopo)
            identidade = self._id(escopo, missao, chave)
            r = db.execute("SELECT * FROM recibos WHERE id=?", (identidade,)).fetchone()
            esperado = "reservada" if estado == "cancelada" else "enviada"
            _exigir(r and r["estado"] == esperado)
            resultado = None
            if valor is not None and r["validade"] > agora:
                resultado = protecao_local.selar(str(valor).encode(), _hash(identidade, r["cache"]).encode())
            db.execute("UPDATE recibos SET estado=?, tokens=?, resultado=? WHERE id=?",
                       (estado, tokens, resultado, identidade))

    def ler(self, escopo, missao, chave):
        """Revalida o escopo e o prazo original antes de abrir um inteiro derivado."""
        with self._db() as (db, agora):
            p = self._politica(db, agora, escopo)
            r = db.execute("SELECT * FROM recibos WHERE id=?", (self._id(escopo, missao, chave),)).fetchone()
            _exigir(r and r["politica"] == p["revisao"] and r["validade"] > agora)
            if r["estado"] == "reutilizada":
                r = db.execute("SELECT * FROM recibos WHERE id=? AND cache=?", (r["origem"], r["cache"])).fetchone()
            _exigir(r and r["estado"] in ("confirmada", "conciliada") and r["resultado"] is not None)
            return int(protecao_local.abrir(r["resultado"], _hash(r["id"], r["cache"]).encode()))

    def conciliar(self, escopo, missao, chave, *, conta, provedor, referencia, micros, tokens=None):
        """O controlador confere o extrato externo antes de fornecer a referência à transação."""
        with self._db() as (db, _):
            self._sem_vinculo(db, escopo)
            self._conciliar(db, self._id(escopo, missao, chave), conta, provedor, referencia, micros, tokens)

    @staticmethod
    def _conciliar(db, identidade, conta, provedor, referencia, micros, tokens):
        _numero(micros)
        if tokens is not None:
            _numero(tokens)
        extrato = _hash(_nome(conta), _nome(provedor), _nome(referencia))
        r = db.execute("SELECT * FROM recibos WHERE id=?", (identidade,)).fetchone()
        _exigir(r and r["conta"] == conta and r["provedor"] == provedor)
        _exigir(tokens is None or r["tokens"] in (None, tokens))
        if r["estado"] == "conciliada":
            _exigir(r["extrato"] == extrato and r["pago"] == micros and tokens in (None, r["tokens"]))
            return
        _exigir(r["estado"] in ("confirmada", "incerta"))
        _exigir(not db.execute("SELECT 1 FROM recibos WHERE extrato=?", (extrato,)).fetchone())
        db.execute("""UPDATE recibos SET estado='conciliada', pago=?, tokens=coalesce(tokens,?), extrato=?
                      WHERE id=?""", (micros, tokens, extrato, identidade))

    def somar(self, escopo, missao, chave, *, dispositivo, fonte, valores):
        """Alternativa determinística local para totais inteiros de uma fonte já autorizada."""
        _exigir(type(valores) is list and 1 <= len(valores) <= 1000)
        for v in valores:
            _numero(v, -10**9, 10**9)
        argumentos = (escopo, missao, chave)
        r = self.reservar(*argumentos, dispositivo=dispositivo, fonte=fonte, digest=_hash("soma-v1", valores),
                          dados="internos", complexidade=1, qualidade=100, teto=0, reutilizar=True,
                          modalidade="local")
        if r["estado"] != "reservada":
            return self.ler(*argumentos)
        self.despachar(*argumentos)
        soma = sum(valores)
        self.finalizar(*argumentos, "confirmada", tokens=0, valor=soma)
        return soma
