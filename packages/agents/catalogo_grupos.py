"""Agentes do Estúdio. Cada passo local publica o parecer e o débito no mesmo recibo."""

from contextlib import closing, contextmanager
import json
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory
from uuid import uuid4

from extensions.local.analistas import MODELOS
from packages.security import acesso
from packages.providers import dupla_ia
from packages.orchestration.fila import Fila
from packages.providers.config_modelos import APIS, HTTP


class ErroCatalogo(ValueError):
    """Mensagens fixas, sem eco de dados enviados pelo operador."""


_ESCOPO = ("local", "piloto")
_INVALIDO = "Confira os campos do cadastro."
_ACESSO = "O catálogo exige o projeto piloto local com dados sintéticos."
_BANCO = "Catálogo indisponível. Confira a pasta do piloto."
_CAMPOS = {
    "catalogo": {"acao"},
    "exemplo": {"acao", "versao"},
    "equipe_livre": {"acao", "versao"},
    "equipe_mista": {"acao", "versao"},
    "conversa": {"acao", "canal", "id"},
    "mensagem": {"acao", "canal", "id", "versao", "destino", "tarefa", "origem"},
    "historico_grupo": {"acao", "grupo"},
    "agente": {"acao", "versao", "dados"},
    "grupo": {"acao", "versao", "dados"},
    "avancar_grupo": {"acao", "versao", "grupo"},
    "reiniciar_grupo": {"acao", "versao", "grupo"},
}
_OPCOES = {
    "icone": ("shield", "chart", "star", "book", "bolt", "box"),
    "cor": ("violet", "teal", "blue", "orange", "rose", "gray"),
    "provedor": ("claude-code", "codex", "antigravity", *HTTP),
    "modelo": (*MODELOS["integridade"], *MODELOS["variacao"]),
}
_SQL = (
    "CREATE TABLE origem(org TEXT, projeto TEXT, versao INTEGER) STRICT",
    "CREATE TABLE agentes(id TEXT PRIMARY KEY, perfil TEXT NOT NULL) STRICT",
    """CREATE TABLE grupos(id TEXT PRIMARY KEY, nome TEXT NOT NULL, membros TEXT NOT NULL,
       rodada INTEGER NOT NULL, lote TEXT) STRICT""",
    """CREATE TABLE passos(grupo TEXT NOT NULL REFERENCES grupos(id), rodada INTEGER NOT NULL,
       posicao INTEGER NOT NULL, agente TEXT NOT NULL REFERENCES agentes(id), perfil TEXT NOT NULL,
       instante INTEGER NOT NULL, parecer TEXT NOT NULL, resumo TEXT NOT NULL,
       PRIMARY KEY(grupo,rodada,posicao), UNIQUE(grupo,rodada,agente)) STRICT""",
)
_SQL_CANAIS = (
    """CREATE TABLE entregas(seq INTEGER PRIMARY KEY, canal TEXT NOT NULL, alvo TEXT NOT NULL,
       ativo INTEGER NOT NULL DEFAULT 1, origem INTEGER NOT NULL, agente TEXT NOT NULL REFERENCES agentes(id),
       instante INTEGER NOT NULL, nome TEXT NOT NULL, icone TEXT NOT NULL, cor TEXT NOT NULL,
       modelo TEXT NOT NULL, provedor TEXT NOT NULL, resumo TEXT NOT NULL, tarefa TEXT NOT NULL,
       automatico INTEGER NOT NULL, parecer TEXT NOT NULL, lote TEXT,
       CHECK((origem=0)=(lote IS NOT NULL))) STRICT""",
    "CREATE UNIQUE INDEX encaminhamentos ON entregas(origem,agente) WHERE origem>0",
    "CREATE INDEX historico_canal ON entregas(canal,alvo,ativo,seq)",
    "CREATE INDEX consumo_canal ON entregas(agente)",
)


