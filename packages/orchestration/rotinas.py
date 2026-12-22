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

from packages.providers import config_modelos, modelos_http
from packages.browser import navegador049, revisao049, vinculos050
from packages.security import protecao_local
from packages.core.estado import conectar_estado, trava_rotinas
from packages.core.caminhos import caminho_local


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
    _exigir(not ("ia" in d and "vinculo" in d))
    _exigir(set(d) - {"ia", "vinculo", "por_evento"} == {"acao", "tipo", "nome", "agente", "id", "alvo", "termo", "intervalo",
                        "limite", "atraso", "confirmar"} and d["confirmar"] is True)
    _texto(d["nome"], 70)
    _texto(d["agente"], 40)
    _texto(d["alvo"], 1024, 0)
    _texto(d["termo"], 80, 0)
    _exigir(d["tipo"] in ("lembrete", "pagina", "git"))
    _exigir(d["tipo"] == "pagina" or not d["termo"])
    _exigir(all(type(d[k]) is int for k in ("intervalo", "limite", "atraso")))
    _exigir(0 <= d["atraso"] <= 10080 and 1 <= d["limite"] <= 100)
    if "por_evento" in d:
        _exigir(d["por_evento"] is True and d["intervalo"] == d["atraso"] == 0 and d["limite"] == 1)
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
        self.raiz = caminho_local(Path(os.environ["LOCALAPPDATA"]) / "WOLF" / "Desktop")
        self.arquivo = self.raiz / "rotinas-049.sqlite"
        self.relogio = relogio

    @contextmanager
    def _banco(self):
        with closing(conectar_estado(self.arquivo)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS rotinas(
                id TEXT PRIMARY KEY, dados BLOB NOT NULL, pendente INTEGER NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS recibos(
                id TEXT NOT NULL, numero INTEGER NOT NULL, quando INTEGER NOT NULL,
                aviso INTEGER NOT NULL, dados BLOB NOT NULL, PRIMARY KEY(id,numero))""")
            db.execute("""CREATE TABLE IF NOT EXISTS entregas050(
                id TEXT NOT NULL, numero INTEGER NOT NULL, referencia TEXT NOT NULL,
                PRIMARY KEY(id,numero))""")
            db.execute("CREATE INDEX IF NOT EXISTS canal050 ON entregas050(referencia)")
            yield db

    def _contexto(self, chave):
        return ("WOLF/desktop/049/" + str(self.raiz) + "/" + chave).encode()

    def _selar(self, chave, dados):
        return protecao_local.selar(json.dumps(dados).encode(), self._contexto(chave))

    def _abrir(self, chave, dados):
        r = json.loads(protecao_local.abrir(dados, self._contexto(chave)))
        return r

    def _salvar(self, db, r):
        # Uma versão 049 restaurada não deve executar uma rotina com contrato mais novo.
        aberto = 2 if "vinculo" in r or r.get("por_evento") else 1
        if r["estado"] in ("concluida", "revogada"):
            aberto = 0
        db.execute("""INSERT INTO rotinas VALUES(?,?,?) ON CONFLICT(id) DO UPDATE
                   SET dados=excluded.dados,pendente=excluded.pendente""",
                   (r["id"], self._selar(r["id"], r), aberto))

    def _ler(self, db, chave):
        linha = db.execute("SELECT dados FROM rotinas WHERE id=?", (chave,)).fetchone()
        return self._abrir(chave, linha[0]) if linha else None

    def _abertas(self, db):
        return [self._abrir(k, b) for k, b in db.execute("SELECT id,dados FROM rotinas WHERE pendente IN (1,2)")]

    def _ativas(self, db):
        return [r for r in self._abertas(db) if r["estado"] == "ativa"
                and (not r.get("por_evento") or r.get("disparo"))]

    def evento(self, chave, evento):
        # Apenas CLI local. O emissor não escolhe a fonte, o texto ou o destino.
        for valor in (chave, evento):
            _exigir(valor == str(UUID(_texto(valor, 36, 36), version=4)))
        _exigir(self.arquivo.exists())
        marca = sha256(evento.encode()).hexdigest()
        with self._banco() as db:
            r = self._ler(db, chave)
            _exigir(r and r.get("por_evento"))
            novo = not r.get("disparo")
            if novo:
                agora = int(self.relogio())
                _exigir(r["estado"] == "ativa" and agora < r["validade"] and self._permitida(r))
                r.update(disparo=marca, proxima=agora, versao=r["versao"] + 1)
                self._salvar(db, r)
            else:
                _exigir(r["disparo"] == marca)
        # Cobre queda depois do commit do evento e antes de acordar o supervisor.
        if r["estado"] == "ativa":
            self.iniciar()
        return {"aceito": True, "repetido": not novo}

    def _recibo(self, db, r, agora, aviso):
        numero = r["limite"] - r["restantes"] + 1
        situacao = ("conciliada" if r["estado"] == "incerta" else "falha" if r["falhou"]
                    else "aviso" if aviso else "estavel")
        dados = dict(id=r["id"], nome=r["nome"], agente=r["agente"], tipo=r["tipo"],
                     situacao=situacao,
                     quando=agora, resumo=r["ultimo"], prevista=r["proxima"], numero=numero,
                     duracao_ms=r.get("duracao_ms"), versao=r["versao"], sugestao=r.get("sugestao"))
        if "vinculo" in r:
            dados.update(equipe=r["equipe"], referencia=r["vinculo"]["referencia"])
            if aviso and r["estado"] != "incerta" and self._permitida(r):
                db.execute("INSERT INTO entregas050 VALUES(?,?,?)", (r["id"], numero, dados["referencia"]))
        db.execute("INSERT INTO recibos VALUES (?,?,?,?,?)",
                   (r["id"], numero, agora, aviso, self._selar(f'{r["id"]}/{numero}', dados)))

    def _encerrar_etapa(self, db, r, agora, aviso, pausar=False):
        self._recibo(db, r, agora, aviso)
        r["restantes"] -= 1
        r["entre"] = r["analisando"] = r["executando"] = False
        r["versao"] += 1
        r["proxima"] = agora + r["intervalo"] * 60
        if not r["restantes"] or r["proxima"] >= r["validade"]:
            r["estado"] = "concluida"
        else:
            r["estado"] = "pausada" if pausar else "ativa"
        self._salvar(db, r)

    def _historico(self, d):
        """Projeção local dos recibos. Nunca acorda, recupera ou concilia o executor."""
        _exigir(set(d) == {"acao", "id", "versao"} and type(d["versao"]) is int)
        chave = _texto(d["id"], 36, 36)
        _exigir(self.arquivo.is_file())
        with self._banco() as db:
            r = self._ler(db, chave)
            _exigir(r and r["versao"] == d["versao"], "A rotina mudou. Atualize o painel.")
            total = r["limite"] - r["restantes"]
            _exigir(0 <= total <= 100)
            itens = []
            linhas = db.execute("SELECT numero,dados FROM recibos WHERE id=? ORDER BY numero DESC LIMIT 101",
                                (chave,))
            for numero, blob in linhas:
                _exigir(numero == total - len(itens) and numero > 0, "Histórico incompleto.")
                recibo = self._abrir(f"{chave}/{numero}", blob)
                _exigir(recibo["id"] == chave and recibo["numero"] == numero)
                item = {k: recibo[k] for k in ("numero", "quando", "prevista", "resumo", "duracao_ms")}
                item["situacao"] = recibo.get("situacao", "anterior")
                # Só medições de respostas registradas. Nunca projetar prompts ou respostas.
                respostas = list(recibo.get("equipe", []))
                sugestao = recibo.get("sugestao")
                if sugestao and not sugestao.get("incerta"):
                    respostas.append(sugestao)
                item["respostas"] = [{k: m.get(k) for k in ("nome", "modelo", "entrada", "saida")}
                                      for m in respostas]
                itens.append(item)
            _exigir(len(itens) == total, "Histórico incompleto.")
        return dict(estado=r["estado"], executando=r["executando"], execucoes=itens)

    def _canal(self, d):
        _exigir(set(d) == {"acao", "canal", "id"} and d["canal"] in ("grupo", "direto"))
        selecao = next((destino for destino in vinculos050.destinos(self.raiz)
                        if destino["canal"] == d["canal"] and destino["id"] == d["id"]), None)
        if not selecao or selecao["bloqueio"] or not self.arquivo.exists():
            return {"avisos": []}
        with self._banco() as db:
            # A projeção usa o mesmo recibo, sem copiar para a memória enviada a modelos.
            linhas = db.execute("""SELECT a.id,a.numero,a.dados FROM entregas050 e
                JOIN recibos a ON a.id=e.id AND a.numero=e.numero
                WHERE e.referencia=? ORDER BY a.rowid DESC LIMIT 20""", (selecao["referencia"],))
            avisos = [self._abrir(f"{k}/{n}", b) for k, n, b in linhas]
            return {"avisos": [a for a in avisos if a.get("referencia") == selecao["referencia"]]}

    def _perfis(self, r):
        return vinculos050.conferir(self.raiz, r, _exigir)

    def _permitida(self, r):
        if "vinculo" not in r:
            return True
        try:
            self._perfis(r)
            return True
        except Recusa:
            return False

    def _suspender(self, db, r):
        r.update(estado="pausada", executando=False, versao=r["versao"] + 1,
                 suspensao="Vínculo indisponível. Confira o cadastro e a conexão antes de retomar.")
        self._salvar(db, r)

    def _progresso(self):
        if getattr(self, "_sinalizar", False):
            try:
                os.write(sys.stdout.fileno(), b".")
            except OSError:
                # A saída do supervisor não invalida o trabalho autorizado.
                self._sinalizar = False

    def _equipe(self, r, inicio):
        # Entre etapas não há envio pendente. Uma queda nesse ponto permite continuar.
        while True:
            with self._banco() as db:
                atual = self._ler(db, r["id"])
                if atual["versao"] != r["versao"] or self.relogio() >= atual["validade"]:
                    return
                try:
                    perfis = self._perfis(r)
                except Recusa:
                    self._suspender(db, r)
                    return
                if len(r["equipe"]) == len(perfis):
                    r["duracao_ms"] = r.get("acumulado", 0) + round((time.monotonic() - inicio) * 1000)
                    self._encerrar_etapa(db, r, int(self.relogio()), True)
                    return
                r.update(analisando=True, entre=False)
                self._salvar(db, r)
            self._progresso()
            try:
                etapa = vinculos050.analisar(self.raiz, r, _Cancelamento(lambda: self._vigente(r)), _exigir)
            except (ValueError, OSError, sqlite3.Error, RuntimeError):
                return  # a reserva em aberto exige conciliação, nunca reenvio cego
            with self._banco() as db:
                atual = self._ler(db, r["id"])
                if atual["versao"] != r["versao"] or self.relogio() >= atual["validade"]:
                    return
                r["equipe"].append(etapa)
                r.update(analisando=False, entre=True,
                         duracao_ms=r.get("acumulado", 0) + round((time.monotonic() - inicio) * 1000))
                self._salvar(db, r)

    def _painel(self):
        from packages.browser.supervisao050 import supervisionando
        destinos = vinculos050.destinos(self.raiz)
        agora = int(self.relogio())
        vazio = dict(agora=agora, executor=False, rotinas=[], avisos=[], destinos=destinos, supervisor=False)
        if not self.arquivo.exists():
            return vazio
        with trava_rotinas(self.raiz) as livre, self._banco() as db:
            if livre:
                self._recuperar(db)
            filas = self._abertas(db)
            filas.extend(self._abrir(k, b) for k, b in db.execute(
                "SELECT id,dados FROM rotinas WHERE pendente=0 ORDER BY rowid DESC LIMIT 30"))
            avisos = [self._abrir(f"{k}/{n}", b) for k, n, b in db.execute(
                "SELECT id,numero,dados FROM recibos WHERE aviso=1 ORDER BY rowid DESC LIMIT 50")]
        return dict(agora=agora, executor=not livre, avisos=avisos,
                    destinos=destinos, supervisor=supervisionando(self),
                    rotinas=[{k: v for k, v in r.items() if k not in ("marca", "acao", "confirmar", "conexao", "vinculos", "disparo")} |
                             {"aguardando": bool(r.get("por_evento") and not r.get("disparo"))}
                             for r in filas])

    def _recuperar(self, db):
        for r in self._abertas(db):
            if r["executando"] and r.get("entre"):
                r.update(executando=False, versao=r["versao"] + 1)
                self._salvar(db, r)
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
                _exigir(("ia" in anterior) == ("ia" in d) and ("vinculo" in anterior) == ("vinculo" in d)
                        and anterior.get("por_evento") == d.get("por_evento")
                        and all(anterior[k] == v for k, v in d.items()), "Identificador já utilizado.")
                return
            _exigir(len(self._abertas(db)) < 64, "Limite de 64 rotinas pendentes atingido.")
            r = _config(d, int(self.relogio()))
            if "vinculo" in d:
                r["vinculos"], _ = vinculos050.preparar(self.raiz, d, _exigir)
                r["equipe"] = []
            self._salvar(db, r)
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
                r["estado"] = "incerta" if r["executando"] and not r.get("entre") else "pausada"
                if r["estado"] == "incerta":
                    r["ultimo"] = _interrompida(r)
            elif acao == "revogar" and r["estado"] in ("ativa", "incerta", "pausada"):
                r.update(estado="revogada", alvo="", termo="", ultimo="Autorização revogada.")
            elif acao == "retomar" and r["estado"] == "pausada" and self.relogio() < r["validade"]:
                _exigir(self._permitida(r), "Permissões ou configuração diferentes. Crie uma nova rotina.")
                r.pop("suspensao", None)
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
        if d["acao"] == "historico":
            return self._historico(d)
        if d["acao"] == "canal":
            return self._canal(d)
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
        with trava_rotinas(self.raiz, espera=250) as livre:
            if not livre:
                return
            with self._banco() as db:
                self._recuperar(db)
                if not self._ativas(db):
                    return
        entrada = Path(__file__).resolve().parents[2]
        if not entrada.is_file():
            entrada /= "estudio.py"
        return subprocess.Popen([sys.executable, "-I", "-B", *([] if sys.platform == "linux" else ["-S"]), str(entrada), "rotinas", "supervisionar"],
                                start_new_session=sys.platform == "linux",
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def _reservar(self, db):
        agora = int(self.relogio())
        self._recuperar(db)
        ativas = self._ativas(db)
        if not ativas:
            return None
        r = min(ativas, key=lambda r: r["proxima"])
        if r["proxima"] > agora:
            return {}
        if not self._permitida(r):
            self._suspender(db, r)
            return {}
        if r.get("entre"):
            r["acumulado"] = r["duracao_ms"] or 0
        else:
            r.update(acumulado=0, duracao_ms=None, sugestao=None, equipe=[])
        r.update(analisando=False, executando=True, versao=r["versao"] + 1)
        self._salvar(db, r)
        return r

    def _vigente(self, r):
        with closing(conectar_estado(self.arquivo)) as db:
            atual = self._ler(db, r["id"])
            return bool(atual and atual["versao"] == r["versao"] and atual["executando"]
                        and atual["estado"] == "ativa" and self.relogio() < atual["validade"]
                        and self._permitida(atual))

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
        if r.get("entre"):
            return self._equipe(r, inicio)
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
            equipe = r.get("vinculo", {}).get("modo") == "analisar"
            if not (aviso and not falhou and (r.get("ia") or equipe)):
                self._encerrar_etapa(db, r, int(self.relogio()), aviso)
                return
            if equipe:
                r["entre"] = True
            else:
                r.update(analisando=True, sugestao={"incerta": True, "modelo": r["ia"]["modelo"]})
            self._salvar(db, r)
        if equipe:
            return self._equipe(r, inicio)
        self._progresso()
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
        with trava_rotinas(self.raiz, espera=1500) as livre:
            if not livre:
                return
            while True:
                self._progresso()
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
        if args in (["executar"], ["executar", "--supervisionado"]):
            servico._sinalizar = len(args) == 2
            servico.trabalhar()
        elif args == ["supervisionar"]:
            from packages.browser.supervisao050 import supervisionar
            return supervisionar(servico)
        elif args == ["iniciar"]:
            servico.iniciar()
        elif args == ["parar"]:
            servico.executar({"acao": "parar"})
        elif len(args) == 3 and args[0] == "evento":
            print(json.dumps(servico.evento(args[1], args[2])))
        elif args == ["estado"]:
            painel = servico.executar({"acao": "painel"})
            print(json.dumps(dict(executor=painel["executor"], **{
                estado: sum(r["estado"] == estado for r in painel["rotinas"])
                for estado in ("ativa", "pausada", "incerta")})))
        else:
            print("rotinas {iniciar,supervisionar,executar,parar,estado,evento}")
            return 2
        return 0
    except Exception:
        print("Confira a disponibilidade do perfil e o painel de rotinas.")
        return 1
