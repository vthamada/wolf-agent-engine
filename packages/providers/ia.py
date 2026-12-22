"""Homologação separada da coleta. Um livro por projeto, sem segredos nem conteúdo de mensagens."""

from contextlib import closing, contextmanager
from hashlib import sha256
import json
import re
import sqlite3
from uuid import uuid4

from wolf_engine import exclusive_worker
from packages.providers import contratos_ia, dupla_ia
from packages.agents import times


class ErroIA(ValueError):
    """Apenas mensagens fixas para apresentação local."""


def _custo(entrada, saida, preco):
    return (entrada * preco["entrada"] + saida * preco["saida"] + 999) // 1000


_AGENTES = ("integridade", "variacao")
_MAXIMO = 100_000_000
CATALOGO = {
    p: dict(modo="assinatura", modelo="padrão do cliente", entrada=None, saida=None, reserva=None)
    for p in ("codex", "claude-code", "antigravity")
}
for _p, _e, _s in (("openai", 100, 500), ("anthropic", 1000, 5000), ("gemini", 300, 2500)):
    _ref = dict(modo="api", modelo=contratos_ia.MODELOS[_p][0], entrada=_e, saida=_s)
    CATALOGO[_p] = dict(_ref, reserva=_custo(512, 128, _ref))

_SQL_V1 = (
    "CREATE TABLE origem(org TEXT, projeto TEXT, formato INTEGER) STRICT",
    """CREATE TABLE perfis(revisao INTEGER PRIMARY KEY, equipe TEXT NOT NULL, versao INTEGER NOT NULL,
       vinculo TEXT NOT NULL, teto INTEGER NOT NULL, dados TEXT NOT NULL, instante INTEGER NOT NULL) STRICT""",
    """CREATE TABLE provas(pedido TEXT PRIMARY KEY, revisao INTEGER NOT NULL REFERENCES perfis(revisao),
       equipe TEXT NOT NULL, agente TEXT NOT NULL, provedor TEXT NOT NULL, modo TEXT NOT NULL,
       real INTEGER NOT NULL, instante INTEGER NOT NULL, estado TEXT NOT NULL, reserva INTEGER NOT NULL,
       consumo INTEGER, entrada INTEGER, saida INTEGER, modelo TEXT NOT NULL, tarifa_in INTEGER,
       tarifa_out INTEGER, CHECK (estado IN ('incerta','confirmada','invalida','conciliada'))) STRICT""",
)
_SQL = _SQL_V1 + (
    """CREATE TABLE limites(id INTEGER PRIMARY KEY, revisao INTEGER NOT NULL REFERENCES perfis(revisao),
       projeto INTEGER NOT NULL CHECK(projeto BETWEEN 0 AND 1000),
       integridade INTEGER NOT NULL CHECK(integridade BETWEEN 0 AND 1000),
       variacao INTEGER NOT NULL CHECK(variacao BETWEEN 0 AND 1000), instante INTEGER NOT NULL) STRICT""",
    """CREATE TABLE autorizacoes(pedido TEXT PRIMARY KEY REFERENCES provas(pedido),
       politica INTEGER NOT NULL REFERENCES limites(id)) STRICT""",
)
_SQL_V3 = _SQL + (
    """CREATE TABLE dialogos(revisao INTEGER NOT NULL REFERENCES perfis(revisao),
       agente TEXT NOT NULL CHECK(agente IN ('integridade','variacao')),
       pedido TEXT NOT NULL UNIQUE REFERENCES provas(pedido), parecer TEXT, entrega TEXT,
       PRIMARY KEY(revisao,agente)) STRICT""",
)


def _valor(x, limite):
    if type(x) is not int or not 0 <= x <= limite:
        raise ErroIA("Limite inválido. Use um inteiro dentro da faixa permitida.")


