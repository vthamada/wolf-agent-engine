"""Custódia empresarial. Operar em raiz local protegida, dedicada a um projeto ou organização."""
import argparse
from base64 import b64decode, b64encode
from contextlib import ExitStack, closing, contextmanager
import getpass
from hashlib import sha256
import json
import os
from pathlib import Path
from secrets import compare_digest, token_urlsafe
import sqlite3
import sys
from tempfile import TemporaryDirectory
import time

from packages.security import acesso, cifra, protecao_local
from packages.core.caminhos import caminho_local
from packages.memory import biblioteca, conhecimento, copia
from packages.providers import consumo
from packages.agents import equipes
from packages.orchestration import turnos
from packages.orchestration.fila import Fila
from packages.core.identidade import chave_registro, validar_identificador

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
        p = caminho_local(fila.pasta / _COFRE)
        for fim in ("-wal", "-shm", "-journal"):
            caminho_local(p.with_name(p.name + fim))
        marca = caminho_local(p.with_suffix(".sqlite.v1"))
        _exigir(marca.exists() == p.exists())
        with closing(sqlite3.connect(p, timeout=0)) as db, db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA secure_delete=ON")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            if not marca.exists():
                db.execute("CREATE TABLE projeto(escopo TEXT) STRICT")
                db.execute("INSERT INTO projeto VALUES(?)", (chave_registro(fila.escopo),))
                db.execute("""CREATE TABLE referencias(agente TEXT, nome TEXT, revisao INTEGER,
                              ate INTEGER, segredo BLOB, PRIMARY KEY(agente,nome)) STRICT""")
                db.commit()
                marca.touch(exist_ok=False)
                db.execute("BEGIN IMMEDIATE")
            _exigir(db.execute("SELECT * FROM projeto").fetchall() == [(chave_registro(fila.escopo),)])
            agora = _agora(indice)
            db.execute("UPDATE referencias SET segredo=NULL WHERE ate<=? AND segredo IS NOT NULL", (agora,))
            yield db, agora


class Cofre:
    """O anfitrião fornece o adaptador e a identidade. Pedidos de agentes não recebem o material."""
    def __init__(self, fila):
        self.fila = fila

    def estado(self, agente, nome):
        chave = (validar_identificador(agente), validar_identificador(nome))
        with _cofre(self.fila, "estado") as (db, _):
            r = db.execute("""SELECT revisao,ate,segredo IS NOT NULL FROM referencias
                              WHERE agente=? AND nome=?""", chave).fetchone() or (0, 0, 0)
            return dict(revisao=r[0], validade=r[1], ativa=bool(r[2]))

    def _alterar(self, agente, nome, revisao, segredo, dias):
        chave = (validar_identificador(agente), validar_identificador(nome))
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
                           (agente, validar_identificador(nome), revisao, agora)).fetchone()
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
    projeto = "projeto-" + chave_registro(escopo)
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
    pasta = raiz if tipo in ("livro", "grupo") else raiz / ("projeto-" + chave_registro(escopo))
    return caminho_local(pasta / nome)


def _listar(fila, *, organizacao=False):
    pasta, escopo = fila.pasta, fila.escopo
    partes = _partes(escopo)
    nomes = set()
    filhos = list(pasta.iterdir())
    for p in filhos:
        caminho_local(p)
    travas = turnos.controles_inativos(filhos)
    for p in pasta.rglob("*"):
        caminho_local(p)
        nome = p.relative_to(pasta).as_posix()
        if organizacao and nome == "governanca.sqlite":
            _exigir(p.is_file())
            nomes.add(nome)
            continue
        if p.is_dir() or p in travas or nome in _IGNORAR or nome == "indice.sqlite-journal":
            continue
        if len(Path(nome).parts) == 3 and p.name in ("fila.runner.sqlite", "missao.sqlite.runner.sqlite"):
            continue
        _exigir(_classe(escopo, nome) not in ("livro", "grupo"))
        nomes.add(nome)
    if organizacao:
        _exigir("indice.sqlite" in nomes)
        return nomes
    for tipo in ("livro", "grupo"):
        p = _local(pasta.parent, escopo, partes[tipo])
        marca = caminho_local(p.with_suffix(".sqlite.v1"))
        _exigir(p.exists() == marca.exists())
        if p.exists():
            nomes.add(p.name)
        for fim in ("-wal", "-shm", "-journal"):
            _exigir(not caminho_local(p.with_name(p.name + fim)).exists())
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
        from packages.memory import memoria_livre as m
        _exigir(db.execute("SELECT org,projeto FROM origem").fetchall() == [escopo])
        _exigir(db.execute("PRAGMA user_version").fetchone()[0] in (6, 7))
        _exigir(not db.execute("SELECT 1 FROM turnos_livres WHERE estado='pendente'").fetchone())
        for rodada, canal, alvo, pedido in db.execute("SELECT rodada,canal,alvo,pedido FROM conversas_livres").fetchall():
            dados = converter(pedido, m._contexto(db, "pedido", canal, alvo, rodada))
            db.execute("UPDATE conversas_livres SET pedido=? WHERE rodada=?", (dados, rodada))
        for seq, blob in db.execute("SELECT seq,resultado FROM passos_memoria WHERE resultado IS NOT NULL").fetchall():
            db.execute("UPDATE passos_memoria SET resultado=? WHERE seq=?", (converter(blob, m._material(db, seq)), seq))


