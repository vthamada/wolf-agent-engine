"""Cópia local v1 da fila sintética. O manifesto nunca escolhe caminhos."""

from contextlib import closing
from hashlib import file_digest
import json
from pathlib import Path, PureWindowsPath
import re
from shutil import copyfile
import sqlite3
from tempfile import TemporaryDirectory

from packages.missions.cotas import _identidade
from packages.missions.equipe import _hash as chave_equipe
from packages.missions.fluxo import _hash as chave_missao
from packages.orchestration.fila import Fila, _chave, _id
from packages.security import acesso
from packages.agents import times
from packages.orchestration import treinos, turnos


_BANCO = re.compile(r"indice\.sqlite|cotas-[a-f0-9]{64}\.sqlite|equipes/equipe-[a-f0-9]{64}\.sqlite"
                    r"|(?:[a-f0-9]{64}/){2}(?:missao|provedor)\.sqlite")


_TABELAS = {
    "indice": {"projeto", "fila"},
    "missao": {"job", "attempt", "result", "trilha", "fluxo", "memoria_trabalho", "skill_proposta", "skill_decisao"},
    "provedor": {"recibos"},
    "cotas": {"regra", "reserva"},
    "equipe": {"equipes"},
}


def _exigir(condicao):
    if not condicao:
        raise ValueError("Cópia incompleta, incompatível ou alterada.")


def _sem_link(p):
    _exigir(not p.is_symlink() and not p.is_junction())
    if p.exists() and not p.is_dir():
        _exigir(p.is_file() and p.stat().st_nlink == 1)


def _local(p):
    p = Path(p)
    _exigir(".." not in p.parts and not PureWindowsPath(p).drive.startswith("\\\\"))
    p = p.absolute()
    for parte in (*reversed(p.parents), p):
        _sem_link(parte)
    return p


