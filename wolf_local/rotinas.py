"""Rotinas de leitura do Desktop. Sugestões locais optativas, sem ferramentas do chat."""
from contextlib import closing, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
from uuid import UUID

from . import config_modelos, modelos_http, navegador049, protecao_local, revisao049
from .copia import _local


class Recusa(ValueError):
    """Apenas mensagens fixas para o painel."""


def _exigir(condicao, mensagem="Confira os campos e a autorização da rotina."):
    if not condicao:
        raise Recusa(mensagem)


def _texto(valor, teto, minimo=1):
    _exigir(type(valor) is str and minimo <= len(valor) <= teto and valor.isprintable()
            and valor == valor.strip())
    return valor


def _ia(d):
    _exigir(type(d) is dict and d.keys() == {"provedor", "modelo", "confirmar", "objetivo"})
    _exigir(d["confirmar"] is True and d["provedor"] in config_modelos.LOCAIS)
    _exigir(modelos_http.id_valido(d["modelo"]) and modelos_http._nome_local(d["modelo"]),
            "Use o identificador de um modelo instalado localmente.")
    _texto(d["objetivo"], 240)
    cfg = config_modelos.configuracao(d["provedor"])
    _exigir(not cfg["modelos"] or d["modelo"] in cfg["modelos"], "Modelo fora da configuração local.")
    return cfg["revisao"]


class _Cancelamento:
    def __init__(self, continuar):
        self.continuar = continuar
        self.fim = time.monotonic() + 180

    def is_set(self):
        try:
            return time.monotonic() >= self.fim or not self.continuar()
        except Exception:
            return True


def _sugestao(r, continuar):
    ia = r["ia"]
    _exigir(ia["provedor"] in config_modelos.LOCAIS)
    _exigir(continuar())
    cfg = config_modelos.configuracao(ia["provedor"], revisao=r["conexao"])
    cfg["max_saida"] = min(384, cfg["max_saida"])
    # Não encaminhar a URL, texto da página, termo, referência Git, nome ou histórico.
    contexto = dict(destinos=[], objetivo=ia["objetivo"], atividade=r["tipo"],
                    evento=r["ultimo"].split(" HEAD ")[0])
    prompt = ("Sugira em português um próximo passo curto para a pessoa, com base no objetivo e no evento. "
              "Não invente detalhes, não execute ações e não delegue. Responda com proximo igual a 0.\n"
              + json.dumps(contexto, ensure_ascii=False))
    texto, proximo, entrada, saida = modelos_http.responder(
        ia["provedor"], prompt, ia["modelo"], _Cancelamento(continuar), conexao=cfg)
    _exigir(proximo == 0)
    return dict(texto=texto[:1200], entrada=entrada, saida=saida, modelo=ia["modelo"])


def _validar(d):
    _exigir(set(d) - {"ia"} == {"acao", "tipo", "nome", "agente", "id", "alvo", "termo", "intervalo",
                        "limite", "atraso", "confirmar"} and d["confirmar"] is True)
    _texto(d["nome"], 70)
    _texto(d["agente"], 40)
    _texto(d["alvo"], 1024, 0)
    _texto(d["termo"], 80, 0)
    _exigir(d["tipo"] in ("lembrete", "pagina", "git"))
    _exigir(d["tipo"] == "pagina" or not d["termo"])
    _exigir(all(type(d[k]) is int for k in ("intervalo", "limite", "atraso")))
    _exigir(0 <= d["atraso"] <= 10080 and 1 <= d["limite"] <= 100)
    if "ia" in d:
        _exigir(d["limite"] <= 20, "Use até 20 execuções com sugestões locais.")
    _exigir((d["intervalo"] == 0 and d["limite"] == 1) or 5 <= d["intervalo"] <= 10080)
    _exigir(d["id"] == str(UUID(_texto(d["id"], 36, 36), version=4)))
    if d["tipo"] == "lembrete":
        _exigir(not d["alvo"])
    elif d["tipo"] == "pagina":
        try:
            navegador049.validar_url(d["alvo"])
        except (ValueError, OSError):
            raise Recusa("Use uma página HTTPS pública, sem login, parâmetros ou fragmento.") from None
    else:
        try:
            revisao049.validar_pasta(d["alvo"])
        except (ValueError, OSError):
            raise Recusa("Escolha uma pasta local com diretório .git regular.") from None


