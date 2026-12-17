"""Versões de equipes no índice do projeto. A Fila controla a trava e a transação."""

from hashlib import sha256
import json
import re

from extensions.local.analistas import MODELOS
from extensions.local.triagem import METODOS, OPCOES


TABELAS = frozenset({"perfis_equipe"})
PROVEDORES = ("local", "processo", "acp", "hermes")
_SQL = """CREATE TABLE perfis_equipe (
    nome TEXT NOT NULL, versao INTEGER NOT NULL CHECK (versao > 0),
    dados TEXT NOT NULL CHECK (length(dados) BETWEEN 1 AND 512),
    resumo TEXT NOT NULL CHECK (length(resumo) = 64),
    PRIMARY KEY (nome, versao)
) STRICT"""


def _id(valor):
    if type(valor) is not str or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,31}", valor):
        raise ValueError("Identificador inválido nos perfis da equipe.")


def _inteiro(valor, minimo=0, maximo=2**63 - 1):
    return type(valor) is int and minimo <= valor <= maximo


def validar(registro):
    """Valida também o retrato de uma versão associado a uma rodada."""
    campos = {"nome", "versao", "perfis", "teto", "instante", "usuario"}
    if type(registro) is not dict or registro.keys() != campos:
        raise ValueError("Estrutura de equipe inválida.")
    _id(registro["nome"])
    if registro["usuario"] is not None:
        _id(registro["usuario"])
    if (not _inteiro(registro["versao"], 1) or not _inteiro(registro["instante"])
            or not _inteiro(registro["teto"], 2, 4)):
        raise ValueError("Versão, instante ou limite de tentativas inválido.")
    perfis = registro["perfis"]
    if type(perfis) is not dict or perfis.keys() != MODELOS.keys():
        raise ValueError("Configure somente integridade e variação.")
    for etapa, p in perfis.items():
        if type(p) is not dict or p.keys() - {"triagem", "treino"} != {"provedor", "modelo", "alternativa", "timeout"}:
            raise ValueError("Campos de perfil inválidos.")
        if "treino" in p and (not _inteiro(p["treino"], 1) or p.get("triagem") not in OPCOES):
            raise ValueError("Escolha um treino local e um classificador Bayes ou Vizinhos.")
        if "triagem" in p and (type(p["triagem"]) is not str or p["triagem"] not in METODOS):
            raise ValueError("Escolha um classificador local disponível ou desative a triagem.")
        provedor, modelo, alternativa = p["provedor"], p["modelo"], p["alternativa"]
        if (type(provedor) is not str or provedor not in PROVEDORES
                or type(modelo) is not str or modelo not in MODELOS[etapa]
                or not _inteiro(p["timeout"], 1, 60)):
            raise ValueError("Provedor, modelo ou prazo inválido.")
        if alternativa is not None and (
                type(alternativa) is not str or alternativa not in PROVEDORES or alternativa == provedor):
            raise ValueError("Escolha um provedor alternativo diferente do principal.")


def _json(valor):
    return json.dumps(valor, sort_keys=True, separators=(",", ":"))


def _escopo(db):
    linhas = db.execute("SELECT org,nome FROM projeto LIMIT 2").fetchall()
    if len(linhas) != 1:
        raise ValueError("Índice de projeto inválido.")
    org, projeto = linhas[0]
    _id(org)
    _id(projeto)
    return org, projeto


def _resumo(escopo, anterior, dados, vinculos=None):
    if vinculos:
        return sha256(_json(["equipe-v2", escopo, anterior, dados, vinculos]).encode()).hexdigest()
    return sha256(_json(["equipe-v1", escopo, anterior, dados]).encode()).hexdigest()


def _vinculos(db, registro, formato):
    from packages.orchestration.treinos import vinculos
    if any("treino" in p for p in registro["perfis"].values()) and formato not in (21, 22, 23, 24, 27, 28, 31, 32):
        raise ValueError("Projeto sem treinos publicados.")
    return vinculos(db, registro["perfis"], registro["instante"])


def _existe(db):
    estrutura = [sql for sql, in db.execute(
        "SELECT sql FROM sqlite_schema WHERE tbl_name='perfis_equipe' COLLATE NOCASE AND sql IS NOT NULL")]
    if estrutura and estrutura != [_SQL]:
        raise ValueError("Estrutura do catálogo de equipes incompatível.")
    return bool(estrutura)


