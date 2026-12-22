"""Conjuntos locais imutáveis de exemplos agregados por projeto e especialista."""

import json
import re

from extensions.local import triagem
from packages.orchestration.avaliacao import _entradas
from packages.core.identidade import chave_registro, validar_identificador


_SQL = """CREATE TABLE treinos (
    numero INTEGER PRIMARY KEY CHECK(numero > 0),
    anterior TEXT NOT NULL, atual TEXT NOT NULL, rodada INTEGER NOT NULL,
    pedido TEXT NOT NULL CHECK(length(pedido)=64),
    dados TEXT NOT NULL CHECK(length(dados) BETWEEN 1 AND 65536),
    resumo TEXT NOT NULL CHECK(length(resumo)=64),
    UNIQUE(anterior, atual, rodada),
    FOREIGN KEY(anterior, atual, rodada) REFERENCES analises(anterior, atual, rodada)
) STRICT"""
_ETAPAS = ("integridade", "variacao")


def _exigir(condicao):
    if not condicao:
        raise ValueError("Treino local ou origem incompatível com o projeto.")


def _digest(s):
    return type(s) is str and re.fullmatch("[0-9a-f]{64}", s)


def _json(dados):
    return json.dumps(dados, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _escopo(db):
    return db.execute("SELECT org,nome FROM projeto").fetchone()


def _selo(db, linha):
    return chave_registro(["treino-v1", _escopo(db), *linha])


def conferir(db, versao):
    estrutura = db.execute("SELECT sql FROM sqlite_schema WHERE tbl_name='treinos' COLLATE NOCASE "
                           "AND sql IS NOT NULL").fetchall()
    if versao not in (21, 22, 23, 24, 27, 28, 31, 32):
        _exigir(not estrutura)
        return False
    _exigir(estrutura == [(_SQL,)])
    total, ultimo = db.execute("SELECT count(*),max(numero) FROM treinos").fetchone()
    _exigir(total > 0 and total == ultimo)
    _exigir(not db.execute("""SELECT 1 FROM treinos t LEFT JOIN analises a USING(anterior,atual,rodada)
                              WHERE a.resumo IS NOT t.pedido LIMIT 1""").fetchone())
    return True


def assinatura(indice):
    # Ordem do CSV, 1 e 1.0 não distinguem dois relatórios. A qualidade faz parte da identidade.
    return chave_registro([[k, q, None if v is None else v.as_integer_ratio()] for k, (q, v) in sorted(indice.items())])


def _evidencias(revisao, s):
    if s["estado"] != "concluida" or s.get("conferencia", {}).get("pendentes") != 0:
        raise PermissionError("Confira as prioridades de todos os achados e aprove a revisão antes de treinar.")
    _, altas, _, _, consultas, entregas = _entradas(s, revisao.linhas, revisao.itens)
    etapas = {}
    for nome, entrega in entregas.items():
        etapas[nome] = triagem.exemplos(nome, revisao.linhas[nome], entrega["achados"], altas,
                                        consulta=consultas[nome], respostas=entrega.get("respostas"))
    return dict(base=s.get("base"), fontes=revisao.fontes(s.get("base")), exemplos=etapas)


def _classes(exemplos):
    _exigir(type(exemplos) is dict and exemplos.keys() == set(_ETAPAS))
    etapas = {nome: triagem.validar_treino(nome, exemplos[nome]) for nome in _ETAPAS}
    _exigir(sum(sum(e.values()) for e in etapas.values()) <= 10000)
    if not any(e["altas"] and e["normais"] for e in etapas.values()):
        raise ValueError("Um especialista precisa ter exemplos humanos de alta e de prioridade normal.")
    return etapas


def _ler(db, numero):
    _exigir(type(numero) is int and 1 <= numero < 2**63)
    linha = db.execute("SELECT numero,anterior,atual,rodada,pedido,dados,resumo FROM treinos "
                       "WHERE numero=?", (numero,)).fetchone()
    _exigir(linha and _selo(db, linha[:-1]) == linha[-1])
    _, a, b, rodada, pedido, dados, resumo = linha
    _exigir(validar_identificador(a) != validar_identificador(b) and rodada > 0 and _digest(pedido))
    try:
        d = json.loads(dados)
        _exigir(type(d) is dict and d.keys() == {"instante", "base", "fontes", "exemplos"} and _json(d) == dados)
    except (ValueError, RecursionError):
        raise ValueError("Formato de treino inválido.") from None
    base = d["base"]
    _exigir(base is None or validar_identificador(base) not in (a, b))
    _exigir(type(d["fontes"]) is list and len(d["fontes"]) == 2 + int(base is not None)
            and all(_digest(h) for h in d["fontes"]))
    _exigir(type(d["instante"]) is int and 0 <= d["instante"] <= db.execute(
        "SELECT instante FROM projeto").fetchone()[0])
    etapas = _classes(d["exemplos"])
    info = dict(treino=numero, anterior=a, atual=b, rodada=rodada, base=base, instante=d["instante"],
                resumo=resumo, etapas=etapas)
    origem = db.execute("SELECT dados,resumo FROM analises WHERE anterior=? AND atual=? AND rodada=?",
                        (a, b, rodada)).fetchone()
    _exigir(origem and origem[1] == pedido)
    try:
        registro = json.loads(origem[0])
        _exigir(chave_registro(registro) == pedido and registro["rodada"] == rodada)
        _exigir(registro["eventos"][-1]["acao"] == "aprovar")
        anteriores = {}
        for evento in registro["eventos"]:
            if "treino" in evento:
                n, h = evento["treino"], evento["resumo_treino"]
                _exigir(evento["acao"] == "reservar" and type(n) is int and 0 < n < numero
                        and _digest(h) and anteriores.setdefault(n, h) == h)
    except (ValueError, TypeError, KeyError, IndexError, RecursionError):
        raise ValueError("Histórico de origem do treino inválido.") from None
    return info, d, anteriores


def obter(db, numero, *, origens=None):
    """Confere a cadeia sem repetir pareceres. Só o coordenador recebe as origens."""
    info, dados, anteriores = _ler(db, numero)
    if origens is not None:
        # Uma conferência humana pode ter visto sugestões de outros treinos.
        # Cada reserva aponta para um número menor e fixa o resumo daquela versão.
        codigos, fontes = origens
        pendentes = [(info, dados, anteriores)]
        visitados = {numero: info["resumo"]}
        while pendentes:
            atual, d, pais = pendentes.pop()
            codigos.update((atual["anterior"], atual["atual"], atual["base"]))
            fontes.update(d["fontes"])
            for n, h in pais.items():
                if n not in visitados:
                    pai = _ler(db, n)
                    visitados[n] = pai[0]["resumo"]
                    pendentes.append(pai)
                _exigir(visitados[n] == h)
    return info, dados


def listar(db):
    if not conferir(db, db.execute("SELECT versao FROM projeto").fetchone()[0]):
        return []
    return [obter(db, n)[0] for n, in db.execute("SELECT numero FROM treinos ORDER BY numero")]


def salvar(db, revisao, s, agora, corte=None):
    """A autorização do gestor e o conteúdo da rodada foram conferidos sob a trava do projeto."""
    origem = (*revisao.par, s["rodada"])
    formato, = db.execute("SELECT versao FROM projeto").fetchone()
    existe = conferir(db, formato)
    if existe:
        igual = db.execute("SELECT numero,pedido FROM treinos WHERE anterior=? AND atual=? AND rodada=?",
                           origem).fetchone()
        if igual:
            _exigir(igual[1] == s["pedido"])
            return obter(db, igual[0])[0]
    d = _evidencias(revisao, s)
    _classes(d["exemplos"])
    db.execute("BEGIN IMMEDIATE")
    if not existe:
        db.execute(_SQL)
        # 23/24 permite treinar em uma conferência anterior à publicação da primeira equipe.
        db.execute("""UPDATE projeto SET versao=(CASE WHEN versao IN (13,14) THEN 24
                      WHEN versao IN (29,30) THEN 32 WHEN versao IN (25,26) THEN 28 ELSE 22 END)-(versao%2)""")
    numero = db.execute("SELECT coalesce(max(numero),0)+1 FROM treinos").fetchone()[0]
    linha = (numero, *origem, s["pedido"], _json(dict(d, instante=agora)))
    db.execute("INSERT INTO treinos VALUES(?,?,?,?,?,?,?)", (*linha, _selo(db, linha)))
    info, _ = obter(db, numero)
    if corte:
        corte("antes_commit")
    db.commit()
    if corte:
        corte("apos_commit")
    return info


def vinculos(db, perfis, instante):
    """Vincula a equipe publicada a uma versão exata do treino de cada especialista."""
    vinculos = {}
    for etapa, perfil in perfis.items():
        if "treino" in perfil:
            info, d = obter(db, perfil["treino"])
            _exigir(info["instante"] <= instante)
            triagem.validar_escolha(etapa, d["exemplos"][etapa], perfil["triagem"])
            vinculos[etapa] = info["resumo"]
    return vinculos


def conferir_origens(db, ler, agora):
    """Antes de restaurar, reconstruir os agregados a partir das revisões aprovadas."""
    from packages.agents.analise import Revisao

    for info in listar(db):
        revisao = Revisao(db, ler(info["anterior"]), ler(info["atual"]), ler=ler)
        s = revisao.operar(agora, None, None, None, info["rodada"], None)
        _, d = obter(db, info["treino"])
        _exigir(s["historico"][-1]["instante"] <= info["instante"])
        _exigir(dict(_evidencias(revisao, s), instante=info["instante"]) == d)