_SQL_LIVRE = (
    """CREATE TABLE turnos_livres(seq INTEGER PRIMARY KEY, agente TEXT NOT NULL REFERENCES agentes(id),
       canal TEXT NOT NULL, alvo TEXT NOT NULL, instante INTEGER NOT NULL, modelo TEXT NOT NULL,
       limite INTEGER NOT NULL, individual INTEGER NOT NULL, estado TEXT NOT NULL,
       entrada INTEGER, saida INTEGER) STRICT""",
    "CREATE UNIQUE INDEX turno_em_aberto ON turnos_livres(estado) WHERE estado='pendente'",
)


_SQL_PROVEDORES = (
    """CREATE TABLE provedores_livres(seq INTEGER PRIMARY KEY REFERENCES turnos_livres(seq),
       provedor TEXT NOT NULL CHECK(provedor IN ('codex','claude-code','antigravity'))) STRICT""",
)


_SQL_MULTIPLOS = (
    """CREATE TABLE provedores_livres(seq INTEGER PRIMARY KEY REFERENCES turnos_livres(seq),
       provedor TEXT NOT NULL CHECK(provedor IN ('codex','claude-code','antigravity',
       'ollama','lmstudio','llamacpp','openai-api','anthropic-api','gemini-api','compatible-api'))) STRICT""",
)


_SQL_PARALELO = (
    "CREATE UNIQUE INDEX turno_por_agente ON turnos_livres(agente) WHERE estado='pendente'",
    """CREATE TABLE etapas_livres(seq INTEGER PRIMARY KEY REFERENCES turnos_livres(seq),
       rodada INTEGER NOT NULL REFERENCES turnos_livres(seq),
       etapa TEXT NOT NULL CHECK(etapa IN ('plano','parecer','revisao','correcao','final'))) STRICT""",
)


_SQL_MEMORIA = (
    "CREATE TABLE identidade_local(id TEXT PRIMARY KEY) STRICT",
    """CREATE TABLE conversas_livres(rodada INTEGER PRIMARY KEY REFERENCES turnos_livres(seq),
       canal TEXT NOT NULL, alvo TEXT NOT NULL, pedido BLOB NOT NULL,
       lembrar INTEGER NOT NULL DEFAULT 1 CHECK(lembrar IN (0,1))) STRICT""",
    "CREATE INDEX conversas_por_canal ON conversas_livres(canal,alvo,rodada)",
    """CREATE TABLE passos_memoria(seq INTEGER PRIMARY KEY REFERENCES turnos_livres(seq),
       rodada INTEGER NOT NULL REFERENCES conversas_livres(rodada) ON DELETE CASCADE,
       etapa TEXT NOT NULL, agente TEXT NOT NULL, iniciado INTEGER NOT NULL DEFAULT 0 CHECK(iniciado IN (0,1)),
       resultado BLOB, UNIQUE(rodada,etapa,agente)) STRICT""",
)


