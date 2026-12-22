"""Fila local durável. O índice aponta para missões e nunca confirma resultados por elas."""

from contextlib import closing, contextmanager
from dataclasses import asdict, replace
import json
from pathlib import Path, PureWindowsPath
import re
import sqlite3
from threading import Lock
import time

from extensions.local.catalogo import propostas
from packages.missions.cenarios import carregar
from packages.missions.cotas import Cotas
from packages.missions.fluxo import Missao, Plano, TERMINAIS
from wolf_engine import Job, SCOPE, WorkerBusy, chave_cota, exclusive_worker
from packages.core.identidade import chave_registro, validar_identificador
from packages.core.arquivos import importar, validar
from packages.security import acesso
from packages.orchestration import conferencia, turnos


_EXECUCAO = ("avancar", "pausar", "retomar", "transferir")
_DECISAO = ("autorizar", "aprovar", "renovar", "cancelar", "expirar", "reconciliar", "reconciliar_cota")
_ANALISE = {"criar": "operar", "reiniciar": "operar", "processar": "operar", "passo": "operar",
            "aprovar": "decidir", "cancelar": "decidir", "renovar": "decidir",
            "incluir": "decidir", "incluir-lote": "decidir", "retirar": "decidir", "resolver": "decidir",
            "redirecionar": "decidir",
            **{acao: "decidir" for acao in conferencia.ACOES}}
_TRILHA = """CREATE TABLE auditoria(seq INTEGER PRIMARY KEY, instante INTEGER NOT NULL,
    usuario TEXT NOT NULL, acao TEXT NOT NULL, alvo TEXT NOT NULL, resultado TEXT NOT NULL
    CHECK(resultado IN ('iniciada','concluida','negada','erro'))) STRICT"""


