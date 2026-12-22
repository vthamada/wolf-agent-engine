"""Reconstrói o uso da equipe somente a partir da rodada e das versões locais publicadas."""

from packages.core import execucao
from packages.orchestration import prioridades, treinos
from packages.agents import times
from packages.core.identidade import chave_registro
from packages.providers.processo import _conferir

ETAPAS = ("integridade", "variacao")


def _exigir(condicao):
    if not condicao:
        raise ValueError("Reserva ou configuração da equipe incompatível com a rodada.")


def referencia(equipe):
    return dict(nome=equipe["nome"], versao=equipe["versao"], resumo=chave_registro(equipe))


def selecionar(db, nome, versao):
    """A versão lida no formulário precisa continuar vigente no instante de criar."""
    if db.execute("SELECT versao FROM projeto").fetchone()[0] in (1, 2, 13, 14, 23, 24):
        _exigir(nome is None and versao is None)
        return None
    if type(nome) is not str or type(versao) is not int or versao < 1:
        raise PermissionError("Selecione uma equipe publicada e sua versão.")
    for equipe in times.listar(db):
        if equipe["nome"] == nome and equipe["versao"] == versao:
            return referencia(equipe)
    raise PermissionError("Equipe desatualizada. Confira a versão publicada.")


def consumo(rodadas):
    """Conta reservas e confirmações. A duração de uma tentativa interrompida é desconhecida."""
    grupos = {}
    for s in rodadas:
        for t in s.get("tentativas", []):
            identidade = tuple(t.get(k) or "" for k in execucao.CAMPOS)
            chave = s["equipe"], s["versao"], t["etapa"], t["provedor"], t["modelo"], identidade
            if chave not in grupos:
                grupos[chave] = dict(equipe=chave[0], versao=chave[1], etapa=chave[2], provedor=chave[3],
                                    modelo=chave[4], reservas=0, confirmadas=0, falhas=0, sem_recibo=0,
                                    medidas=0, duracao_ms=None, desfechos={},
                                    **{k: t.get(k) for k in execucao.CAMPOS})
            g = grupos[chave]
            g["reservas"] += 1
            g["desfechos"][t["estado"]] = g["desfechos"].get(t["estado"], 0) + 1
            if "estado_triagem" in t:
                if "treino" in t:
                    g.update(treino=t["treino"], resumo_treino=t["resumo_treino"])
                g["triagem"] = t["triagem"]
                contagens = g.setdefault("triagens", {})
                if t["estado_triagem"] is not None:
                    estado = t["estado_triagem"]
                    contagens[estado] = contagens.get(estado, 0) + 1
                for campo in ("classificados", "altas"):
                    if t[campo] is not None:
                        g[campo] = (g.get(campo) or 0) + t[campo]
                    else:
                        g.setdefault(campo, None)
            if t["estado"] == "confirmada":
                g["confirmadas"] += 1
            elif t["estado"] in execucao.FALHAS:
                g["falhas"] += 1
            else:
                g["sem_recibo"] += 1
            if t["duracao_ms"] is not None:
                g["medidas"] += 1
                g["duracao_ms"] = (g["duracao_ms"] or 0) + t["duracao_ms"]
    return [grupos[k] for k in sorted(grupos)]


