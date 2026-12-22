"""Inventário de bancos aceitos e verificação da consistência de um projeto."""

from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3

from packages.core.caminhos import verificar_entrada
from packages.missions.cotas import _identidade
from packages.missions.equipe import _hash as chave_equipe
from packages.missions.fluxo import _hash as chave_missao
from packages.orchestration.fila import Fila
from packages.core.identidade import chave_registro, validar_identificador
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


def banco_permitido(nome):
    return type(nome) is str and _BANCO.fullmatch(nome) is not None


def _conferir_journal(caminho):
    """Sob a trava do projeto, deixe o SQLite recuperar e conferir o arquivo associado."""
    banco = caminho.with_name(caminho.name.removesuffix("-journal"))
    verificar_entrada(banco)
    _exigir(banco.is_file() and caminho.is_file())
    uri = banco.resolve().as_uri() + "?mode=rw"
    with closing(sqlite3.connect(uri, uri=True, timeout=0)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("BEGIN EXCLUSIVE")
        _exigir(db.execute("PRAGMA journal_mode").fetchone() == ("delete",))
        db.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchall()
        db.rollback()


def listar_bancos(raiz, *, ativo=False):
    """Aceita somente a estrutura do projeto, sem seguir referências a outros arquivos."""
    arquivos = set()
    controles = set()
    if ativo:
        # Sob controle do projeto, novos turnos não podem entrar. Em alguns sistemas
        # o journal da trava aparece antes dela na enumeração, até o fim do turno.
        filhos = list(raiz.iterdir())
        for p in filhos:
            verificar_entrada(p)
        controles = turnos.controles_inativos(filhos)

    def visitar(pasta, nivel):
        filhos = list(pasta.iterdir())
        _exigir(filhos)
        for p in filhos:
            verificar_entrada(p)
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
                _exigir(p.is_file() and banco_permitido(rel))
                arquivos.add(rel)

    visitar(raiz, 0)
    _exigir("indice.sqlite" in arquivos)
    return arquivos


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


def conferir_catalogo(db, escopo, arquivos):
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
        _exigir(pronta == chave_missao(org, (projeto, validar_identificador(codigo), "v1")))
        _exigir(cota is not None or json.loads(entrada)["fonte"] == "arquivo")
        missoes.append(codigo)
        pasta = f"{chave_registro(codigo)}/{pronta}"
        esperados.add(f"{pasta}/missao.sqlite")
        if f"{pasta}/provedor.sqlite" in arquivos:
            esperados.add(f"{pasta}/provedor.sqlite")
    equipes = dict(db.execute("SELECT codigo, nome FROM times")) if "times" in tabelas else {}
    for codigo, nome in equipes.items():
        _exigir(codigo in missoes and nome == f"equipe-{chave_equipe([org, projeto, codigo, 'v1'])}.sqlite")
        esperados.add(f"equipes/{nome}")
    _exigir(arquivos == esperados)
    return missoes, equipes


def validar_projeto(raiz, escopo, arquivos):
    """Exercita as verificações de identidade da fila em uma área descartável."""
    _exigir("indice.sqlite" in arquivos and all(map(banco_permitido, arquivos)))
    pasta = raiz / ("projeto-" + chave_registro(escopo))
    for nome in arquivos:
        with closing(sqlite3.connect((pasta / nome).as_uri() + "?mode=ro", uri=True)) as db:
            tipo = Path(nome).stem.split("-")[0]
            if tipo == "indice":
                missoes, equipes = conferir_catalogo(db, escopo, arquivos)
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
