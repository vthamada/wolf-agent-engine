"""Laboratório Evolution. Uma regra declarativa, sem ferramentas ou chamadas a modelos."""
from contextlib import closing, contextmanager
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from time import time


ESCOPO = ("local", "piloto", "conselho", "analista")
NIVEIS = ("organizacao", "projeto", "grupo", "agente")
_BASE = 18
# Amostras sintéticas de supervisão. Os rótulos dos testes não participam do ajuste.
_TREINO = ((-4, False), (7, False), (10, True), (-13, True), (19, True))
_TESTE = ((0, False), (-3, False), (9, False), (-11, True), (12, True),
          (15, True), (-17, True), (18, True), (-21, True), (28, True))
_MONITOR = ((-1, False), (8, False), (-12, True), (16, True), (20, True))
_MUDANCA = ((-1, False), (8, False), (-12, False), (16, False), (20, True))


class ErroEvolution(ValueError):
    """Mensagem fixa exibível no Estúdio."""


def _exigir(condicao, aviso="Operação de evolução indisponível."):
    if not condicao:
        raise ErroEvolution(aviso)


def _json(objeto):
    return json.dumps(objeto, sort_keys=True, separators=(",", ":"))


def _resumo(*partes):
    return sha256(_json(partes).encode("ascii")).hexdigest()