def _validar(perfis):
    if type(perfis) is not dict or perfis.keys() != set(_AGENTES):
        raise ErroIA("Escolha os dois especialistas.")
    for p in perfis.values():
        if (type(p) is not dict or p.keys() != {"provedor", "teto"}
                or type(p["provedor"]) is not str or p["provedor"] not in CATALOGO):
            raise ErroIA("Perfil inválido. Não informe chaves ou endereços.")
        _valor(p["teto"], 1000 if CATALOGO[p["provedor"]]["modo"] == "assinatura" else _MAXIMO)


def _saldo(db, teto, modo, equipe=None, agente=None, real=False):
    sql = """SELECT coalesce(sum(consumo),0),
        coalesce(sum(CASE WHEN estado='incerta' THEN reserva ELSE 0 END),0)
        FROM provas WHERE modo=? AND real=?"""
    args = [modo, int(real)]
    if equipe:
        sql += " AND equipe=? AND agente=?"
        args.extend((equipe, agente))
    gasto, reservado = db.execute(sql, args).fetchone()
    return dict(teto=teto, gasto=gasto, reservado=reservado, saldo=max(0, teto - gasto - reservado))


def _publicacao(indice, equipe):
    for r in times.listar(indice):
        if r["nome"] == equipe:
            return r["versao"], sha256(json.dumps(r, sort_keys=True).encode()).hexdigest()
    raise ErroIA("Escolha uma equipe publicada.")


def _painel(db, equipe, versao, vinculo, formato=None):
    if formato is None:
        formato = db.execute("SELECT formato FROM origem").fetchone()[0]
    linha = db.execute("""SELECT revisao,dados FROM perfis WHERE equipe=? AND versao=? AND vinculo=?
                        ORDER BY revisao DESC LIMIT 1""", (equipe, versao, vinculo)).fetchone()
    topo = db.execute("SELECT revisao,teto FROM perfis ORDER BY revisao DESC LIMIT 1").fetchone()
    teto = topo[1] if topo else 0
    perfis = json.loads(linha[1]) if linha else {
        a: dict(provedor=p, teto=0) for a, p in zip(_AGENTES, ("codex", "claude-code"))}
    _validar(perfis)
    revisao = linha[0] if linha else 0
    politica = limites = None
    if formato >= 2:
        politica = db.execute("SELECT id,projeto FROM limites ORDER BY id DESC LIMIT 1").fetchone()
        limites = db.execute("SELECT * FROM limites WHERE revisao=? ORDER BY id DESC LIMIT 1",
                             (revisao,)).fetchone()
    projeto = _saldo(db, politica["projeto"] if politica else 0, "assinatura", real=True)
    projeto["politica"] = politica["id"] if politica else 0
    for a, perfil in perfis.items():
        modo = CATALOGO[perfil["provedor"]]["modo"]
        perfil.update(_saldo(db, perfil["teto"], modo, equipe, a))
        if modo == "assinatura":
            externo = _saldo(db, limites[a] if limites else 0, modo, equipe, a, True)
            externo["disponivel"] = (min(externo["saldo"], projeto["saldo"])
                                     if perfil["provedor"] == "codex" and not perfil["reservado"]
                                     and not projeto["reservado"] else 0)
            perfil["externo"] = externo
    if formato == 3:
        # Um turno ainda livre pertence ao encaminhamento já confirmado.
        reserva_dupla = db.execute("""SELECT 1 FROM dialogos d JOIN provas p ON p.pedido=d.pedido
               WHERE d.revisao=? AND d.agente='integridade' AND p.estado='confirmada'
               AND NOT EXISTS (SELECT 1 FROM dialogos WHERE revisao=d.revisao AND agente='variacao')""",
                                   (revisao,)).fetchone()
        if reserva_dupla:
            perfis["variacao"]["encaminhamento"] = True
    return dict(equipe=equipe, versao=versao, revisao=revisao, topo=topo[0] if topo else 0,
                perfis=perfis, formato=formato, externo=projeto, **_saldo(db, teto, "api"))


