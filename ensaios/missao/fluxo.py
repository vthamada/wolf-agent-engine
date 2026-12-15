"""Máquina de estados da prova sintética. Um escritor e uma fonte por missão."""

from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3

from wolf_engine import Job, SCOPE, exclusive_worker, open_state, run_job, snapshot
from .adaptadores import ADAPTADORES, Despacho
from .politicas import Politicas
from .recibos import Recibos
from .revisao import conferir, consumo, limite_da_rota, revisar

TERMINAIS = ("concluida", "cancelada", "expirada")
MODOS = ("deterministico", "central", "delegado")


@dataclass(frozen=True)
class Plano:
    organizacao: str = "org-a"
    adaptador: str = "direto"
    modo: str = "deterministico"
    provedor: str = "eventos"
    alternativa: str | None = None
    limite: int = 2
    prazo: int = 60
    omitir: str | None = None
    falha: str | None = None
    versao: int = 1
    teto_unidades: int = 3
    validade_aprovacao: int = 5

    def validar(self, job):
        ids = tuple(item for item, _ in job.items)
        conferir(ids, () if self.omitir is None else (self.omitir,))
        if any(type(x) is not str or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,31}", x)
               for x in (self.organizacao, *job.scope)):
            raise ValueError("escopo inválido")
        if (type(self.versao) is not int or self.versao != 1 or self.modo not in MODOS
                or self.adaptador not in ADAPTADORES or self.provedor not in ADAPTADORES
                or self.alternativa not in (*ADAPTADORES, None) or self.provedor == self.alternativa
                or self.falha not in (None, "quota", "timeout", "tardia", "invalida")
                or type(self.prazo) is not int or not 0 < self.prazo <= 2**40
                or type(self.validade_aprovacao) is not int or not 1 <= self.validade_aprovacao <= 3600
                or type(self.teto_unidades) is not int or not 0 <= self.teto_unidades <= 3
                or type(self.limite) is not int or not 0 <= self.limite <= 2):
            raise ValueError("plano sintético inválido")


def _hash(*partes):
    return sha256(json.dumps(partes, sort_keys=True).encode()).hexdigest()


def _acoes(s):
    estado = s["estado"]
    if estado in TERMINAIS:
        return []
    if estado == "pausada":
        return ["retomar", "cancelar"]
    if estado == "incerta":
        return ["reconciliar", "cancelar"]
    if estado == "revisao":
        return ["cancelar"]
    if estado == "autorizacao":
        return ["autorizar", "cancelar"]
    if estado == "aprovacao":
        return ["aprovar", "renovar", "cancelar"]
    acoes = ["avancar", "pausar", "cancelar"]
    if estado == "espera" or (estado == "delegada" and s["troca"]):
        acoes.append("transferir")
    return acoes