def _conferir_journal(caminho):
    """Sob a trava do projeto, deixe o SQLite recuperar e conferir o arquivo associado."""
    banco = caminho.with_name(caminho.name.removesuffix("-journal"))
    _sem_link(banco)
    _exigir(banco.is_file() and caminho.is_file())
    uri = banco.resolve().as_uri() + "?mode=rw"
    with closing(sqlite3.connect(uri, uri=True, timeout=0)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("BEGIN EXCLUSIVE")
        _exigir(db.execute("PRAGMA journal_mode").fetchone() == ("delete",))
        db.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchall()
        db.rollback()


def _arquivos(raiz, *, ativo=False):
    """Aceita somente a estrutura do projeto, sem seguir referências a outros arquivos."""
    arquivos = set()
    controles = set()
    if ativo:
        # Sob controle do projeto, novos turnos não podem entrar. Em alguns sistemas
        # o journal da trava aparece antes dela na enumeração, até o fim do turno.
        filhos = list(raiz.iterdir())
        for p in filhos:
            _sem_link(p)
        controles = turnos.controles_inativos(filhos)

    def visitar(pasta, nivel):
        filhos = list(pasta.iterdir())
        _exigir(filhos)
        for p in filhos:
            _sem_link(p)
            rel = p.relative_to(raiz).as_posix()
            if p.is_dir():
                _exigir(nivel < 2 and (rel == "equipes" or re.fullmatch("[a-f0-9]{64}", p.name)))
                visitar(p, nivel + 1)
            elif p in controles:
                continue
            elif ativo and nivel == 0 and (rel == "indice.sqlite-journal"
                                           or re.fullmatch(r"cotas-[a-f0-9]{64}\.sqlite-journal", rel)):
                _conferir_journal(p)
            elif ativo and nivel == 2 and p.name in ("missao.sqlite-journal", "fila.runner.sqlite-journal",
                                                       "missao.sqlite.runner.sqlite-journal"):
                # Um encerramento forçado pode deixar journals frios inclusive nas travas.
                # Não copie, apague ou interprete o conteúdo desses arquivos.
                _conferir_journal(p)
            elif ativo and (rel in ("controle.v1", "controle.runner.sqlite", "controle.runner.sqlite-journal")
                            or (nivel == 2 and p.name in ("fila.runner.sqlite", "missao.sqlite.runner.sqlite"))):
                continue
            else:
                _exigir(p.is_file() and _BANCO.fullmatch(rel))
                arquivos.add(rel)

    visitar(raiz, 0)
    _exigir("indice.sqlite" in arquivos)
    return arquivos


def _manifesto(pasta, arquivos, escopo):
    resumos = {}
    for nome in sorted(arquivos):
        with (pasta / nome).open("rb") as f:
            resumos[nome] = file_digest(f, "sha256").hexdigest()
    return json.dumps(dict(versao=1, escopo=escopo, sha256=resumos), sort_keys=True).encode("utf-8")


def _verificar_sqlite(db, tipo):
    db.execute("PRAGMA trusted_schema=OFF")
    tabelas = set()
    for classe, nome, sql in db.execute("SELECT type, name, sql FROM sqlite_schema WHERE sql IS NOT NULL"):
        _exigir(classe == "table" and sql.startswith("CREATE TABLE "))
        tabelas.add(nome)
    esperado = _TABELAS[tipo]
    opcionais = ({"times", "analises", "auditoria", "treinos"} | acesso.TABELAS | times.TABELAS
                 if tipo == "indice" else set())
    _exigir(esperado <= tabelas <= esperado | opcionais)
    _exigir(db.execute("PRAGMA quick_check").fetchall() == [("ok",)])
    _exigir(db.execute("PRAGMA foreign_key_check").fetchone() is None)
    return tabelas


def _catalogo(db, escopo, arquivos):
    tabelas = _verificar_sqlite(db, "indice")
    registros = db.execute("SELECT versao, org, nome, cotas FROM projeto").fetchmany(2)
    _exigir(len(registros) == 1)
    versao, org, projeto, cota = registros[0]
    modo = acesso.conferir(db)
    _exigir((versao - modo in (2, 4, 6, 8, 10, 14, 16, 18, 20, 24, 26, 28, 30) if times.TABELAS <= tabelas
             else versao - modo in (0, 12, 22))
            and (org, projeto) == escopo)
    turnos.conferir_historico(db, versao)
    treinos.conferir(db, versao)
    equipe_sem_rodada = times.conferir(db)
    _exigir(versao < 5 or "analises" in tabelas or (versao >= 9 and equipe_sem_rodada))
    _exigir(("auditoria" in tabelas) == (modo == 2))
    esperados = {"indice.sqlite"}
    if cota is not None:
        _exigir(cota == f"cotas-{_identidade(*escopo, 'fonte-teste')}.sqlite")
        esperados.add(cota)
    missoes = []
    for codigo, pronta, entrada in db.execute("SELECT codigo, pronta, entrada FROM fila"):
        _exigir(pronta == chave_missao(org, (projeto, _id(codigo), "v1")))
        _exigir(cota is not None or json.loads(entrada)["fonte"] == "arquivo")
        missoes.append(codigo)
        pasta = f"{_chave(codigo)}/{pronta}"
        esperados.add(f"{pasta}/missao.sqlite")
        if f"{pasta}/provedor.sqlite" in arquivos:
            esperados.add(f"{pasta}/provedor.sqlite")
    equipes = dict(db.execute("SELECT codigo, nome FROM times")) if "times" in tabelas else {}
    for codigo, nome in equipes.items():
        _exigir(codigo in missoes and nome == f"equipe-{chave_equipe([org, projeto, codigo, 'v1'])}.sqlite")
        esperados.add(f"equipes/{nome}")
    _exigir(arquivos == esperados)
    return missoes, equipes


def _validar(raiz, escopo, arquivos):
    """Exercita as verificações de identidade da fila em uma área descartável."""
    pasta = raiz / ("projeto-" + _chave(escopo))
    for nome in arquivos:
        with closing(sqlite3.connect((pasta / nome).as_uri() + "?mode=ro", uri=True)) as db:
            tipo = Path(nome).stem.split("-")[0]
            if tipo == "indice":
                missoes, equipes = _catalogo(db, escopo, arquivos)
            else:
                _verificar_sqlite(db, tipo)
                if tipo == "missao":
                    _exigir(db.execute("SELECT id FROM fluxo").fetchall() == [(1,)])
                if tipo == "equipe":
                    _exigir(db.execute("SELECT chave FROM equipes").fetchall() == [(Path(nome).stem[7:],)])
    fila = Fila(raiz, *escopo)
    from packages.orchestration.coleta import inspecionar
    with fila._banco() as db:
        instante, = db.execute("SELECT instante FROM projeto").fetchone()
        if db.execute("SELECT cotas FROM projeto").fetchone()[0]:
            fila._cota(db)
        for codigo in missoes:
            m, _ = fila._abrir(db, codigo)
            inspecionar(m, instante)
            with m._abrir() as (estado, _):
                s = m._ler(estado)
            if s["reconciliacao"] == "confirmado" or m.recibos.caminho.exists():
                _exigir(m.recibos.caminho.is_file() and s.get("_reserva"))
                situacao, _ = m.recibos.consultar(m.chave, s.get("_reserva"), s.get("_resumo"), "supervisor")
                _exigir(situacao == "confirmado" or (situacao == "ausente" and s["estado"] == "incerta"))
        from packages.agents.analise import revisoes
        revisoes(db, lambda codigo: fila._ver(db, codigo, instante), instante)
        treinos.conferir_origens(db, lambda codigo: fila._ver(db, codigo, instante), instante)
        for codigo in equipes:
            fila._equipe(db, codigo)
    return dict(organizacao=escopo[0], projeto=escopo[1], missoes=len(missoes),
                equipes=len(equipes), bancos=len(arquivos))


def salvar(fila: Fila, destino: Path) -> dict:
    with fila._conexao("copiar", "copiar") as db:
        if acesso.protegido(db):
            raise PermissionError("Use uma cópia cifrada para projetos protegidos.")
        return _salvar(fila, db, destino)


def _salvar(fila, db, destino):
    destino = _local(destino)
    _exigir(not destino.exists() and not destino.is_relative_to(_local(fila.pasta)))
    arquivos = _arquivos(fila.pasta, ativo=True)
    _catalogo(db, fila.escopo, arquivos)
    with TemporaryDirectory(dir=destino.parent) as tmp:
        raiz = Path(tmp)
        pasta = raiz / fila.pasta.name
        pasta.mkdir(mode=0o700)
        for nome in arquivos:
            alvo = pasta / nome
            alvo.parent.mkdir(parents=True, exist_ok=True)
            uri = (fila.pasta / nome).as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True)) as fonte, closing(sqlite3.connect(alvo)) as copia:
                fonte.backup(copia)
        info = _validar(raiz, fila.escopo, arquivos)
        saida = raiz / "copia"
        saida.mkdir(mode=0o700)
        dados = saida / "dados"
        for nome in arquivos:
            (dados / nome).parent.mkdir(parents=True, exist_ok=True)
            (pasta / nome).rename(dados / nome)
        (saida / "manifesto.json").write_bytes(_manifesto(dados, arquivos, fila.escopo))
        _exigir(not destino.exists())
        saida.rename(destino)
        return info


