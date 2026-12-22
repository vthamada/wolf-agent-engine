"""Contas opcionais por índice. A Fila detém a trava, o relógio e a transação."""

from dataclasses import dataclass
from hashlib import pbkdf2_hmac, sha256
import os
import re
from secrets import compare_digest, token_bytes
from threading import Lock
from weakref import WeakKeyDictionary

from packages.core.estado import exigir_copia_em_memoria


TABELAS = frozenset({"operadores"})
PAPEIS = ("gestor", "operador", "supervisor", "auditor")
_DURACAO = 15 * 60
_SEM_RELOGIO = object()
PERMISSOES = {
    "ler": PAPEIS,
    "operar": ("operador",),
    "decidir": ("supervisor",),
    "exportar": ("operador", "supervisor"),
    "administrar": ("gestor",),
    "configurar": ("gestor",),
    "copiar": ("gestor",),
    "auditar": ("gestor", "auditor"),
}
_SQL = """CREATE TABLE operadores (
    nome TEXT NOT NULL PRIMARY KEY,
    papel TEXT NOT NULL CHECK (papel IN ('gestor','operador','supervisor','auditor')),
    ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0,1)),
    sal BLOB NOT NULL UNIQUE CHECK (length(sal)=16),
    derivada BLOB NOT NULL CHECK (length(derivada)=32),
    revisao INTEGER NOT NULL DEFAULT 1 CHECK (revisao>=1),
    falhas INTEGER NOT NULL DEFAULT 0 CHECK (falhas BETWEEN 0 AND 4),
    bloqueio INTEGER NOT NULL DEFAULT 0 CHECK (bloqueio>=0)
) STRICT"""


@dataclass(frozen=True, eq=False, repr=False, slots=True, weakref_slot=True)
class Sessao:
    nome: str
    papel: str
    validade: int


# A identidade do objeto emitido vale apenas neste processo. Uma cópia com os
# mesmos campos não tem registro, e a última referência libera a entrada.
_emitidas = WeakKeyDictionary()
_trava = Lock()


def _nome(valor):
    return type(valor) is str and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,31}", valor)


def _projeto(db, agora=_SEM_RELOGIO):
    linhas = db.execute("SELECT versao,org,nome,instante FROM projeto LIMIT 2").fetchall()
    if len(linhas) != 1:
        raise ValueError("Índice de projeto inválido.")
    versao, org, projeto, instante = linhas[0]
    if (type(versao) is not int or versao not in range(1, 33) or not _nome(org) or not _nome(projeto)
            or type(instante) is not int or instante < 0):
        raise ValueError("Projeto ou versão incompatível.")
    if agora is not _SEM_RELOGIO and (type(agora) is not int or not instante <= agora < 2**63 - _DURACAO):
        raise ValueError("Relógio inválido ou regressivo.")
    # Os pares 3/4 (equipes) e 5/6 (consultas históricas) conservam o modo
    # de acesso e a identidade da sessão quando o índice avança.
    versao = 2 if versao % 2 == 0 else 1
    estrutura = [sql for sql, in db.execute(
        "SELECT sql FROM sqlite_schema WHERE tbl_name='operadores' COLLATE NOCASE AND type!='index'")]
    if estrutura != ([_SQL] if versao == 2 else []):
        raise ValueError("Estrutura de controle de acesso inconsistente.")
    return versao, org, projeto


def conferir(db):
    """Valida o índice aberto ou protegido, inclusive ao conferir uma cópia."""
    versao, _, _ = _projeto(db)
    if versao == 2:
        gestor = False
        for nome, papel, ativo, sal, derivada, revisao, falhas, bloqueio in db.execute("SELECT * FROM operadores"):
            if (not _nome(nome) or papel not in PAPEIS or ativo not in (0, 1)
                    or type(sal) is not bytes or len(sal) != 16
                    or type(derivada) is not bytes or len(derivada) != 32
                    or revisao < 1 or not 0 <= falhas <= 4 or bloqueio < 0 or (falhas and bloqueio)):
                raise ValueError("Cadastro de operadores inconsistente.")
            if papel == "gestor" and ativo:
                gestor = True
        if not gestor:
            raise ValueError("Projeto protegido sem gestor ativo.")
    return versao


