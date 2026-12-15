"""Autoridade SQLite de cota e disjuntor. Só relógio e recursos sintéticos."""

from contextlib import closing, contextmanager
from hashlib import sha256
from pathlib import Path
import re
import sqlite3


def _identidade(*partes):
    if any(type(p) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.:_-]{0,191}", p) for p in partes):
        raise ValueError("identificador sintético inválido")
    return sha256("\0".join(partes).encode("ascii")).hexdigest()


def _numero(n, minimo=0):
    if type(n) is not int or not minimo <= n < 2**62:
        raise ValueError("instante ou quantidade inválidos")
    return n


class Cotas:
    """Um arquivo por organização, projeto e recurso, compartilhado entre missões."""

    def __init__(self, pasta: Path, escopo: tuple[str, str], recurso: str, *,
                 limite: int, janela: int, concorrencia: int = 1, leitura=False):
        if not isinstance(escopo, tuple) or len(escopo) != 2:
            raise ValueError("escopo inválido")
        self._id = _identidade(*escopo, recurso)
        self.limite = _numero(limite, 1)
        self.janela = _numero(janela, 1)
        self.concorrencia = _numero(concorrencia, 1)
        self.banco = Path(pasta) / f"cotas-{self._id}.sqlite"
        self._leitura = leitura
        if leitura:
            if self.banco.is_symlink() or self.banco.stat().st_nlink != 1:
                raise PermissionError("Arquivo de cota inválido.")
            return
        self.banco.parent.mkdir(parents=True, exist_ok=True)
        with self._transacao(iniciar=True):
            pass

    @contextmanager
    def _transacao(self, agora=None, *, iniciar=False):
        if self._leitura and (agora is not None or iniciar):
            raise PermissionError("Consulta de cota sem permissão de escrita.")
        origem = self.banco.resolve().as_uri() + "?mode=ro" if self._leitura else self.banco
        with closing(sqlite3.connect(origem, uri=self._leitura, timeout=10)) as db, db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA synchronous = FULL")
            db.execute("BEGIN" if self._leitura else "BEGIN IMMEDIATE")
            contrato = (self._id, self.limite, self.janela, self.concorrencia)
            if iniciar and not db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
                db.execute("""CREATE TABLE regra (
                    id INTEGER PRIMARY KEY CHECK(id = 1), escopo TEXT, limite INTEGER, janela INTEGER,
                    concorrencia INTEGER, relogio INTEGER, falhas INTEGER, motivo TEXT, bloqueio INTEGER)""")
                db.execute("""CREATE TABLE reserva (
                    chave TEXT PRIMARY KEY, inicio INTEGER NOT NULL, unidades INTEGER NOT NULL CHECK(unidades>0),
                    sonda INTEGER NOT NULL CHECK(sonda IN (0,1)), fim INTEGER, desfecho TEXT, retry_at INTEGER,
                    CHECK(desfecho IN ('ok','erro','429','incerta')), CHECK((desfecho IS NULL) = (fim IS NULL)),
                    CHECK(fim >= inicio), CHECK(retry_at IS NULL OR (desfecho IN ('429','incerta') AND retry_at>fim)))""")
                db.execute("INSERT INTO regra VALUES (1, ?, ?, ?, ?, 0, 0, NULL, NULL)", contrato)
            regra = db.execute("""SELECT relogio, falhas, motivo, bloqueio FROM regra
                               WHERE id=1 AND escopo=? AND limite=? AND janela=? AND concorrencia=?""",
                               contrato).fetchone()
            if not regra:
                raise ValueError("escopo ou política de cota divergente")
            if agora is not None:
                if agora < regra[0]:
                    raise ValueError("relógio regressivo")
                db.execute("UPDATE regra SET relogio = ?", (agora,))
            yield db, regra[1:]

    def _situacao(self, db, estado, agora):
        falhas, motivo, ate = estado
        # Uma saída sem recibo mantém orçamento e vaga mesmo fora da janela.
        ativos = db.execute("""SELECT inicio, unidades, desfecho FROM reserva
                            WHERE desfecho IS NULL OR inicio > ? ORDER BY inicio""",
                            (agora - self.janela,)).fetchall()
        gasto = sum(n for _, n, _ in ativos)
        pendentes = sum(fim is None for _, _, fim in ativos)
        circuito = "fechado"
        if ate is not None:
            circuito = "aberto" if agora < ate else "meio_aberto"
        if db.execute("SELECT 1 FROM reserva WHERE desfecho='429' AND retry_at IS NULL LIMIT 1").fetchone():
            circuito = motivo = "revisao"
        return dict(limite=self.limite, janela=self.janela, concorrencia=self.concorrencia,
                    gasto=gasto, saldo=self.limite - gasto, pendentes=pendentes,
                    circuito=circuito, bloqueio=ate, motivo=motivo, falhas=falhas), ativos

    def resumo(self, agora: int) -> dict:
        with self._transacao(_numero(agora)) as (db, estado):
            return self._situacao(db, estado, agora)[0]

    def consultar(self, chave: str) -> dict | None:
        return self.consultar_lote([chave]).get(chave)

    def consultar_lote(self, chaves, *, anexo=None):
        """Consulta exata das referências autorizadas em uma única visão da cota."""
        if anexo is not None:
            return self._reservas(anexo, chaves, anexa=True)
        with self._transacao() as (db, _):
            return self._reservas(db, chaves)

    def _reservas(self, db, chaves, *, anexa=False):
        esquema = "cota_wolf" if anexa else "main"
        consulta = f"SELECT inicio, unidades, sonda, fim, desfecho, retry_at FROM {esquema}.reserva WHERE chave=?"
        resultado = {}
        cursor = db.cursor()
        cursor.row_factory = sqlite3.Row
        for chave in chaves:
            linha = cursor.execute(consulta, (_identidade(self._id, chave),)).fetchone()
            if linha:
                resultado[chave] = dict(linha)
        return resultado

    def reservar(self, chave: str, agora: int, unidades: int = 1) -> dict:
        def negar(motivo, proximo=None):
            return dict(permitida=False, motivo=motivo, proximo=proximo)

        ref = _identidade(self._id, chave)
        _numero(unidades, 1)
        with self._transacao(_numero(agora)) as (db, estado):
            if db.execute("SELECT 1 FROM reserva WHERE chave=?", (ref,)).fetchone():
                return negar("repetida")
            s, ativos = self._situacao(db, estado, agora)
            if s["circuito"] == "revisao":
                return negar("revisao")
            aberto = s["circuito"] == "aberto"
            sonda = s["circuito"] == "meio_aberto"
            if s["pendentes"] >= (1 if aberto or sonda else self.concorrencia):
                return negar("concorrencia")
            if s["saldo"] < unidades:
                saldo = s["saldo"]
                for inicio, n, fim in ativos:
                    if fim is not None:
                        saldo += n
                        if saldo >= unidades:
                            return negar("saldo", max(inicio + self.janela, s["bloqueio"] or 0))
                return negar("saldo")
            if aberto:
                return negar(s["motivo"], s["bloqueio"])
            db.execute("INSERT INTO reserva VALUES (?, ?, ?, ?, NULL, NULL, NULL)",
                       (ref, agora, unidades, sonda))
            return dict(permitida=True, motivo="reservada", proximo=None)

    def confirmar(self, chave: str, agora: int, desfecho: str, retry_at: int | None = None):
        self._confirmar(chave, agora, desfecho, retry_at, agora)

    def concluir_reconciliacao(self, chave: str, agora: int, decisao: int, ate: int):
        """Aplica uma decisão já gravada na missão sem recuar o relógio da cota."""
        if _numero(decisao) > _numero(agora) or _numero(ate) < decisao + 3:
            raise ValueError("Prazo de reconciliação inválido.")
        self._confirmar(chave, agora, "incerta", ate, decisao)

    def _confirmar(self, chave, agora, desfecho, retry_at, fim):
        ref = _identidade(self._id, chave)
        if (desfecho not in ("ok", "erro", "429", "incerta")
                or (desfecho not in ("429", "incerta") and retry_at is not None)
                or (desfecho == "incerta" and retry_at is None)):
            raise ValueError("desfecho inválido")
        if retry_at is not None:
            _numero(retry_at)
        with self._transacao(_numero(agora)) as (db, estado):
            self._aplicar(db, estado, ref, agora, desfecho, retry_at, fim)

    def anexar(self, db):
        if self._leitura or db.in_transaction or self.banco.is_symlink() or self.banco.stat().st_nlink != 1:
            raise PermissionError("Controle de cota indisponível.")
        db.execute("ATTACH DATABASE ? AS cota_wolf", (str(self.banco),))
        db.execute("PRAGMA cota_wolf.synchronous=FULL")
        if db.execute("PRAGMA cota_wolf.journal_mode").fetchone() != ("delete",):
            raise ValueError("Modo de gravação de cota incompatível.")

    def confirmar_recibo(self, db, chave, agora, inicio, prazo):
        """Completa a reserva no commit da recuperação, mantendo o relógio atual da autoridade."""
        if self._leitura or not db.in_transaction or _numero(agora) < _numero(inicio):
            raise PermissionError("Recuperação fora de transação.")
        if prazo is not None:
            _numero(prazo)
        contrato = (self._id, self.limite, self.janela, self.concorrencia, agora)
        regra = db.execute("""SELECT falhas, motivo, bloqueio FROM cota_wolf.regra
                              WHERE id=1 AND escopo=? AND limite=? AND janela=? AND concorrencia=?
                              AND relogio<=?""", contrato).fetchone()
        if not regra:
            raise ValueError("Cota ou relógio divergente.")
        db.execute("UPDATE cota_wolf.regra SET relogio=? WHERE id=1", (agora,))
        self._aplicar(db, regra, _identidade(self._id, chave), agora,
                      "429" if prazo is not None else "ok", prazo, inicio, anexa=True)

    def _aplicar(self, db, estado, ref, agora, desfecho, retry_at, fim, *, anexa=False):
        esquema = "cota_wolf" if anexa else "main"
        linha = db.execute(f"SELECT sonda, desfecho, retry_at, inicio FROM {esquema}.reserva WHERE chave=?",
                           (ref,)).fetchone()
        if linha is None:
            raise ValueError("reserva inexistente neste escopo")
        sonda, anterior, prazo, inicio = linha
        if anexa and (inicio != fim or anterior is not None or prazo is not None):
            raise ValueError("A reserva desta leitura mudou.")
        if fim < inicio:
            raise ValueError("Decisão anterior à reserva.")
        if anterior is not None:
            if (anterior, prazo) == (desfecho, retry_at):
                return
            # Uma revisão só pode completar o prazo de um 429 ainda indeterminado.
            if not (anterior == desfecho == "429" and prazo is None):
                raise ValueError("confirmação divergente")
        if retry_at is not None and retry_at <= fim:
            raise ValueError("prazo de 429 deve ser futuro")
        falhas, motivo, ate = estado
        if desfecho == "ok":
            # Uma resposta anterior à abertura não vale como sonda de recuperação.
            if sonda or ate is None:
                falhas, motivo, ate = 0, None, None
        elif desfecho == "erro":
            falhas += 1
            if (sonda or falhas >= 2) and agora + self.janela > (ate or 0):
                motivo, ate = "circuito", agora + self.janela
        elif retry_at is not None and retry_at > (ate or 0):
            motivo, ate = desfecho, retry_at
        db.execute(f"UPDATE {esquema}.reserva SET fim=COALESCE(fim, ?), desfecho=?, retry_at=? WHERE chave=?",
                   (fim, desfecho, retry_at, ref))
        db.execute(f"UPDATE {esquema}.regra SET falhas=?, motivo=?, bloqueio=?", (falhas, motivo, ate))