def _uso(db):
    uso = dict(agentes={}, tentativas=0, pendente=0, entrada=0, saida=0, sem_medicao=0)
    formato = db.execute("PRAGMA user_version").fetchone()[0]
    if formato >= 3:
        for agente, n, entrada, saida, faltam, pendente in db.execute("""
            SELECT agente,count(*),sum(entrada),sum(saida),count(*)-count(entrada),
                   max(CASE WHEN estado='pendente' THEN seq END) FROM turnos_livres GROUP BY agente"""):
            uso["agentes"][agente] = n
            uso["tentativas"] += n
            uso["entrada"] += entrada or 0
            uso["saida"] += saida or 0
            uso["sem_medicao"] += faltam
            if pendente:
                uso["pendente"] = min(uso["pendente"] or pendente, pendente)
                uso["pendentes"] = uso.get("pendentes", 0) + 1
        if uso["pendente"]:
            agente, modelo, instante = db.execute(
                "SELECT agente,modelo,instante FROM turnos_livres WHERE seq=?", (uso["pendente"],)).fetchone()
            uso["detalhe"] = dict(agente=agente, modelo=modelo, instante=instante)
            if formato >= 6:
                reserva = db.execute("""SELECT t.canal,t.alvo FROM turnos_livres t JOIN passos_memoria p USING(seq)
                                        WHERE t.seq=? AND p.iniciado=0""", (uso["pendente"],)).fetchone()
                if formato >= 7 and not reserva:
                    local = db.execute("""SELECT t.canal,t.alvo,p.provedor FROM turnos_livres t
                        JOIN provedores_livres p USING(seq) JOIN passos_memoria m USING(seq)
                        WHERE t.seq=? AND m.iniciado=1 AND m.resultado IS NULL AND m.etapa='parecer'
                        AND t.seq<>m.rodada""", (uso["pendente"],)).fetchone()
                    from packages.providers.config_modelos import LOCAIS
                    if local and local[2] in LOCAIS:
                        uso["detalhe"].update(local=True, canal=local[0], alvo=local[1])
                if reserva:
                    uso["detalhe"].update(reservada=True, canal=reserva[0], alvo=reserva[1])
        if formato >= 4:
            uso["provedores"] = {}
            for nome, n, entrada, saida, faltam in db.execute("""
                SELECT p.provedor,count(*),sum(t.entrada),sum(t.saida),count(*)-count(t.entrada)
                FROM turnos_livres t JOIN provedores_livres p USING(seq) GROUP BY p.provedor"""):
                uso["provedores"][nome] = dict(tentativas=n, entrada=entrada, saida=saida, sem_medicao=faltam)
            if sum(p["tentativas"] for p in uso["provedores"].values()) != uso["tentativas"]:
                raise ErroCatalogo(_BANCO)
        elif uso["tentativas"]:
            uso["provedores"] = {"codex": {k: uso[k] for k in ("tentativas", "entrada", "saida", "sem_medicao")}}
    return uso


def _id(valor):
    return type(valor) is str and re.fullmatch("[a-f0-9]{32}", valor)


def _texto(valor, limite, linhas=False):
    if type(valor) is not str or not valor.strip() or len(valor) > limite:
        raise ErroCatalogo(_INVALIDO)
    texto = valor.replace("\r\n", "\n").strip()
    if not (texto.replace("\n", "") if linhas else texto).isprintable():
        raise ErroCatalogo(_INVALIDO)
    return texto


def _lista(lista, permitidos):
    return (type(lista) is list and all(type(v) is str and v in permitidos for v in lista)
            and len(lista) == len(set(lista)))


