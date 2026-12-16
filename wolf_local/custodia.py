"""Custódia empresarial. Operar em raiz local protegida, dedicada a um projeto."""
import argparse
from base64 import b64decode, b64encode
from contextlib import ExitStack, closing, contextmanager
import getpass
from hashlib import sha256
import json
import os
from pathlib import Path
from secrets import compare_digest
import sqlite3
import sys
from tempfile import TemporaryDirectory
import time

from . import acesso, biblioteca, cifra, conhecimento, consumo, copia, equipes, protecao_local, turnos
from .fila import Fila, _chave, _id

_COFRE = "segredos.sqlite"
_IGNORAR = {_COFRE, _COFRE + ".v1", "governanca.sqlite", "controle.runner.sqlite",
            "controle.runner.sqlite-journal", "controle.v1"}
_FMT = "wolf-custodia-1"


def _exigir(ok):
    if not ok:
        raise ValueError("Custódia indisponível. Confira a origem, revisão, escopo e integridade.")


def _agora(db):
    return db.execute("SELECT instante FROM projeto").fetchone()[0]


def _protegido(db):
    if not acesso.protegido(db):
        raise PermissionError("Ative a proteção de operadores antes de usar a custódia.")


def _bytes(obj):
    return json.dumps(obj, separators=(",", ":"), sort_keys=True).encode()


def _vinculo(fila, agente, nome, revisao, ate):
    return _bytes([_FMT, fila.escopo, agente, nome, revisao, ate])


@contextmanager
def _cofre(fila, acao, agente=None):
    with fila._conexao("operar" if acao == "usar" else "administrar", "cofre_" + acao) as indice:
        _protegido(indice)
        if acao == "rotacionar":
            _exigir(indice.execute("SELECT 1 FROM operadores WHERE nome=? AND papel='operador' AND ativo=1",
                                   (agente,)).fetchone())
        p = copia._local(fila.pasta / _COFRE)
        for fim in ("-wal", "-shm", "-journal"):
            copia._local(p.with_name(p.name + fim))
        marca = copia._local(p.with_suffix(".sqlite.v1"))
        _exigir(marca.exists() == p.exists())
        with closing(sqlite3.connect(p, timeout=0)) as db, db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA secure_delete=ON")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            if not marca.exists():
                db.execute("CREATE TABLE projeto(escopo TEXT) STRICT")
                db.execute("INSERT INTO projeto VALUES(?)", (_chave(fila.escopo),))
                db.execute("""CREATE TABLE referencias(agente TEXT, nome TEXT, revisao INTEGER,
                              ate INTEGER, segredo BLOB, PRIMARY KEY(agente,nome)) STRICT""")
                db.commit()
                marca.touch(exist_ok=False)
                db.execute("BEGIN IMMEDIATE")
            _exigir(db.execute("SELECT * FROM projeto").fetchall() == [(_chave(fila.escopo),)])
            agora = _agora(indice)
            db.execute("UPDATE referencias SET segredo=NULL WHERE ate<=? AND segredo IS NOT NULL", (agora,))
            yield db, agora


