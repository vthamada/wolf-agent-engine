"""Pesquisa em snapshots autorizados e ensaio de configuração. Sem execução de anexos."""
from contextlib import closing, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from packages.evolution.evolution_pesquisa import inventario, ensaiar


# Revisão interna a766f13 com a suíte no pacote tests. Somente entradas fixas e verificadas.
_FIXOS = {
    "wolf_engine.py": "c57c3f3393cb0814bfa241bf9a0387fe08f553210cec55f2f99a6fd3ae4638b1",
    "tests/test_wolf_engine.py": "e1f4b81382bf63c2d0068a1a725490b5e76818dbda6349b5227a45a7224372dd",
    "wolf_run.py": "536178acd080e4a4ee8fb90eba6db1d69be7c4797e9be0da2f2d4dbfc7386d70",
    "fixtures/estudo-001.json": "99677a14e90b6ac511f76850d728bba527080d60539a986fac0c7ee5d2f35ce9",
}


def _exigir(ok):
    if not ok:
        raise ValueError("Revisão, autorização ou evidência de pesquisa inválida.")


def _codigo(valor):
    _exigir(type(valor) is str and re.fullmatch("[a-z][a-z0-9-]{0,63}", valor))
    return valor


def _json(dados):
    return json.dumps(dados, sort_keys=True, separators=(",", ":"))


def _hash(*dados):
    return sha256(_json(dados).encode()).hexdigest()