def _recibo(db, pedido, formato=2):
    r = db.execute("""SELECT pedido,revisao,equipe,agente,provedor,modo,real,instante,estado,
                    reserva,consumo,entrada,saida,modelo FROM provas WHERE pedido=?""", (pedido,)).fetchone()
    if r:
        d = dict(r)
        d["custo"] = d["consumo"] if d["modo"] == "api" else None
        if d["real"]:
            limite = db.execute("SELECT politica FROM autorizacoes WHERE pedido=?",
                                (pedido,)).fetchone() if formato >= 2 else None
            d["politica"] = limite[0] if limite else None
        return d


class Homologacao:
    def __init__(self, fila):
        self.fila = fila
        self.arquivo = fila.pasta.parent / (fila.pasta.name + ".homologacao.sqlite")

    @contextmanager
    def _turno(self):
        # Uma prova por projeto. A leitura do histórico não depende da posse.
        trava = self.arquivo.with_suffix(".runner.sqlite")
        if trava.is_symlink() or (trava.exists() and (not trava.is_file() or trava.stat().st_nlink != 1)):
            raise ErroIA("Trava do piloto inválida.")
        with exclusive_worker(self.arquivo.with_suffix("")):
            yield

    @contextmanager
    def _abrir(self, equipe, permissao="ler", acao=None):
        if type(equipe) is not str or not re.fullmatch("[a-z0-9][a-z0-9-]{0,31}", equipe):
            raise ErroIA("Equipe inválida.")
        with self.fila._conexao(permissao, acao, equipe) as indice:
            versao, vinculo = _publicacao(indice, equipe)
            caminho = self.arquivo
            existe = caminho.exists()
            marca = caminho.with_suffix(".v1")
            if marca.is_symlink() or (marca.exists() and not existe):
                raise ErroIA("Livro de custos ausente. Restaure a pasta completa do piloto.")
            if caminho.is_symlink() or (existe and (not caminho.is_file() or caminho.stat().st_nlink != 1)):
                raise ErroIA("Livro de custos inválido.")
            if not existe and acao not in (None, "ia_configurar"):
                raise ErroIA("Configure os provedores antes da prova.")
            with closing(sqlite3.connect(caminho if existe or acao else ":memory:")) as db:
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA trusted_schema=OFF")
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("PRAGMA synchronous=FULL")
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    if not existe:
                        for sql in _SQL:
                            db.execute(sql)
                        db.execute("INSERT INTO origem VALUES (?,?,2)", self.fila.escopo)
                    esquema = sorted(r[0] for r in db.execute(
                        "SELECT sql FROM sqlite_schema WHERE sql IS NOT NULL"))
                    formato = next((i for i, sql in enumerate((_SQL_V1, _SQL, _SQL_V3), 1)
                                    if esquema == sorted(sql)), None)
                    if (not formato
                            or [tuple(r) for r in db.execute("SELECT * FROM origem")] != [(*self.fila.escopo, formato)]):
                        raise ErroIA("Livro de custos de outro projeto ou formato.")
                    if formato == 1 and acao:
                        for sql in _SQL[len(_SQL_V1):]:
                            db.execute(sql)
                        db.execute("UPDATE origem SET formato=2")
                        formato = 2
                    if formato == 2 and acao == "ia_cooperar":
                        db.execute(_SQL_V3[-1])
                        db.execute("UPDATE origem SET formato=3")
                        formato = 3
                    if acao and not marca.exists():
                        marca.touch(exist_ok=False)
                    yield db, vinculo, _painel(db, equipe, versao, vinculo, formato), self.fila.atualizar_instante(indice)

    def painel(self, equipe):
        with self._abrir(equipe) as (_, _, painel, _):
            return painel

    def historico(self, equipe):
        with self._abrir(equipe) as (db, _, painel, _):
            return [_recibo(db, r[0], painel["formato"]) for r in db.execute(
                """SELECT pedido FROM provas WHERE equipe=?
                   ORDER BY (estado='incerta') DESC, rowid DESC LIMIT 100""", (equipe,))]

    def consumo(self, equipe):
        """Resumo de todas as equipes e revisões, independente da janela de histórico."""
        with self._abrir(equipe) as (db, _, painel, _):
            grupos = db.execute("""SELECT equipe, agente, provedor,
                 sum(estado='confirmada') AS confirmadas, sum(estado='invalida') AS invalidas,
                 sum(estado='conciliada') AS conciliadas, sum(estado='incerta') AS incertas,
                 sum(entrada) AS entrada_medida, sum(saida) AS saida_medida,
                 sum(entrada IS NULL OR saida IS NULL) AS sem_medicao
                 FROM provas WHERE real=1 AND modo='assinatura'
                 GROUP BY equipe, agente, provedor ORDER BY equipe, agente, provedor""")
            return dict(projeto=painel["externo"], grupos=[dict(g) for g in grupos])

    def limitar(self, equipe, versao, revisao, politica, projeto, integridade, variacao):
        """O teto comum é cumulativo. Os limites por agente valem só para o perfil conferido."""
        cotas = dict(integridade=integridade, variacao=variacao)
        for valor in (projeto, *cotas.values()):
            _valor(valor, 1000)
        with self._turno(), self._abrir(equipe, "configurar", "ia_limitar") as (db, vinculo, painel, agora):
            self._vigente(painel, versao, revisao)
            if not revisao or type(politica) is not int or politica != painel["externo"]["politica"]:
                raise ErroIA("Limites desatualizados ou perfil ausente. Confira o painel.")
            if any(cotas[a] and painel["perfis"][a]["provedor"] != "codex" for a in _AGENTES):
                raise ErroIA("Somente o Codex admite turnos reais neste piloto.")
            db.execute("""INSERT INTO limites(revisao,projeto,integridade,variacao,instante)
                          VALUES (?,?,?,?,?)""", (revisao, projeto, integridade, variacao, agora))
            return _painel(db, equipe, versao, vinculo)

    @staticmethod
    def _vigente(painel, versao, revisao):
        if (type(versao) is not int or type(revisao) is not int
                or (versao, revisao) != (painel["versao"], painel["revisao"])):
            raise ErroIA("Equipe ou perfil alterado. Atualize antes de agir.")

    def salvar(self, equipe, versao, revisao, teto, perfis, *, topo=None):
        _valor(teto, _MAXIMO)
        _validar(perfis)
        dados = json.dumps(perfis, sort_keys=True)
        with self._abrir(equipe, "configurar", "ia_configurar") as (db, vinculo, painel, agora):
            self._vigente(painel, versao, revisao)
            if topo is None:
                topo = painel["topo"] if painel["teto"] == teto else revisao
            if type(topo) is not int or topo != painel["topo"]:
                raise ErroIA("Outra equipe alterou o orçamento. Atualize antes de salvar.")
            if db.execute("SELECT 1 FROM provas WHERE equipe=? AND estado='incerta'", (equipe,)).fetchone():
                raise ErroIA("Concilie a tentativa incerta antes de editar.")
            db.execute("""INSERT INTO perfis(equipe,versao,vinculo,teto,dados,instante)
                         VALUES (?,?,?,?,?,?)""", (equipe, versao, vinculo, teto, dados, agora))
            return _painel(db, equipe, versao, vinculo)

    def simular(self, equipe, versao, revisao, agente, pedido, corte=None):
        with self._turno():
            return self._prova(equipe, versao, revisao, agente, pedido, False, corte)

    def dialogo(self, equipe, revisao=None):
        """Expõe pareceres e recibos. A projeção numérica é exclusiva do segundo especialista."""
        with self._abrir(equipe) as (db, _, painel, _):
            if revisao is None:
                revisao = painel["revisao"]
            if type(revisao) is not int or revisao <= 0 or not db.execute(
                    "SELECT 1 FROM perfis WHERE equipe=? AND revisao=?", (equipe, revisao)).fetchone():
                raise ErroIA("Escolha uma configuração publicada da equipe.")
            passos = {}
            if painel["formato"] == 3:
                for r in db.execute("SELECT * FROM dialogos WHERE revisao=?", (revisao,)):
                    recibo = _recibo(db, r["pedido"])
                    if (recibo["equipe"], recibo["revisao"], recibo["agente"], recibo["real"]) != (
                            equipe, revisao, r["agente"], 0):
                        raise ErroIA("Vínculo de cooperação inválido.")
                    passos[r["agente"]] = dict(recibo=recibo, parecer=json.loads(r["parecer"]) if r["parecer"] else None)
            proximo = next((a for a in _AGENTES if a not in passos), None)
            estado = "pendente" if proximo else "concluida"
            if any(p["recibo"]["estado"] != "confirmada" or not p["parecer"] for p in passos.values()):
                estado, proximo = "bloqueada", None
            elif revisao != painel["revisao"] and proximo:
                estado, proximo = "arquivada", None
            return dict(equipe=equipe, revisao=revisao, estado=estado, proximo=proximo, passos=passos)

    def cooperar(self, equipe, versao, revisao, agente, *, corte=None):
        """Uma simulação por especialista em cada revisão, sem usar o canal externo."""
        with self._turno():
            self._prova(equipe, versao, revisao, agente, uuid4().hex, False, corte, dupla=True)
            return self.dialogo(equipe, revisao)

    def provar_codex(self, equipe, versao, revisao, agente, pedido, *, politica=None):
        """Somente uma sonda fixa, solicitada expressamente pelo titular no terminal."""
        with self._turno():
            return self._prova(equipe, versao, revisao, agente, pedido, True, None, politica)

    def _prova(self, equipe, versao, revisao, agente, pedido, real, corte, politica=None, *, dupla=False):
        if (type(agente) is not str or agente not in _AGENTES or type(pedido) is not str
                or not re.fullmatch("[0-9a-f]{32}", pedido)):
            raise ErroIA("Informe agente e identificador da prova.")
        acao = "ia_cooperar" if dupla else "ia_provar" if real else "ia_simular"
        with self._abrir(equipe, "operar", acao) as (db, _, painel, agora):
            self._vigente(painel, versao, revisao)
            if dupla:
                if real or not revisao or any(CATALOGO[p["provedor"]]["modo"] != "assinatura"
                                             for p in painel["perfis"].values()):
                    raise ErroIA("A cooperação usa dois perfis simulados de assinatura.")
                etapa = db.execute("SELECT pedido FROM dialogos WHERE revisao=? AND agente=?",
                                   (revisao, agente)).fetchone()
                if etapa:
                    return _recibo(db, etapa["pedido"])
                if agente == "integridade":
                    outro = painel["perfis"]["variacao"]
                    if outro["saldo"] < 1 or outro["reservado"] or outro["externo"]["reservado"]:
                        raise ErroIA("Confira o saldo simulado e as reservas de Variação.")
                else:
                    origem = db.execute("""SELECT d.parecer,d.entrega FROM dialogos d
                        JOIN provas p ON d.pedido=p.pedido AND d.revisao=p.revisao AND d.agente=p.agente
                        WHERE d.revisao=? AND d.agente='integridade' AND p.equipe=? AND p.real=0
                        AND p.estado='confirmada'""", (revisao, equipe)).fetchone()
                    if not origem or not origem["parecer"] or not origem["entrega"]:
                        raise ErroIA("Aguardando o parecer confirmado de Integridade.")
            anterior = _recibo(db, pedido)
            if anterior:
                if dupla or (painel["formato"] == 3 and db.execute(
                        "SELECT 1 FROM dialogos WHERE pedido=?", (pedido,)).fetchone()):
                    raise ErroIA("Identificador em uso por outra operação.")
                if (anterior["revisao"], anterior["agente"], anterior["real"]) != (revisao, agente, real):
                    raise ErroIA("Identificador já usado em outro contexto.")
                return anterior
            perfil = painel["perfis"][agente]
            if not real and not dupla and perfil.get("encaminhamento") and perfil["saldo"] <= 1:
                raise ErroIA("O último turno simulado está destinado à cooperação.")
            provedor = perfil["provedor"]
            ref = CATALOGO[provedor]
            if not revisao or (real and provedor != "codex"):
                raise ErroIA("Prova indisponível para esta rota.")
            if db.execute("""SELECT 1 FROM provas WHERE equipe=? AND agente=? AND estado='incerta'""",
                          (equipe, agente)).fetchone():
                raise ErroIA("Tentativa incerta. Confira o histórico antes de prosseguir.")
            reserva = ref["reserva"] or 1
            if real and (type(politica) is not int or politica != painel["externo"]["politica"]):
                raise ErroIA("Confira a política atual de turnos reais.")
            if ((perfil["externo"]["disponivel"] if real else perfil["saldo"]) < reserva
                    or (ref["modo"] == "api" and painel["saldo"] < reserva)):
                raise ErroIA("O saldo disponível não cobre a reserva.")
            if real:
                from packages.providers import assinaturas
                assinaturas.exigir_franquia()
            db.execute("""INSERT INTO provas(pedido,revisao,equipe,agente,provedor,modo,real,instante,
                       estado,reserva,modelo,tarifa_in,tarifa_out) VALUES(?,?,?,?,?,?,?,?,'incerta',?,?,?,?)""",
                       (pedido, revisao, equipe, agente, provedor, ref["modo"], int(real), agora,
                        reserva, ref["modelo"], ref["entrada"], ref["saida"]))
            if real:
                db.execute("INSERT INTO autorizacoes VALUES (?,?)", (pedido, politica))
            if dupla:
                db.execute("INSERT INTO dialogos(revisao,agente,pedido) VALUES(?,?,?)", (revisao, agente, pedido))
        if corte:
            corte("reserva")
        entrada = saida = None
        consumo = 1
        ok = True
        entrega = None
        try:
            if dupla:
                if agente == "integridade":
                    parecer, entrega = dupla_ia.integridade(provedor)
                else:
                    parecer = dupla_ia.variacao(provedor, json.loads(origem["parecer"]), json.loads(origem["entrega"]))
            elif real:
                entrada, saida, ok = assinaturas._provar(agente)
            elif ref["modo"] == "api":
                modelo = ref["modelo"]
                contratos_ia.requisicao(provedor, modelo, agente)
                entrada, saida, ok = contratos_ia.interpretar(provedor, modelo, contratos_ia.simulada(provedor, modelo))
                consumo = _custo(entrada, saida, ref)
                if entrada > 512 or consumo > reserva:
                    raise ValueError()
        except (ValueError, OSError, RuntimeError, TimeoutError, KeyError, TypeError):
            raise ErroIA("Resposta não confirmada. Reserva mantida para conferência.") from None
        with self._abrir(equipe, "operar", "ia_confirmar") as (db, _, painel, _):
            self._vigente(painel, versao, revisao)
            res = db.execute("""UPDATE provas SET estado=?,consumo=?,entrada=?,saida=?
                              WHERE pedido=? AND estado='incerta' AND revisao=?""",
                             ("confirmada" if ok else "invalida", consumo, entrada, saida, pedido, revisao))
            if res.rowcount != 1:
                raise ErroIA("Reserva indisponível.")
            if dupla:
                if corte:
                    corte("antes_parecer")
                res = db.execute("UPDATE dialogos SET parecer=?,entrega=? WHERE pedido=? AND parecer IS NULL",
                                 (json.dumps(parecer), json.dumps(entrega) if entrega else None, pedido))
                if res.rowcount != 1:
                    raise ErroIA("Parecer indisponível.")
            final = _recibo(db, pedido)
        if corte:
            corte("confirmacao")
        return final

    def conciliar(self, equipe, pedido):
        """Encerrar sem reembolso e sem atribuir resposta. Nenhuma repetição implícita."""
        with self._turno(), self._abrir(equipe, "decidir", "ia_conciliar") as (db, *_):
            res = db.execute("""UPDATE provas SET estado='conciliada',consumo=reserva
                              WHERE pedido=? AND equipe=? AND estado='incerta'""", (pedido, equipe))
            if res.rowcount != 1:
                raise ErroIA("Reserva incerta não encontrada.")
            return _recibo(db, pedido)