def _validar(d):
    if (type(d) is not dict or type(d.get("acao")) is not str
            or d.keys() != _CAMPOS.get(d["acao"])):
        raise ErroCatalogo(_INVALIDO)
    if d["acao"] == "catalogo":
        return
    if d["acao"] in ("conversa", "mensagem"):
        if d["canal"] not in ("direto", "grupo") or not _id(d["id"]):
            raise ErroCatalogo(_INVALIDO)
        if d["acao"] == "conversa":
            return
    if d["acao"] == "historico_grupo":
        if not _id(d["grupo"]):
            raise ErroCatalogo(_INVALIDO)
        return
    if type(d["versao"]) is not int or d["versao"] < 0:
        raise ErroCatalogo(_INVALIDO)
    if d["acao"] in ("exemplo", "equipe_livre", "equipe_mista"):
        if d["versao"] != 0:
            raise ErroCatalogo("O exemplo exige um catálogo novo.")
        return
    if d["acao"] == "mensagem":
        if ((d["destino"] != "" and not _id(d["destino"]))
                or d["tarefa"] not in ("analisar", "integridade", "variacao")
                or type(d["origem"]) is not int or not 0 <= d["origem"] < 2**63
                or (d["canal"] == "direto" and (d["id"] != d["destino"] or d["origem"]))):
            raise ErroCatalogo(_INVALIDO)
        return
    if "grupo" in d:
        if not _id(d["grupo"]):
            raise ErroCatalogo(_INVALIDO)
        return
    p = d["dados"]
    if type(p) is not dict or (p.get("id") != "" and not _id(p.get("id"))):
        raise ErroCatalogo(_INVALIDO)
    if d["acao"] == "agente":
        if (p.keys() - {"modelo_real", "conta", "conexao_api"} != {"id", "nome", "instrucoes", "ferramentas", "permissoes", "teto", *_OPCOES}
                or any(p[k] not in opcoes for k, opcoes in _OPCOES.items())
                or not _lista(p["ferramentas"], MODELOS)
                or not _lista(p["permissoes"], ("ler", "enviar", "receber"))
                or type(p["teto"]) is not int or not 0 <= p["teto"] <= 1000):
            raise ErroCatalogo(_INVALIDO)
        if "conexao_api" in p and (p["provedor"] not in APIS or not _id(p["conexao_api"])):
            raise ErroCatalogo(_INVALIDO)
        if "conta" in p and (p["provedor"] in HTTP or not _id(p["conta"])):
            raise ErroCatalogo(_INVALIDO)
        if "modelo_real" in p and p["modelo_real"] != "":
            if _texto(p["modelo_real"], 100) != p["modelo_real"]:
                raise ErroCatalogo(_INVALIDO)
        _texto(p["instrucoes"], 500, linhas=True)
    elif (p.keys() != {"id", "nome", "membros"} or type(p["membros"]) is not list
          or not 2 <= len(p["membros"]) <= 8 or not all(map(_id, p["membros"]))):
        raise ErroCatalogo("Escolha de dois a oito agentes diferentes.")
    _texto(p["nome"], 40)


def _ferramenta(p):
    return next(k for k, modelos in MODELOS.items() if p["modelo"] in modelos)


def _bloqueio(grupo, agentes):
    inicio = len(grupo["passos"])
    membros = [agentes[k] for k in grupo["membros"]]
    # Revalidar também a permissão do remetente antes da entrega ao destinatário.
    for i in range(inicio, len(membros)):
        p = membros[i]
        if i == 0 and "ler" not in p["permissoes"]:
            return "O primeiro agente precisa de permissão para ler o lote."
        if i and "enviar" not in membros[i - 1]["permissoes"]:
            return f"O agente da etapa {i} precisa de permissão para enviar."
        if i and "receber" not in p["permissoes"]:
            return f"O agente da etapa {i + 1} precisa de permissão para receber."
        if _ferramenta(p) not in p["ferramentas"]:
            return f"Habilite a ferramenta do modelo na etapa {i + 1}."
        if p["gasto"] >= p["teto"]:
            return f"Não há saldo de turnos na etapa {i + 1}."
    return None


def _coletar():
    """Projeções internas. O navegador nunca recebe os pares numéricos."""
    with TemporaryDirectory(prefix="wolf-grupo-") as pasta:
        base, anterior, atual = (dupla_ia._relatorio(Path(pasta), caso)[0]
                                for caso in ("nenhuma", "permanente", "transitoria"))
    lote = dict(qualidades=[], pares=[], recuperados=[])
    for i, item in enumerate(sorted(atual), 1):
        ref = f"r{i:05d}"
        qa, a = anterior[item]
        qb, b = atual[item]
        lote["qualidades"].append([ref, qa, None, qb, None])
        if qa == qb == "known":
            lote["pares"].append([ref, qa, a, qb, b])
        elif qb == "known" and base[item][0] == "known":
            lote["recuperados"].append([ref, "known", base[item][1], qb, b])
    return lote


def _quantidade(n, singular, plural):
    return f"{n} {singular if n == 1 else plural}"