class Rota:
    """Um único especialista em curso, no máximo duas tentativas por etapa."""

    def __init__(self, db, ref):
        _exigir(type(ref) is dict and set(ref) == {"nome", "versao", "resumo"})
        equipe = times.obter(db, ref["nome"], ref["versao"])
        _exigir(referencia(equipe) == ref)
        self.equipe = equipe
        self.perfis = equipe["perfis"]
        self.origens = (set(), set())
        self.treinos = {etapa: treinos.obter(db, p["treino"], origens=self.origens)
                        for etapa, p in self.perfis.items() if "treino" in p}
        self.tentativas = []
        self.redirecionamentos = []
        self.pendente = None
        self.impedimento = None
        self.indice = 0
        self.provedor = self.perfis[ETAPAS[0]]["provedor"]

    def _alternativa(self):
        """Decisão anterior ao primeiro envio. Após reservar, vale a política de recuperação."""
        if self.pendente or self.impedimento or self.indice >= len(ETAPAS):
            return None
        etapa = ETAPAS[self.indice]
        perfil = self.perfis[etapa]
        if (not perfil["alternativa"] or self.provedor != perfil["provedor"]
                or any(t["etapa"] == etapa for t in self.tentativas)):
            return None
        return dict(etapa=etapa, de=self.provedor, para=perfil["alternativa"],
                    modelo=perfil["modelo"], timeout=perfil["timeout"])

    def _reserva(self, evento):
        etapa = ETAPAS[self.indice]
        perfil = self.perfis[etapa]
        _exigir(not self.pendente and not self.impedimento and evento["provedor"] == self.provedor
                and len(self.tentativas) + len(ETAPAS) - self.indice <= self.equipe["teto"])
        self.pendente = dict(numero=len(self.tentativas) + 1, etapa=etapa, provedor=self.provedor,
                             modelo=perfil["modelo"], inicio=evento["instante"], estado="reservada",
                             usuario=evento.get("usuario"), duracao_ms=None)
        if "selo" in evento:
            self.pendente.update({k: evento[k] for k in execucao.CAMPOS})
            self.pendente.update(reserva=evento["selo"], recibo=None)
        if self.provedor == "hermes":
            _exigir("selo" in evento and all(evento[k] == v for k, v in execucao.identidade("hermes").items()))
        if etapa in self.treinos:
            info, _ = self.treinos[etapa]
            _exigir("selo" in evento and type(evento.get("treino")) is int
                    and evento["treino"] == info["treino"] and evento.get("resumo_treino") == info["resumo"])
            self.pendente.update(treino=info["treino"], resumo_treino=info["resumo"])
        else:
            _exigir("treino" not in evento and "resumo_treino" not in evento)
        if "triagem" in perfil:
            # A classificação é local mesmo quando o parecer é do Hermes.
            if self.provedor != "hermes":
                modelo = None if perfil["triagem"] == "regra:impacto" else perfil["triagem"]
                _exigir("selo" in evento and evento["modelo_ia"] == modelo
                        and evento["revisao_executor"] in execucao.VERSOES_TRIAGEM)
            self.pendente.update(triagem=perfil["triagem"], estado_triagem=None, classificados=None, altas=None)
        elif evento.get("executor") != "hermes-acp":
            _exigir(evento.get("modelo_ia") is None)
        self.tentativas.append(self.pendente)

    def _concluir(self, estado, tempo):
        self.pendente.update(estado=estado, duracao_ms=tempo)
        self.pendente = None

    def _outra(self, etapa, manual):
        # Preservar saldo para o especialista seguinte. Uma reserva sem recibo
        # pode ter consumido a tentativa mesmo antes de sair do processo.
        perfil = self.perfis[etapa]
        reserva = perfil["alternativa"] or (perfil["provedor"] if manual else None)
        if any(d["etapa"] == etapa for d in self.redirecionamentos):
            # Não voltar ao principal descartado. Uma nova tentativa nesta mesma
            # rota exige conciliação explícita de envio incerto e saldo extra.
            reserva = self.provedor if manual else None
        if sum(t["etapa"] == etapa for t in self.tentativas) == 2:
            self.impedimento = "tentativas"
        elif len(self.tentativas) + len(ETAPAS) - self.indice > self.equipe["teto"]:
            self.impedimento = "teto"
        elif not reserva:
            self.impedimento = "sem_alternativa"
        else:
            self.provedor = reserva

    def aplicar(self, evento, linhas):
        acao, etapa = evento["acao"], evento["etapa"]
        if acao == "cancelar":
            if self.pendente:
                self._concluir("cancelada", None)
            return
        if acao == "criar":
            _exigir(evento["instante"] >= self.equipe["instante"])
            return
        if self.indice == len(ETAPAS):
            _exigir(acao not in ("reservar", "falhar", "resolver", "redirecionar"))
            return
        _exigir(etapa == ETAPAS[self.indice] and not self.impedimento)
        if acao == "redirecionar":
            opcao = self._alternativa()
            _exigir(opcao and evento["de"] == opcao["de"] and evento["para"] == opcao["para"])
            self.provedor = opcao["para"]
            self.redirecionamentos.append(dict(etapa=etapa, de=opcao["de"], para=opcao["para"],
                                               instante=evento["instante"], usuario=evento.get("usuario")))
            return
        if acao == "reservar":
            self._reserva(evento)
            return
        _exigir(self.pendente and acao in ("confirmar", "falhar", "resolver"))
        if acao == "resolver":
            self._concluir("incerta", None)
            self._outra(etapa, True)
            return
        tempo = evento["duracao_ms"]
        _exigir(type(tempo) is int and tempo >= 0 and evento.get("usuario") == self.pendente["usuario"])
        if "reserva" in self.pendente:
            self.pendente["recibo"] = evento["selo"]
        if acao == "confirmar":
            _conferir(etapa, self.perfis[etapa]["modelo"], linhas[etapa], evento["achados"])
            sugestoes = prioridades.conferir(evento, self.pendente)
            self._concluir("confirmada", tempo)
            self.indice += 1
            self.provedor = (self.perfis[ETAPAS[self.indice]]["provedor"]
                             if self.indice < len(ETAPAS) else None)
            return sugestoes
        else:
            _exigir(evento["motivo"] in execucao.FALHAS)
            self._concluir(evento["motivo"], tempo)
            if evento["motivo"] == "tempo":
                self._outra(etapa, False)
            else:
                self.impedimento = evento["motivo"]

    def resumo(self, estado):
        if estado == "pronta":
            if self.pendente:
                estado = "incerta"
            elif self.impedimento:
                estado = "bloqueada"
        return dict(estado=estado, equipe=self.equipe["nome"], versao=self.equipe["versao"],
                    alternativa_disponivel=self._alternativa() if estado == "pronta" else None,
                    redirecionamentos=self.redirecionamentos,
                    teto=self.equipe["teto"], saldo=self.equipe["teto"] - len(self.tentativas),
                    tentativas=self.tentativas, impedimento=self.impedimento,
                    proximo_provedor=self.provedor if estado == "pronta" else None)