def protegido(db):
    return _projeto(db)[0] == 2


def _vinculo(db, projeto, sessao, revisao, sal):
    arquivo = db.execute("PRAGMA database_list").fetchone()[2]
    return (os.getpid(), sha256(os.fsencode(arquivo) + sal).digest(), projeto,
            sessao.nome, sessao.papel, sessao.validade, revisao)


def _emitir(db, projeto, nome, agora):
    papel, revisao, sal = db.execute(
        "SELECT papel,revisao,sal FROM operadores WHERE nome=? AND ativo=1", (nome,)).fetchone()
    sessao = Sessao(nome, papel, agora + _DURACAO)
    with _trava:
        _emitidas[sessao] = _vinculo(db, projeto, sessao, revisao, sal)
    return sessao


def encerrar(sessao):
    if type(sessao) is Sessao:
        with _trava:
            _emitidas.pop(sessao, None)


def exigir(db, sessao, agora, permissao):
    projeto = _projeto(db, agora)
    if type(permissao) is not str or permissao not in PERMISSOES:
        raise PermissionError("Permissão desconhecida.")
    if projeto[0] == 1:
        if sessao is None and permissao not in ("administrar", "auditar"):
            return
        raise PermissionError("Projeto sem controle de operadores.")
    if type(sessao) is not Sessao:
        raise PermissionError("Entre no projeto para continuar.")
    with _trava:
        vinculo = _emitidas.get(sessao)
    if not vinculo or not _nome(sessao.nome) or type(sessao.papel) is not str:
        raise PermissionError("Sessão inválida.")
    if type(sessao.validade) is not int or not sessao.validade - _DURACAO <= agora < sessao.validade:
        raise PermissionError("Sessão inválida ou expirada.")
    conta = db.execute("SELECT revisao,sal FROM operadores WHERE nome=? AND papel=? AND ativo=1",
                       (sessao.nome, sessao.papel)).fetchone()
    if not conta or vinculo != _vinculo(db, projeto, sessao, *conta):
        raise PermissionError("Sessão revogada ou de outro projeto.")
    if sessao.papel not in PERMISSOES[permissao]:
        raise PermissionError("Operação não permitida para este papel.")


def _codificar(senha):
    if type(senha) is str and 15 <= len(senha) <= 256:
        try:
            dados = senha.encode("utf-8")
        except UnicodeError:
            return None
        if len(dados) <= 256:
            return dados
    return None


def _derivar(dados, sal):
    return pbkdf2_hmac("sha256", dados, sal, 600_000)


def _credencial(senha):
    dados = _codificar(senha)
    if dados is None:
        raise ValueError("Use ao menos 15 caracteres e até 256 bytes em UTF-8.")
    sal = token_bytes(16)
    return sal, _derivar(dados, sal)


def ativar(db, nome, senha, agora):
    versao, org, projeto = _projeto(db, agora)
    if versao != 1:
        raise PermissionError("O controle de acesso já está ativo.")
    if not _nome(nome):
        raise ValueError("Identificador de gestor inválido.")
    sal, derivada = _credencial(senha)
    db.execute(_SQL)
    db.execute("INSERT INTO operadores(nome,papel,sal,derivada) VALUES (?,'gestor',?,?)",
               (nome, sal, derivada))
    db.execute("UPDATE projeto SET versao=versao+1")
    return _emitir(db, (2, org, projeto), nome, agora)