class Cofre:
    """O anfitrião fornece o adaptador e a identidade. Pedidos de agentes não recebem o material."""
    def __init__(self, fila):
        self.fila = fila

    def estado(self, agente, nome):
        chave = (_id(agente), _id(nome))
        with _cofre(self.fila, "estado") as (db, _):
            r = db.execute("""SELECT revisao,ate,segredo IS NOT NULL FROM referencias
                              WHERE agente=? AND nome=?""", chave).fetchone() or (0, 0, 0)
            return dict(revisao=r[0], validade=r[1], ativa=bool(r[2]))

    def _alterar(self, agente, nome, revisao, segredo, dias):
        chave = (_id(agente), _id(nome))
        _exigir(type(revisao) is int and revisao >= 0)
        acao = "revogar" if segredo is None else "rotacionar"
        with _cofre(self.fila, acao, agente) as (db, agora):
            anterior = db.execute("SELECT revisao FROM referencias WHERE agente=? AND nome=?", chave).fetchone()
            _exigir((anterior or (0,))[0] == revisao)
            nova, ate, blob = revisao+1, agora, None
            if segredo is None:
                _exigir(anterior)
            else:
                _exigir(type(segredo) is str and segredo.strip() and 1 <= len(segredo.encode()) <= 4096)
                _exigir(type(dias) is int and 1 <= dias <= 365)
                ate += dias * 86400
                blob = protecao_local.selar(segredo.encode(), _vinculo(self.fila, *chave, nova, ate))
            db.execute("INSERT OR REPLACE INTO referencias VALUES(?,?,?,?,?)", (*chave, nova, ate, blob))
            return dict(revisao=nova, validade=ate, ativa=blob is not None)

    def rotacionar(self, agente, nome, revisao, segredo, dias):
        _exigir(segredo is not None)
        return self._alterar(agente, nome, revisao, segredo, dias)

    def revogar(self, agente, nome, revisao):
        return self._alterar(agente, nome, revisao, None, None)

    def usar(self, nome, revisao, adaptador):
        """Somente para adaptadores confiáveis no processo do controlador. Sem retorno do adaptador."""
        _exigir(callable(adaptador) and type(revisao) is int)
        with _cofre(self.fila, "usar") as (db, agora):
            agente = self.fila._sessao.nome
            r = db.execute("""SELECT ate,segredo FROM referencias WHERE agente=? AND nome=?
                              AND revisao=? AND ate>? AND segredo IS NOT NULL""",
                           (agente, _id(nome), revisao, agora)).fetchone()
            if not r:
                raise PermissionError("Referência não autorizada.")
            claro = bytearray(protecao_local.abrir(r[1], _vinculo(self.fila, agente, nome, revisao, r[0])))
            try:
                adaptador(memoryview(claro).toreadonly())
            except Exception:
                raise RuntimeError("Falha no adaptador. Concilie antes de repetir.") from None
            finally:
                claro[:] = bytes(len(claro))


def _partes(escopo):
    projeto = "projeto-" + _chave(escopo)
    return {
        "equipe": "equipes-" + sha256(equipes._bytes(escopo)).hexdigest() + ".sqlite",
        "biblioteca": "biblioteca-" + biblioteca._hash(*escopo) + ".sqlite",
        "memoria": "conhecimento.sqlite",
        "evolucao": "evolution.sqlite",
        "grupo": projeto + ".grupos.sqlite",
        "livro": "consumo-" + consumo._hash(escopo[0]) + ".sqlite",
    }


def _classe(escopo, nome):
    if copia._BANCO.fullmatch(nome):
        return "fila"
    for tipo, caminho in _partes(escopo).items():
        if nome == caminho:
            return tipo
    raise ValueError("Arquivo não previsto para esta partição.")


def _local(raiz, escopo, nome):
    tipo = _classe(escopo, nome)
    pasta = raiz if tipo in ("livro", "grupo") else raiz / ("projeto-" + _chave(escopo))
    return copia._local(pasta / nome)


def _listar(fila):
    pasta, escopo = fila.pasta, fila.escopo
    partes = _partes(escopo)
    nomes = set()
    filhos = list(pasta.iterdir())
    for p in filhos:
        copia._local(p)
    travas = turnos.controles_inativos(filhos)
    for p in pasta.rglob("*"):
        copia._local(p)
        nome = p.relative_to(pasta).as_posix()
        if p.is_dir() or p in travas or nome in _IGNORAR or nome == "indice.sqlite-journal":
            continue
        if len(Path(nome).parts) == 3 and p.name in ("fila.runner.sqlite", "missao.sqlite.runner.sqlite"):
            continue
        _exigir(_classe(escopo, nome) not in ("livro", "grupo"))
        nomes.add(nome)
    for tipo in ("livro", "grupo"):
        p = _local(pasta.parent, escopo, partes[tipo])
        marca = copia._local(p.with_suffix(".sqlite.v1"))
        _exigir(p.exists() == marca.exists())
        if p.exists():
            nomes.add(p.name)
        for fim in ("-wal", "-shm", "-journal"):
            _exigir(not copia._local(p.with_name(p.name + fim)).exists())
    # O catálogo de conversas é exclusivo do piloto. A raiz empresarial não deve combinar projetos.
    _exigir(not any(p != pasta for p in pasta.parent.glob("projeto-*") if p.is_dir()))
    _exigir(not any((pasta.parent / n).exists() for n in
                    ("conhecimento.sqlite", "evolution.sqlite", "WOLF-sessao.sqlite")))
    _exigir(not any(pasta.parent.glob("operacao-*.sqlite")))
    _exigir("indice.sqlite" in nomes)
    return nomes