def _conectar(arquivo):
    for sufixo in ("-journal", "-shm", "-wal"):
        _local(arquivo.with_name(arquivo.name + sufixo))
    db = sqlite3.connect(_local(arquivo), isolation_level=None, timeout=3)
    db.execute("PRAGMA trusted_schema=OFF")
    return db


@contextmanager
def _trava(raiz, *, espera=0):
    # A posse pertence ao processo, inclusive durante uma visita lenta. A queda a libera.
    with closing(_conectar(raiz / "WOLF-rotinas-lock.sqlite")) as db:
        db.execute(f"PRAGMA busy_timeout={espera}")
        try:
            db.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as erro:
            if erro.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                raise
            yield False
        else:
            yield True


def _config(d, agora):
    primeira = agora + d["atraso"] * 60
    fim = primeira + (d["limite"] - 1) * d["intervalo"] * 60 + 86400
    conexao = _ia(d["ia"]) if "ia" in d else None
    return dict(d, conexao=conexao, sugestao=None, analisando=False, estado="ativa", versao=1,
                restantes=d["limite"], proxima=primeira, validade=fim,
                executando=False, ultimo="", marca=None, falhou=False)


def _interrompida(r):
    if r.get("analisando"):
        return r["ultimo"] + " Sugestão incerta. A leitura foi preservada."
    return "Verificação interrompida. Confira antes de continuar."


def _resultado(r, texto):
    if r["tipo"] == "lembrete":
        return None, "Chegou a hora do seu lembrete.", True
    if r["termo"]:
        marca = r["termo"].casefold() in texto.casefold()
        resumo = "Termo encontrado." if marca else "Termo ausente."
    else:
        marca = sha256(texto.encode()).hexdigest()
        natureza = "Revisão do Git" if r["tipo"] == "git" else "Texto da página"
        if r["marca"] is None:
            resumo = "Referência inicial de " + natureza.lower() + "."
        elif marca == r["marca"]:
            resumo = natureza + " sem mudança."
        else:
            resumo = natureza + " mudou."
        if r["tipo"] == "git":
            resumo += " HEAD " + texto[:10]
    return marca, resumo, marca != r["marca"] or r["falhou"]


