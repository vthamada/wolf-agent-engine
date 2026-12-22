"""Histórico cifrado e reconstrução local das conversas do Estúdio."""
from collections import deque
from hashlib import sha256
import json

from packages.core.estado import exigir_copia_em_memoria
from packages.agents import catalogo_grupos
from packages.security import protecao_local
from packages.orchestration.piloto import ErroMesa


_INTEGRO = "Histórico indisponível. Confira a conta do Windows e a pasta original do Estúdio."
_MUDOU = "O canal ou a configuração dos agentes mudou. Confira os perfis antes de retomar."
_BLOQUEIO = "Há uma rodada pausada neste canal. Abra o histórico local antes de enviar outra tarefa."


def _exigir(ok, aviso=_INTEGRO):
    if not ok:
        raise ErroMesa(aviso)


def _bytes(valor):
    return json.dumps(valor, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def _contexto(db, *partes):
    identidade, = db.execute("SELECT id FROM identidade_local").fetchall()
    return _bytes(["WOLF-conversas-1", identidade[0], *partes])


def _ler(blob, contexto):
    try:
        return json.loads(protecao_local.abrir(blob, contexto))
    except (ValueError, OSError, RuntimeError, RecursionError):
        raise ErroMesa(_INTEGRO) from None


def _perfil(agente):
    return sha256(_bytes({k: v for k, v in agente.items() if k != "gasto"})).hexdigest()


def _membros(c, canal, alvo):
    _exigir(canal in ("direto", "grupo") and catalogo_grupos._id(alvo), "Canal inválido.")
    if canal == "direto":
        ids = [a["id"] for a in c["agentes"] if a["id"] == alvo]
    else:
        ids = next((g["membros"] for g in c["grupos"] if g["id"] == alvo), [])
    _exigir(ids, "Canal indisponível.")
    return ids


def _material(db, seq):
    dados = db.execute("""SELECT m.rodada,m.etapa,m.agente,t.canal,t.alvo,t.modelo,p.provedor
                          FROM passos_memoria m JOIN turnos_livres t USING(seq)
                          JOIN provedores_livres p USING(seq) WHERE m.seq=? AND m.agente=t.agente""",
                       (seq,)).fetchone()
    _exigir(dados)
    return _contexto(db, "resultado", seq, *dados)


def confirmar(db, seq, texto, proximo):
    blob = protecao_local.selar(_bytes([texto, proximo]), _material(db, seq))
    _exigir(db.execute("""UPDATE passos_memoria SET resultado=?
                          WHERE seq=? AND iniciado=1 AND resultado IS NULL""", (blob, seq)).rowcount == 1)


def iniciar(db, seq):
    # A partir deste commit o cliente pode ter consumido franquia, mesmo sem resposta.
    _exigir(db.execute("""UPDATE passos_memoria SET iniciado=1 WHERE seq=? AND iniciado=0
                          AND resultado IS NULL AND EXISTS(
                          SELECT 1 FROM turnos_livres WHERE seq=? AND estado='pendente')""",
                       (seq, seq)).rowcount == 1, "Tentativa já despachada. Confira o consumo.")


class Registro:
    def __init__(self, base, rodada=None):
        self.base, self.rodada = base, rodada
        self.pedido = base["pedido"]
        self.paralela = self.pedido["acao"] == "coordenar"
        self.inicio, self.membros = base["inicio"], base["membros"]
        self.ativos = [k for k in self.membros if k in base["perfis"]]
        self.posicoes = {self.membros.index(k)+1: k for k in self.ativos if k != self.inicio}
        self.confirmados, self.reservados = {}, {}
        self.respostas = []
        self.estado = "pausada"
        self.restantes = base["capacidade"]

    @classmethod
    def novo(cls, d, membros, equipe, inicio, capacidade):
        pedido = {k: v for k, v in d.items() if k not in ("versao", "autorizo", "perfis")}
        pedido["perfis"] = {k: dict(modelo=d["perfis"][k]["modelo"], teto=d["perfis"][k]["teto"],
                                    provedor=a["provedor"],
                                    **{c: d["perfis"][k][c] for c in ("revisao", "pago", "conta") if c in d["perfis"][k]})
                            for k, a in equipe.items()}
        return cls(dict(pedido=pedido, membros=membros, inicio=inicio, capacidade=capacidade,
                        perfis={k: dict(nome=a["nome"], marca=_perfil(a), permissoes=a["permissoes"])
                                for k, a in equipe.items()}))

    def funcao(self, etapa, agente):
        # A preparação é o recibo do coordenador no mesmo lote atômico dos pareceres.
        if etapa == "parecer" and agente == self.inicio and self.pedido.get("assincrona"):
            return "preparacao"
        return etapa

    def anexar(self, db, reservas, etapa):
        if self.rodada is None:
            self.rodada = next(iter(reservas.values()))
            canal, alvo = self.pedido["canal"], self.pedido["id"]
            blob = protecao_local.selar(_bytes(self.base), _contexto(db, "pedido", canal, alvo, self.rodada))
            db.execute("INSERT INTO conversas_livres(rodada,canal,alvo,pedido) VALUES(?,?,?,?)",
                       (self.rodada, canal, alvo, blob))
        for k, seq in reservas.items():
            db.execute("INSERT INTO passos_memoria(seq,rodada,etapa,agente) VALUES(?,?,?,?)",
                       (seq, self.rodada, etapa, k))

    def correcao_sem_destino(self, etapa, k, proximo):
        from packages.providers.config_modelos import LOCAIS
        revisao = self.confirmados.get(("revisao", self.inicio))
        return bool(proximo and etapa == "correcao" and self.paralela and revisao
                    and self.posicoes.get(revisao[1]) == k
                    and self.pedido["perfis"][k]["provedor"] in LOCAIS)

    def carregar(self, db):
        passos = db.execute("""SELECT m.seq,m.etapa,m.agente,m.iniciado,m.resultado,t.estado,t.entrada,t.saida
            FROM passos_memoria m JOIN turnos_livres t USING(seq) WHERE m.rodada=? ORDER BY m.seq""",
                           (self.rodada,)).fetchall()
        _exigir(passos and passos[0][0] == self.rodada)
        perfis = self.base["perfis"]
        visitados = set()
        for seq, etapa, k, enviado, blob, estado, entrada, saida in passos:
            _exigir(k in perfis and (estado == "confirmada") == (blob is not None))
            if estado != "confirmada":
                if estado == "pendente" and not enviado:
                    self.reservados[etapa, k] = seq
                elif estado == "pendente":
                    self.estado = "incerta"
                elif self.estado != "incerta":
                    self.estado = "bloqueada"
                continue
            texto, proximo = _ler(blob, _material(db, seq))
            p = self.pedido["perfis"][k]
            # A correção volta obrigatoriamente ao coordenador. Nunca executar uma segunda
            # delegação sugerida pelo especialista. O recibo original permanece íntegro.
            ignorado = self.correcao_sem_destino(etapa, k, proximo)
            if ignorado:
                proximo = 0
            self.confirmados[etapa, k] = (texto, proximo, entrada, saida)
            item = dict(recibo=seq, agente=k, nome=perfis[k]["nome"], texto=texto, provedor=p["provedor"],
                        modelo=p["modelo"], entrada=entrada, saida=saida)
            if ignorado:
                item["encaminhamento_recusado"] = True
            self.respostas.append(item)
            if self.paralela:
                item["etapa"] = self.funcao(etapa, k)
                if k != self.inicio:
                    item.update(origem=self.inicio, origemNome=perfis[self.inicio]["nome"])
                if etapa == "plano":
                    from packages.agents.coordenacao import _tarefas
                    try:
                        plano = _tarefas(texto, self.posicoes)
                        item["texto"] = "\n".join(perfis[a]["nome"] + " · " + t for a, t in plano.items())
                    except ErroMesa:
                        self.estado = "bloqueada"
                if proximo and (etapa != "revisao" or proximo not in self.posicoes):
                    self.estado = "bloqueada"
                if etapa == "revisao" and not proximo:
                    self.restantes -= 1
                if etapa == "final" and self.estado == "pausada":
                    self.estado = "concluida"
            else:
                visitados.add(k)
                if not proximo:
                    self.estado = "concluida"
                elif (proximo not in self.posicoes or self.posicoes[proximo] in visitados
                      or "enviar" not in perfis[k]["permissoes"]
                      or "receber" not in perfis[self.posicoes[proximo]]["permissoes"]
                      or len(visitados) >= self.base["capacidade"]):
                    self.estado = "bloqueada"
        self.restantes = self.restantes - len(self.confirmados) if self.estado == "pausada" else 0
        return self

    def exibir(self):
        participantes = [dict(nome=self.base["perfis"][k]["nome"], modelo=p["modelo"], provedor=p["provedor"])
                         for k, p in self.pedido["perfis"].items()]
        return dict(rodada=self.rodada, pergunta=self.pedido["texto"], respostas=self.respostas,
                    estado=self.estado, restantes=self.restantes, participantes=participantes, paralela=self.paralela,
                    assincrona=self.pedido.get("assincrona", False))

    def equipe(self, catalogo):
        _exigir(_membros(catalogo, self.pedido["canal"], self.pedido["id"]) == self.membros, _MUDOU)
        agentes = {a["id"]: a for a in catalogo["agentes"]}
        _exigir(all(k in agentes and _perfil(agentes[k]) == self.base["perfis"][k]["marca"]
                    for k in self.ativos), _MUDOU)
        return {k: agentes[k] for k in self.ativos}

    def precisa_consultar(self, chave):
        if not self.paralela:
            return ("sequencia", chave) not in self.confirmados
        if chave == self.inicio or ("parecer", chave) not in self.confirmados:
            return True
        revisao = self.confirmados.get(("revisao", self.inicio))
        return bool(revisao and self.posicoes.get(revisao[1]) == chave
                    and ("correcao", chave) not in self.confirmados)

    def reautorizar(self, catalogo):
        self.equipe(catalogo)
        uso = catalogo["uso"]
        _exigir(self.estado == "pausada" and self.restantes > 0, "Esta rodada não admite novo despacho.")
        _exigir(uso.get("pendentes", 0) == len(self.reservados), "Confira as tentativas pendentes.")
        _exigir(uso["tentativas"] + self.restantes - len(self.reservados) <= self.pedido["teto"],
                "O teto original não cobre as etapas restantes.")
        perfis = {k: dict(p, confirmado=True) for k, p in self.pedido["perfis"].items()}
        return dict(self.pedido, perfis=perfis, autorizo=True, versao=catalogo["versao"])


def ler(catalogo, d, c):
    canal, alvo = d["canal"], d["id"]
    membros = _membros(c, canal, alvo)
    registros, lembrancas = [], {}
    agentes = {a["id"]: _perfil(a) for a in c["agentes"]}
    with catalogo.fila._conexao("operar"), catalogo._abrir(False) as db:
        _exigir(db.execute("SELECT versao FROM origem").fetchone()[0] == c["versao"], _MUDOU)
        if db.execute("PRAGMA user_version").fetchone()[0] < 6:
            return registros, lembrancas
        linhas = db.execute("""SELECT rodada,pedido,lembrar FROM conversas_livres WHERE canal=? AND alvo=?
                              ORDER BY rodada DESC LIMIT 20""", (canal, alvo)).fetchall()
        linhas = list(reversed(linhas))
        perfis = d.get("perfis", {})
        if d["acao"] == "retomar_livre" and linhas and linhas[-1][0] == d["rodada"]:
            rodada, blob, _ = linhas[-1]
            perfis = _ler(blob, _contexto(db, "pedido", canal, alvo, rodada))["pedido"]["perfis"]
        for rodada, blob, lembrar in linhas:
            base = _ler(blob, _contexto(db, "pedido", canal, alvo, rodada))
            registro = Registro(base, rodada).carregar(db)
            if registro.estado in ("incerta", "pausada") and c["uso"]["pendente"]:
                from packages.orchestration.turno import ativo
                pendentes = db.execute("""SELECT seq FROM passos_memoria JOIN turnos_livres USING(seq)
                                           WHERE rodada=? AND estado='pendente'""", (rodada,))
                if any(ativo(catalogo, seq) for seq, in pendentes):
                    registro.estado = "executando"
                    registro.restantes = 0
            registros.append(registro)
            if not lembrar or registro.estado != "concluida" or registro.membros != membros:
                continue
            # Uma troca por autor e rodada. A correção substitui o primeiro parecer.
            for k, r in {r["agente"]: r for r in registro.respostas}.items():
                mesma_conexao = all(registro.pedido["perfis"][k].get(c) == perfis.get(k, {}).get(c)
                                    for c in ("revisao", "conta"))
                if agentes.get(k) == base["perfis"][k]["marca"] and mesma_conexao:
                    lembrancas.setdefault(k, deque(maxlen=4)).append(
                        dict(pedido=registro.pedido["texto"], resposta=r["texto"][:4000]))
    return registros, lembrancas


def limpar(catalogo, canal, alvo, versao, *, apagar=False):
    with catalogo.fila._conexao("operar"), catalogo._abrir(True) as db:
        _exigir(db.execute("SELECT versao FROM origem").fetchone()[0] == versao, _MUDOU)
        _exigir(not catalogo_grupos._uso(db)["pendente"], "Confira as tentativas pendentes antes de apagar.")
        if db.execute("PRAGMA user_version").fetchone()[0] >= 6:
            sql = "DELETE FROM conversas_livres" if apagar else "UPDATE conversas_livres SET lembrar=0"
            db.execute(sql + " WHERE canal=? AND alvo=?", (canal, alvo))
            db.execute("UPDATE origem SET versao=versao+1")


def transferir_copia(db, escopo, *, restaurando):
    """Converte somente uma cópia em memória, com o formato nativo do módulo."""
    exigir_copia_em_memoria(db)
    converter = protecao_local.selar if restaurando else protecao_local.abrir
    _exigir(db.execute("SELECT org,projeto FROM origem").fetchall() == [escopo])
    _exigir(db.execute("PRAGMA user_version").fetchone()[0] in (6, 7))
    _exigir(not db.execute("SELECT 1 FROM turnos_livres WHERE estado='pendente'").fetchone())
    for rodada, canal, alvo, pedido in db.execute("SELECT rodada,canal,alvo,pedido FROM conversas_livres").fetchall():
        dados = converter(pedido, _contexto(db, "pedido", canal, alvo, rodada))
        db.execute("UPDATE conversas_livres SET pedido=? WHERE rodada=?", (dados, rodada))
    for seq, blob in db.execute("SELECT seq,resultado FROM passos_memoria WHERE resultado IS NOT NULL").fetchall():
        db.execute("UPDATE passos_memoria SET resultado=? WHERE seq=?", (converter(blob, _material(db, seq)), seq))