def _analisar(p, lote, anterior):
    ferramenta = _ferramenta(p)
    if ferramenta == "integridade":
        linhas, consulta = lote["qualidades"], []
    else:
        pedidos = anterior.get("pedidos", []) if anterior else []
        consulta = [r for r in lote["recuperados"] if r[0] in pedidos]
        if [r[0] for r in consulta] != pedidos:
            raise ErroCatalogo("Pedido sem referência de comparação válida.")
        linhas = lote["pares"]
    parecer = dupla_ia._parecer(p["provedor"], ferramenta, p["modelo"], linhas, consulta)
    partes = []
    if anterior:
        partes.append("Recebi " + _quantidade(len(anterior["achados"]), "achado", "achados") + ".")
    if ferramenta == "integridade":
        partes.append(f"{len(linhas)} itens verificados.")
        partes.append(_quantidade(len(parecer["pedidos"]), "pedido", "pedidos") + " de comparação.")
    else:
        partes.append(f"{len(linhas)} pares comparados.")
        if consulta:
            partes.append(_quantidade(len(consulta), "pedido respondido", "pedidos respondidos") + ".")
    alertas = len(parecer["achados"]) + sum(
        r["motivo"] != "sem_alerta" for r in parecer.get("respostas", []))
    partes.append(_quantidade(alertas, "alerta", "alertas") + "." if alertas else "Sem alerta.")
    # As instruções são declarativas. Só esta diretiva afeta a apresentação.
    if "[detalhes]" in p["instrucoes"].casefold():
        refs = [r["ref"] for r in parecer["achados"]] + parecer.get("pedidos", [])
        refs.extend(r["ref"] for r in parecer.get("respostas", []))
        if refs:
            partes.append("Referências " + ", ".join(refs) + ".")
    return parecer, " ".join(partes)


def _recibos(db, grupo, rodada):
    passos = []
    for posicao, agente, perfil, resumo, instante in db.execute(
            """SELECT posicao,agente,perfil,resumo,instante FROM passos
               WHERE grupo=? AND rodada=? ORDER BY posicao""", (grupo, rodada)):
        p = json.loads(perfil)
        p.pop("gasto", None)
        _validar(dict(acao="agente", versao=0, dados=p))
        if posicao != len(passos) or not _id(agente) or p["id"] != agente:
            raise ErroCatalogo(_BANCO)
        passos.append(dict(agente=agente, nome=p["nome"], provedor=p["provedor"], icone=p["icone"],
                           cor=p["cor"], modelo=p["modelo"], resumo=resumo, instante=instante))
    return passos


def _historico(db, grupo):
    if not db.execute("SELECT 1 FROM grupos WHERE id=?", (grupo,)).fetchone():
        raise ErroCatalogo("Grupo indisponível.")
    rodadas = db.execute("""SELECT DISTINCT rodada FROM passos WHERE grupo=?
                             ORDER BY rodada DESC LIMIT 20""", (grupo,))
    return [dict(rodada=n, passos=_recibos(db, grupo, n)) for n, in rodadas]


def _tem_canais(db):
    return db.execute("PRAGMA user_version").fetchone()[0] in (2, 3, 4, 5, 6, 7)


def _estado(db):
    agentes = {}
    # A troca de membros encerra o canal antigo sem renovar os saldos.
    gastos = dict(db.execute("SELECT agente,count(*) FROM entregas GROUP BY agente")) if _tem_canais(db) else {}
    for chave, perfil, gasto in db.execute("""SELECT id, perfil, (SELECT count(*) FROM passos WHERE agente=agentes.id)
                                              FROM agentes ORDER BY rowid"""):
        p = json.loads(perfil)
        _validar(dict(acao="agente", versao=0, dados=p))
        if not _id(chave) or p["id"] != chave:
            raise ErroCatalogo(_BANCO)
        agentes[chave] = dict(p, gasto=gasto + gastos.get(chave, 0))
    grupos = {}
    for gid, nome, membros, rodada in db.execute("SELECT id,nome,membros,rodada FROM grupos ORDER BY rowid"):
        g = dict(id=gid, nome=nome, membros=json.loads(membros), rodada=rodada, passos=[])
        if (not _id(gid) or not _lista(g["membros"], agentes) or not 2 <= len(g["membros"]) <= 8
                or type(rodada) is not int or rodada < 1):
            raise ErroCatalogo(_BANCO)
        g["passos"] = _recibos(db, gid, rodada)
        if [p["agente"] for p in g["passos"]] != g["membros"][:len(g["passos"])]:
            raise ErroCatalogo(_BANCO)
        g["bloqueio"] = _bloqueio(g, agentes)
        grupos[gid] = g
    return agentes, grupos