def _preparar(nome, dados, escopo, novo=None, *, projetos=None):
    if nome == _diario(escopo):
        tipo = "diario"
    elif nome == "governanca.sqlite":
        tipo = "governanca"
    else:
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
                           (validar_identificador(nome_novo), *acesso._credencial(senha)))
                acesso.conferir(db)
        elif tipo == "livro":
            _exigir(db.execute("SELECT org FROM controle").fetchall() == [(consumo._hash(escopo[0]),)])
            permitidos = projetos if projetos is not None else {escopo[1]}
            _exigir(all(p in permitidos for p, in db.execute("SELECT DISTINCT projeto FROM recibos")))
            _exigir(not db.execute("SELECT 1 FROM recibos WHERE estado IN ('enviada','reservada')").fetchone())
            db.execute("UPDATE recibos SET resultado=NULL,validade=0")
            db.execute("DELETE FROM politicas")
            if db.execute("PRAGMA user_version").fetchone()[0] == 2:
                db.execute("DELETE FROM vinculos")
            for filtro, in db.execute("SELECT filtro FROM limites"):
                _exigir(json.loads(filtro).get("projeto", escopo[1]) in permitidos)
        elif tipo == "governanca":
            _exigir(db.execute("SELECT escopo FROM piloto").fetchall() ==
                    [(sha256(json.dumps(escopo).encode()).hexdigest(),)])
            if novo:
                db.execute("UPDATE piloto SET estado='suspenso',versao=versao+1")
                db.execute("UPDATE propostas SET estado='cancelada',origem=NULL WHERE estado IN ('proposta','aprovada')")
        elif tipo == "diario":
            _exigir(not db.execute("SELECT 1 FROM eventos WHERE escopo IS NOT ?", (chave_registro(escopo),)).fetchone())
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
    destino = caminho_local(destino)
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
    arquivo = caminho_local(arquivo)
    _exigir(not arquivo.is_relative_to(fila.pasta))
    with fila._conexao("copiar", "custodia_excluir") as db:
        _protegido(db)
        antes = arquivo.stat()
        _abrir(arquivo, fila.escopo, senha, digest)
        depois = caminho_local(arquivo).stat()
        _exigir(os.path.samestat(antes, depois) and antes.st_mtime_ns == depois.st_mtime_ns)
        arquivo.unlink()
        return dict(excluida=True)


def restaurar(origem, destino, organizacao, projeto, senha, *, digest, gestor, nova_senha):
    """Publica a nova raiz apenas depois de proteger novamente os dados e verificar a fila."""
    escopo = validar_identificador(organizacao), validar_identificador(projeto)
    origem, destino = caminho_local(origem), caminho_local(destino)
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


_ORG = "wolf-organizacao-1"
_ADMIN = "administracao"
_MARCA = "WOLF-organizacao"


def _diario(escopo):
    return "homologacao-" + chave_registro(escopo) + ".sqlite"


