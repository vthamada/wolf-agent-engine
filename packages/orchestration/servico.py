"""Trabalhador independente e optativo. Executa somente tarefas locais da fila autorizada."""
import argparse
from contextlib import closing
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
import time

from packages.evolution import evolution
from packages.enterprise import operacao
from packages.enterprise.operacao import Operacao, _SERVICO, _codigo, _exigir, _numero

_PRAZO = 20
_AVISOS = {"incerta": "conciliar", "aprovacao": "aprovar", "concluida": "conclusao",
           "bloqueada": "falha", "espera": "falha", "pausada": "pausa",
           "cancelada": "cancelamento", "rejeitada": "rejeicao"}


def _referencia(db, seq):
    # O evento inclui a origem aleatória da autorização. Um número de sequência
    # sozinho pode apontar para outra missão em outra instalação.
    r = db.execute("""SELECT m.evento,r.etapa,r.agente,r.modelo FROM recibos r
                    JOIN missoes m ON m.id=r.missao JOIN automacoes a ON a.chave=m.agenda
                    WHERE r.seq=? AND r.provedor='local' AND r.modalidade='local'""", (seq,)).fetchone()
    _exigir(r is not None)
    return sha256(json.dumps([seq, *r], separators=(",", ":")).encode()).hexdigest()


def _vigente(db, agora, m, r, versao):
    return (m["estado"] == "incerta" and m["versao"] == versao and m["validade"] > agora
            and r["estado"] == "incerta" and r["missao"] == m["id"]
            and any(a["chave"] == m["agenda"] for a in _ativo(db, agora, False))
            and not db.execute("SELECT 1 FROM eventos WHERE missao=? AND estado='cancelando'",
                               (m["id"],)).fetchone())


def _ativo(db, agora, automatica):
    return db.execute("""SELECT a.*, b.tipo,b.prioridade,b.origem FROM agenda a JOIN automacoes b
        USING(chave) WHERE a.ativa=1 AND a.fim>? AND (?=0 OR b.automatica=1)
        ORDER BY b.prioridade DESC,a.inicio""", (agora, automatica)).fetchall()


def _sinal(t, agendas):
    """Vincula a espera a uma posse e ao conjunto de autorizações observado."""
    dados = (t["dono"], t["ultimo"], sorted(a["origem"] for a in agendas))
    return sha256(json.dumps(dados, separators=(",", ":")).encode("ascii")).hexdigest()


def _monitorar(raiz, ocorrencia):
    """O marcador pertence à mesma transação do monitoramento, inclusive em uma reversão."""
    if not (raiz / "evolution.sqlite").is_file():
        return "sem_regra"
    chaves = evolution._chaves(evolution.ESCOPO)
    with evolution._abrir(raiz) as db:
        db.execute("CREATE TABLE IF NOT EXISTS agendadas(id TEXT PRIMARY KEY, resultado TEXT) STRICT")
        feita = db.execute("SELECT resultado FROM agendadas WHERE id=?", (ocorrencia,)).fetchone()
        if feita:
            return feita[0]
        e, niveis, versao, _ = evolution._ler(db, chaves)
        resultado = "sem_permissao"
        if ("monitorar" in evolution._acoes(e, min(niveis.values()), False)
                and (not e["correcoes"] or e.get("expira", 0) > int(time.time()))):
            evolution._validar(e["proposta"], chaves["agente"])
            resultado, autor = evolution._alterar(dict(acao="monitorar", versao=versao),
                                                  e, niveis, False, chaves["agente"])
            evolution._salvar(db, chaves, e, resultado, autor, niveis)
        db.execute("INSERT INTO agendadas VALUES(?,?)", (ocorrencia, resultado))
        return resultado