def _salvar(db, d, agentes, grupos):
    p = dict(d["dados"])
    registros = agentes if d["acao"] == "agente" else grupos
    antigo = registros.get(p["id"])
    if p["id"] and not antigo:
        raise ErroCatalogo("Cadastro indisponível.")
    p["nome"] = _texto(p["nome"], 40)
    if any(r["nome"].casefold() == p["nome"].casefold() and r != antigo for r in registros.values()):
        raise ErroCatalogo("Já existe um cadastro com esse nome.")
    chave = p["id"] = p["id"] or uuid4().hex
    if d["acao"] == "agente":
        p["instrucoes"] = _texto(p["instrucoes"], 500, linhas=True)
        db.execute("""INSERT INTO agentes VALUES(?,?) ON CONFLICT(id)
                      DO UPDATE SET perfil=excluded.perfil""", (chave, json.dumps(p)))
    else:
        if not _lista(p["membros"], agentes):
            raise ErroCatalogo("Escolha membros diferentes deste projeto.")
        if antigo and antigo["passos"] and antigo["membros"] != p["membros"]:
            raise ErroCatalogo("Inicie outra rodada antes de mudar os membros ou a ordem.")
        if antigo and antigo["membros"] != p["membros"] and _tem_canais(db):
            db.execute("UPDATE entregas SET ativo=0 WHERE canal='grupo' AND alvo=? AND ativo=1", (chave,))
        db.execute("""INSERT INTO grupos VALUES(?,?,?,1,NULL) ON CONFLICT(id)
                      DO UPDATE SET nome=excluded.nome,membros=excluded.membros""",
                   (chave, p["nome"], json.dumps(p["membros"])))


def _exemplo(db, agentes, grupos, livre=False, mista=False):
    if agentes or grupos:
        raise ErroCatalogo("O exemplo exige um catálogo novo.")
    perfis = (
        ("Atlas", "codex", "cobertura", "shield", "violet", ["ler", "enviar"],
         "Confira o lote e indique os itens recuperados. [detalhes]"),
        ("Iris", "antigravity", "robusto", "chart", "teal", ["receber", "enviar"],
         "Compare os valores encaminhados com a base. [detalhes]"),
        ("Orion", "claude-code", "cadastro", "book", "blue", ["receber"],
         "Revise os cadastros e informe os achados. [detalhes]"),
    )
    if livre:
        perfis = (
            ("Lia", "codex", "cobertura", "star", "violet", ["ler", "receber", "enviar"],
             "Coordene o trabalho. Responda ao pedido e encaminhe sua proposta ao revisor disponível para validação."),
            ("Caio", "codex", "robusto", "chart", "teal", ["ler", "receber", "enviar"],
             "Revise a proposta recebida, corrija eventuais erros e entregue a resposta final ao usuário."),
        )
    if mista:
        perfis = (
            ("Lia", "claude-code", "cobertura", "star", "violet", ["ler", "enviar", "receber"],
             "Coordene o trabalho. Proponha uma solução e encaminhe ao Caio se disponível, ou ao revisor disponível."),
            ("Caio", "codex", "robusto", "chart", "teal", ["ler", "receber", "enviar"],
             "Analise o pedido e a proposta anterior, se houver. Encaminhe à Nina para revisão final se disponível."),
            ("Nina", "antigravity", "cadastro", "book", "blue", ["receber", "enviar"],
             "Se começar a tarefa, proponha a solução e encaminhe à Lia ou, se indisponível, ao Caio. "
             "Se receber uma proposta, verifique os dados e entregue a conclusão."),
        )
    for nome, provedor, modelo, icone, cor, permissoes, instrucoes in perfis:
        p = dict(id="", nome=nome, provedor=provedor, modelo=modelo, icone=icone, cor=cor,
                 permissoes=permissoes, instrucoes=instrucoes, teto=3)
        p["ferramentas"] = [_ferramenta(p)]
        _salvar(db, dict(acao="agente", dados=p), agentes, grupos)
    agentes, _ = _estado(db)
    nome = "Conselho" if mista else "Planejamento" if livre else "Equipe de revisão"
    equipe = dict(id="", nome=nome, membros=list(agentes))
    _salvar(db, dict(acao="grupo", dados=equipe), agentes, grupos)