def _inventario(filas):
    """Organização exclusiva. A lista declarada deve cobrir a raiz por inteiro."""
    admin = filas[_ADMIN]
    raiz, org = caminho_local(admin.pasta.parent), admin.escopo[0]
    marca = caminho_local(raiz / _MARCA)
    _exigir(marca.is_file() and marca.stat().st_size == 64 and marca.read_bytes() == chave_registro(org).encode())
    livro = _partes(admin.escopo)["livro"]
    permitidos = {_MARCA, livro, livro + ".v1"}
    _exigir(caminho_local(raiz / livro).is_file() and caminho_local(raiz / (livro + ".v1")).is_file())
    nomes = {}
    for projeto, f in filas.items():
        _exigir(f.escopo == (org, projeto) and f.pasta == raiz / ("projeto-" + chave_registro(f.escopo)))
        permitidos.add(f.pasta.name)
        # O exercício de continuidade tem estado transitório preso à estação.
        rec = caminho_local(raiz / ("rec-" + chave_registro(f.escopo)[:32]))
        if rec.is_dir():
            permitidos.add(rec.name)
        nomes[projeto] = _listar(f, organizacao=True)
        diario = _diario(f.escopo)
        if caminho_local(raiz / diario).is_file():
            permitidos.add(diario)
            nomes[projeto].add(diario)
    _exigir({p.name for p in raiz.iterdir()} == permitidos)
    _exigir(sum(map(len, nomes.values())) < 256)
    return nomes


def _caminho(raiz, escopo, nome):
    if nome == _diario(escopo):
        return caminho_local(raiz / nome)
    if nome == "governanca.sqlite":
        return caminho_local(raiz / ("projeto-" + chave_registro(escopo)) / nome)
    _exigir(_classe(escopo, nome) not in ("livro", "grupo"))
    return _local(raiz, escopo, nome)