class Fila:
    """Uma pasta local por partição. O sistema operacional controla o acesso à pasta."""

    def __init__(self, raiz, organizacao, projeto, *, relogio=time.time, hermes=None, existente=False):
        # O canal pertence à instância aberta pelo controlador. Não é persistido nem descoberto.
        if hermes is not None and not callable(hermes):
            raise ValueError("Canal Hermes inválido.")
        self._hermes = hermes
        self.escopo = (validar_identificador(organizacao), validar_identificador(projeto))
        self._sessao = None
        self._uso = Lock()
        self.relogio = relogio
        if PureWindowsPath(raiz).drive.startswith("\\\\"):
            raise ValueError("Escolha uma raiz de dados local.")
        self.pasta = Path(raiz).resolve() / ("projeto-" + chave_registro(self.escopo))
        if self.pasta.is_symlink() or self.pasta.is_junction():
            raise PermissionError("Diretório de projeto inválido.")
        self.indice = self.pasta / "indice.sqlite"
        self.marca = self.pasta / "controle.v1"
        if existente:
            if not self.marca.is_file():
                raise PermissionError("Projeto indisponível.")
            with self._banco():
                return
        self.pasta.mkdir(exist_ok=True, parents=True, mode=0o700)
        if self.marca.exists():
            self._exigir_banco(self.indice)
        elif not self.indice.exists() and any(self.pasta.iterdir()):
            raise ValueError("A pasta de projeto perdeu o índice.")
        with self._banco(inicial=True) as db:
            if not db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
                db.execute("BEGIN IMMEDIATE")
                db.execute("CREATE TABLE projeto (versao INTEGER, org TEXT, nome TEXT, instante INTEGER, cotas TEXT)")
                db.execute("INSERT INTO projeto VALUES (1, ?, ?, 0, NULL)", self.escopo)
                db.execute("""CREATE TABLE fila (
                    codigo TEXT PRIMARY KEY, resumo TEXT, entrada TEXT, criada INTEGER,
                    prioridade INTEGER, anterior TEXT REFERENCES fila(codigo), pronta TEXT)""")
            self._conferir(db)
        self.marca.touch(exist_ok=True)

    @property
    def hermes_disponivel(self):
        return self._hermes is not None

    @staticmethod
    def _exigir_banco(arquivo):
        if arquivo.is_symlink() or not arquivo.is_file() or arquivo.stat().st_size < 512:
            raise ValueError("Banco ausente ou incompleto. Restaure a cópia do projeto.")
        tabela = {"indice": "projeto", "missao": "fluxo", "cotas": "regra",
                  "equipe": "equipes"}[arquivo.stem.split("-")[0]]
        # mode=rw admite rollback automático do SQLite depois de uma queda, sem criar arquivo.
        with closing(sqlite3.connect(arquivo.resolve().as_uri() + "?mode=rw", uri=True)) as banco:
            banco.execute("PRAGMA trusted_schema=OFF")
            if not banco.execute(f"SELECT 1 FROM {tabela} LIMIT 1").fetchone():
                raise ValueError("Banco vazio. Restaure a cópia do projeto.")

    def _conferir_cota(self, db):
        nome, = db.execute("SELECT cotas FROM projeto").fetchone()
        if nome:
            if not re.fullmatch(r"cotas-[a-f0-9]{64}\.sqlite", nome):
                raise ValueError("Registro de cota inválido.")
            self._exigir_banco(self.pasta / nome)

    def _conferir(self, db):
        if db.execute("SELECT org, nome FROM projeto").fetchall() != [self.escopo]:
            raise ValueError("Projeto ou versão incompatível.")
        versao = acesso.conferir(db)
        indice = db.execute("SELECT versao FROM projeto").fetchone()[0]
        catalogo = db.execute("SELECT 1 FROM sqlite_schema WHERE name='perfis_equipe' AND type='table'").fetchone()
        if bool(catalogo) != (3 <= indice <= 12 or 15 <= indice <= 22 or 25 <= indice <= 32):
            raise ValueError("Catálogo de equipes inconsistente.")
        turnos.conferir_historico(db, indice)
        from packages.orchestration import treinos
        treinos.conferir(db, indice)
        log = db.execute("SELECT sql FROM sqlite_schema WHERE tbl_name='auditoria' COLLATE NOCASE").fetchall()
        if log != ([(_TRILHA,)] if versao == 2 else []):
            raise ValueError("Trilha de acesso inconsistente.")
        self._conferir_cota(db)

    @contextmanager
    def _exclusivo(self):
        if not self._uso.acquire(blocking=False):
            raise WorkerBusy("executor ocupado")
        try:
            yield
        finally:
            self._uso.release()

    @contextmanager
    def _banco(self, *, inicial=False):
        if self.pasta.is_symlink() or self.pasta.is_junction():
            raise PermissionError("Diretório de projeto inválido.")
        for arquivo in (self.indice, self.marca, self.pasta / "controle.runner.sqlite"):
            if arquivo.is_symlink() or (arquivo.exists() and (not arquivo.is_file() or arquivo.stat().st_nlink != 1)):
                raise ValueError("Arquivo de controle inválido.")
        if not inicial or self.marca.exists():
            self._exigir_banco(self.indice)
        with (self._exclusivo(), exclusive_worker(self.pasta / "controle") as controle,
              closing(sqlite3.connect(self.indice, factory=turnos.Indice)) as db, db):
            db.controle = controle
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            if not inicial:
                self._conferir(db)
            yield db

    @staticmethod
    def _registrar(db, agora, nome, acao, alvo, resultado):
        return db.execute("INSERT INTO auditoria(instante,usuario,acao,alvo,resultado) VALUES (?,?,?,?,?)",
                          (agora, nome, acao, alvo, resultado)).lastrowid

    @contextmanager
    def operacao_protegida(self, permissao, acao, alvo="-"):
        """Índice e sessão autenticada sob a trava e auditoria da fila."""
        with self._conexao(permissao, acao, alvo) as db:
            if not acesso.protegido(db) or self._sessao is None:
                raise PermissionError("Ative a proteção de operadores antes desta operação.")
            yield db, self._sessao

    @contextmanager
    def _conexao(self, permissao="ler", acao=None, alvo="-"):
        """Verifica o acesso sob a mesma trava usada pela operação, inclusive após reabertura."""
        with self._banco() as db:
            protegida = acesso.protegido(db)
            agora = self.atualizar_instante(db) if protegida else db.execute("SELECT instante FROM projeto").fetchone()[0]
            sessao = self._sessao
            nome = sessao.nome if sessao else "-"
            try:
                acesso.exigir(db, sessao, agora, permissao)
            except PermissionError:
                if protegida:
                    self._registrar(db, agora, nome, acao or permissao, alvo, "negada")
                    db.commit()
                raise
            if not protegida or not acao:
                yield db
                return
            inicio = self._registrar(db, agora, nome, acao, alvo, "iniciada")
            operacao = permissao == "operar" and acao.startswith("analise_")
            par = alvo
            if operacao:
                # A trava geral é liberada durante o turno. Outra janela pode iniciar
                # um comando idêntico no mesmo segundo e receber uma recusa.
                alvo = f"{par}@{inicio}"
                db.execute("UPDATE auditoria SET alvo=? WHERE seq=?", (alvo, inicio))
            db.commit()
            conclusao = None

            def concluir_decisao(indice, instante):
                nonlocal conclusao
                if not indice.in_transaction or conclusao is not None:
                    raise RuntimeError("Decisão fora da transação da revisão.")
                if acao == "recuperar_leitura":
                    # A conexão da missão anexou este índice durante a decisão.
                    conclusao = indice.execute("""INSERT INTO controle_wolf.auditoria
                        (instante,usuario,acao,alvo,resultado) VALUES (?,?,?,?,'concluida')""",
                        (instante, nome, acao, alvo)).lastrowid
                else:
                    conclusao = self._registrar(indice, instante, nome, acao, alvo, "concluida")

            def auditar_revisao(indice, instante, rodada, evento, etapa, estado):
                if operacao and evento != "criar":
                    marco = "reserva_" if evento == "reservar" else "parecer_"
                    rotulo = etapa if etapa == "consolidacao" else marco + etapa
                    self._registrar(indice, instante, nome, rotulo, f"{par}#{rodada}@{inicio}",
                                    "erro" if evento == "falhar" else "concluida")
                    # Uma reserva antecede o envio. Processar pode ainda ter outra
                    # etapa ou uma alternativa publicada após uma falha.
                    if evento == "reservar" or (acao == "analise_processar" and estado == "pronta"):
                        return
                concluir_decisao(indice, instante)

            if acao.startswith("analise_"):
                db.auditar_revisao = auditar_revisao
            elif acao == "recuperar_leitura" and permissao == "decidir":
                db.auditar_decisao = concluir_decisao
            try:
                yield db
            except Exception as erro:
                db.rollback()
                if not db.controle.in_transaction:
                    # A reserva ficou incerta. Nenhuma escrita sem o controle geral.
                    raise
                # Uma exceção pode ter ocorrido após confirmar a decisão e a auditoria.
                if conclusao is not None and db.execute(
                        "SELECT 1 FROM auditoria WHERE seq=?", (conclusao,)).fetchone():
                    raise
                ultimo, = db.execute("SELECT instante FROM projeto").fetchone()
                self._registrar(db, ultimo, nome, acao, alvo,
                                "negada" if isinstance(erro, PermissionError) else "erro")
                db.commit()
                raise
            if conclusao is None:
                ultimo, = db.execute("SELECT instante FROM projeto").fetchone()
                self._registrar(db, ultimo, nome, acao, alvo, "concluida")

    def identidade(self):
        with self._banco() as db:
            protegida = acesso.protegido(db)
            if self._sessao:
                try:
                    acesso.exigir(db, self._sessao, self.atualizar_instante(db), "ler")
                except PermissionError:
                    self._encerrar()
            s = self._sessao
            return dict(protegido=protegida, nome=s and s.nome, papel=s and s.papel, validade=s and s.validade)

    def sair(self):
        with self._exclusivo():
            self._encerrar()

    def _encerrar(self):
        if self._sessao:
            acesso.encerrar(self._sessao)
            self._sessao = None

    def proteger(self, nome, senha):
        with self._banco() as db:
            agora = self.atualizar_instante(db)
            db.execute("BEGIN IMMEDIATE")
            sessao = acesso.ativar(db, nome, senha, agora)
            db.execute(_TRILHA)
            self._registrar(db, agora, sessao.nome, "proteger", "-", "concluida")
            db.commit()
            self._sessao = sessao

    def entrar(self, nome, senha):
        with self._banco() as db:
            self._encerrar()
            if not acesso.protegido(db):
                raise PermissionError("Projeto sem proteção ativa.")
            agora = self.atualizar_instante(db)
            db.execute("BEGIN IMMEDIATE")
            try:
                sessao = acesso.autenticar(db, nome, senha, agora)
            except PermissionError:
                # Persistir também a contagem de falhas. Nunca copiar o texto digitado.
                self._registrar(db, agora, "-", "entrar", "-", "negada")
                db.commit()
                raise
            self._registrar(db, agora, sessao.nome, "entrar", "-", "concluida")
            db.commit()
            self._sessao = sessao

    def operadores(self):
        with self._conexao("administrar") as db:
            return acesso.listar(db, self._sessao, self.atualizar_instante(db))

    def operador(self, acao, nome, papel=None, senha=None):
        if acao not in ("criar", "senha", "suspender", "reativar"):
            raise ValueError("Ação de acesso inválida.")
        with self._conexao("administrar" if acao != "senha" else "ler", "acesso_" + acao, validar_identificador(nome)) as db:
            propria = acao == "senha" and self._sessao is not None and nome == self._sessao.nome
            agora = self.atualizar_instante(db)
            db.execute("BEGIN IMMEDIATE")
            acesso.manter(db, self._sessao, agora, acao, nome, papel=papel, senha=senha)
            if propria:
                self._encerrar()

    def auditoria(self):
        with self._conexao("auditar") as db:
            campos = ("instante", "usuario", "acao", "alvo", "resultado")
            return [dict(zip(campos, r)) for r in db.execute(
                "SELECT instante,usuario,acao,alvo,resultado FROM auditoria ORDER BY seq DESC LIMIT 100")]

    def atualizar_instante(self, db):
        instante = int(self.relogio())
        ultimo, = db.execute("SELECT instante FROM projeto").fetchone()
        if instante < ultimo:
            raise ValueError("O relógio regrediu. Confira o horário do dispositivo.")
        if instante != ultimo:
            db.execute("UPDATE projeto SET instante=?", (instante,))
            db.commit()
        return instante

    def nova(self, codigo, *, arquivo=None, fonte="transitoria", modo="deterministico", adaptador="direto",
             provedor="direto", alternativa=None, falha=None, teto=3, perfil="qualidade", prioridade=2,
             depende=None, duracao=7 * 86400, perfis=None):
        validar_identificador(codigo)
        if type(prioridade) is not int or prioridade not in (1, 2, 3):
            raise ValueError("Prioridade inválida.")
        if type(duracao) is not int or not 1 <= duracao <= 365 * 86400:
            raise ValueError("Prazo inválido.")
        if perfil not in ("qualidade", "disponibilidade"):
            raise ValueError("Perfil de triagem inválido.")
        if depende is not None:
            validar_identificador(depende)
        with self._conexao("operar") as db:
            linhas = importar(arquivo) if arquivo is not None else None
        if linhas is not None:
            fonte = "arquivo"
            if modo != "deterministico" or falha or alternativa or perfis or adaptador != "direto":
                raise ValueError("Arquivos locais usam apenas a conferência direta sem modelo.")
        elif fonte not in ("nenhuma", "transitoria", "permanente"):
            raise ValueError("Fonte inválida.")
        if modo == "deterministico" and (falha or alternativa):
            raise ValueError("A conferência local não utiliza um provedor.")
        if perfis is not None:
            if not isinstance(perfis, dict) or set(perfis) - {"coordenador", "tecnico", "cadastro", "reserva"}:
                raise ValueError("Equipe inválida.")
            for p in perfis.values():
                if (not isinstance(p, dict) or set(p) != {"provedor", "modelo"} or
                        p["provedor"] not in ("direto", "eventos") or p["modelo"] not in ("sim-a", "sim-b")):
                    raise ValueError("Perfil de agente inválido.")
        plano = Plano(organizacao=self.escopo[0], modo=modo, adaptador=adaptador, provedor=provedor,
                      alternativa=alternativa, falha=falha, teto_unidades=teto, validade_aprovacao=300)
        dados = dict(linhas=linhas, codigo=codigo, escopo=self.escopo, plano=asdict(plano),
                     fonte=fonte, perfil=perfil, duracao=duracao, depende=depende, prioridade=prioridade,
                     perfis=perfis)
        plano.validar(self._job(dados))
        with self._conexao("operar", "criar_missao", codigo) as db:
            agora = self.atualizar_instante(db)
            if depende and not db.execute("SELECT 1 FROM fila WHERE codigo=?", (depende,)).fetchone():
                raise ValueError("A dependência deve existir no projeto antes da missão.")
            linha = db.execute("SELECT resumo FROM fila WHERE codigo=?", (codigo,)).fetchone()
            if linha and linha[0] != chave_registro(dados):
                raise ValueError("Este código já tem uma entrada diferente. Crie outra missão.")
            if not linha:
                db.execute("INSERT INTO fila VALUES (?,?,?,?,?,?,NULL)",
                           (codigo, chave_registro(dados), json.dumps(dados), agora, prioridade, depende))
                db.commit()
            return self._ver(db, codigo, agora)

    def _job(self, dados):
        codigo = dados["codigo"]
        projeto = self.escopo[1]
        escopo = (projeto, codigo, "v1")
        if dados["fonte"] == "arquivo":
            validar(dados["linhas"])
            # Identificadores de origem e valores ficam fora das mensagens e da trilha.
            return Job.from_source(dict(project_id=projeto, task_id=codigo, snapshot_id="v1",
                                    items=[dict(id=f"i{i:05}", value=v)
                                           for i, (_, v) in enumerate(dados["linhas"], 1)]),
                                   recovery_seconds=0)
        modelo = carregar("beta" if projeto == "beta" else "alpha", dados["fonte"])
        return replace(modelo, scope=escopo)

    def _cota(self, db):
        cota = Cotas(self.pasta, self.escopo, "fonte-teste", limite=30, janela=10)
        if db.execute("SELECT cotas FROM projeto").fetchone()[0] is None:
            db.execute("UPDATE projeto SET cotas=?", (cota.banco.name,))
            db.commit()
        return cota

    def _abrir(self, db, codigo, *, consulta_exemplo=False):
        linha = db.execute("SELECT resumo,entrada,criada,pronta,anterior,prioridade FROM fila WHERE codigo=?",
                           (validar_identificador(codigo),)).fetchone()
        if not linha:
            raise ValueError("Missão inexistente neste projeto.")
        resumo, entrada, criada, pronta, anterior, prioridade = linha
        d = json.loads(entrada)
        if (chave_registro(d) != resumo or tuple(d["escopo"]) != self.escopo or d["codigo"] != codigo
                or d["depende"] != anterior or d["prioridade"] != prioridade):
            raise ValueError("Entrada da missão inconsistente.")
        pasta = self.pasta / chave_registro(codigo)
        if consulta_exemplo and (pronta is None or d["linhas"] is not None
                                 or d["fonte"] not in ("nenhuma", "transitoria", "permanente")):
            raise PermissionError("Exemplo indisponível.")
        # Nunca tratar a perda de um banco já inicializado como missão nova.
        if pronta is not None:
            if not re.fullmatch("[a-f0-9]{64}", pronta):
                raise ValueError("Estado da missão indisponível.")
            banco = pasta / pronta / "missao.sqlite"
            if consulta_exemplo and (banco.resolve() != banco or banco.stat().st_nlink != 1):
                raise PermissionError("Arquivo inválido.")
            self._exigir_banco(banco)
        plano = replace(Plano(**d["plano"]), prazo=criada + d["duracao"])
        if consulta_exemplo:
            cota = Cotas(self.pasta, self.escopo, "fonte-teste", limite=30, janela=10, leitura=True)
            if db.execute("SELECT cotas FROM projeto").fetchone() != (cota.banco.name,):
                raise PermissionError("Cota indisponível.")
            m = Missao(pasta, self._job(d), plano, cota=cota, contexto=resumo, leitura=True)
            if pronta != m.chave:
                raise PermissionError("Partição indisponível.")
            return m, d
        cota = self._cota(db) if d["fonte"] != "arquivo" else None
        m = Missao(pasta, self._job(d), plano, cota=cota, contexto=resumo)
        if pronta is None:
            db.execute("UPDATE fila SET pronta=? WHERE codigo=?", (m.chave, codigo))
            db.commit()
        elif pronta != m.chave:
            raise ValueError("Partição da missão inconsistente.")
        return m, d

    @staticmethod
    def _pendente(m):
        from packages.orchestration.coleta import reservas
        pendentes = [(item, n, chave_cota(m.job.scope, item, n), r["inicio"])
                     for (item, n), r in reservas(m).items() if r["desfecho"] is None]
        if len(pendentes) > 1:
            raise ValueError("Mais de uma cota pendente sob limite de uma consulta.")
        return pendentes[0] if pendentes else None

    def _reconciliar_cota(self, m, agora, corte):
        item, numero, chave, inicio = self._pendente(m)
        espera = max(3, m.job.recovery_seconds)
        with m._abrir() as (db, _), db:
            s = m._ler(db)
            key = (*m.job.scope, item, numero)
            # Mesmo na lacuna entre os dois bancos, conservar a tentativa.
            db.execute("INSERT OR IGNORE INTO attempt VALUES (?, ?, ?, ?, ?, ?, 'reserved', NULL)",
                       (*key, inicio))
            tentativa = db.execute(f"""SELECT started_at, outcome, retry_at FROM attempt WHERE {SCOPE}
                                        AND item=? AND number=?""", key).fetchone()
            if tentativa[:2] != (inicio, "reserved") or inicio > agora:
                raise ValueError("Desfecho de tentativa divergente.")
            ate = tentativa[2]
            if ate is None:
                decisao, ate = agora, agora + espera
                db.execute(f"UPDATE attempt SET retry_at=? WHERE {SCOPE} AND item=? AND number=?", (ate, *key))
                s.update(estado="espera", agora=agora, proximo=ate, restricao="incerta")
                s["intervencoes"] += 1
                m._salvar(db, s, "reconciliar_cota", "supervisor", usuario=self._sessao and self._sessao.nome)
            else:
                # O mesmo commit gravou o prazo da tentativa e a decisão. Não votar de novo.
                from packages.orchestration.coleta import decisao_gravada
                decisao = decisao_gravada(db, s, inicio, ate, espera, agora)
        if corte:
            corte("apos_registro_cota", item, numero, "incerta", ate)
        m.cota.concluir_reconciliacao(chave, agora, decisao, ate)
        if corte:
            corte("apos_confirmar_cota", item, numero, "incerta", ate)

    def _ver(self, db, codigo, agora):
        m, d = self._abrir(db, codigo)
        s = m.ver()
        bloqueio = None
        if d["depende"] and s["estado"] == "autorizacao":
            anterior = self._abrir(db, d["depende"])[0].ver()
            if anterior["estado"] != "concluida":
                bloqueio = d["depende"]
                s["acoes"] = ["cancelar"]
        if agora >= s["prazo"] and s["estado"] not in TERMINAIS:
            s["acoes"] = ["expirar", "cancelar"]
        elif s["estado"] == "aprovacao" and agora >= s["validade"]:
            s["acoes"].remove("aprovar")
        if s["estado"] == "espera" and agora < s["proximo"] and "avancar" in s["acoes"]:
            s["acoes"].remove("avancar")
        if m.cota and m.cota.resumo(agora)["pendentes"]:
            if self._pendente(m):
                s["acoes"] = ["reconciliar_cota"]
                s["restricao"] = "incerta"
            elif s["estado"] in ("pronta", "espera"):
                s["acoes"] = [x for x in s["acoes"] if x != "avancar"]
                s["restricao"] = "concorrencia"
        if (s["estado"] in ("pronta", "espera") and s["trilha"]
                and s["trilha"][-1].get("tool") == "read_item"):
            from packages.orchestration.coleta import inspecionar
            leitura = inspecionar(m, agora).get("recuperavel")
            if leitura:
                s["leitura_recuperavel"] = True
                if leitura.get("origem") == "antes_cota":
                    s["acoes"] = []
                    s["restricao"] = "recibo"
        if d["linhas"] is not None:
            for r in s["resultados"]:
                r["item"] = d["linhas"][int(r["item"][1:]) - 1][0]
        fila = propostas(s["resultados"], d["perfil"]) if s["estado"] == "concluida" else []
        if self._sessao:
            permitidas = {"operador": _EXECUCAO, "supervisor": _DECISAO}.get(self._sessao.papel, ())
            s["acoes"] = [a for a in s["acoes"] if a in permitidas]
        return dict(**s, codigo=codigo, fonte=d["fonte"], perfil=d["perfil"], prioridade=d["prioridade"],
                    total=len(m.ids), bloqueio=bloqueio, propostas=fila, relogio=agora)

    def ver(self, codigo):
        with self._conexao() as db:
            return self._ver(db, codigo, self.atualizar_instante(db))

    def coleta(self, codigo):
        """Exibe apenas as referências internas e a evidência de cada tentativa."""
        from packages.orchestration.coleta import inspecionar

        with self._conexao() as db:
            agora = self.atualizar_instante(db)
            m, _ = self._abrir(db, codigo)
            return inspecionar(m, agora)

    def recuperar_leitura(self, codigo, pedido, comprovante, *, corte=None):
        """Decisão explícita sobre uma única leitura sintética atestada pela cota."""
        from packages.orchestration.coleta import recuperar
        with self._conexao("decidir", "recuperar_leitura", validar_identificador(codigo)) as db:
            agora = self.atualizar_instante(db)
            m, _ = self._abrir(db, codigo)
            if self._sessao:
                acesso.exigir(db, self._sessao, agora, "decidir")
            recuperar(m, agora, pedido, comprovante, self.indice, db.auditar_decisao,
                      self._sessao and self._sessao.nome, corte)
            return self._ver(db, codigo, agora)

    def listar(self):
        with self._conexao() as db:
            agora = self.atualizar_instante(db)
            nomes = db.execute("SELECT codigo FROM fila ORDER BY prioridade, criada, codigo").fetchall()
            lista = []
            for (codigo,) in nomes:
                v = self._ver(db, codigo, agora)
                lista.append(dict(codigo=codigo, confirmados=len(v["resultados"]), **{
                    k: v[k] for k in ("estado", "total", "prioridade", "dono", "proximo", "acoes",
                                      "bloqueio", "revisao", "coleta", "fonte", "leituras", "prazo")}))
            return lista

    def cota(self):
        with self._conexao() as db:
            return self._cota(db).resumo(self.atualizar_instante(db))

    def agir(self, codigo, acao, pedido, *, corte=None, em_lote=False):
        """O pedido é a revisão exibida. Uma janela antiga não pode aprovar outra entrega."""
        if acao not in _EXECUCAO + _DECISAO:
            raise PermissionError("Ação inválida.")
        with self._conexao("operar" if acao in _EXECUCAO else "decidir", acao, validar_identificador(codigo)) as db:
            agora = self.atualizar_instante(db)
            s = self._ver(db, codigo, agora)
            if pedido != s["pedido"] or acao not in s["acoes"]:
                raise PermissionError("Etapa alterada ou indisponível. Atualize a fila.")
            if em_lote and s.get("leitura_recuperavel"):
                raise PermissionError("Confira a leitura interrompida em Coleta antes de processar o lote.")
            m, _ = self._abrir(db, codigo)
            if acao == "reconciliar_cota":
                self._reconciliar_cota(m, agora, corte)
                return self._ver(db, codigo, agora)
            m.agir(acao, agora, s["dono"] if acao == "avancar" else "supervisor", pedido, corte=corte,
                   usuario=self._sessao and self._sessao.nome)
            return self._ver(db, codigo, agora)

    def processar(self, codigo, pedido, *, pausa=None, progresso=None):
        """Executa somente etapas previamente autorizadas, sem aprovar ou adiantar o relógio."""
        with self._conexao("operar") as db:
            s = self._ver(db, codigo, self.atualizar_instante(db))
        if s["pedido"] != pedido or "avancar" not in s["acoes"]:
            raise PermissionError("Etapa alterada ou indisponível. Atualize a fila.")
        confirmados = len(s["resultados"])

        def apos_item(fase, item, numero, outcome, prazo):
            nonlocal confirmados
            if fase != "after_commit":
                return
            # Não contar uma espera 429 como evidência de coleta concluída.
            if progresso is not None and outcome in ("known", "missing"):
                confirmados += 1
                progresso(confirmados, s["total"])
            if pausa is not None and pausa():
                return "pause"

        while "avancar" in s["acoes"]:
            if pausa is not None and pausa():
                return self.agir(codigo, "pausar", s["pedido"])
            s = self.agir(codigo, "avancar", s["pedido"], corte=apos_item)
            if s["estado"] == "espera":
                break
        return s

    def planejar_lote(self):
        """Relaciona as missões e seus pedidos atuais sem iniciar uma etapa."""
        from packages.orchestration.lote import planejar
        return planejar(self)

    def executar_lote(self, pedidos, *, espera=0, parar=None, informar=None):
        """Avança só a seleção autorizada. O limite em segundos vale para todas as esperas."""
        from packages.orchestration.lote import executar
        return executar(self, pedidos, espera=espera, parar=parar, informar=informar)

    def rodada(self):
        # Uma etapa por missão, na ordem de prioridade. Nunca pede aprovação em nome do usuário.
        with self._conexao("operar"):
            pass
        executadas = []
        for linha in self.listar():
            if "avancar" not in linha["acoes"]:
                continue
            s = self.ver(linha["codigo"])
            if s["revisao"] == linha["revisao"] and "avancar" in s["acoes"] and not s.get("leitura_recuperavel"):
                executadas.append(self.agir(s["codigo"], "avancar", s["pedido"], em_lote=True)["codigo"])
        return executadas

    def equipe(self, codigo, acao=None, etapa=None, pedido=None, destino=None):
        with self._conexao("operar", "equipe", validar_identificador(codigo)) as db:
            return self._equipe(db, codigo, acao, etapa, pedido, destino)

    def _equipe(self, db, codigo, acao=None, etapa=None, pedido=None, destino=None):
        from packages.missions.equipe import Equipe

        with db:
            m, dados = self._abrir(db, codigo)
            s = m.ver()
            if dados["fonte"] == "arquivo" or s["estado"] != "concluida":
                raise PermissionError("A equipe simulada só recebe resultados de exemplos aprovados.")
            pasta = self.pasta / "equipes"
            db.execute("""CREATE TABLE IF NOT EXISTS times (
                       codigo TEXT PRIMARY KEY REFERENCES fila(codigo), nome TEXT NOT NULL)""")
            registro = db.execute("SELECT nome FROM times WHERE codigo=?", (codigo,)).fetchone()
            if registro:
                if not re.fullmatch(r"equipe-[a-f0-9]{64}\.sqlite", registro[0]):
                    raise ValueError("Registro de equipe inválido.")
                self._exigir_banco(pasta / registro[0])
            e = Equipe(pasta, s["escopo"], s["resultados"], perfis=dados["perfis"])
            if not registro:
                db.execute("INSERT INTO times VALUES (?,?)", (codigo, e.banco.name))
                db.commit()
            visao = e.ver()
            if acao is None:
                return visao
            if etapa not in visao["etapas"] or acao not in ("concluir", "transferir", "cancelar"):
                raise ValueError("Ação de equipe inválida.")
            ator = visao["etapas"][etapa]["dono"] if acao == "concluir" else "coordenador"
            return e.agir(acao, etapa, ator, pedido, destino=destino)

    def comparar(self, anterior, atual):
        from packages.orchestration.comparacao import comparar
        with self._conexao() as db:
            agora = self.atualizar_instante(db)
            return comparar(self._ver(db, anterior, agora), self._ver(db, atual, agora))

    def bases(self, anterior, atual):
        """Relatórios elegíveis. Somente o operador sabe a ordem real dos arquivos importados."""
        from packages.orchestration.comparacao import indices
        with self._conexao() as db:
            agora = self.atualizar_instante(db)
            a, b = (self._ver(db, validar_identificador(c), agora) for c in (anterior, atual))
            indices(a, b)
            elegiveis = []
            for codigo, in db.execute("SELECT codigo FROM fila WHERE codigo NOT IN (?,?) ORDER BY codigo",
                                      (anterior, atual)):
                s = self._ver(db, codigo, agora)
                if s["estado"] == "concluida" and (s["fonte"] == "arquivo") == (a["fonte"] == "arquivo"):
                    indices(s, b)
                    elegiveis.append(codigo)
            return elegiveis

    def times(self):
        """Última versão de cada equipe que pode receber novas revisões."""
        from packages.agents.times import listar
        with self._conexao() as db:
            return listar(db)

    def configurar_time(self, nome, perfis, teto, versao=0):
        from packages.agents.times import salvar
        with self._conexao("configurar", "publicar_equipe", validar_identificador(nome)) as db:
            agora = self.atualizar_instante(db)
            db.execute("BEGIN IMMEDIATE")
            equipe = salvar(db, nome, perfis, teto, versao, agora, self._sessao and self._sessao.nome,
                            hermes_disponivel=self.hermes_disponivel)
            db.execute("UPDATE projeto SET versao=versao+2 WHERE versao IN (1,2)")
            # 13/14 identificam conferência sem catálogo. A primeira equipe ativa 11/12.
            db.execute("UPDATE projeto SET versao=versao-2 WHERE versao IN (13,14,23,24)")
            return equipe

    def analise(self, anterior, atual, acao=None, *, pedido=None, perfis=None, rodada=None, corte=None,
                item=None, itens=None, equipe=None, versao=None, base=None):
        """Revê dois relatórios locais aprovados sem reconsultar o conector."""
        from packages.agents.analise import Revisao
        if acao is not None and acao not in _ANALISE:
            raise ValueError("Ação de revisão inválida.")
        with self._conexao(_ANALISE.get(acao, "ler"), acao and "analise_" + acao,
                           validar_identificador(anterior) + "/" + validar_identificador(atual)) as db:
            par = anterior, atual
            if acao and turnos.ocupado(self.pasta, *par):
                raise WorkerBusy("O especialista ainda está executando esta revisão. Atualize a rodada.")
            agora = self.atualizar_instante(db)
            anterior, atual = self._ver(db, anterior, agora), self._ver(db, atual, agora)
            sessao = self._sessao

            def revalidar():
                instante = self.atualizar_instante(db)
                acesso.exigir(db, sessao, instante, _ANALISE[acao])
                return instante

            @contextmanager
            def turno():
                with db.turno(self.pasta, *par) as intervir:
                    @contextmanager
                    def conferir():
                        with intervir():
                            self._conferir(db)
                            yield

                    yield conferir
                self._conferir(db)

            r = Revisao(db, anterior, atual, usuario=sessao and sessao.nome, revalidar=revalidar,
                        hermes=self._hermes, turno=turno, auditar_revisao=db.auditar_revisao,
                        ler=lambda codigo: self._ver(db, codigo, agora))
            s = r.operar(agora, acao, pedido, perfis, rodada, corte, item, equipe=equipe, versao=versao,
                         base=base, itens=itens)
            return turnos.projetar(self.pasta, s)

    def treinos(self):
        from packages.orchestration.treinos import listar
        with self._conexao() as db:
            return listar(db)

    def treinar(self, anterior, atual, rodada, *, pedido, corte=None):
        """Congela exemplos de uma conferência aprovada sem alterar as equipes publicadas."""
        from packages.agents.analise import Revisao
        from packages.orchestration.treinos import salvar
        if (type(rodada) is not int or not 1 <= rodada < 2**63 or type(pedido) is not str
                or not re.fullmatch("[a-f0-9]{64}", pedido)):
            raise ValueError("Indique uma rodada e o identificador completo da revisão aprovada.")
        with self._conexao("configurar", "treinar", validar_identificador(anterior) + "/" + validar_identificador(atual)) as db:
            agora = self.atualizar_instante(db)
            r = Revisao(db, self._ver(db, anterior, agora), self._ver(db, atual, agora),
                        ler=lambda codigo: self._ver(db, codigo, agora))
            s = r.operar(agora, None, None, None, rodada, None)
            if not s or s["pedido"] != pedido:
                raise PermissionError("Revisão ausente ou desatualizada.")
            instante = self.atualizar_instante(db)
            acesso.exigir(db, self._sessao, instante, "configurar")
            return salvar(db, r, s, instante, corte)

    def avaliar_triagem(self, anterior, atual, rodada, *, limite=10, pedido=None):
        """Mede métodos locais sobre uma rodada já aprovada em vez de reenviar pareceres."""
        from packages.agents.analise import Revisao
        from packages.orchestration.avaliacao import avaliar
        if type(rodada) is not int or not 1 <= rodada < 2**63:
            raise ValueError("Indique uma rodada aprovada.")
        with self._conexao("ler", "avaliar_triagem", validar_identificador(anterior) + "/" + validar_identificador(atual)) as db:
            agora = self.atualizar_instante(db)
            r = Revisao(db, self._ver(db, anterior, agora), self._ver(db, atual, agora),
                        ler=lambda codigo: self._ver(db, codigo, agora))
            s = r.operar(agora, None, None, None, rodada, None)
            if not s or pedido is not None and pedido != s["pedido"]:
                raise PermissionError("Revisão ausente ou desatualizada.")
            resultado = avaliar(s, r.linhas, r.itens, limite=limite)
            acesso.exigir(db, self._sessao, self.atualizar_instante(db), "ler")
            return resultado

    def cobertura(self, anterior, atual, rodada, *, pedido=None):
        """Confere as mudanças da rodada contra o histórico aprovado do mesmo par."""
        from packages.orchestration import cobertura
        from packages.agents.analise import Revisao
        with self._conexao("ler", "cobertura", validar_identificador(anterior) + "/" + validar_identificador(atual)) as db:
            agora = self.atualizar_instante(db)
            r = Revisao(db, self._ver(db, anterior, agora), self._ver(db, atual, agora),
                        ler=lambda codigo: self._ver(db, codigo, agora))
            resultado = cobertura.projetar(r, agora, rodada, pedido)
            fim = self.atualizar_instante(db)
            acesso.exigir(db, self._sessao, fim, "ler")
            if resultado["estado"] == "revisao" and fim >= resultado["validade"]:
                resultado["expirou"] = True
                resultado["resumo"]["disponiveis"] = 0
                for linha in resultado["linhas"]:
                    linha["incluivel"] = False
            return resultado

    def comparar_rodadas(self, anterior, atual, referencia, candidata, *,
                         pedido_referencia=None, pedido_candidata=None):
        """Compara duas revisões deste projeto sem redespachar agentes ou consultar a fonte."""
        from packages.orchestration import rodadas
        from packages.agents.analise import Revisao
        with self._conexao("ler", "comparar_rodadas", validar_identificador(anterior) + "/" + validar_identificador(atual)) as db:
            agora = self.atualizar_instante(db)
            r = Revisao(db, self._ver(db, anterior, agora), self._ver(db, atual, agora),
                        ler=lambda codigo: self._ver(db, codigo, agora))
            a, b = rodadas.selecionar(r, agora, referencia, candidata, pedido_referencia, pedido_candidata)
            resultado = rodadas.comparar(a, b)
            fim = self.atualizar_instante(db)
            acesso.exigir(db, self._sessao, fim, "ler")
            if b["estado"] == "revisao" and fim >= b["validade"]:
                resultado["candidata"]["expirou"] = True
                resultado["resumo"]["recuperaveis"] = 0
                for linha in resultado["linhas"]:
                    linha["incluivel"] = False
            return resultado

    def revisoes(self):
        from packages.agents.analise import revisoes
        with self._conexao() as db:
            agora = self.atualizar_instante(db)
            linhas = revisoes(db, lambda codigo: self._ver(db, codigo, agora), agora)
            return [turnos.projetar(self.pasta, s) for s in linhas]

    def conferir_tentativa(self, anterior, atual, rodada, codigo):
        """Verifica um identificador inteiro em uma rodada explícita, sem novo despacho."""
        if (type(rodada) is not int or not 1 <= rodada < 2**63 or type(codigo) is not str
                or not re.fullmatch("[a-f0-9]{64}", codigo)):
            raise ValueError("Informe o número da rodada e o identificador completo.")
        s = self.analise(anterior, atual, rodada=rodada)
        for tentativa in s.get("tentativas", []):
            for campo in ("reserva", "recibo"):
                if tentativa.get(campo) == codigo:
                    # Uma reserva identifica a tentativa, inclusive quando não há recibo.
                    return dict(tipo=campo, rodada=rodada, estado_rodada=s["estado"], equipe=s["equipe"],
                                versao=s["versao"], numero=tentativa["numero"], etapa=tentativa["etapa"],
                                provedor=tentativa["provedor"], regra=tentativa["modelo"],
                                executor=tentativa["executor"], revisao_executor=tentativa["revisao_executor"],
                                modelo_ia=tentativa["modelo_ia"], desfecho=tentativa["estado"],
                                **{k: tentativa[k] for k in ("triagem", "estado_triagem", "classificados", "altas",
                                                             "treino", "resumo_treino")
                                   if k in tentativa},
                                tem_recibo=tentativa["recibo"] is not None, duracao_ms=tentativa["duracao_ms"])
        raise ValueError("Identificador ausente na rodada indicada.")

    def exportar_analise(self, anterior, atual, destino, *, rodada=None, pedido=None):
        from packages.core.arquivos import exportar_analise
        from packages.agents.analise import Revisao
        with self._conexao("exportar", "exportar_analise", validar_identificador(anterior) + "/" + validar_identificador(atual)) as db:
            agora = self.atualizar_instante(db)
            r = Revisao(db, self._ver(db, anterior, agora), self._ver(db, atual, agora),
                        ler=lambda codigo: self._ver(db, codigo, agora))
            s = r.operar(agora, None, None, None, rodada, None)
            if s is None or (pedido is not None and pedido != s["pedido"]):
                raise PermissionError("Revisão ausente ou desatualizada.")
            exportar_analise(destino, s)
            return dict(exportados=len(s["achados"]), rodada=s["rodada"])

    def exportar(self, codigo, destino, *, pedido=None):
        from packages.core.arquivos import exportar
        with self._conexao("exportar", "exportar", validar_identificador(codigo)) as db:
            s = self._ver(db, codigo, self.atualizar_instante(db))
            if pedido is not None and pedido != s["pedido"]:
                raise PermissionError("Relatório desatualizado.")
            exportar(destino, s)
            return dict(exportados=len(s["resultados"]))