def autenticar(db, nome, senha, agora):
    """O chamador deve confirmar também em PermissionError para reter falhas."""
    projeto = _projeto(db, agora)
    if projeto[0] != 2:
        raise PermissionError("Projeto sem controle de operadores.")
    conta = db.execute("SELECT sal,derivada,falhas,bloqueio FROM operadores WHERE nome=? AND ativo=1",
                       (nome if _nome(nome) else "",)).fetchone()
    sal, esperado, falhas, bloqueio = conta or (bytes(16), bytes(32), 0, 0)
    dados = _codificar(senha)
    # Mesmo trabalho de derivação para conta ausente, suspensa ou bloqueada.
    coincide = compare_digest(_derivar(dados or b"", sal), esperado)
    if conta and agora >= bloqueio:
        if coincide and dados is not None:
            db.execute("UPDATE operadores SET falhas=0,bloqueio=0 WHERE nome=?", (nome,))
            return _emitir(db, projeto, nome, agora)
        falhas += 1
        db.execute("UPDATE operadores SET falhas=?,bloqueio=? WHERE nome=?",
                   (falhas % 5, agora + 60 if falhas == 5 else 0, nome))
    raise PermissionError("Acesso negado. Confira os dados ou tente mais tarde.")


def manter(db, sessao, agora, acao, nome, papel=None, senha=None):
    if type(acao) is not str:
        raise ValueError("Alteração de conta inválida.")
    propria = type(sessao) is Sessao and acao == "senha" and sessao.nome == nome
    exigir(db, sessao, agora, "ler" if propria else "administrar")
    if not _nome(nome):
        raise ValueError("Identificador de operador inválido.")
    conta = db.execute("SELECT papel,ativo FROM operadores WHERE nome=?", (nome,)).fetchone()
    if acao == "criar":
        if conta or type(papel) is not str or papel not in PAPEIS:
            raise ValueError("Identificador em uso ou papel inválido.")
        db.execute("INSERT INTO operadores(nome,papel,sal,derivada) VALUES (?,?,?,?)",
                   (nome, papel, *_credencial(senha)))
        return
    if not conta or papel is not None:
        raise ValueError("Conta inexistente ou alteração de papel não permitida.")
    if acao == "senha":
        db.execute("""UPDATE operadores SET sal=?, derivada=?, revisao=revisao+1,
                      falhas=0, bloqueio=0 WHERE nome=?""", (*_credencial(senha), nome))
        return
    if acao not in ("suspender", "reativar") or senha is not None:
        raise ValueError("Alteração de conta inválida.")
    ativo = int(acao == "reativar")
    if ativo == conta[1]:
        raise ValueError("A conta já está nesse estado.")
    if not ativo and conta[0] == "gestor" and not db.execute(
            "SELECT 1 FROM operadores WHERE papel='gestor' AND ativo=1 AND nome<>?", (nome,)).fetchone():
        raise PermissionError("O projeto exige ao menos um gestor ativo.")
    db.execute("UPDATE operadores SET ativo=?, revisao=revisao+1 WHERE nome=?", (ativo, nome))


def listar(db, sessao, agora):
    exigir(db, sessao, agora, "administrar")
    return [dict(nome=nome, papel=papel, ativo=bool(ativo))
            for nome, papel, ativo in db.execute("SELECT nome,papel,ativo FROM operadores ORDER BY nome")]


def preparar_copia(db, novo):
    """Invalida operadores na cópia e cria apenas o gestor do destino indicado."""
    exigir_copia_em_memoria(db)
    # Nunca entregar o banco de autenticação antigo ao novo projeto.
    db.execute("UPDATE operadores SET ativo=0,sal=randomblob(16),derivada=randomblob(32),revisao=revisao+1")
    if novo:
        nome_novo, senha = novo
        if not _nome(nome_novo):
            raise ValueError("Nome de gestor inválido.")
        db.execute("INSERT INTO operadores(nome,papel,sal,derivada) VALUES (?,'gestor',?,?)",
                   (nome_novo, *_credencial(senha)))
        conferir(db)