def _conferir_diario(indice, diario, escopo):
    marco = indice.execute("SELECT alvo FROM auditoria WHERE acao='exigir_aceite' ORDER BY seq DESC LIMIT 1").fetchone()
    if diario is None:
        _exigir(marco is None and not indice.execute(
            "SELECT 1 FROM auditoria WHERE acao='implantacao_selecao'").fetchone())
        return
    tabelas = {t for t, in diario.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
    _exigir(tabelas in ({"eventos"}, {"eventos", "liberacoes"}))
    chave = chave_registro(escopo)
    v, ultimo, estado = 0, 0, None
    for numero, projeto, instante, bruto in diario.execute(
            "SELECT versao,escopo,instante,estado FROM eventos ORDER BY versao"):
        _exigir(projeto == chave and numero == v + 1 and ultimo <= instante <= _agora(indice))
        v, ultimo, estado = numero, instante, json.loads(bruto)
        _exigir(estado["modo"] in ("treino", "empresarial"))
    esperado = (chave_registro([v, estado]),) if estado and estado["modo"] == "empresarial" else None
    _exigir(marco == esperado)
    selecoes = {a for a, in indice.execute(
        "SELECT alvo FROM auditoria WHERE acao='implantacao_selecao' AND resultado='concluida'")}
    if "liberacoes" in tabelas:
        for versao, etapa, equipe, titulares, quando, bruto, instante in diario.execute("""
                SELECT l.versao,l.etapa,l.equipe,l.titulares,l.instante,e.estado,e.instante
                FROM liberacoes l LEFT JOIN eventos e USING(versao)"""):
            _exigir(bruto and instante <= quando <= _agora(indice))
            anterior = json.loads(bruto)
            _exigir(anterior["modo"] == "empresarial" and anterior["estado"] in ("piloto", "concluida")
                    and anterior["decisao"] == "aceitar" and anterior["publico"] == equipe
                    and etapa == chave_registro([chave, versao, anterior]))
            recibo = chave_registro((etapa, equipe, titulares, quando))
            # Antes da vinculação de seleções, havia liberações sem esse marco.
            if anterior.get("instalacao"):
                _exigir(recibo in selecoes)
                selecoes.remove(recibo)
            ids = json.loads(titulares)
            _exigir(type(ids) is list and ids and len(ids) == len(set(ids)))
    _exigir(not selecoes)
    return estado


def _banco_org(stack, caminho, total):
    _exigir(caminho.is_file())
    total[0] += caminho.stat().st_size
    _exigir(total[0] <= cifra.MAX_CLARO * 3 // 4)
    db = stack.enter_context(closing(sqlite3.connect(caminho.as_uri()+"?mode=rw", uri=True, timeout=0)))
    db.execute("PRAGMA trusted_schema=OFF")
    _exigir(db.execute("PRAGMA journal_mode").fetchone() == ("delete",))
    db.execute("BEGIN IMMEDIATE")
    return db


def _particoes(filas):
    _exigir(type(filas) in (tuple, list) and 1 <= len(filas) <= 64 and all(isinstance(f, Fila) for f in filas))
    por_nome = {f.escopo[1]: f for f in filas}
    _exigir(len(por_nome) == len(filas) and _ADMIN in por_nome)
    return {_ADMIN: por_nome[_ADMIN], **dict(sorted(por_nome.items()))}


def exportar_organizacao(filas, destino, senha, *, dias=7):
    """Cada projeto deve fornecer uma sessão de gestor própria, inclusive a administração."""
    filas = _particoes(filas)
    admin = filas[_ADMIN]
    raiz, org = admin.pasta.parent, admin.escopo[0]
    destino = caminho_local(destino)
    _exigir(destino.suffix == ".wolforg" and not destino.exists() and destino.parent.is_dir()
            and not destino.is_relative_to(raiz) and type(dias) is int and 1 <= dias <= 90)
    with ExitStack() as stack:
        bancos = {}
        for projeto, f in filas.items():
            _exigir(f.pasta.parent == raiz and f.escopo[0] == org)
            indice = stack.enter_context(f._conexao("copiar", "custodia_exportar_org"))
            _protegido(indice)
            indice.execute("BEGIN IMMEDIATE")
            bancos[projeto] = {"indice.sqlite": indice}
        nomes = _inventario(filas)
        total = [sum(f.indice.stat().st_size for f in filas.values())]
        livro = _banco_org(stack, _local(raiz, admin.escopo, _partes(admin.escopo)["livro"]), total)
        for projeto, f in filas.items():
            grupo = bancos[projeto]
            for nome in sorted(nomes[projeto] - grupo.keys()):
                grupo[nome] = _banco_org(stack, _caminho(raiz, f.escopo, nome), total)
            indice = grupo["indice.sqlite"]
            copia._catalogo(indice, f.escopo, {n for n in grupo if copia._BANCO.fullmatch(n)})
            _conferir_diario(indice, grupo.get(_diario(f.escopo)), f.escopo)
        dados = _preparar(_partes(admin.escopo)["livro"], livro.serialize(), admin.escopo, projetos=set(filas))
        arquivos = {}
        for projeto, grupo in bancos.items():
            escopo = filas[projeto].escopo
            arquivos[projeto] = {n: b64encode(_preparar(n, b.serialize(), escopo)).decode()
                                 for n, b in grupo.items()}
        criado = int(time.time())
        from packages.memory import recuperacao
        sal = token_urlsafe(24)
        desafio = protecao_local.selar(sal.encode(), recuperacao._CONTEXT)
        _exigir(protecao_local.abrir(desafio, recuperacao._CONTEXT) == sal.encode())
        prova = dict(sal=sal, maquina=recuperacao._maquina(sal), desafio=desafio.hex())
        meta = dict(formato=_ORG, organizacao=org, criado=criado, validade=criado+dias*86400, prova=prova)
        pacote = cifra.cifrar(_bytes(dict(meta, projetos=arquivos, livro=b64encode(dados).decode())), senha)
        _exigir(_inventario(filas) == nomes)
        for projeto, f in filas.items():
            indice = bancos[projeto]["indice.sqlite"]
            agora = int(f.relogio())
            _exigir(agora >= _agora(indice))
            acesso.exigir(indice, f._sessao, agora, "copiar")
        with TemporaryDirectory(dir=destino.parent) as tmp:
            pronto = Path(tmp) / "copia"
            _gravar_novo(pronto, pacote)
            pronto.rename(destino)
        return dict(sha256=sha256(pacote).hexdigest(), validade=meta["validade"],
                    bases=1+sum(map(len, nomes.values())), projetos=len(filas))


def _gravar_novo(alvo, dados):
    alvo.parent.mkdir(parents=True, exist_ok=True)
    with alvo.open("xb") as f:
        f.write(dados)
        f.flush()
        os.fsync(f.fileno())


def _abrir_org(origem, org, senha, digest, projetos):
    _exigir(origem.suffix == ".wolforg" and origem.is_file() and origem.stat().st_size <= cifra.MAX_CIFRADO)
    pacote = origem.read_bytes()
    _exigir(type(digest) is str and compare_digest(sha256(pacote).hexdigest(), digest))
    o = json.loads(cifra.decifrar(pacote, senha))
    _exigir(o["formato"] == _ORG and o["organizacao"] == validar_identificador(org))
    _exigir(type(o["projetos"]) is dict and o["projetos"].keys() == projetos
            and _ADMIN in projetos and 1 <= len(projetos) <= 64)
    return o


def excluir_organizacao(filas, arquivo, senha, *, digest, confirmar=False):
    _exigir(confirmar is True)
    filas = _particoes(filas)
    admin = filas[_ADMIN]
    arquivo = caminho_local(arquivo)
    _exigir(not arquivo.is_relative_to(admin.pasta.parent))
    with ExitStack() as stack:
        for f in filas.values():
            _exigir(f.pasta.parent == admin.pasta.parent and f.escopo[0] == admin.escopo[0])
            _protegido(stack.enter_context(f._conexao("copiar", "custodia_excluir_org")))
        antes = arquivo.stat()
        _abrir_org(arquivo, admin.escopo[0], senha, digest, set(filas))
        depois = caminho_local(arquivo).stat()
        _exigir(os.path.samestat(antes, depois) and antes.st_mtime_ns == depois.st_mtime_ns)
        arquivo.unlink()
    return dict(excluida=True)


def _vigente(obj):
    agora = int(time.time())
    _exigir(type(obj["criado"]) is int and type(obj["validade"]) is int
            and obj["criado"] <= agora < obj["validade"] <= obj["criado"] + 90*86400)
    return agora


def _comparar(antes, depois, consulta, *, admite_acrescimo=False):
    """Confere os registros em ordem, sem persistir identidades ou conteúdo no relatório."""
    linhas = depois.execute(consulta)
    total = 0
    for original in antes.execute(consulta):
        _exigir(linhas.fetchone() == original)
        total += 1
    _exigir(admite_acrescimo or linhas.fetchone() is None)
    return total


@contextmanager
def _reler(caminho, bruto):
    """A cópia autenticada já teve segredos, cache e permissões revogados na exportação."""
    uri = caminho_local(caminho).as_uri() + "?mode=ro"
    with closing(sqlite3.connect(":memory:")) as antes, closing(sqlite3.connect(uri, uri=True)) as depois:
        antes.deserialize(b64decode(bruto, validate=True))
        for db in (antes, depois):
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA query_only=ON")
            db.execute("PRAGMA temp_store=MEMORY")
            db.execute("BEGIN")
        _exigir(depois.execute("PRAGMA integrity_check").fetchall() == [("ok",)])
        _exigir(not depois.execute("PRAGMA foreign_key_check").fetchone())
        yield antes, depois


def _conferir_restauracao(raiz, obj, gestores):
    org = obj["organizacao"]
    admin = org, _ADMIN
    livro = _local(raiz, admin, _partes(admin)["livro"])
    _exigir(caminho_local(raiz / _MARCA).read_bytes() == chave_registro(org).encode("ascii")
            and caminho_local(livro.with_suffix(".sqlite.v1")).is_file())
    with _reler(livro, obj["livro"]) as (antes, depois):
        recibos = _comparar(antes, depois, "SELECT * FROM recibos ORDER BY id")
        limites = _comparar(antes, depois, "SELECT * FROM limites ORDER BY filtro,periodo")
        _exigir(not depois.execute("SELECT 1 FROM politicas").fetchone())
        if depois.execute("PRAGMA user_version").fetchone()[0] == 2:
            _exigir(not depois.execute("SELECT 1 FROM vinculos").fetchone())
        incertas, = depois.execute("SELECT count(*) FROM recibos WHERE estado='incerta'").fetchone()
    missoes = eventos = liberacoes = 0
    for projeto, arquivos in obj["projetos"].items():
        escopo = org, projeto
        indice = _local(raiz, escopo, "indice.sqlite")
        with _reler(indice, arquivos["indice.sqlite"]) as (antes, depois):
            _exigir(depois.execute("SELECT nome,papel FROM operadores WHERE ativo=1").fetchall()
                    == [(gestores[projeto][0], "gestor")])
            missoes += _comparar(antes, depois, "SELECT * FROM fila ORDER BY codigo")
            eventos += _comparar(antes, depois, "SELECT * FROM auditoria ORDER BY seq", admite_acrescimo=True)
            _exigir(depois.execute("""SELECT 1 FROM auditoria WHERE acao='custodia_restaurar_org'
                                    AND resultado='concluida' AND usuario=?""", (gestores[projeto][0],)).fetchone())
            diario = _diario(escopo)
            if diario in arquivos:
                with _reler(raiz / diario, arquivos[diario]) as (origem, atual):
                    estado = _conferir_diario(depois, atual, escopo)
                    _exigir(not estado or estado["estado"] in ("incidente", "suspensa", "interromper"))
                    _comparar(origem, atual, "SELECT * FROM eventos ORDER BY versao", admite_acrescimo=True)
                    if origem.execute("SELECT 1 FROM sqlite_schema WHERE name='liberacoes'").fetchone():
                        liberacoes += _comparar(origem, atual, "SELECT * FROM liberacoes ORDER BY versao")
            else:
                _conferir_diario(depois, None, escopo)
    return dict(recibos=recibos, limites=limites, incertas=incertas, missoes=missoes,
                eventos_auditoria=eventos, liberacoes_historicas=liberacoes)


def restaurar_organizacao(origem, destino, organizacao, senha, *, digest, gestores,
                           ensaio=False, exigir_outra_estacao=False):
    """Com ensaio=True, valida uma restauração inteira sem publicar a nova raiz."""
    inicio = time.monotonic_ns()
    _exigir(type(ensaio) is bool and type(exigir_outra_estacao) is bool)
    origem, destino = caminho_local(origem), caminho_local(destino)
    _exigir(not destino.exists() and destino.parent.is_dir() and type(gestores) is dict)
    obj = _abrir_org(origem, organizacao, senha, digest, set(gestores))
    _vigente(obj)
    if exigir_outra_estacao:
        from packages.memory import recuperacao
        _exigir(type(obj.get("prova")) is dict)
        recuperacao._validar_destino(obj["prova"])
    projetos = obj["projetos"]
    bases = 1 + sum(map(len, projetos.values()))
    _exigir(bases <= 256)
    admin = (organizacao, _ADMIN)
    with TemporaryDirectory(dir=destino.parent) as tmp:
        raiz = Path(tmp) / "conferida"
        raiz.mkdir(mode=0o700)
        _gravar_novo(raiz / _MARCA, chave_registro(organizacao).encode("ascii"))
        nome = _partes(admin)["livro"]
        alvo = _local(raiz, admin, nome)
        dados = _preparar(nome, b64decode(obj["livro"], validate=True), admin, projetos=set(projetos))
        _gravar_novo(alvo, dados)
        alvo.with_suffix(".sqlite.v1").touch(exist_ok=False)
        with consumo.Consumo(raiz, organizacao)._db():
            pass
        for projeto, arquivos in projetos.items():
            escopo = organizacao, validar_identificador(projeto)
            gestor, segredo = gestores[projeto]
            _exigir(segredo != senha and type(arquivos) is dict and "indice.sqlite" in arquivos)
            for nome, b64 in arquivos.items():
                alvo = _caminho(raiz, escopo, nome)
                dados = _preparar(nome, b64decode(b64, validate=True), escopo, (gestor, segredo))
                _gravar_novo(alvo, dados)
            copia._validar(raiz, escopo, {n for n in arquivos if copia._BANCO.fullmatch(n)})
            f = Fila(raiz, *escopo, existente=True)
            f.entrar(gestor, segredo)
            try:
                _reabrir(f)
            finally:
                f.sair()
        conferencia = _conferir_restauracao(raiz, obj, gestores)
        _exigir(not caminho_local(destino).exists())
        fim = _vigente(obj)
        if not ensaio:
            raiz.rename(destino)
    return dict(bases=bases, projetos=len(projetos), contas_ativas=0 if ensaio else len(projetos),
                referencias=0, autorizacoes_de_consumo=0, publicada=not ensaio,
                estacao_distinta_verificada=exigir_outra_estacao, segundos_desde_corte=fim-obj["criado"],
                tempo_tecnico_ms=(time.monotonic_ns()-inicio+999999)//1000000, **conferencia)


def _reabrir(fila):
    """Preserva a trilha histórica, mas exige nova homologação para o novo cadastro."""
    with fila._conexao("administrar", "custodia_restaurar_org") as indice, ExitStack() as stack:
        arquivo = caminho_local(fila.pasta.parent / _diario(fila.escopo))
        diario = _banco_org(stack, arquivo, [0]) if arquivo.exists() else None
        estado = _conferir_diario(indice, diario, fila.escopo)
        if estado and estado["estado"] not in ("incidente", "suspensa", "interromper"):
            from packages.enterprise import implantacao
            v = diario.execute("SELECT max(versao) FROM eventos").fetchone()[0]+1
            agora = fila._agora(indice)
            estado.update(estado="suspensa", alerta="acesso", parada=agora)
            implantacao.registrar(indice, estado, agora, fila._sessao, v)
            diario.execute("INSERT INTO eventos VALUES(?,?,?,?,?,?,NULL)",
                           (v, chave_registro(fila.escopo), agora, "gestor", "restaurar", json.dumps(estado, sort_keys=True)))
            _conferir_diario(indice, diario, fila.escopo)
            diario.commit()


def _cli_org(args, confirmar):
    _exigir(args.projeto == _ADMIN)
    responsaveis = {_ADMIN: args.gestor}
    for projeto, nome in args.projetos:
        _exigir(validar_identificador(projeto) not in responsaveis)
        responsaveis[projeto] = validar_identificador(nome)
    if args.acao == "restaurar-org":
        senha = getpass.getpass("Senha da cópia: ")
        gestores = {p: (nome, token_urlsafe(24) if args.ensaio else confirmar(f"Nova senha de gestão de {p}: "))
                    for p, nome in responsaveis.items()}
        return restaurar_organizacao(args.arquivo, args.raiz, args.organizacao, senha,
                                     digest=args.sha256, gestores=gestores, ensaio=args.ensaio,
                                     exigir_outra_estacao=args.outra_estacao)
    with ExitStack() as stack:
        filas = []
        for projeto, gestor in responsaveis.items():
            f = Fila(caminho_local(args.raiz), args.organizacao, projeto, existente=True)
            f.entrar(gestor, getpass.getpass(f"Senha de gestão de {projeto}: "))
            stack.callback(f.sair)
            filas.append(f)
        if args.acao == "exportar-org":
            return exportar_organizacao(filas, args.arquivo, confirmar("Senha da cópia: "), dias=args.dias)
        return excluir_organizacao(filas, args.arquivo, getpass.getpass("Senha da cópia: "),
                                   digest=args.sha256, confirmar=args.confirmar)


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
    for acao in ("exportar-org", "restaurar-org", "excluir-org"):
        a = sub.add_parser(acao)
        a.add_argument("arquivo", type=Path)
        a.add_argument("--incluir", dest="projetos", action="append", nargs=2, default=[],
                       metavar=("PROJETO", "GESTOR"))
        if acao == "exportar-org":
            a.add_argument("--dias", type=int, default=7)
        else:
            a.add_argument("--sha256", required=True)
        if acao == "restaurar-org":
            a.add_argument("--ensaio", action="store_true", help="Confere a recuperação e descarta a raiz temporária.")
            a.add_argument("--outra-estacao", action="store_true", help="Exige instalação e proteção local distintas.")
        if acao == "excluir-org":
            a.add_argument("--confirmar", action="store_true", required=True)
    args = p.parse_args(argv)
    if not sys.stdin.isatty():
        p.error("Use um terminal interativo com entrada oculta.")

    def confirmar(rotulo):
        segredo = getpass.getpass(rotulo)
        _exigir(segredo == getpass.getpass("Confirme: "))
        return segredo

    try:
        if args.acao.endswith("-org"):
            resultado = _cli_org(args, confirmar)
        elif args.acao == "restaurar":
            resultado = restaurar(args.arquivo, args.raiz, args.organizacao, args.projeto,
                                  getpass.getpass("Senha da cópia: "), digest=args.sha256,
                                  gestor=args.gestor, nova_senha=confirmar("Senha do novo gestor: "))
        else:
            fila = Fila(caminho_local(args.raiz), args.organizacao, args.projeto, existente=True)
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