def _memoria(db, tipo, escopo, restaurando):
    """As conversões DPAPI ocorrem somente dentro de uma base SQLite em memória."""
    converter = protecao_local.selar if restaurando else protecao_local.abrir
    if tipo == "memoria":
        db.execute("DELETE FROM indice")
        db.execute("DELETE FROM fatos WHERE expira<=?", (int(time.time()),))
        for codigo, chave, rev, expira, blob in db.execute("SELECT * FROM fatos").fetchall():
            base = chave.removesuffix(":pendente")
            _exigir(base == escopo[0] or base == "/".join(escopo) or base.startswith("/".join(escopo)+"/"))
            dados = converter(blob, conhecimento._contexto(chave, codigo, rev, expira))
            db.execute("UPDATE fatos SET conteudo=? WHERE codigo=?", (dados, codigo))
    elif tipo == "equipe":
        _exigir(db.execute("SELECT escopo FROM projeto").fetchall() == [(equipes._bytes(escopo),)])
        _exigir(not db.execute("SELECT 1 FROM ocupacoes LIMIT 1").fetchone())
        for mid, rev, blob in db.execute("SELECT * FROM missoes").fetchall():
            dados = converter(blob, equipes._bytes(("equipes-v1", escopo, mid, rev)))
            db.execute("UPDATE missoes SET dados=? WHERE id=?", (dados, mid))
    elif tipo == "grupo":
        from . import memoria_livre as m
        _exigir(db.execute("SELECT org,projeto FROM origem").fetchall() == [escopo])
        _exigir(db.execute("PRAGMA user_version").fetchone()[0] in (6, 7))
        _exigir(not db.execute("SELECT 1 FROM turnos_livres WHERE estado='pendente'").fetchone())
        for rodada, canal, alvo, pedido in db.execute("SELECT rodada,canal,alvo,pedido FROM conversas_livres").fetchall():
            dados = converter(pedido, m._contexto(db, "pedido", canal, alvo, rodada))
            db.execute("UPDATE conversas_livres SET pedido=? WHERE rodada=?", (dados, rodada))
        for seq, blob in db.execute("SELECT seq,resultado FROM passos_memoria WHERE resultado IS NOT NULL").fetchall():
            db.execute("UPDATE passos_memoria SET resultado=? WHERE seq=?", (converter(blob, m._material(db, seq)), seq))


def _preparar(nome, dados, escopo, novo=None):
    tipo = _classe(escopo, nome)
    with closing(sqlite3.connect(":memory:")) as db:
        db.deserialize(dados)
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA secure_delete=ON")
        db.execute("PRAGMA temp_store=MEMORY")
        _exigir(db.execute("PRAGMA quick_check").fetchall() == [("ok",)])
        _exigir(not db.execute("SELECT 1 FROM sqlite_schema WHERE type NOT IN ('table','index')").fetchone())
        if nome == "indice.sqlite":
            _exigir(db.execute("SELECT org,nome FROM projeto").fetchall() == [escopo])
            _protegido(db)
            # Nunca entregar o banco de autenticação antigo ao novo projeto.
            db.execute("UPDATE operadores SET ativo=0,sal=randomblob(16),derivada=randomblob(32),revisao=revisao+1")
            if novo:
                nome_novo, senha = novo
                db.execute("INSERT INTO operadores(nome,papel,sal,derivada) VALUES (?,'gestor',?,?)",
                           (_id(nome_novo), *acesso._credencial(senha)))
                acesso.conferir(db)
        elif tipo == "livro":
            _exigir(db.execute("SELECT org FROM controle").fetchall() == [(consumo._hash(escopo[0]),)])
            _exigir(not db.execute("SELECT 1 FROM recibos WHERE projeto<>? OR estado IN ('enviada','reservada')",
                                   (escopo[1],)).fetchone())
            db.execute("UPDATE recibos SET resultado=NULL,validade=0")
            db.execute("DELETE FROM politicas")
            if db.execute("PRAGMA user_version").fetchone()[0] == 2:
                db.execute("DELETE FROM vinculos")
            for filtro, in db.execute("SELECT filtro FROM limites"):
                _exigir(json.loads(filtro).get("projeto", escopo[1]) == escopo[1])
        elif tipo == "biblioteca":
            _exigir(db.execute("SELECT escopo FROM controle").fetchall() == [(biblioteca._hash(*escopo),)])
        elif tipo == "evolucao":
            db.execute("UPDATE limites SET nivel=0, revisao=(SELECT coalesce(max(seq),0)+1 FROM evolucao)")
        else:
            _memoria(db, tipo, escopo, novo is not None)
        db.commit()
        db.execute("VACUUM")
        return db.serialize()