@contextmanager
def _abrir(pasta):
    raiz = Path(pasta)
    _exigir(raiz.is_dir() and not raiz.is_symlink() and not raiz.is_junction())
    arquivo = raiz / "evolution.sqlite"
    for sufixo in ("", "-shm", "-wal", "-journal"):
        p = arquivo.with_name(arquivo.name + sufixo)
        _exigir(not p.is_symlink() and (not p.exists() or (p.is_file() and p.stat().st_nlink == 1)))
    with closing(sqlite3.connect(arquivo, timeout=5)) as db, db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA secure_delete=ON")
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS evolucao(
                      seq INTEGER PRIMARY KEY, escopo TEXT NOT NULL, acao TEXT NOT NULL,
                      autor TEXT NOT NULL, instante INTEGER NOT NULL, estado TEXT NOT NULL,
                      selo TEXT NOT NULL) STRICT""")
        db.execute("CREATE INDEX IF NOT EXISTS ev_escopo ON evolucao(escopo,seq)")
        db.execute("""CREATE TABLE IF NOT EXISTS limites(
                      chave TEXT PRIMARY KEY, nivel INTEGER NOT NULL CHECK(nivel BETWEEN 0 AND 5),
                      revisao INTEGER NOT NULL) STRICT""")
        yield db


def _chaves(escopo):
    _exigir(type(escopo) is tuple and len(escopo) == 4 and
            all(type(s) is str and re.fullmatch("[a-z0-9][a-z0-9-]{0,63}", s) for s in escopo))
    return {k: _resumo(*escopo[:i]) for i, k in enumerate(NIVEIS, 1)}


def _nova():
    return dict(ativa=1, limiar=_BASE, automatico=False, experiencias=0, proposta=None,
                monitoramento=None, diagnostico=None, ultima=1, amostras=[], bloqueio=False,
                correcoes={})


def _ler(db, chaves):
    niveis, revisao = {}, 0
    for nome, chave in chaves.items():
        n, seq = db.execute("SELECT nivel,revisao FROM limites WHERE chave=?", (chave,)).fetchone() or (0, 0)
        niveis[nome] = n
        revisao = max(revisao, seq)
    versao_politica = revisao
    estado, historico = None, []
    for seq, acao, autor, instante, dados, selo in db.execute("""SELECT seq,acao,autor,instante,estado,selo
            FROM evolucao WHERE escopo=? ORDER BY seq DESC LIMIT 20""", (chaves["agente"],)):
        _exigir(selo == _resumo(chaves["agente"], seq, acao, autor, instante, dados),
                "Histórico de evolução inconsistente.")
        if estado is None:
            estado = json.loads(dados)
            # A restauração de um teto superior não reativa uma autorização anterior.
            if estado.get("autorizacao", 0) < versao_politica:
                estado["automatico"] = False
        revisao = max(revisao, seq)
        historico.append(dict(acao=acao, autor=autor, versao=seq, instante=instante))
    return estado or _nova(), niveis, revisao, historico


def _salvar(db, chaves, estado, acao, autor, niveis):
    seq = db.execute("SELECT coalesce(max(seq),0)+1 FROM evolucao").fetchone()[0]
    if acao == "configurar":
        estado["autorizacao"] = seq if estado["automatico"] else 0
    agora, dados = int(time()), _json(estado)
    selo = _resumo(chaves["agente"], seq, acao, autor, agora, dados)
    db.execute("INSERT INTO evolucao VALUES(?,?,?,?,?,?,?)",
               (seq, chaves["agente"], acao, autor, agora, dados, selo))
    if acao in ("esquecer", "expirar"):
        # Preserva a cronologia e os papéis, elimina as cópias anteriores dos exemplos.
        chave = chaves["agente"]
        registros = db.execute("""SELECT seq,acao,autor,instante,estado,selo FROM evolucao
                                  WHERE escopo=? AND seq<?""", (chave, seq)).fetchall()
        for n, nome, papel, t, antigo, digest in registros:
            _exigir(digest == _resumo(chave, n, nome, papel, t, antigo))
            db.execute("UPDATE evolucao SET estado='{}',selo=? WHERE seq=?",
                       (_resumo(chave, n, nome, papel, t, "{}"), n))
    if acao == "configurar":
        for nome, chave in chaves.items():
            db.execute("""INSERT INTO limites VALUES(?,?,?) ON CONFLICT(chave)
                       DO UPDATE SET nivel=excluded.nivel,revisao=excluded.revisao
                       WHERE nivel<>excluded.nivel""", (chave, niveis[nome], seq))


def _predicao(limiar, valor):
    return None if valor is None else abs(valor) >= limiar


def _comparar(antigo, novo, casos):
    antes = depois = regressoes = omissoes = 0
    for x, esperado in casos:
        a = _predicao(antigo, x) == esperado
        b = _predicao(novo, x) == esperado
        antes += a
        depois += b
        regressoes += a and not b
        omissoes += esperado and not b
    # Custo sintético em comparações. Nenhum preço, tempo ou token é inferido.
    return dict(total=len(casos), antes=antes, depois=depois, regressoes=regressoes,
                omissoes=omissoes, custo_antes=len(casos), custo_depois=len(casos))


def _melhor(m):
    return (m["depois"] > m["antes"] and m["regressoes"] == m["omissoes"] == 0
            and m["custo_depois"] <= m["custo_antes"])


def _propor(e, chave):
    # Os rótulos do operador têm prioridade sobre os exemplos da demonstração.
    # Empates favorecem o menor ajuste da competência em uso.
    def perda(limiar):
        def erros(casos):
            return sum(_predicao(limiar, x) != y for x, y in casos)
        return erros(e["correcoes"].values()), erros(e["amostras"]), abs(limiar - e["limiar"])

    limiar = min(range(1, 101), key=perda)
    e["ultima"] += 1
    manifesto = dict(formato=1, nome="priorizar-variacao", escopo=chave, versao=e["ultima"],
                     autor="aprendizado-local", entrada="diferenca-inteira-ou-ausente",
                     saida="prioridade-ou-ausente", limiar=limiar, permissoes=[], dependencias=[],
                     origem=_resumo(chave, e["amostras"], e["correcoes"]), licenca="uso-interno-sintetico")
    e["proposta"] = dict(versao=e["ultima"], estado="proposta", anterior=e["ativa"],
                         limiar_anterior=e["limiar"], manifesto=manifesto, resumo=_resumo(manifesto),
                         descricao=f"Priorizar diferenças absolutas de {limiar} unidades ou mais.",
                         metricas=None)
    e["monitoramento"] = e["diagnostico"] = None


def _validar(p, chave):
    m = p["manifesto"]
    _exigir(_resumo(m) == p["resumo"] and m["escopo"] == chave and m["versao"] == p["versao"]
            and m["permissoes"] == m["dependencias"] == [] and m["nome"] == "priorizar-variacao"
            and type(m["limiar"]) is int and 1 <= m["limiar"] <= 100,
            "Manifesto de evolução inválido.")
    return m["limiar"]


def _ativar(e, chave, automatica):
    p = e["proposta"]
    limiar = _validar(p, chave)
    m = _comparar(e["limiar"], limiar, _TESTE)
    _exigir(p["anterior"] == e["ativa"] and p["metricas"] == m and _melhor(m))
    if automatica:
        _exigir(e["automatico"] and not e["bloqueio"] and e["limiar"] == _BASE and limiar == 10)
    e["ativa"], e["limiar"] = p["versao"], limiar
    p.update(estado="ativa", automatica=automatica)


def _reverter(e):
    p = e["proposta"]
    e["ativa"], e["limiar"] = p["anterior"], p["limiar_anterior"]
    p["estado"] = "revertida"
    e["automatico"] = False
    e["bloqueio"] = True


def _acoes(e, nivel, supervisor):
    p = e["proposta"]
    estado = p and p["estado"]
    acoes = ["configurar"] if supervisor else []
    if supervisor and e["correcoes"]:
        acoes.append("esquecer")
    if nivel >= 1 and supervisor:
        acoes.append("feedback")
    if nivel >= 1 and estado not in ("ativa", "proposta", "avaliada"):
        acoes.append("aprender")
    if nivel >= 3 and estado == "proposta":
        acoes.append("avaliar")
    if supervisor and estado in ("proposta", "avaliada"):
        acoes.append("rejeitar")
    if supervisor and nivel >= 3 and estado == "avaliada":
        acoes.append("aprovar")
    if estado == "ativa":
        if nivel >= 1:
            acoes.append("monitorar")
        if supervisor:
            acoes.append("reverter")
    if nivel == 5:
        acoes.append("diagnosticar")
    return acoes


def _esquecer(e):
    # A versão derivada dos exemplos também perde a autorização.
    ultima = e["ultima"]
    e.clear()
    e.update(_nova(), ultima=ultima, bloqueio=True)


def _alterar(d, e, niveis, supervisor, chave):
    acao = d["acao"]
    nivel = min(niveis.values())
    _exigir(acao in _acoes(e, nivel, supervisor))
    autor = "supervisor" if supervisor else "agente"
    campos = {"acao", "versao"}
    if acao == "esquecer":
        _exigir(d.keys() == campos)
        _esquecer(e)
        return acao, autor
    if acao == "configurar":
        _exigir(d.keys() == campos | {"niveis", "automatico"} and type(d["niveis"]) is dict
                and d["niveis"].keys() == niveis.keys()
                and all(type(n) is int and 0 <= n <= 5 for n in d["niveis"].values())
                and type(d["automatico"]) is bool)
        niveis.update(d["niveis"])
        _exigir(not d["automatico"] or min(niveis.values()) >= 4,
                "A adaptação automática exige nível 4 em todo o escopo.")
        e["automatico"] = d["automatico"]
        e["bloqueio"] = False
        return acao, autor

    p = e["proposta"]
    if acao == "feedback":
        _exigir(d.keys() == campos | {"diferenca", "prioridade", "evidencia"}
                and type(d["diferenca"]) is int and abs(d["diferenca"]) <= 1_000_000
                and type(d["prioridade"]) is bool and type(d["evidencia"]) is str
                and re.fullmatch(r"[a-zA-Z0-9_.:-]{1,128}", d["evidencia"]))
        ref = _resumo(chave, d["evidencia"])
        anterior = e["correcoes"].get(ref)
        _exigir(anterior is not None or len(e["correcoes"]) < 100,
                "Limite de cem evidências sintéticas atingido.")
        _exigir(anterior is None or anterior[0] == d["diferenca"],
                "A diferença desta evidência já foi registrada.")
        if anterior is not None and anterior[1] == d["prioridade"]:
            return None, autor
        if not e["correcoes"]:
            e["expira"] = int(time()) + 30 * 86400
        e["correcoes"][ref] = [d["diferenca"], d["prioridade"]]
        e["experiencias"] = len(e["amostras"]) + len(e["correcoes"])
        if p and p["estado"] in ("proposta", "avaliada"):
            p["estado"] = "desatualizada"
        return acao, autor
    if acao == "aprender":
        # A UI envia apenas identificadores fechados de lotes fictícios, nunca textos de conversa.
        _exigir(d.keys() == campos or (supervisor and d.keys() == campos | {"cenario"}
                                      and d["cenario"] == "ruidoso"))
        amostras = list(_TREINO)
        if d.get("cenario") == "ruidoso":
            amostras.extend(((5, True), (6, True)))
        e["amostras"] = amostras
        e["experiencias"] = len(amostras) + len(e["correcoes"])
        if nivel >= 2:
            _propor(e, chave)
        else:
            e["proposta"] = None
        return acao, autor

    if acao == "monitorar":
        _exigir(d.keys() == campos or (supervisor and d.keys() == campos | {"cenario"}
                                      and d["cenario"] == "mudanca"))
        m = _comparar(p["limiar_anterior"], e["limiar"], _MUDANCA if "cenario" in d else _MONITOR)
        e["monitoramento"] = m
        if m["regressoes"]:
            _reverter(e)
            return "reverter_regressao", "politica"
        return acao, autor

    _exigir(d.keys() == campos)
    if acao == "avaliar":
        m = _comparar(e["limiar"], _validar(p, chave), _TESTE)
        p.update(metricas=m, estado="avaliada" if _melhor(m) else "reprovada")
        if (_melhor(m) and nivel >= 4 and e["automatico"] and not e["bloqueio"]
                and p["manifesto"]["limiar"] == 10):
            _ativar(e, chave, True)
            return "adaptar", "politica"
    elif acao == "aprovar":
        _ativar(e, chave, False)
    elif acao == "rejeitar":
        p["estado"] = "rejeitada"
        e["automatico"] = False
        e["bloqueio"] = True
    elif acao == "reverter":
        _reverter(e)
    elif acao == "diagnosticar":
        m = e["monitoramento"] or (p and p["metricas"])
        if not m:
            e["diagnostico"] = "Reunir correções e testar uma proposta em amostras separadas."
        elif m["regressoes"]:
            e["diagnostico"] = "Revisar o critério com o operador antes de propor outro limiar."
        else:
            e["diagnostico"] = "Ampliar a validação com dados de outro período antes de expandir o uso."
    return acao, autor


def executar(pasta, d, *, supervisor=False, escopo=ESCOPO):
    """Recebe o papel e o escopo do chamador confiável, nunca do corpo da ação."""
    _exigir(type(d) is dict and type(d.get("acao")) is str and type(supervisor) is bool)
    chaves = _chaves(escopo)
    with _abrir(pasta) as db:
        e, niveis, versao, historico = _ler(db, chaves)
        if e["correcoes"] and e.get("expira", 0) <= int(time()):
            _esquecer(e)
            _salvar(db, chaves, e, "expirar", "politica", niveis)
            e, niveis, versao, historico = _ler(db, chaves)
        if d != {"acao": "estado"}:
            _exigir(type(d.get("versao")) is int and d["versao"] == versao,
                    "Estado alterado. Atualize o painel antes de continuar.")
            acao, autor = _alterar(d, e, niveis, supervisor, chaves["agente"])
            if acao is not None:
                _salvar(db, chaves, e, acao, autor, niveis)
            e, niveis, versao, historico = _ler(db, chaves)
        if e["proposta"]:
            _validar(e["proposta"], chaves["agente"])
        nivel = min(niveis.values())
        return dict(versao=versao, niveis=niveis, nivel=nivel, ativa=e["ativa"], limiar=e["limiar"],
                    automatico=e["automatico"] and nivel >= 4, experiencias=e["experiencias"],
                    proposta=e["proposta"], historico=historico, acoes=_acoes(e, nivel, supervisor),
                    monitoramento=e["monitoramento"], diagnostico=e["diagnostico"],
                    feedbacks=len(e["correcoes"]), expira=e.get("expira"))


def classificar(pasta, diferenca, *, escopo=ESCOPO, versao=None):
    """Aplica a versão ativa do classificador somente a um valor sintético já disponível."""
    _exigir(diferenca is None or (type(diferenca) is int and abs(diferenca) <= 1_000_000))
    e = executar(pasta, {"acao": "estado"}, escopo=escopo)
    _exigir(versao is None or (type(versao) is int and versao == e["ativa"]),
            "A versão da competência mudou. Confira a nova avaliação.")
    return dict(versao=e["ativa"], limiar=e["limiar"], prioridade=_predicao(e["limiar"], diferenca))