class Servico:
    """O controlador recebe o diretório do catálogo, nunca uma pasta enviada por um modelo."""

    def __init__(self, pasta, *, relogio=time.time, fonte_local=None):
        self.pasta = Path(pasta).absolute()
        self.relogio = relogio
        # Adaptador de laboratório definido pelo controlador, nunca por um pedido.
        self.fonte_local = fonte_local

    def _fila(self):
        return Operacao(self.pasta, relogio=self.relogio)

    def _configurado(self):
        if not self.pasta.exists():
            return False
        arquivo = self._fila().arquivo
        if not arquivo.is_file():
            return False
        for sufixo in ("", "-wal", "-shm", "-journal"):
            p = arquivo.with_name(arquivo.name + sufixo)
            operacao._arquivo_local(p)
        with closing(sqlite3.connect(arquivo.as_uri() + "?mode=ro", uri=True)) as db:
            return bool(db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='automacoes'").fetchone())

    def autorizar(self, nome, responsavel, grupo, tipo, inicio, fim, intervalo, limite,
                  *, confirmar=False, automatica=False, prioridade=5):
        _exigir(confirmar is True and type(automatica) is bool)
        _exigir(tipo in ("horario", "evento", "avaliacao") and grupo in operacao._GRUPOS)
        _exigir(tipo != "avaliacao" or grupo == "alpha")
        _exigir(_numero(limite, 1, 100) and _numero(intervalo, 60, 31*86400)
                and _numero(prioridade, 1, 9))
        _exigir(isinstance(inicio, datetime) and inicio.utcoffset() is not None
                and isinstance(fim, datetime) and fim.utcoffset() is not None)
        chave = _codigo(nome)
        a, b = int(inicio.timestamp()), int(fim.timestamp())
        _exigir(0 <= a < b <= a + 366*86400)
        with self._fila()._abrir() as (db, agora):
            _exigir(b > agora)
            if not db.execute("SELECT 1 FROM sqlite_schema WHERE name='automacoes'").fetchone():
                for sql in _SERVICO:
                    db.execute(sql)
                db.execute("INSERT INTO trabalhador VALUES(1,NULL,NULL,0)")
            _exigir(db.execute("SELECT count(*) FROM agenda WHERE ativa=1 AND fim>?", (agora,)).fetchone()[0] < 32)
            db.execute("INSERT INTO agenda VALUES(?,?,?,?,?,?,1)", (chave, grupo, a, intervalo, b, limite))
            db.execute("INSERT INTO automacoes VALUES(?,?,?,?,?,?,?,NULL,?)",
                       (chave, tipo, _codigo(responsavel), agora, inicio.strftime("%z"),
                        prioridade, automatica, secrets.token_hex(16)))

    def revogar(self, nome):
        _exigir(self._configurado())
        chave = _codigo(nome)
        op = self._fila()
        with op._abrir() as (db, agora):
            _exigir(db.execute("UPDATE automacoes SET revogada=? WHERE chave=? AND revogada IS NULL",
                               (agora, chave)).rowcount)
            db.execute("UPDATE agenda SET ativa=0 WHERE chave=?", (chave,))
            for m in db.execute("SELECT * FROM missoes WHERE agenda=?", (chave,)).fetchall():
                if "cancelar" in operacao._ACOES.get(m["estado"], ()):
                    op._cancelar(db, agora, m)

    def evento(self, nome, identificador):
        _exigir(self._configurado())
        op = self._fila()
        with op._abrir() as (db, agora):
            a = next((x for x in _ativo(db, agora, False) if x["chave"] == _codigo(nome)), None)
            _exigir(a and a["tipo"] == "evento" and a["inicio"] <= agora)
            return self._ocorrer(op, db, agora, a, _codigo(identificador))

    def _ocorrer(self, op, db, agora, a, slot):
        chave = a["chave"]
        ocorrencia = sha256(f'{a["origem"]}/{slot}'.encode()).hexdigest()
        if a["tipo"] == "avaliacao":
            if db.execute("SELECT 1 FROM avaliacoes WHERE ocorrencia=?", (ocorrencia,)).fetchone():
                return False
            total, ultima = db.execute("SELECT count(*),max(instante) FROM avaliacoes WHERE chave=?",
                                       (chave,)).fetchone()
            if total >= a["limite"] or (ultima is not None and ultima + a["intervalo"] > agora):
                return False
            resultado = _monitorar(self.pasta, ocorrencia)
            db.execute("INSERT INTO avaliacoes VALUES(?,?,?,?)", (ocorrencia, chave, agora, resultado))
            return True
        if db.execute("SELECT 1 FROM missoes WHERE evento=?", (ocorrencia,)).fetchone():
            return False
        if db.execute("SELECT count(*) FROM missoes WHERE agenda=?", (chave,)).fetchone()[0] >= a["limite"]:
            _exigir(a["tipo"] != "evento")
            return False
        op._criar(db, agora, ocorrencia, a["grupo"], a["prioridade"], False, a["fim"], chave)
        return True

    def painel(self, *, depois=0):
        _exigir(_numero(depois, 0))
        # O journal pode desaparecer durante um commit. A recuperação do SQLite
        # também pode retornar BUSY imediatamente ao configurar a conexão.
        # Reabrir somente o painel, sem repetir comandos ou despachos.
        for tentativa in range(3):
            try:
                return self._painel(depois)
            except (PermissionError, ValueError, sqlite3.OperationalError) as erro:
                if tentativa == 2:
                    raise
                if isinstance(erro, sqlite3.OperationalError):
                    codigo = getattr(erro, "sqlite_errorcode", 0)
                    if (codigo & 0xff) != sqlite3.SQLITE_BUSY:
                        raise
                time.sleep(.05)

    def _painel(self, depois):
        if not self._configurado():
            return dict(saude="desativado", ultimo=None, agendas=0, alertas=[], avaliacoes=0)
        with self._fila()._abrir() as (db, agora):
            t = db.execute("SELECT * FROM trabalhador").fetchone()
            saude = "parado"
            if t["dono"]:
                saude = "ativo" if t["ultimo"] + _PRAZO > agora else "sem_sinal"
            alertas = [dict(r) for r in db.execute("""SELECT e.* FROM eventos e JOIN missoes m ON e.missao=m.id
                JOIN automacoes a ON a.chave=m.agenda WHERE e.seq>? AND (e.estado IN
                ('incerta','aprovacao','concluida','bloqueada','espera','pausada','cancelada','rejeitada')
                OR e.motivo LIKE 'Falha%' OR e.motivo LIKE 'Sem provedor%'
                OR e.motivo LIKE 'Limite de turnos%' OR e.motivo LIKE 'Recibo recuperado%'
                OR e.motivo LIKE 'Especialista ocupado%') ORDER BY e.seq LIMIT 100""", (depois,))]
            pendencias = dict(reservada=0, enviada=0, incerta=0)
            for estado, n in db.execute("""SELECT r.estado,count(*) FROM recibos r
                    JOIN missoes m ON m.id=r.missao JOIN automacoes a ON a.chave=m.agenda
                    WHERE r.estado IN ('reservada','enviada','incerta') GROUP BY r.estado"""):
                pendencias[estado] = n
            idade = agora - t["ultimo"] if t["dono"] else None
            return dict(saude=saude, ultimo=t["ultimo"], agendas=len(_ativo(db, agora, False)), alertas=alertas,
                        idade_sinal_s=idade, validade_sinal_s=max(0, _PRAZO-idade) if idade is not None else None,
                        pendencias=pendencias, parada_solicitada=bool(t["parado"]),
                        avaliacoes=db.execute("SELECT count(*) FROM avaliacoes").fetchone()[0])

    def avisos(self, *, depois=0, ciclos=1):
        """Notifica por saída local. O consumidor salva o cursor após tratar o evento."""
        _exigir(_numero(ciclos, 1, 86400) and _numero(depois, 0))
        anterior = None
        for n in range(ciclos):
            if n:
                time.sleep(1)
            painel = self.painel(depois=depois)
            if painel["saude"] != anterior:
                anterior = painel["saude"]
                yield dict(tipo="saude", estado=anterior, ultimo=painel["ultimo"])
            for r in painel["alertas"]:
                depois = r["seq"]
                tipo = _AVISOS.get(r["estado"], "recuperacao" if r["motivo"] == "Recibo recuperado." else "falha")
                yield dict(tipo=tipo, seq=depois, missao=r["missao"], instante=r["instante"])

    def recuperar(self, missao, versao):
        """Consulta um recibo em fonte local independente, sem repetir a operação."""
        _exigir(self.fonte_local is not None and _numero(missao) and _numero(versao) and self._configurado())
        op = self._fila()
        with op._abrir() as (db, agora):
            m = db.execute("SELECT * FROM missoes WHERE id=?", (missao,)).fetchone()
            r = db.execute("SELECT * FROM recibos WHERE missao=? AND estado='incerta'", (missao,)).fetchone()
            _exigir(m and r and _vigente(db, agora, m, r, versao))
            ref = _referencia(db, r["seq"])
        # Nenhuma transação aberta durante a consulta. Se a fonte não confirmar,
        # o pedido permanece incerto e continua contando no limite.
        resposta = self.fonte_local.consultar(ref)
        if resposta is None:
            return False
        # Só um recibo explícito de falha autoriza o caminho de redistribuição.
        # Ausência de resposta e valor nulo continuam inconclusivos.
        _exigir(type(resposta) is dict and resposta.get("referencia") == ref)
        falha = resposta.keys() == {"referencia", "falha"} and resposta["falha"] is True
        _exigir(falha or (resposta.keys() == {"referencia", "valor"}
                           and _numero(resposta["valor"], 0, 10**6)))

        def validar(db, agora, atual, recibo):
            return (atual["id"] == missao and _vigente(db, agora, atual, recibo, versao)
                    and _referencia(db, recibo["seq"]) == ref)

        op._confirmar(r["seq"], resposta.get("valor"), validar_recibo=validar,
                      falha_confirmada=falha)
        return True

    def parar(self):
        _exigir(self._configurado())
        with self._fila()._abrir() as (db, _):
            db.execute("UPDATE trabalhador SET dono=NULL, parado=1")

    def _ciclo(self, op, dono, automaticas):
        with op._abrir() as (db, agora):
            _exigir(db.execute("UPDATE trabalhador SET ultimo=? WHERE dono=? AND parado=0 AND ultimo>?",
                               (agora, dono, agora-_PRAZO)).rowcount == 1)
            agendas = _ativo(db, agora, automaticas)
            if not agendas:
                return "fim"
            for a in agendas:
                if a["inicio"] <= agora and a["tipo"] != "evento":
                    self._ocorrer(op, db, agora, a, (agora-a["inicio"]) // a["intervalo"])
            opcoes = db.execute("""SELECT m.* FROM missoes m JOIN automacoes b ON b.chave=m.agenda
                JOIN agenda a ON a.chave=b.chave WHERE m.estado='pronta' AND a.ativa=1
                AND (?=0 OR b.automatica=1) ORDER BY m.prioridade DESC,m.id""", (automaticas,)).fetchall()
            for m in opcoes:
                seq, motivo = op._reservar(db, agora, m)
                if seq is not None:
                    if self.fonte_local is not None:
                        referencia = _referencia(db, seq)
                    break
                if m["alerta"] != motivo:
                    op._alterar(db, agora, m["id"], "pronta", motivo)
            else:
                return "ocioso"

        def vigente(db, agora, m):
            return db.execute("""SELECT 1 FROM trabalhador WHERE dono=? AND parado=0 AND ultimo>?""",
                              (dono, agora-_PRAZO)).fetchone() and any(
                a["chave"] == m["agenda"] for a in _ativo(db, agora, automaticas))

        chamada = op._iniciar(seq, validar=vigente)
        if chamada:
            if self.fonte_local is None:
                valor = operacao._simular(*chamada)
            else:
                try:
                    valor = self.fonte_local.executar(referencia, *chamada)
                    _exigir(valor is None or _numero(valor, 0, 10**6))
                except (OSError, ValueError):
                    # Uma interrupção de transporte não é uma falha confirmada.
                    with op._abrir() as (db, agora):
                        db.execute("UPDATE recibos SET prazo=? WHERE seq=? AND estado='enviada'", (agora, seq))
                        op._recuperar(db, agora)
                    return "incerta"
            op._confirmar(seq, valor)
        return "trabalhando"

    def _aguardar_sinal(self, op, sinal):
        # Não segurar a transação durante o sono. Outro executor ou um operador
        # pode renovar o sinal, parar o serviço ou revogar a autorização.
        limite = time.monotonic() + _PRAZO + 1
        while time.monotonic() < limite:
            with op._abrir() as (db, agora):
                t = db.execute("SELECT * FROM trabalhador").fetchone()
                agendas = _ativo(db, agora, True)
                if not agendas or t["parado"] or not t["dono"] or _sinal(t, agendas) != sinal:
                    return False
                if t["ultimo"] + _PRAZO <= agora:
                    return True
            time.sleep(1)
        return False

    def executar(self, *, ciclos=None, automaticas=False, aguardar_sinal=None):
        _exigir(ciclos is None or _numero(ciclos, 1, 10000))
        _exigir(type(automaticas) is bool and self._configurado())
        op, dono = self._fila(), secrets.token_hex(16)
        if aguardar_sinal is not None:
            _exigir(automaticas and type(aguardar_sinal) is str and len(aguardar_sinal) == 64)
            if not self._aguardar_sinal(op, aguardar_sinal):
                return 0
        with op._abrir() as (db, agora):
            agendas = _ativo(db, agora, automaticas)
            if aguardar_sinal is not None:
                t = db.execute("SELECT * FROM trabalhador").fetchone()
                if _sinal(t, agendas) != aguardar_sinal:
                    return 0
            if not agendas:
                return 0
            if not db.execute("""UPDATE trabalhador SET dono=?,ultimo=?,parado=0
                    WHERE (dono IS NULL OR ultimo<=?) AND (parado=0 OR ?=0)""",
                              (dono, agora, agora-_PRAZO, automaticas)).rowcount:
                return 0
        n = 0
        try:
            while ciclos is None or n < ciclos:
                try:
                    status = self._ciclo(op, dono, automaticas)
                except ValueError:
                    with op._abrir() as (db, _):
                        if not db.execute("SELECT 1 FROM trabalhador WHERE dono=?", (dono,)).fetchone():
                            break
                    raise
                if status == "fim":
                    break
                n += 1
                if status == "ocioso" and (ciclos is None or n < ciclos):
                    time.sleep(2)
        finally:
            with op._abrir() as (db, _):
                db.execute("UPDATE trabalhador SET dono=NULL WHERE dono=?", (dono,))
        return n

def iniciar_automatico(pasta):
    """O Estúdio não inicia nem cria serviço sem autorização explícita e vigente."""
    servico = Servico(pasta)
    if not servico._configurado():
        return None
    with servico._fila()._abrir() as (db, agora):
        t = db.execute("SELECT * FROM trabalhador").fetchone()
        agendas = _ativo(db, agora, True)
        if t["parado"] or not agendas:
            return None
        espera = []
        if t["dono"] and t["ultimo"] + _PRAZO > agora:
            espera = ["--aguardar-sinal", _sinal(t, agendas)]
    raiz = Path(__file__).resolve().parents[2]
    entrada = [str(raiz), "servico"] if raiz.is_file() else [str(raiz / "wolf_servico.py")]
    return subprocess.Popen([sys.executable, "-I", "-B", "-S", *entrada, "--pasta", str(servico.pasta),
                             "executar", "--automaticas", *espera], stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--pasta", type=Path, required=True, help="Diretório local do catálogo do Estúdio")
    sub = cli.add_subparsers(dest="acao", required=True)
    ag = sub.add_parser("autorizar")
    ag.add_argument("nome")
    ag.add_argument("--responsavel", required=True, help="Identificador interno impessoal")
    ag.add_argument("--grupo", choices=operacao._GRUPOS, default="alpha")
    ag.add_argument("--tipo", choices=["horario","evento","avaliacao"], required=True)
    ag.add_argument("--inicio", type=datetime.fromisoformat, required=True)
    ag.add_argument("--fim", type=datetime.fromisoformat, required=True)
    ag.add_argument("--intervalo", type=int, default=3600)
    ag.add_argument("--prioridade", type=int, default=5)
    ag.add_argument("--limite", type=int, required=True)
    ag.add_argument("--automatico", dest="automatica", action="store_true")
    ag.add_argument("--confirmar", required=True, action="store_true")
    ev = sub.add_parser("evento")
    ev.add_argument("nome")
    ev.add_argument("identificador")
    sub.add_parser("revogar").add_argument("nome")
    sub.add_parser("parar")
    sub.add_parser("painel").add_argument("--depois", type=int, default=0)
    avisos = sub.add_parser("avisos", help="Emitir mudanças de saúde e alertas locais em JSON por linha")
    avisos.add_argument("--depois", type=int, default=0)
    avisos.add_argument("--ciclos", type=int, default=1)
    sub.add_parser("perfis-locais").add_argument("--confirmar", required=True, action="store_true")
    rodar = sub.add_parser("executar")
    rodar.add_argument("--ciclos", type=int)
    rodar.add_argument("--automaticas", action="store_true")
    rodar.add_argument("--aguardar-sinal", help=argparse.SUPPRESS)
    op = sub.add_parser("missao")
    op.add_argument("decisao", choices=["pausar","retomar","cancelar","aprovar","rejeitar","conciliar"])
    op.add_argument("id", type=int)
    op.add_argument("versao", type=int)
    sub.add_parser("fila")
    diagnostico = sub.add_parser("continuidade", help="Comparar recibos do Desktop e inicialização do Windows")
    escolha = diagnostico.add_mutually_exclusive_group(required=True)
    escolha.add_argument("--marcar", action="store_true", help="Gravar um novo marco protegido de sete dias")
    escolha.add_argument("--conferir", metavar="MARCO", help="Consultar o marco sem enviar tarefas")
    args = vars(cli.parse_args())
    acao = args.pop("acao")
    svc = Servico(args.pop("pasta"))
    try:
        if acao == "continuidade":
            from packages.memory.continuidade_desktop import diagnosticar
            resultado = diagnosticar(svc.pasta, args["conferir"])
            print(json.dumps(dict(ok=True, resultado=resultado)))
            return
        if acao == "avisos":
            for aviso in svc.avisos(**args):
                print(json.dumps(aviso, ensure_ascii=True), flush=True)
            return
        if acao == "perfis-locais":
            fila = svc._fila()
            with fila._abrir() as (db, _):
                db.execute("UPDATE perfis SET principal='local',alternativa=NULL")
            res = dict(perfis="local")
        elif acao in ("fila", "missao"):
            _exigir(svc._configurado())
            d = dict(acao="estado") if acao == "fila" else dict(acao=args.pop("decisao"), **args)
            r = svc._fila().executar(d)
            res = dict(uso=r["uso"], missoes=[{k:m[k] for k in ("id","versao","estado","tentativas","resultado")}
                                               for m in r["missoes"]])
        else:
            res = getattr(svc, acao)(**args)
        print(json.dumps(dict(ok=True, resultado=res), ensure_ascii=True))
    except KeyboardInterrupt:
        return
    except (OSError, ValueError, OverflowError, sqlite3.Error):
        cli.exit(1, "Operação indisponível. Confira autorização, escopo, datas e versão.\n")