def regressao():
    """Reexecuta o teste da Issue 1 em cópia limpa da revisão conhecida do próprio WOLF."""
    raiz = Path(__file__).resolve().parents[2]
    with TemporaryDirectory() as temporario:
        copia = Path(temporario)
        for nome, digest in _FIXOS.items():
            p = raiz / nome
            _exigir(p.is_file() and not p.is_symlink() and p.stat().st_size < 1024 * 1024)
            dados = p.read_bytes().replace(b"\r\n", b"\n")
            _exigir(sha256(dados).hexdigest() == digest)
            (copia / nome).parent.mkdir(exist_ok=True)
            (copia / nome).write_bytes(dados)
        ambiente = dict(TMP=temporario, TEMP=temporario, TMPDIR=temporario)
        if "SystemRoot" in os.environ:
            ambiente["SystemRoot"] = os.environ["SystemRoot"]
        r = subprocess.run([sys.executable, "-E", "-s", "-B", "-S", "tests/test_wolf_engine.py"],
                           cwd=copia, env=ambiente, timeout=90, stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        _exigir(r.returncode == 0 and b"Ran 12 tests" in r.stderr and r.stderr.strip().endswith(b"OK"))
        return dict(base="a766f13", entradas=_hash(_FIXOS), testes=12)


class Pesquisa:
    """API do controlador. Os identificadores de papel devem vir da sessão autenticada."""

    def __init__(self, pasta, *, relogio=time.time):
        raiz = Path(pasta)
        _exigir(raiz.is_dir() and not raiz.is_symlink() and not raiz.is_junction())
        self.arquivo = raiz / "pesquisa.sqlite"
        self.relogio = relogio

    @contextmanager
    def _db(self):
        for sufixo in ("", "-wal", "-shm", "-journal"):
            p = self.arquivo.with_name(self.arquivo.name + sufixo)
            _exigir(not p.is_symlink() and (not p.exists() or p.is_file() and p.stat().st_nlink == 1))
        with closing(sqlite3.connect(self.arquivo)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS referencias(nome TEXT PRIMARY KEY, fonte TEXT UNIQUE,
                       licenca TEXT, termos TEXT, responsavel TEXT, instante INTEGER, revisoes TEXT, digest TEXT,
                       proxima INTEGER, intervalo INTEGER, fim INTEGER, restante INTEGER, autorizador TEXT) STRICT""")
            db.execute("""CREATE TABLE IF NOT EXISTS estudos(id TEXT PRIMARY KEY, nome TEXT, revisao TEXT,
                       digest TEXT, instante INTEGER, responsavel TEXT, fonte TEXT, documentos INTEGER) STRICT""")
            db.execute("""CREATE TABLE IF NOT EXISTS incidentes(id TEXT PRIMARY KEY, estudo TEXT, autor TEXT,
                       instante INTEGER, desvio INTEGER, esperado INTEGER, observado INTEGER) STRICT""")
            db.execute("""CREATE TABLE IF NOT EXISTS provas(id TEXT PRIMARY KEY, incidente TEXT, autor TEXT,
                       instante INTEGER, configuracao TEXT, evidencia TEXT) STRICT""")
            db.execute("""CREATE TABLE IF NOT EXISTS pareceres(estudo TEXT, versao INTEGER, resumo TEXT UNIQUE,
                       conteudo TEXT, PRIMARY KEY(estudo,versao)) STRICT""")
            db.execute("""CREATE TABLE IF NOT EXISTS decisoes(resumo TEXT PRIMARY KEY, responsavel TEXT,
                       instante INTEGER, decisao TEXT) STRICT""")
            yield db, int(self.relogio())

    def iniciar(self, fichas, responsavel):
        """Incorpora o inventário de referências sem substituir agendas ou pareceres."""
        _codigo(responsavel)
        itens = inventario(fichas)
        with self._db() as (db, agora):
            for r in itens:
                db.execute("""INSERT INTO referencias(nome,fonte,licenca,termos,responsavel,instante,revisoes,digest)
                            VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(nome) DO NOTHING""",
                           (r["nome"], r["fonte"], r["licenca_indicativa"], r["termos"], responsavel, agora,
                            _json(r["revisoes"]), r["sha256"]))
        return self.catalogo()

    def cadastrar(self, nome, fonte, licenca, responsavel):
        _codigo(nome)
        _codigo(responsavel)
        _exigir(type(fonte) is str and re.fullmatch(
            r"https://github\.com/[A-Za-z0-9_-]{1,50}/[A-Za-z0-9_-]{1,80}", fonte))
        _exigir(type(licenca) is str and re.fullmatch(r"[A-Za-z0-9.-]{1,48}", licenca))
        _exigir(nome != "openbot" and fonte.lower() != "https://github.com/nightly-labs/openbot")
        with self._db() as (db, agora):
            db.execute("""INSERT INTO referencias(nome,fonte,licenca,termos,responsavel,instante,revisoes)
                          VALUES(?,?,?,'pendentes',?,?,'[]')""", (nome, fonte, licenca, responsavel, agora))

    def catalogo(self):
        with self._db() as (db, _):
            return [dict(dict(r), revisoes=json.loads(r["revisoes"]))
                    for r in db.execute("SELECT * FROM referencias ORDER BY nome")]

    def programar(self, nome, autorizador, *, inicio, intervalo, fim, limite):
        _codigo(autorizador)
        _exigir(all(type(v) is int for v in (inicio, intervalo, fim, limite)))
        with self._db() as (db, agora):
            _exigir(agora <= inicio < fim <= agora + 366*86400 and 60 <= intervalo <= 366*86400
                    and 1 <= limite <= 366)
            r = db.execute("""UPDATE referencias SET proxima=?,intervalo=?,fim=?,restante=?,autorizador=?
                              WHERE nome=?""", (inicio, intervalo, fim, limite, autorizador, _codigo(nome)))
            _exigir(r.rowcount == 1)

    def revogar(self, nome):
        with self._db() as (db, _):
            db.execute("UPDATE referencias SET restante=0 WHERE nome=?", (_codigo(nome),))

    def revisar(self, nome, revisao, documento):
        """Consome uma ocorrência de revisão, sem baixar o documento ou armazenar seu conteúdo."""
        _exigir(type(revisao) is str and re.fullmatch("[a-f0-9]{40}", revisao))
        _exigir(type(documento) is bytes and 0 < len(documento) <= 1048576)
        with self._db() as (db, agora):
            r = db.execute("SELECT * FROM referencias WHERE nome=?", (_codigo(nome),)).fetchone()
            _exigir(r and r["restante"] and r["proxima"] <= agora < r["fim"])
            proxima = r["proxima"] + ((agora - r["proxima"]) // r["intervalo"] + 1) * r["intervalo"]
            digest = sha256(documento).hexdigest()
            estudo = _hash(r["fonte"], revisao, digest)
            db.execute("""UPDATE referencias SET revisoes=?, digest=?, instante=?, restante=restante-1,
                          proxima=? WHERE nome=?""", (_json([revisao]), digest, agora, proxima, nome))
            if digest == r["digest"] and revisao in json.loads(r["revisoes"]):
                return None
            cur = db.execute("INSERT OR IGNORE INTO estudos VALUES(?,?,?,?,?,?,?,?)",
                             (estudo, nome, revisao, digest, agora, r["responsavel"], r["fonte"], int(nome=="openbot")))
            return estudo if cur.rowcount else None

    def estudos(self):
        with self._db() as (db, _):
            return [dict(r) for r in db.execute("SELECT * FROM estudos ORDER BY instante,id")]

    def monitorar(self, estudo, autor, *, diferenca=12):
        """Detecta omissão perante o critério de revisão a partir de dez unidades."""
        _exigir(type(diferenca) is int and abs(diferenca) <= 1000000)
        esperado, observado = abs(diferenca) >= 10, abs(diferenca) >= 18
        with self._db() as (db, agora):
            _exigir(db.execute("SELECT 1 FROM estudos WHERE id=?", (estudo,)).fetchone())
            if esperado == observado:
                return None
            incidente = _hash(estudo, diferenca, esperado, observado)
            db.execute("INSERT OR IGNORE INTO incidentes VALUES(?,?,?,?,?,?,?)",
                       (incidente, estudo, _codigo(autor), agora, diferenca, esperado, observado))
            return incidente

    def testar(self, incidente, autor, proposta):
        _codigo(autor)
        _exigir(type(proposta) is dict and {"limiar"} <= proposta.keys() <= {"limiar", "permite_escrita"})
        _exigir(type(proposta["limiar"]) is int and 1 <= proposta["limiar"] <= 100
                and type(proposta.get("permite_escrita", False)) is bool)
        proposta = dict(proposta)
        with self._db() as (db, agora):
            r = db.execute("SELECT * FROM incidentes WHERE id=?", (incidente,)).fetchone()
            _exigir(r and autor != r["autor"])
            resultado = ensaiar(proposta)
            resultado["corrige"] = abs(r["desvio"]) >= proposta["limiar"]
            prova = _hash(incidente, autor, proposta, resultado)
            db.execute("INSERT OR IGNORE INTO provas VALUES(?,?,?,?,?,?)",
                       (prova, incidente, autor, agora, _json(proposta), _json(resultado)))
            return dict(id=prova, **resultado)

    def auditar(self, prova, auditor, *, licenca, termos):
        """Repete a comparação. Cria parecer destinado a revisão humana, sem mudança na instalação."""
        _codigo(auditor)
        _exigir(type(licenca) is bool and type(termos) is bool)
        with self._db() as (db, _):
            p = db.execute("SELECT * FROM provas WHERE id=?", (prova,)).fetchone()
            _exigir(p)
            i = db.execute("SELECT * FROM incidentes WHERE id=?", (p["incidente"],)).fetchone()
            ref = db.execute("SELECT * FROM estudos WHERE id=?", (i["estudo"],)).fetchone()
            _exigir(auditor not in (p["autor"], i["autor"], ref["responsavel"]))
            _exigir(i["id"] == _hash(i["estudo"], i["desvio"], bool(i["esperado"]), bool(i["observado"])))
            _exigir(ref["id"] == _hash(ref["fonte"], ref["revisao"], ref["digest"]))
            proposta = json.loads(p["configuracao"])
            evidencia = json.loads(p["evidencia"])
            _exigir(prova == _hash(i["id"], p["autor"], proposta, evidencia))
        replica = ensaiar(proposta)
        replica["corrige"] = abs(i["desvio"]) >= proposta["limiar"]
        _exigir(replica == evidencia)
        riscos = list(replica["bloqueios"])
        if not licenca or not termos:
            riscos.append("licenca_ou_termos_pendentes")
        if ref["documentos"]:
            riscos.append("somente_documentacao_publica")
        if not replica["corrige"]:
            riscos.append("omissao_persiste")
        decisao = "descartar" if replica["proposta"] == "descartar" else "adiar" if riscos else "adaptar"
        gates = regressao() if decisao == "adaptar" else None
        codigo = None
        if gates:
            from packages.evolution.engenharia import comparar_codigo
            codigo = comparar_codigo(proposta["limiar"])
            _exigir(codigo["antes"] == replica["antes"] and codigo["depois"] == replica["depois"])
        parecer = dict(estudo=dict(ref), incidente=dict(i), prova=prova, autor=p["autor"], auditor=auditor,
                       licenca_conferida=licenca, termos_conferidos=termos,
                       hipotese="Reduzir omissões sem ampliar permissões ou custo.",
                       alteracao=proposta, resultado=replica, regressao=gates, riscos=riscos, decisao=decisao,
                       destino="revisao-humana-de-engenharia", reverter={"limiar": 18},
                       codigo=codigo, integrar=False, distribuir=False)
        with self._db() as (db, agora):
            chave = _hash(parecer)
            anterior = db.execute("SELECT conteudo FROM pareceres WHERE resumo=?", (chave,)).fetchone()
            if anterior:
                return json.loads(anterior[0])
            numero = db.execute("SELECT count(*)+1 FROM pareceres WHERE estudo=?", (ref["id"],)).fetchone()[0]
            parecer.update(versao=numero, instante=agora, resumo=chave)
            db.execute("INSERT INTO pareceres VALUES(?,?,?,?)", (ref["id"], numero, chave, _json(parecer)))
            return parecer

    def decidir(self, estudo, resumo, responsavel, decisao):
        """Registra uma orientação humana, sem delegar autorização de integração ou de distribuição."""
        _codigo(responsavel)
        _exigir(decisao in ("adotar", "adaptar", "integrar", "adiar", "descartar"))
        with self._db() as (db, agora):
            r = db.execute("SELECT * FROM pareceres WHERE estudo=? ORDER BY versao DESC LIMIT 1",
                           (estudo,)).fetchone()
            _exigir(r and r["resumo"] == resumo)
            p = json.loads(r["conteudo"])
            _exigir(p["resumo"] == _hash({k: v for k, v in p.items()
                                         if k not in ("resumo", "versao", "instante")}) == resumo)
            _exigir(responsavel not in (p["autor"], p["auditor"], p["incidente"]["autor"],
                                         p["estudo"]["responsavel"]))
            if decisao not in ("adiar", "descartar"):
                _exigir(p["decisao"] == "adaptar" and not p["riscos"] and p["regressao"])
                ref = db.execute("SELECT digest, revisoes FROM referencias WHERE nome=?",
                                 (p["estudo"]["nome"],)).fetchone()
                _exigir(ref and ref["digest"] == p["estudo"]["digest"]
                        and p["estudo"]["revisao"] in json.loads(ref["revisoes"]))
            _exigir(not db.execute("SELECT 1 FROM decisoes WHERE resumo=?", (resumo,)).fetchone())
            db.execute("INSERT INTO decisoes VALUES(?,?,?,?)", (resumo, responsavel, agora, decisao))

    def decisoes(self, estudo):
        with self._db() as (db, _):
            return [dict(r) for r in db.execute("""SELECT d.*,p.versao FROM decisoes d
                       JOIN pareceres p USING(resumo) WHERE p.estudo=? ORDER BY p.versao""", (estudo,))]

    def fila(self, estudo):
        with self._db() as (db, _):
            return [json.loads(r[0]) for r in db.execute(
                "SELECT conteudo FROM pareceres WHERE estudo=? ORDER BY versao", (estudo,))]