class Missao:
    """Os papéis vêm do supervisor do ensaio, sem autenticação de usuário real."""

    def __init__(self, raiz: Path, job: Job, plano: Plano, *, cota=None, contexto=None, leitura=False):
        plano.validar(job)
        self.job = job
        self.plano = plano
        self.cota = cota
        self.ids = tuple(item for item, _ in job.items)
        self.particao = (plano.organizacao, job.scope[0])
        self.chave = _hash(plano.organizacao, job.scope)
        politicas = asdict(plano)
        if plano.teto_unidades == 3:
            del politicas["teto_unidades"]  # Preserva as identidades v1.
        if plano.validade_aprovacao == 5:
            del politicas["validade_aprovacao"]
        if contexto is not None:
            # Vincula o banco e cada pedido aos IDs externos e à política de triagem
            # sem revelar a entrada ao executor ou à trilha.
            if not isinstance(contexto, str) or not re.fullmatch("[a-f0-9]{64}", contexto):
                raise ValueError("Resumo de entrada inválido.")
            politicas["contexto"] = contexto
        self.digest = _hash(self.chave, job.digest(), politicas)
        pasta = Path(raiz) / self.chave
        self.banco = pasta / "missao.sqlite"
        self._leitura = leitura
        self._com_recibo = contexto is not None
        if leitura:
            return  # A consulta não inicializa banco, políticas ou provedor.
        pasta.mkdir(parents=True, exist_ok=True)
        self.recibos = Recibos(pasta / "provedor.sqlite", self.chave)
        with self._abrir() as (db, politica):
            db.execute("CREATE TABLE IF NOT EXISTS fluxo (id INTEGER PRIMARY KEY CHECK(id=1), plano TEXT, dados TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS trilha (seq INTEGER PRIMARY KEY, evento TEXT)")
            if not db.execute("SELECT 1 FROM fluxo").fetchone():
                with db:
                    politica.propor("consulta", 1, ("read_item",))
                    s = dict(estado="autorizacao", dono="supervisor", revisao=0, agora=0, prazo=plano.prazo,
                             adaptador=plano.adaptador, troca=plano.alternativa is not None,
                             provedor=plano.provedor, proximo=None,
                             coleta=None, restricao=None, chamadas=0, tentativas=[], omitidos=[], unidades=0,
                             teto_unidades=plano.teto_unidades, reconciliacao=None,
                             mensagens=0, intervencoes=0, consolidacoes=0)
                    db.execute("INSERT INTO fluxo VALUES (1, ?, ?)", (self.digest, json.dumps(s)))
            self._ler(db)

    @contextmanager
    def _abrir(self):
        if self._leitura:
            with closing(sqlite3.connect(self.banco.resolve().as_uri() + "?mode=ro", uri=True)) as db:
                db.execute("PRAGMA trusted_schema=OFF")
                db.execute("BEGIN")
                if db.execute("PRAGMA user_version").fetchone() != (1,):
                    raise ValueError("Versão de missão incompatível.")
                yield db, None
            return
        # O bloqueio cobre a transição inteira, inclusive as transações da coleta.
        with exclusive_worker(self.banco.with_name("fila")), closing(open_state(self.banco)) as db:
            yield db, Politicas(db, self.particao)

    def _ler(self, db):
        resumo, dados = db.execute("SELECT plano, dados FROM fluxo WHERE id=1").fetchone()
        if resumo != self.digest:
            raise ValueError("alteração da fonte ou da política sob a mesma identidade")
        s = json.loads(dados)
        # Um plano v1 aberto antes desta prova pode não possuir registro do provedor.
        s.setdefault("restricao", None)
        s.setdefault("teto_unidades", self.plano.teto_unidades)
        s.setdefault("reconciliacao", "pendente" if s["estado"] == "incerta" else None)
        if "unidades" not in s:
            s["unidades"] = None if s["chamadas"] is None else consumo(s["tentativas"])
        if s["estado"] in ("aprovacao", "concluida"):
            self._conferir_relatorio(db, s)
        return s

    def _conferir_relatorio(self, db, s):
        # Um resultado alterado após a conferência não herda a decisão anterior.
        # Bancos 0.2 não têm o resumo e ainda devem corresponder à entrada e às tentativas.
        resultados = self._resultados(db)
        resumo = _hash(self.digest, resultados)
        if s.get("_relatorio", resumo) != resumo or len(resultados) != len(self.ids):
            raise ValueError("Relatório divergente. Confira a cópia do projeto.")
        valores = dict(self.job.items)
        finais = {i: (n, desfecho) for i, n, desfecho in db.execute(
            f"SELECT item, number, outcome FROM attempt WHERE {SCOPE} ORDER BY number", self.job.scope)}
        for r in resultados:
            item = r["item"]
            if item not in valores or item not in finais:
                raise ValueError("Relatório sem evidência de consulta.")
            numero, desfecho = finais[item]
            if r["quality"] == "failed":
                valido = numero == self.job.limit and desfecho in ("reserved", "rate_limited")
            else:
                valido = (desfecho == r["quality"] and r["value"] == valores[item]
                          and numero <= self.job.limit)
            if not valido:
                raise ValueError("Relatório incompatível com a entrada e as tentativas.")
        return resumo

    def _evento(self, db, dados):
        db.execute("INSERT INTO trilha(evento) VALUES (?)", (json.dumps(dados),))

    def _salvar(self, db, s, acao, ator, *, usuario=None, leitura=None):
        s.pop("_recibo_leitura", None)
        s["revisao"] += 1
        self._evento(db, dict(acao=acao, autor=ator, estado=s["estado"], dono=s["dono"],
                              **({"usuario": usuario} if usuario else {}),
                              **(dict(item=leitura["item"], attempt=leitura["numero"], outcome=leitura["leitura"],
                                      retry_at=leitura["proximo"]) if leitura else {}),
                              revisao=s["revisao"], time=s["agora"], version=1,
                              chamadas=s["chamadas"], unidades=s["unidades"], reconciliacao=s["reconciliacao"]))
        db.execute("UPDATE fluxo SET dados=? WHERE id=1", (json.dumps(s),))

    def _resultados(self, db):
        return snapshot(db, self.job.scope, False, "")["results"]

    def _pedido(self, db, s):
        partes = (self.digest, s["revisao"], s["estado"], s["dono"], self._resultados(db))
        # Mesmo no primeiro item ainda sem resultado, invalidar a ordem anterior à resposta.
        if "_recibo_leitura" in s:
            return _hash(*partes, s["_recibo_leitura"])
        return _hash(*partes)

    def _ver(self, db, s):
        eventos = [json.loads(r[0]) for r in db.execute("SELECT evento FROM trilha ORDER BY seq")]
        leituras = [e for e in eventos if "tool" in e and e["outcome"] != "denied"]
        publico = {k: v for k, v in s.items() if not k.startswith("_")}
        # Uma queda pode separar o commit do HTTP 429 do salvamento do fluxo.
        # Projetar o prazo sem alterar a revisão, o pedido ou as permissões salvas.
        if self.job.fault and s["estado"] in ("pronta", "espera", "pausada"):
            ultima = db.execute(
                f"SELECT number, outcome, retry_at FROM attempt WHERE {SCOPE} AND item=? "
                "ORDER BY number DESC LIMIT 1", (*self.job.scope, self.job.fault.item)
            ).fetchone()
            if (ultima and ultima[0] < self.job.limit and ultima[1] == "rate_limited"
                    and ultima[2] is not None and (s["proximo"] is None or ultima[2] > s["proximo"])):
                publico.update(proximo=ultima[2], restricao="429")
                if s["estado"] != "pausada":
                    publico.update(estado="espera", coleta="waiting")
        return dict(**publico, escopo=[self.plano.organizacao, *self.job.scope], modo=self.plano.modo,
                    pedido=self._pedido(db, s), acoes=_acoes(s), resultados=self._resultados(db),
                    trilha=eventos, leituras=len(leituras),
                    repetidos=sum(e["repetidos"] for e in leituras))

    def ver(self):
        with self._abrir() as (db, _):
            return self._ver(db, self._ler(db))

    def agir(self, acao, agora, ator, pedido, *, corte=None, usuario=None):
        """Pedido vinculado ao escopo, à revisão vigente e aos recibos confirmados."""
        if type(agora) is not int or not 0 <= agora <= 2**40:
            raise ValueError("instante inválido")
        with self._abrir() as (db, politica):
            s = self._ler(db)
            vencida = acao == "expirar" and agora >= s["prazo"] and s["estado"] not in TERMINAIS
            vigente = pedido == self._pedido(db, s) and (acao in _acoes(s) or vencida)
            autorizado = ator == (s["dono"] if acao == "avancar" else "supervisor")
            if acao == "reconciliar" and (not vigente or not autorizado or agora < s["agora"]):
                with db:
                    self._evento(db, dict(acao="reconciliacao_recusada", revisao=s["revisao"],
                                          time=s["agora"], estado=s["estado"], version=1))
            if not vigente:
                raise PermissionError("pedido obsoleto ou ação indisponível")
            if not autorizado:
                raise PermissionError("responsável inválido")
            if agora < s["agora"]:
                raise ValueError("relógio regressivo")
            s["agora"] = agora
            # Persistir o relógio antes de qualquer saída. Um corte ou uma aprovação
            # vencida não podem devolver o tempo lógico ao último passo concluído.
            with db:
                db.execute("UPDATE fluxo SET dados=? WHERE id=1", (json.dumps(s),))
            if agora >= s["prazo"] and acao != "cancelar":
                s.update(estado="expirada", dono=None, proximo=None)
                acao = "expirar"
            elif acao == "avancar":
                self._avancar(db, politica, s, corte)
            elif acao == "reconciliar":
                s["intervencoes"] += 1
                self._reconciliar(db, s, ator)
            else:
                s["intervencoes"] += 1
                self._operar(politica, s, acao)
            with db:
                politica.memoria(agora)
                self._salvar(db, s, acao, ator, usuario=usuario)
            return self._ver(db, s)

    def _operar(self, politica, s, acao):
        if acao == "autorizar":
            politica.aprovar("consulta", 1, "supervisor")
            s.update(estado="pronta", dono="coletor")
        elif acao == "cancelar":
            s.update(estado="cancelada", dono=None, proximo=None)
        elif acao == "pausar":
            s.update(anterior=[s["estado"], s["dono"]], estado="pausada", dono="supervisor")
        elif acao == "retomar":
            s["estado"], s["dono"] = s.pop("anterior")
        elif acao == "transferir":
            campo = "provedor" if s["estado"] == "delegada" else "adaptador"
            opcoes = ADAPTADORES if campo == "adaptador" else (self.plano.provedor, self.plano.alternativa)
            outro = next(p for p in opcoes if p != s[campo])
            if outro is None:
                raise PermissionError("troca não autorizada")
            s[campo] = outro
            s["dono"] = "substituto" if s["dono"] != "substituto" else (
                "revisor" if campo == "provedor" else "coletor")
        elif acao == "renovar":
            s["validade"] = min(s["agora"] + self.plano.validade_aprovacao, s["prazo"])
        elif acao == "aprovar":
            if s["agora"] >= s["validade"]:
                raise PermissionError("aprovação expirada")
            s.update(estado="concluida", dono=None)

    def recibo_leitura(self, evento, prazo):
        # O digest já vincula partição, política, conteúdo e ordem da entrada imutável.
        return _hash("resposta-validada-v1", self.digest, evento, prazo)

    def _avancar(self, db, politica, s, corte):
        if s["estado"] in ("pronta", "espera"):
            if politica.ativa("consulta") != 1:
                raise PermissionError("versão da skill não autorizada")
            despacho = Despacho(s["adaptador"], self.plano.organizacao, s["dono"], s["revisao"])
            observacao = None

            def auditar(evento):
                nonlocal observacao
                observacao = dict(**evento, dono=s["dono"], revisao=s["revisao"], repetidos=despacho.repetidos)
                with db:
                    db.execute("UPDATE fluxo SET dados=json_remove(dados, '$._recibo_leitura') "
                               "WHERE id=1 AND json_type(dados, '$._recibo_leitura') IS NOT NULL")
                    self._evento(db, observacao)
                despacho.repetidos = 0

            def validada(item, numero, resultado, prazo):
                if (not observacao or observacao["tool"] != "read_item"
                        or (observacao["item"], observacao["attempt"], observacao["outcome"],
                            observacao["time"]) != (item, numero, resultado, s["agora"])):
                    raise ValueError("Resposta sem observação correspondente.")
                if corte:
                    corte("before_receipt", item, numero, resultado, prazo)
                # Somente a última leitura pode estar entre a validação e o commit da tentativa.
                recibo = self.recibo_leitura(observacao, prazo)
                with db:
                    db.execute("UPDATE fluxo SET dados=json_set(dados, '$._recibo_leitura', ?) WHERE id=1",
                               (recibo,))
                if corte:
                    corte("after_receipt", item, numero, resultado, prazo)

            lote = run_job(self.banco, self.job, s["agora"], dispatch=despacho,
                           checkpoint=corte, audit=auditar, cota=self.cota,
                           validated=validada if self._com_recibo else None)
            s["restricao"] = lote.get("restricao")
            if corte:
                corte("apos_coleta", None, None, None, None)
            s.update(coleta=lote["state"], proximo=lote["retry_at"])
            for r in lote["results"]:
                evidencia = ":".join((*self.job.scope, r["item"]))
                politica.lembrar(evidencia, r["quality"], s["agora"], 8)
            if lote["state"] == "paused":
                s["intervencoes"] += 1
                anterior = "espera" if s["proximo"] is not None else "pronta"
                s.update(estado="pausada", anterior=[anterior, s["dono"]], dono="supervisor")
            elif lote["state"] == "waiting":
                s.update(estado="espera")
            elif lote["state"] == "review":
                s.update(estado="revisao", dono="supervisor")
            elif self.plano.modo == "delegado":
                s.update(estado="delegada", dono="revisor", mensagens=1)
            else:
                s.update(estado="coletada", dono="coordenador")
            return

        if s["estado"] in ("coletada", "delegada"):
            self._revisar(db, s, corte)
            return

        if s["estado"] != "conferida" or s["consolidacoes"]:
            raise ValueError("etapa de consolidação inválida")
        # O pai reconstrói o relatório a partir dos recibos, nunca de texto do modelo.
        s["_relatorio"] = self._conferir_relatorio(db, s)
        s.update(estado="aprovacao", dono="supervisor", consolidacoes=1,
                 validade=min(s["agora"] + self.plano.validade_aprovacao, s["prazo"]))

    def _revisar(self, db, s, corte):
        resultados = self._resultados(db)
        itens = tuple(r["item"] for r in resultados if r["item"] != self.plano.omitir)
        if self.plano.modo == "deterministico":
            s["omitidos"] = conferir(self.ids, itens)
            s.update(estado="conferida", dono="coordenador")
            return

        nome = s["provedor"]
        outro = self.plano.alternativa if nome == self.plano.provedor else self.plano.provedor
        limite = limite_da_rota(nome, outro, self.plano.limite, self.plano.teto_unidades)
        if limite == 0:
            s.update(estado="revisao", dono="supervisor")
            return

        dono = s["dono"]
        reserva = dict(id=_hash(self.digest, self._pedido(db, s), s["agora"]),
                       provedor=nome, limite=limite, instante=s["agora"], revisao=s["revisao"],
                       evidencias=_hash(resultados))
        s.update(estado="incerta", dono="supervisor", chamadas=None, unidades=None,
                 reconciliacao="pendente", _reserva=reserva)
        with db:
            self._salvar(db, s, "reservar_revisao", dono)

        def emitir():
            return revisar(self.ids, itens, provedor=nome, alternativa=outro,
                           falha=self.plano.falha, limite=limite)

        def ancorar(resumo):
            s["_resumo"] = resumo
            with db:
                db.execute("UPDATE fluxo SET dados=? WHERE id=1", (json.dumps(s),))
            if corte:
                corte("antes_recibo_revisao", None, None, None, None)

        retorno = self.recibos.entregar(reserva, emitir, ancorar)
        if corte:
            corte("apos_revisao", None, None, None, None)
        self._confirmar(s, retorno)

    def _reconciliar(self, db, s, ator):
        reserva = s.get("_reserva")
        if reserva and reserva.get("evidencias") != _hash(self._resultados(db)):
            s["reconciliacao"] = "invalido"
            return
        situacao, retorno = self.recibos.consultar(self.chave, reserva, s.get("_resumo"), ator)
        s["reconciliacao"] = situacao
        if situacao == "confirmado":
            self._confirmar(s, retorno)

    def _confirmar(self, s, retorno):
        unidades = consumo(retorno["tentativas"])
        if unidades > self.plano.teto_unidades or retorno["chamadas"] > s["_reserva"]["limite"]:
            raise ValueError("consumo acima da reserva")
        s.update(chamadas=retorno["chamadas"], unidades=unidades, tentativas=retorno["tentativas"],
                 provedor=retorno["provedor"], omitidos=retorno["omitidos"], reconciliacao="confirmado")
        if self.plano.modo == "delegado":
            s["mensagens"] += 1
        if retorno["estado"] == "ok":
            s.update(estado="conferida", dono="coordenador")
        else:
            s.update(estado="revisao", dono="supervisor")