def restaurar(origem: Path, raiz: Path, organizacao: str, projeto: str) -> dict:
    escopo = (_id(organizacao), _id(projeto))
    origem, raiz = _local(origem), _local(raiz)
    _exigir(not raiz.is_relative_to(origem) and (not raiz.exists() or not any(raiz.iterdir())))
    _exigir({p.name for p in origem.iterdir()} == {"manifesto.json", "dados"})
    dados, manifesto = origem / "dados", origem / "manifesto.json"
    _sem_link(dados)
    _sem_link(manifesto)
    arquivos = _arquivos(dados)
    with TemporaryDirectory(dir=raiz.parent) as tmp:
        pasta = Path(tmp) / ("projeto-" + _chave(escopo))
        pasta.mkdir(mode=0o700)
        for nome in arquivos:
            (pasta / nome).parent.mkdir(parents=True, exist_ok=True)
            copyfile(dados / nome, pasta / nome)
        esperado = _manifesto(pasta, arquivos, escopo)
        _exigir(manifesto.stat().st_size == len(esperado) and manifesto.read_bytes() == esperado)
        info = _validar(Path(tmp), escopo, arquivos)
        raiz.mkdir(mode=0o700, exist_ok=True)
        _exigir(not any(raiz.iterdir()))
        pasta.rename(raiz / pasta.name)
        return info