def _historico(db, nome=None):
    if not _existe(db):
        return
    escopo = _escopo(db)
    formato, = db.execute("SELECT versao FROM projeto").fetchone()
    consulta = "SELECT nome,versao,dados,resumo FROM perfis_equipe"
    parametros = ()
    if nome is not None:
        consulta += " WHERE nome=?"
        parametros = (nome,)
    anterior = None
    for chave, versao, dados, resumo in db.execute(consulta + " ORDER BY nome,versao", parametros):
        if anterior != chave:
            anterior, ultima, instante, elo = chave, 0, 0, None
        if versao != ultima + 1 or len(dados) > 512:
            raise ValueError("Sequência ou resumo de equipe inconsistente.")
        try:
            registro = json.loads(dados)
        except ValueError:
            raise ValueError("Registro de equipe inválido.") from None
        validar(registro)
        if resumo != _resumo(escopo, elo, dados, _vinculos(db, registro, formato)):
            raise ValueError("Sequência ou resumo de equipe inconsistente.")
        if formato < 15 and usa_hermes(registro["perfis"]):
            raise ValueError("Versão de projeto incompatível com a equipe Hermes.")
        if formato < 9 and usa_triagem(registro):
            raise ValueError("Versão de projeto incompatível com a triagem.")
        if (registro["nome"] != chave or registro["versao"] != versao
                or registro["instante"] < instante or _json(registro) != dados):
            raise ValueError("Histórico de equipe inconsistente.")
        ultima, instante, elo = versao, registro["instante"], resumo
        yield registro, resumo
    if anterior is None and (nome is None or not db.execute("SELECT 1 FROM perfis_equipe LIMIT 1").fetchone()):
        raise ValueError("Catálogo de equipes vazio.")


def usa_triagem(registro):
    return any("triagem" in perfil for perfil in registro["perfis"].values())


def usa_hermes(perfis):
    return any("hermes" in (p.get("provedor"), p.get("alternativa")) for p in perfis.values())


def conferir(db):
    permite_sem_rodada = False
    for registro, _ in _historico(db):
        permite_sem_rodada |= usa_triagem(registro) or usa_hermes(registro["perfis"])
    return permite_sem_rodada


def listar(db):
    """Retorna a publicação vigente de cada equipe, em ordem de nome."""
    vigentes = {r["nome"]: r for r, _ in _historico(db)}
    return list(vigentes.values())


def obter(db, nome, versao):
    _id(nome)
    if not _inteiro(versao, 1):
        raise ValueError("Escolha uma versão positiva da equipe.")
    alvo = None
    for registro, _ in _historico(db, nome):
        if registro["versao"] == versao:
            alvo = registro
    # A equipe pode ter sido republicada, mas a cadeia inteira precisa ser consistente.
    if alvo is not None:
        return alvo
    raise ValueError("Versão da equipe inexistente neste projeto.")


def salvar(db, nome, perfis, teto, versao, agora, usuario=None, *, hermes_disponivel=False):
    """A versão recebida indica qual publicação o autor abriu para edição."""
    if not _inteiro(versao):
        raise ValueError("Versão de origem inválida.")
    registro = dict(nome=nome, versao=versao + 1, perfis=perfis, teto=teto, instante=agora, usuario=usuario)
    validar(registro)
    if usa_hermes(perfis) and hermes_disponivel is not True:
        raise PermissionError("Hermes exige o canal isolado do laboratório.")
    dados = _json(registro)
    registro = json.loads(dados)
    atual, elo = None, None
    for atual, elo in _historico(db, nome):
        pass
    if atual and agora < atual["instante"]:
        raise ValueError("O relógio da equipe regrediu.")
    if versao != (atual["versao"] if atual else 0):
        if atual and registro == dict(atual, instante=agora):
            return atual
        raise PermissionError("A equipe mudou. Confira a versão vigente antes de salvar.")
    formato = db.execute("SELECT versao FROM projeto").fetchone()[0]
    resumo = _resumo(_escopo(db), elo, dados, _vinculos(db, registro, formato))
    if not atual and not _existe(db):
        db.execute(_SQL)
    db.execute("INSERT INTO perfis_equipe VALUES(?,?,?,?)", (nome, versao + 1, dados, resumo))
    if usa_hermes(registro["perfis"]):
        db.execute("UPDATE projeto SET versao=16-(versao%2) WHERE versao < 15")
    elif usa_triagem(registro):
        # Publicação e atualização indivisíveis, inclusive antes da primeira revisão.
        db.execute("UPDATE projeto SET versao=10-(versao%2) WHERE versao < 9")
    return registro