def exportar(fila, destino, senha, *, dias=7):
    """Cópia integral do projeto empresarial e recibos. Offline, sob exclusividade das bases."""
    destino = copia._local(destino)
    _exigir(destino.suffix == ".wolf15" and not destino.exists() and destino.parent.is_dir()
            and not destino.is_relative_to(fila.pasta) and type(dias) is int and 1 <= dias <= 90)
    with fila._conexao("copiar", "custodia_exportar") as indice, ExitStack() as stack:
        _protegido(indice)
        nomes = _listar(fila)
        copia._catalogo(indice, fila.escopo, {n for n in nomes if copia._BANCO.fullmatch(n)})
        _exigir(len(nomes) <= 256)
        bancos = {"indice.sqlite": indice}
        total = 0
        for nome in sorted(nomes):
            p = _local(fila.pasta.parent, fila.escopo, nome)
            total += p.stat().st_size
            _exigir(total <= cifra.MAX_CLARO * 3 // 4)
            if nome not in bancos:
                db = stack.enter_context(closing(sqlite3.connect(p.as_uri() + "?mode=rw", uri=True, timeout=0)))
                db.execute("PRAGMA trusted_schema=OFF")
                _exigir(db.execute("PRAGMA journal_mode").fetchone() == ("delete",))
                db.execute("BEGIN IMMEDIATE")
                bancos[nome] = db
        arquivos = {}
        for nome, db in bancos.items():
            dados = _preparar(nome, db.serialize(), fila.escopo)
            arquivos[nome] = b64encode(dados).decode()
        _exigir(_listar(fila) == nomes)
        criado = int(time.time())
        meta = dict(formato=_FMT, escopo=fila.escopo, criado=criado, validade=criado+dias*86400)
        pacote = cifra.cifrar(_bytes(dict(meta, arquivos=arquivos)), senha)
        with TemporaryDirectory(dir=destino.parent) as tmp:
            pronto = Path(tmp) / "copia"
            with pronto.open("xb") as f:
                f.write(pacote)
                f.flush()
                os.fsync(f.fileno())
            pronto.rename(destino)
        return dict(sha256=sha256(pacote).hexdigest(), validade=meta["validade"], bases=len(nomes))


def _abrir(origem, escopo, senha, digest):
    _exigir(origem.suffix == ".wolf15" and origem.stat().st_size <= cifra.MAX_CIFRADO and origem.is_file())
    pacote = origem.read_bytes()
    _exigir(type(digest) is str and compare_digest(sha256(pacote).hexdigest(), digest))
    obj = json.loads(cifra.decifrar(pacote, senha))
    _exigir(obj["formato"] == _FMT and obj["escopo"] == list(escopo))
    return obj


def excluir(fila, arquivo, senha, *, digest, confirmar=False):
    """Remove apenas uma cópia autenticada do próprio projeto, inclusive após expiração."""
    _exigir(confirmar is True)
    arquivo = copia._local(arquivo)
    _exigir(not arquivo.is_relative_to(fila.pasta))
    with fila._conexao("copiar", "custodia_excluir") as db:
        _protegido(db)
        antes = arquivo.stat()
        _abrir(arquivo, fila.escopo, senha, digest)
        depois = copia._local(arquivo).stat()
        _exigir(os.path.samestat(antes, depois) and antes.st_mtime_ns == depois.st_mtime_ns)
        arquivo.unlink()
        return dict(excluida=True)


def restaurar(origem, destino, organizacao, projeto, senha, *, digest, gestor, nova_senha):
    """Publica a nova raiz apenas depois de proteger novamente os dados e verificar a fila."""
    escopo = _id(organizacao), _id(projeto)
    origem, destino = copia._local(origem), copia._local(destino)
    _exigir(not destino.exists() and destino.parent.is_dir() and senha != nova_senha)
    obj = _abrir(origem, escopo, senha, digest)
    _exigir(obj["criado"] <= int(time.time()) < obj["validade"] <= obj["criado"] + 90*86400)
    arquivos = obj["arquivos"]
    _exigir(type(arquivos) is dict and 1 <= len(arquivos) <= 256 and "indice.sqlite" in arquivos)
    with TemporaryDirectory(dir=destino.parent) as tmp:
        raiz = Path(tmp) / "conferida"
        raiz.mkdir(mode=0o700)
        for nome, b64 in arquivos.items():
            alvo = _local(raiz, escopo, nome)
            dados = _preparar(nome, b64decode(b64, validate=True), escopo, (gestor, nova_senha))
            alvo.parent.mkdir(parents=True, exist_ok=True)
            with alvo.open("xb") as f:
                f.write(dados)
                f.flush()
                os.fsync(f.fileno())
            if _classe(escopo, nome) in ("grupo", "livro"):
                alvo.with_suffix(".sqlite.v1").touch(exist_ok=False)
        copia._validar(raiz, escopo, {n for n in arquivos if copia._BANCO.fullmatch(n)})
        conferida = Fila(raiz, *escopo, existente=True)
        conferida.entrar(gestor, nova_senha)
        with conferida._conexao("administrar", "custodia_restaurar"):
            pass
        conferida.sair()
        raiz.rename(destino)
    return dict(bases=len(arquivos), contas_ativas=1, referencias=0, autorizacoes_de_consumo=0)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raiz", type=Path)
    p.add_argument("organizacao")
    p.add_argument("projeto")
    p.add_argument("gestor")
    sub = p.add_subparsers(dest="acao", required=True)
    for acao in ("estado", "rotacionar", "revogar"):
        a = sub.add_parser(acao)
        a.add_argument("agente")
        a.add_argument("referencia")
        if acao != "estado":
            a.add_argument("revisao", type=int)
        if acao == "rotacionar":
            a.add_argument("--dias", type=int, required=True)
    a = sub.add_parser("exportar")
    a.add_argument("arquivo", type=Path)
    a.add_argument("--dias", type=int, default=7)
    a = sub.add_parser("restaurar")
    a.add_argument("arquivo", type=Path)
    a.add_argument("--sha256", required=True)
    a = sub.add_parser("excluir")
    a.add_argument("arquivo", type=Path)
    a.add_argument("--sha256", required=True)
    a.add_argument("--confirmar", action="store_true", required=True)
    args = p.parse_args(argv)
    if not sys.stdin.isatty():
        p.error("Use um terminal interativo com entrada oculta.")

    def confirmar(rotulo):
        segredo = getpass.getpass(rotulo)
        _exigir(segredo == getpass.getpass("Confirme: "))
        return segredo

    try:
        if args.acao == "restaurar":
            resultado = restaurar(args.arquivo, args.raiz, args.organizacao, args.projeto,
                                  getpass.getpass("Senha da cópia: "), digest=args.sha256,
                                  gestor=args.gestor, nova_senha=confirmar("Senha do novo gestor: "))
        else:
            fila = Fila(copia._local(args.raiz), args.organizacao, args.projeto, existente=True)
            fila.entrar(args.gestor, getpass.getpass("Senha do gestor: "))
            try:
                c = Cofre(fila)
                if args.acao == "exportar":
                    resultado = exportar(fila, args.arquivo, confirmar("Senha da cópia: "), dias=args.dias)
                elif args.acao == "excluir":
                    resultado = excluir(fila, args.arquivo, getpass.getpass("Senha da cópia: "),
                                        digest=args.sha256, confirmar=args.confirmar)
                elif args.acao == "estado":
                    resultado = c.estado(args.agente, args.referencia)
                elif args.acao == "rotacionar":
                    resultado = c.rotacionar(args.agente, args.referencia, args.revisao,
                                             confirmar("Novo segredo do conector: "), args.dias)
                else:
                    resultado = c.revogar(args.agente, args.referencia, args.revisao)
            finally:
                fila.sair()
        print(json.dumps(resultado))
    except Exception:
        p.exit(1, "Custódia indisponível. Preserve a origem e confira as permissões e a cópia.\n")