class Rotinas:
    def __init__(self, *, relogio=time.time):
        self.raiz = _local(Path(os.environ["LOCALAPPDATA"]) / "WOLF" / "Desktop")
        self.arquivo = self.raiz / "rotinas-049.sqlite"
        self.relogio = relogio

    @contextmanager
    def _banco(self):
        with closing(_conectar(self.arquivo)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS rotinas(
                id TEXT PRIMARY KEY, dados BLOB NOT NULL, pendente INTEGER NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS recibos(
                id TEXT NOT NULL, numero INTEGER NOT NULL, quando INTEGER NOT NULL,
                aviso INTEGER NOT NULL, dados BLOB NOT NULL, PRIMARY KEY(id,numero))""")
            yield db

    def _contexto(self, chave):
        return ("WOLF/desktop/049/" + str(self.raiz) + "/" + chave).encode()

    def _selar(self, chave, dados):
        return protecao_local.selar(json.dumps(dados).encode(), self._contexto(chave))

    def _abrir(self, chave, dados):
        return json.loads(protecao_local.abrir(dados, self._contexto(chave)))

    def _salvar(self, db, r):
        aberto = r["estado"] not in ("concluida", "revogada")
        db.execute("""INSERT INTO rotinas VALUES(?,?,?) ON CONFLICT(id) DO UPDATE
                   SET dados=excluded.dados,pendente=excluded.pendente""",
                   (r["id"], self._selar(r["id"], r), aberto))

    def _ler(self, db, chave):
        linha = db.execute("SELECT dados FROM rotinas WHERE id=?", (chave,)).fetchone()
        return self._abrir(chave, linha[0]) if linha else None

    def _abertas(self, db):
        return [self._abrir(k, b) for k, b in db.execute("SELECT id,dados FROM rotinas WHERE pendente=1")]

    def _recibo(self, db, r, agora, aviso):
        numero = r["limite"] - r["restantes"] + 1
        dados = dict(id=r["id"], nome=r["nome"], agente=r["agente"], tipo=r["tipo"],
                     quando=agora, resumo=r["ultimo"], prevista=r["proxima"], numero=numero,
                     duracao_ms=r.get("duracao_ms"), versao=r["versao"], sugestao=r.get("sugestao"))
        db.execute("INSERT INTO recibos VALUES (?,?,?,?,?)",
                   (r["id"], numero, agora, aviso, self._selar(f'{r["id"]}/{numero}', dados)))

    def _encerrar_etapa(self, db, r, agora, aviso, pausar=False):
        self._recibo(db, r, agora, aviso)
        r["restantes"] -= 1
        r["analisando"] = r["executando"] = False
        r["versao"] += 1
        r["proxima"] = agora + r["intervalo"] * 60
        if not r["restantes"] or r["proxima"] >= r["validade"]:
            r["estado"] = "concluida"
        else:
            r["estado"] = "pausada" if pausar else "ativa"
        self._salvar(db, r)

    def _painel(self):
        agora = int(self.relogio())
        vazio = dict(agora=agora, executor=False, rotinas=[], avisos=[])
        if not self.arquivo.exists():
            return vazio
        with _trava(self.raiz) as livre, self._banco() as db:
            if livre:
                self._recuperar(db)
            filas = self._abertas(db)
            filas.extend(self._abrir(k, b) for k, b in db.execute(
                "SELECT id,dados FROM rotinas WHERE pendente=0 ORDER BY rowid DESC LIMIT 30"))
            avisos = [self._abrir(f"{k}/{n}", b) for k, n, b in db.execute(
                "SELECT id,numero,dados FROM recibos WHERE aviso=1 ORDER BY rowid DESC LIMIT 50")]
        return dict(agora=agora, executor=not livre, avisos=avisos,
                    rotinas=[{k: v for k, v in r.items() if k not in ("marca", "acao", "confirmar", "conexao")}
                             for r in filas])

    def _recuperar(self, db):
        for r in self._abertas(db):
            if r["executando"]:
                r.update(estado="incerta", executando=False, versao=r["versao"] + 1,
                         ultimo=_interrompida(r))
                self._salvar(db, r)
            elif r["estado"] != "incerta" and r["validade"] <= self.relogio():
                r.update(estado="concluida", versao=r["versao"] + 1, ultimo="Autorização vencida.")
                self._salvar(db, r)

    def _alterar(self, db, d):
        acao = d["acao"]
        if acao == "criar":
            anterior = self._ler(db, d["id"])
            if anterior:
                _exigir(("ia" in anterior) == ("ia" in d) and all(anterior[k] == v for k, v in d.items()), "Identificador já utilizado.")
                return
            _exigir(len(self._abertas(db)) < 64, "Limite de 64 rotinas pendentes atingido.")
            self._salvar(db, _config(d, int(self.relogio())))
            return
        if acao == "parar":
            _exigir(len(d) == 1)
            alvos = [r for r in self._abertas(db) if r["estado"] == "ativa"]
        else:
            _exigir(set(d) == {"acao", "id", "versao"} and type(d["versao"]) is int)
            r = self._ler(db, _texto(d["id"], 36, 36))
            _exigir(r and r["versao"] == d["versao"], "A rotina mudou. Atualize o painel.")
            alvos = [r]
        for r in alvos:
            if acao in ("pausar", "parar") and r["estado"] == "ativa":
                r["estado"] = "incerta" if r["executando"] else "pausada"
                if r["executando"]:
                    r["ultimo"] = _interrompida(r)
            elif acao == "revogar" and r["estado"] in ("ativa", "incerta", "pausada"):
                r.update(estado="revogada", alvo="", termo="", ultimo="Autorização revogada.")
            elif acao == "retomar" and r["estado"] == "pausada" and self.relogio() < r["validade"]:
                r["estado"] = "ativa"
            elif acao == "conciliar" and r["estado"] == "incerta":
                r["ultimo"] += " Ocorrência encerrada sem nova consulta."
                self._encerrar_etapa(db, r, int(self.relogio()), True, pausar=True)
                continue
            else:
                raise Recusa("Esta ação não está disponível no estado atual.")
            r.update(versao=r["versao"] + 1, executando=False)
            self._salvar(db, r)

    def executar(self, d):
        _exigir(type(d) is dict and type(d.get("acao")) is str)
        if d == {"acao": "painel"}:
            return self._painel()
        if d["acao"] == "criar":
            _validar(d)
            self.raiz.mkdir(parents=True, exist_ok=True)
        elif not self.arquivo.exists():
            _exigir(d in ({"acao": "parar"}, {"acao": "iniciar"}))
            return self._painel()
        if d != {"acao": "iniciar"}:
            with self._banco() as db:
                self._alterar(db, d)
        if d["acao"] in ("criar", "retomar", "iniciar"):
            self.iniciar()
        return self._painel()

    def iniciar(self):
        if not self.arquivo.exists():
            return
        with _trava(self.raiz, espera=250) as livre:
            if not livre:
                return
            with self._banco() as db:
                self._recuperar(db)
                if not any(r["estado"] == "ativa" for r in self._abertas(db)):
                    return
        entrada = Path(__file__).resolve().parents[1]
        if not entrada.is_file():
            entrada /= "estudio.py"
        return subprocess.Popen([sys.executable, "-I", "-B", "-S", str(entrada), "rotinas", "executar"],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def _reservar(self, db):
        agora = int(self.relogio())
        self._recuperar(db)
        ativas = [r for r in self._abertas(db) if r["estado"] == "ativa"]
        if not ativas:
            return None
        r = min(ativas, key=lambda r: r["proxima"])
        if r["proxima"] > agora:
            return {}
        r.update(duracao_ms=None, sugestao=None, analisando=False, executando=True, versao=r["versao"] + 1)
        self._salvar(db, r)
        return r

    def _vigente(self, r):
        with closing(_conectar(self.arquivo)) as db:
            atual = self._ler(db, r["id"])
            return bool(atual and atual["versao"] == r["versao"] and atual["executando"]
                        and atual["estado"] == "ativa" and self.relogio() < atual["validade"])

    def _observar(self, r):
        def continuar():
            return self._vigente(r)
        if not continuar():
            raise InterruptedError()
        if r["tipo"] == "lembrete":
            return ""
        if r["tipo"] == "git":
            return revisao049.observar(r["alvo"], continuar)
        _exigir(r["tipo"] == "pagina")
        return navegador049.observar(r["alvo"], continuar)

    def _processar(self, r):
        inicio = time.monotonic()
        try:
            texto = self._observar(r)
            marca, resumo, aviso = _resultado(r, texto)
            falhou = False
        except InterruptedError:
            return  # a próxima reserva concilia qualquer interrupção ainda sem desfecho
        except (OSError, ValueError):
            marca, resumo = r["marca"], "Leitura indisponível. Confira a fonte e as permissões."
            aviso, falhou = not r["falhou"], True
        with self._banco() as db:
            atual = self._ler(db, r["id"])
            if atual["versao"] != r["versao"] or self.relogio() >= r["validade"]:
                return  # parada ou revogação ganha de um resultado atrasado
            r.update(ultimo=resumo, marca=marca, falhou=falhou,
                     duracao_ms=round((time.monotonic() - inicio) * 1000))
            if not (aviso and not falhou and r.get("ia")):
                self._encerrar_etapa(db, r, int(self.relogio()), aviso)
                return
            # Persiste a leitura antes da única inferência autorizada por ocorrência.
            r.update(analisando=True, sugestao={"incerta": True, "modelo": r["ia"]["modelo"]})
            self._salvar(db, r)
        try:
            sugestao = _sugestao(r, lambda: self._vigente(r))
        except (ValueError, OSError, sqlite3.Error, RuntimeError):
            return  # conciliação conservadora, inclusive se o modelo não chegar a responder
        with self._banco() as db:
            atual = self._ler(db, r["id"])
            if atual["versao"] != r["versao"] or self.relogio() >= r["validade"]:
                return
            r.update(sugestao=sugestao, duracao_ms=round((time.monotonic() - inicio) * 1000))
            self._encerrar_etapa(db, r, int(self.relogio()), True)

    def trabalhar(self):
        if not self.arquivo.exists():
            return
        with _trava(self.raiz, espera=1500) as livre:
            if not livre:
                return
            while True:
                with self._banco() as db:
                    r = self._reservar(db)
                    if r is None:
                        return
                if r:
                    self._processar(r)
                else:
                    time.sleep(2)


def main(args):
    try:
        servico = Rotinas()
        if args == ["executar"]:
            servico.trabalhar()
        elif args == ["iniciar"]:
            servico.iniciar()
        elif args == ["parar"]:
            servico.executar({"acao": "parar"})
        elif args == ["estado"]:
            painel = servico.executar({"acao": "painel"})
            print(json.dumps(dict(executor=painel["executor"], **{
                estado: sum(r["estado"] == estado for r in painel["rotinas"])
                for estado in ("ativa", "pausada", "incerta")})))
        else:
            print("rotinas {iniciar,executar,parar,estado}")
            return 2
        return 0
    except Exception:
        print("Confira a disponibilidade do perfil e o painel de rotinas.")
        return 1
