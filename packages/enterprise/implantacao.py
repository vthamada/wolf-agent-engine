"""Liberação local por projeto. O diário decide a etapa e o supervisor escolhe os operadores."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from packages.security import acesso
from packages.core.caminhos import caminho_local
from packages.enterprise import homologacao
from packages.core.identidade import chave_registro, validar_identificador


def _exigir(ok):
    if not ok:
        raise PermissionError("Confira o aceite, a etapa e os operadores autorizados.")


def instalacao():
    """Hash do PYZ em execução ou das fontes do controlador no desenvolvimento."""
    arquivo = getattr(__loader__, "archive", None)
    if arquivo:
        return sha256(Path(arquivo).read_bytes()).hexdigest()
    raiz = Path(__file__).resolve().parents[2]
    fontes = [raiz / nome for nome in ("estudio.py", "wolf_engine.py")]
    for pacote in ("apps", "packages", "extensions", "integrations"):
        fontes.extend((raiz / pacote).rglob("*.py"))
    return chave_registro([(p.relative_to(raiz).as_posix(), sha256(p.read_bytes()).hexdigest())
                   for p in sorted(fontes, key=lambda p: p.as_posix())])


def _marcado(indice):
    return indice.execute("SELECT 1 FROM auditoria WHERE acao='exigir_aceite' LIMIT 1").fetchone() is not None


def registrar(indice, estado, agora, sessao, versao):
    """Na primeira avaliação, exigir aceite mesmo se o commit do diário falhar."""
    if estado["modo"] != "empresarial":
        _exigir(not _marcado(indice))
        return
    # O aceite se refere à mesma equipe que será apresentada para liberação.
    if estado["estado"] in ("piloto", "concluida"):
        estado["publico"] = chave_registro(_publico(indice))
    # Registre primeiro a exigência no índice. Um diário perdido ou anterior
    # ao marco não pode voltar a liberar ninguém após uma queda ou restauração.
    indice.execute("""INSERT INTO auditoria(instante,usuario,acao,alvo,resultado)
                      VALUES(?,?,'exigir_aceite',?,'concluida')""",
                   (agora, sessao.nome, chave_registro([versao, estado])))
    indice.commit()


def _arquivo(fila):
    p = fila.pasta.parent / ("homologacao-" + chave_registro(fila.escopo) + ".sqlite")
    for sufixo in ("", "-wal", "-shm", "-journal"):
        alvo = caminho_local(p.with_name(p.name+sufixo))
        _exigir(not alvo.exists() or alvo.is_file() and alvo.stat().st_nlink == 1)
    return p


def _publico(indice):
    return {nome: chave_registro([nome, rev, sal.hex()]) for nome, rev, sal in indice.execute(
        "SELECT nome,revisao,sal FROM operadores WHERE papel='operador' AND ativo=1 ORDER BY nome")}


def _selecao(escopo, v, e, instante, agora, publico, registro):
    etapa, equipe, titulares, quando = registro
    _exigir(etapa == chave_registro([escopo, v, e]) and instante <= quando <= agora)
    _exigir(equipe == chave_registro(publico) == e.get("publico"))
    ids = json.loads(titulares)
    limite = len(publico) * e["percentual"] // 100
    _exigir(type(ids) is list and 0 < len(ids) == len(set(ids)) <= limite and set(ids) <= set(publico.values()))
    return ids


def observar(fila, indice, versao, recibo):
    """Vincula a validação final do cliente à versão e à sessão do operador."""
    if versao is not None:
        nome = fila._sessao.nome
        alvo = chave_registro([versao, _publico(indice)[nome], recibo])
        fila._registrar(indice, fila.atualizar_instante(indice), nome, "implantacao_envio", alvo, "concluida")


def observar_etapa(fila, indice, db, linha, e, agora):
    """Só uma etapa liberada, observada e sem pendências pode avançar."""
    v, escopo, instante, _ = linha
    _exigir(e.get("instalacao") == instalacao() and e["decisao"] == "aceitar" and not e["pendencias"])
    homologacao._revalidar(indice, e["equipe"])
    marco = indice.execute("SELECT seq,alvo FROM auditoria WHERE acao='exigir_aceite' ORDER BY seq DESC LIMIT 1").fetchone()
    _exigir(marco and marco[1] == chave_registro([v, e]))
    _exigir(db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='liberacoes'").fetchone())
    registro = db.execute("SELECT etapa,equipe,titulares,instante FROM liberacoes WHERE versao=?", (v,)).fetchone()
    _exigir(registro)
    publico = _publico(indice)
    ids = _selecao(escopo, v, e, instante, agora, publico, registro)
    inicio = registro[3]
    _exigir(agora >= inicio + e["medicao"]["janela_s"])
    selecao = indice.execute("""SELECT seq,alvo FROM auditoria WHERE seq>? AND acao='implantacao_selecao'
                                AND resultado='concluida' ORDER BY seq DESC LIMIT 1""", (marco[0],)).fetchone()
    _exigir(selecao and selecao[1] == chave_registro(registro))
    sinais = _medir(fila, indice, v, selecao[0], inicio, agora, ids)
    _exigir(sinais["pendentes"] == 0 and sinais["observados"] == len(ids))
    usados = sinais["observados"]
    return dict(versao=v, liberados=len(ids), observados=usados, inicio=inicio, fim=agora,
                selecao=selecao[1], instalacao=e["instalacao"])


def _medir(fila, indice, v, seq, inicio, agora, ids):
    from packages.providers.consumo import Consumo
    # Leitura sem criar livro, vencer reservas ou alterar relógios. A trava do
    # projeto exclui novos despachos durante a transição do diário.
    livro = Consumo(fila.pasta.parent, fila.escopo[0], relogio=fila.relogio)
    caminho = caminho_local(livro.arquivo)
    _exigir(caminho.is_file() and caminho.stat().st_nlink == 1)
    with closing(sqlite3.connect(caminho.as_uri() + "?mode=ro", uri=True)) as uso:
        uso.execute("PRAGMA trusted_schema=OFF")
        uso.execute("BEGIN")
        _exigir(uso.execute("SELECT org FROM controle").fetchall() == [(livro.org,)])
        pendentes, incertas = uso.execute("""SELECT count(*),count(*) FILTER(WHERE estado='incerta')
                    FROM recibos WHERE projeto=? AND estado IN ('reservada','enviada','incerta')""",
                    (fila.escopo[1],)).fetchone()
        marcadores = {alvo for alvo, in indice.execute("""SELECT alvo FROM auditoria WHERE seq>?
                AND acao='implantacao_envio' AND resultado='concluida' AND instante BETWEEN ? AND ?""",
                (seq, inicio, agora))}
        usados = set()
        for recibo, in uso.execute("""SELECT id FROM recibos WHERE projeto=? AND instante BETWEEN ? AND ?
                AND estado='confirmada' AND origem IS NULL AND modalidade='assinatura' AND tokens>0""",
                (fila.escopo[1], inicio, agora)):
            for titular in ids:
                alvo = chave_registro([v, titular, recibo])
                if alvo in marcadores:
                    usados.add(titular)
                    break
            if len(usados) == len(ids):
                break
    return dict(observados=len(usados), pendentes=pendentes, incertas=incertas)


def _ler(fila, indice, pedido):
    # O chamador mantém a trava do projeto até persistir a reserva ou o despacho.
    acao = pedido["acao"]
    liberar = acao == "liberar"
    s = fila._sessao
    simples = dict(estado="sem_avaliacao", liberado=False, alcance=0)
    p = _arquivo(fila)
    if not p.exists():
        _exigir(not liberar and not _marcado(indice))
        return simples
    with closing(sqlite3.connect(p.as_uri()+"?mode=rw", uri=True)) as db, db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        linha = db.execute("SELECT versao,escopo,instante,estado FROM eventos ORDER BY versao DESC LIMIT 1").fetchone()
        if not linha:
            _exigir(not liberar and not _marcado(indice))
            return simples
        v, escopo, instante, bruto = linha
        agora = fila.atualizar_instante(indice)
        _exigir(escopo == chave_registro(fila.escopo) and agora >= instante)
        e = json.loads(bruto)
        if e["modo"] == "treino":
            _exigir(not liberar and not _marcado(indice))
            return dict(simples, estado="treinamento")
        _exigir(e["modo"] == "empresarial")
        publico = _publico(indice)
        limite = len(publico) * e["percentual"] // 100
        r = dict(estado=e["estado"], versao=v, percentual=e["percentual"], total=len(publico),
                 limite=limite, revisao=e["revisao"], metas=e["metas"], alcance=0, liberado=False,
                 alerta=e.get("alerta"), parada=e.get("parada"), agora=agora,
                 pendencias=e.get("pendencias", []), pode_liberar=False, selecionado=False)
        if e["estado"] not in ("piloto","concluida"):
            _exigir(not liberar)
            return r
        _exigir(e["decisao"] == "aceitar" and not e["pendencias"])
        marco = indice.execute("SELECT alvo FROM auditoria WHERE acao='exigir_aceite' ORDER BY seq DESC LIMIT 1").fetchone()
        if (e.get("publico") != chave_registro(publico) or not marco or marco[0] != chave_registro([v,e])
                or e.get("instalacao") != instalacao()):
            _exigir(not liberar)
            return dict(r, estado="cadastro_alterado")
        try:
            homologacao._revalidar(indice, e["equipe"])
        except PermissionError:
            _exigir(not liberar)
            return dict(r, estado="cadastro_alterado")
        r["instalacao"] = e["instalacao"]
        supervisor = s.papel == "supervisor" and homologacao._ativo(indice, s.nome, s.papel) == e["equipe"]["supervisor"]
        if supervisor:
            r["operadores"] = list(publico)
        db.execute("""CREATE TABLE IF NOT EXISTS liberacoes(
            versao INTEGER PRIMARY KEY, etapa TEXT NOT NULL, equipe TEXT NOT NULL,
            titulares TEXT NOT NULL, instante INTEGER NOT NULL) STRICT""")
        registro = db.execute("SELECT etapa,equipe,titulares,instante FROM liberacoes WHERE versao=?", (v,)).fetchone()
        if liberar:
            nomes = pedido["operadores"]
            _exigir(supervisor and not registro and type(pedido["versao"]) is int and pedido["versao"] == v
                    and pedido["confirmar"] is True and pedido["revisao"] == e["revisao"]
                    and type(nomes) is list and 0 < len(nomes) <= limite
                    and all(validar_identificador(n) in publico for n in nomes) and len(set(nomes)) == len(nomes))
            registro = (chave_registro([escopo,v,e]), chave_registro(publico), json.dumps(sorted(publico[n] for n in nomes)), agora)
            db.execute("INSERT INTO liberacoes VALUES(?,?,?,?,?)", (v,*registro))
            fila._registrar(indice, agora, s.nome, "implantacao_selecao", chave_registro(registro), "concluida")
            # O índice confirma antes do diário. Uma falha impede expansão e uso.
            indice.commit()
        if not registro:
            return dict(r, pode_liberar=supervisor and limite > 0)
        r.pop("operadores", None)
        ids = _selecao(escopo, v, e, instante, agora, publico, registro)
        quando = registro[3]
        atual = indice.execute("""SELECT alvo,seq FROM auditoria WHERE acao='implantacao_selecao'
                                  AND resultado='concluida' ORDER BY seq DESC LIMIT 1""").fetchone()
        _exigir(atual and atual[0] == chave_registro(registro))
        r["observacao_ate"] = quando + e["medicao"]["janela_s"]
        if supervisor or s.papel in ("gestor","auditor"):
            r["incluidos"] = [n for n in publico if publico[n] in ids]
            if not liberar:
                try:
                    r["medicao"] = _medir(fila, indice, v, atual[1], quando, agora, ids)
                except (OSError, sqlite3.Error, PermissionError, ValueError):
                    # Estado desconhecido nunca substitui a comprovação na transição.
                    r["medicao"] = None
        return dict(r, alcance=len(ids), liberado=True, selecionado=publico.get(s.nome) in ids, liberado_em=quando)


def exigir(fila, indice):
    r = _ler(fila, indice, {"acao":"estado"})
    if r["estado"] not in ("sem_avaliacao","treinamento"):
        _exigir(r["liberado"] and r["selecionado"])
        return r["versao"]
    return None


def executar(fila, pedido):
    _exigir(type(pedido) is dict and pedido.get("acao") in ("estado", "liberar"))
    liberar = pedido["acao"] == "liberar"
    _exigir(pedido.keys() == ({"acao","versao","revisao","operadores","confirmar"} if liberar else {"acao"}))
    with fila._conexao("decidir" if liberar else "ler", "implantacao_"+pedido["acao"]) as indice:
        _exigir(acesso.protegido(indice))
        return _ler(fila, indice, pedido)