def _avancar(db, g, agentes, instante):
    i = len(g["passos"])
    if i == len(g["membros"]):
        raise ErroCatalogo("Esta rodada já terminou.")
    if g["bloqueio"]:
        raise ErroCatalogo(g["bloqueio"])
    p = agentes[g["membros"][i]]
    anterior = None
    if i:
        lote, parecer = db.execute("""SELECT g.lote,p.parecer FROM grupos g JOIN passos p
            ON p.grupo=g.id AND p.rodada=g.rodada WHERE g.id=? AND p.posicao=?""", (g["id"], i - 1)).fetchone()
        lote, anterior = json.loads(lote), json.loads(parecer)
    else:
        lote = _coletar()
        db.execute("UPDATE grupos SET lote=? WHERE id=?", (json.dumps(lote), g["id"]))
    parecer, resumo = _analisar(p, lote, anterior)
    perfil = {k: v for k, v in p.items() if k != "gasto"}
    db.execute("INSERT INTO passos VALUES(?,?,?,?,?,?,?,?)",
               (g["id"], g["rodada"], i, p["id"], json.dumps(perfil), instante, json.dumps(parecer), resumo))


class Catalogo:
    def __init__(self, fila):
        if not isinstance(fila, Fila) or fila.escopo != _ESCOPO or fila.hermes_disponivel:
            raise ErroCatalogo(_ACESSO)
        self.fila = fila
        self.arquivo = fila.pasta.parent / (fila.pasta.name + ".grupos.sqlite")

    @contextmanager
    def _abrir(self, gravar, enviar=False, livre=False, multiplos=False):
        caminho = self.arquivo
        for sufixo in ("", "-wal", "-journal", "-shm", ".v1"):
            p = caminho.with_name(caminho.name + sufixo)
            if p.is_symlink() or (p.exists() and (not p.is_file() or p.stat().st_nlink != 1)):
                raise ErroCatalogo(_BANCO)
        existe = caminho.exists()
        marca = caminho.with_name(caminho.name + ".v1")
        if marca.exists() and not existe:
            raise ErroCatalogo("Restaure o catálogo do piloto antes de continuar.")
        with closing(sqlite3.connect(caminho if existe or gravar else ":memory:")) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            if not existe:
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    for sql in _SQL:
                        db.execute(sql)
                    db.execute("INSERT INTO origem VALUES(?,?,0)", _ESCOPO)
            with db:
                db.execute("BEGIN IMMEDIATE")
                esquema = sorted(r[0] for r in db.execute("SELECT sql FROM sqlite_schema WHERE sql IS NOT NULL"))
                formato = db.execute("PRAGMA user_version").fetchone()[0]
                turnos = _SQL_LIVRE[:1] + _SQL_PARALELO if formato >= 5 else _SQL_LIVRE
                esperado = (_SQL + (_SQL_CANAIS if formato else ()) + (turnos if formato >= 3 else ())
                            + (_SQL_MULTIPLOS if formato == 7 else _SQL_PROVEDORES if formato >= 4 else ()) + (_SQL_MEMORIA if formato >= 6 else ()))
                if (formato not in (0, 2, 3, 4, 5, 6, 7) or esquema != sorted(esperado)
                        or db.execute("SELECT org,projeto FROM origem").fetchall() != [_ESCOPO]):
                    raise ErroCatalogo(_BANCO)
                # A extensão do catálogo 05 só é confirmada junto ao primeiro recibo do canal.
                if (enviar or livre) and formato == 0:
                    for sql in _SQL_CANAIS:
                        db.execute(sql)
                    db.execute("PRAGMA user_version=2")
                if livre and formato < 3:
                    for sql in _SQL_LIVRE:
                        db.execute(sql)
                    db.execute("PRAGMA user_version=3")
                if livre and formato < 4:
                    for sql in _SQL_PROVEDORES:
                        db.execute(sql)
                    db.execute("INSERT INTO provedores_livres SELECT seq,'codex' FROM turnos_livres")
                    db.execute("PRAGMA user_version=4")
                if livre and formato < 5:
                    db.execute("DROP INDEX turno_em_aberto")
                    for sql in _SQL_PARALELO:
                        db.execute(sql)
                    db.execute("PRAGMA user_version=5")
                if livre and formato < 6:
                    for sql in _SQL_MEMORIA:
                        db.execute(sql)
                    db.execute("INSERT INTO identidade_local VALUES(?)", (uuid4().hex,))
                    db.execute("PRAGMA user_version=6")
                if livre and multiplos and formato < 7:
                    db.execute("ALTER TABLE provedores_livres RENAME TO provedores_v6")
                    db.execute(_SQL_MULTIPLOS[0])
                    db.execute("INSERT INTO provedores_livres SELECT * FROM provedores_v6")
                    db.execute("DROP TABLE provedores_v6")
                    db.execute("PRAGMA user_version=7")
                if gravar and not marca.exists():
                    marca.touch(exist_ok=False)
                yield db

    def executar(self, d):
        _validar(d)
        gravar = d["acao"] not in ("catalogo", "historico_grupo", "conversa")
        with self.fila._conexao("operar") as indice:
            if acesso.protegido(indice) or indice.execute(
                    "SELECT 1 FROM fila WHERE json_type(entrada,'$.linhas') IS NOT 'null' LIMIT 1").fetchone():
                raise ErroCatalogo(_ACESSO)
            with self._abrir(gravar, d["acao"] == "mensagem") as db:
                if d["acao"] == "historico_grupo":
                    return _historico(db, d["grupo"])
                versao = db.execute("SELECT versao FROM origem").fetchone()[0]
                if gravar and d["versao"] != versao:
                    raise ErroCatalogo("O catálogo mudou. Atualize antes de continuar.")
                agentes, grupos = _estado(db)
                if d["acao"] in ("conversa", "mensagem"):
                    from packages.agents import mensagens_grupo
                    return mensagens_grupo.executar(db, d, agentes, grupos, versao,
                                                self.fila.atualizar_instante(indice) if gravar else None)
                if gravar:
                    if d["acao"] in ("exemplo", "equipe_livre", "equipe_mista"):
                        _exemplo(db, agentes, grupos, d["acao"] == "equipe_livre", d["acao"] == "equipe_mista")
                    elif d["acao"] in ("agente", "grupo"):
                        _salvar(db, d, agentes, grupos)
                    elif d["grupo"] not in grupos:
                        raise ErroCatalogo("Grupo indisponível.")
                    elif d["acao"] == "reiniciar_grupo":
                        db.execute("UPDATE grupos SET rodada=rodada+1,lote=NULL WHERE id=?", (d["grupo"],))
                    else:
                        _avancar(db, grupos[d["grupo"]], agentes, self.fila.atualizar_instante(indice))
                    versao += 1
                    db.execute("UPDATE origem SET versao=?", (versao,))
                    agentes, grupos = _estado(db)
                uso = _uso(db)
                if uso["pendente"]:
                    from packages.orchestration.turno import ativo
                    if ativo(self, uso["pendente"]):
                        uso["detalhe"]["ativo"] = True
                return dict(versao=versao, agentes=list(agentes.values()), grupos=list(grupos.values()), uso=uso)
