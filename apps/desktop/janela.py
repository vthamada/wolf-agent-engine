"""Interface gráfica local. Nenhum servidor HTTP ou provedor remoto é iniciado."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from queue import Empty, SimpleQueue
import sqlite3
from threading import Event
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from packages.missions.equipe import DONOS, PERFIS
from wolf_engine import WorkerBusy
from packages.security.acesso import PERMISSOES
from packages.orchestration.fila import Fila

FUNDO = "#f0f4f3"
TINTA = "#123036"
VERDE = "#096754"
MENTA = "#d5fa86"
NEUTRO = "#536c70"
BRANCO = "#ffffff"
ESTADOS = {"autorizacao": "Autorizar", "pronta": "Pronta", "espera": "Em espera",
           "preparando": "Preparando", "executando": "Em execução",
           "delegada": "Delegada", "coletada": "Coletada", "revisao": "Sob revisão",
           "incerta": "Incerta", "conferida": "Conferida", "aprovacao": "Aprovar",
           "pausada": "Pausada", "concluida": "Concluída", "expirada": "Expirada",
           "cancelada": "Cancelada", "bloqueada": "Bloqueada"}
ACOES = {"autorizar": "Autorizar leitura", "avancar": "Um passo", "processar": "Processar",
         "transferir": "Transferir", "cancelar": "Cancelar", "aprovar": "Aprovar relatório",
         "reconciliar": "Conferir recibo", "reconciliar_cota": "Reconciliar cota",
         "pausar": "Pausar", "retomar": "Retomar", "renovar": "Renovar", "expirar": "Encerrar"}
ROTULOS = {"known": "Conhecido", "missing": "Ausente", "failed": "Falha",
           "rate_limited": "HTTP 429", "consulta_falhou": "Revisar consulta",
           "dado_ausente": "Revisar cadastro", "valor_zero": "Conferir zero"}
ERROS = (ValueError, OSError, sqlite3.Error, RuntimeError, KeyError, IndexError, TypeError, OverflowError)


def _texto(pai, texto, tamanho=10, cor=TINTA, negrito=False, **kw):
    return tk.Label(pai, text=texto, font=("Segoe UI", tamanho, "bold" if negrito else "normal"),
                    anchor="w", justify="left", fg=cor, bg=pai["bg"], **kw)


def _botao(pai, texto, comando, forte=False):
    return tk.Button(pai, text=texto, command=comando, font=("Segoe UI", 10, "bold"),
                     cursor="hand2", relief="flat", bd=0, padx=12, pady=7,
                     fg=BRANCO if forte else VERDE, bg=VERDE if forte else "#e5f1ec",
                     activebackground=MENTA, activeforeground=TINTA)


def _tabela(pai, colunas, altura):
    grupo = tk.Frame(pai, bg=BRANCO)
    grupo.pack(fill="both", expand=True)
    t = ttk.Treeview(grupo, columns=[k for k, _ in colunas], show="headings",
                     selectmode="browse", height=altura)
    for k, largura in colunas:
        t.heading(k, text=k, anchor="w")
        t.column(k, width=largura, minwidth=40)
    barra = ttk.Scrollbar(grupo, command=t.yview)
    t.configure(yscrollcommand=barra.set)
    barra.pack(side="right", fill="y")
    t.pack(side="left", fill="both", expand=True)
    t.tag_configure("aviso", foreground="#97531a")
    t.tag_configure("ok", foreground=VERDE)
    return t


def _explicar(s):
    if "expirar" in s["acoes"]:
        return "O prazo da missão venceu. Encerre a missão para manter o histórico."
    if s.get("leitura_recuperavel"):
        if s.get("restricao") == "recibo":
            return ("A fonte respondeu e a cota ainda está reservada. "
                    "Abra Coleta para que a supervisão recupere a leitura e confirme a cota.")
        return ("Avançar agora pode reler a fonte e consumir outra tentativa. "
                "Abra Coleta para que a supervisão recupere a leitura já registrada.")
    if s["bloqueio"]:
        return "Aguardando a aprovação de " + s["bloqueio"] + "."
    if "reconciliar_cota" in s["acoes"]:
        return "Há uma reserva pendente. Confira a coleta antes de reconciliar. O custo da reserva será mantido."
    if s.get("restricao") == "concorrencia":
        return "Outra missão tem uma reserva pendente. Confira a cota antes de prosseguir."
    if s["estado"] == "espera":
        hora = datetime.fromtimestamp(s["proximo"]).strftime("%H:%M:%S")
        return f"Próxima tentativa a partir de {hora}. Os itens confirmados estão salvos."
    if s["estado"] == "aprovacao":
        if "aprovar" not in s["acoes"]:
            return "O prazo de aprovação venceu. Renove a revisão e confira o relatório."
        hora = datetime.fromtimestamp(s["validade"]).strftime("%H:%M:%S")
        aviso = "A coleta terminou com falha parcial. " if s["coleta"] == "partial" else ""
        return f"{aviso}Confira o relatório antes de aprovar. Revisão válida até {hora}."
    if s["estado"] == "incerta":
        return "Despacho sem confirmação. Confira o recibo antes de decidir."
    if s["estado"] == "revisao":
        return "Etapa bloqueada. Confira o histórico e a política antes de iniciar uma nova missão."
    if s["coleta"] == "partial":
        return "Coleta parcial. Há falha explícita no relatório."
    return {"autorizacao": "Somente leitura. A origem não será alterada.",
            "concluida": "Relatório aprovado e disponível para exportação.",
            "pausada": "Novos despachos estão suspensos.",
            "cancelada": "Cancelada. Os resultados anteriores foram preservados.",
            "expirada": "Prazo encerrado. Não serão feitas novas consultas."}.get(
                s["estado"], "Processar avança até a próxima espera ou decisão humana.")


class Janela:
    def __init__(self, root, raiz, org="local", projeto="alpha", *, hermes=None):
        self.root, self.raiz = root, Path(raiz)
        self.fila = Fila(raiz, org, projeto, hermes=hermes)
        # Só o lançador pode vincular o canal ao projeto sintético inicial.
        self._laboratorio = (self.fila.pasta.parent, self.fila.escopo)
        self._hermes = hermes
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.ocupada = False
        self.pausa = Event()
        self.selecionada = None
        self.timer = None
        self.identidade = None
        root.configure(bg=FUNDO)
        root.geometry(f"{min(root.winfo_screenwidth() - 42, 1180)}x{min(root.winfo_screenheight() - 95, 780)}")
        root.minsize(1000, 680)
        root.protocol("WM_DELETE_WINDOW", self.fechar)
        estilo = ttk.Style(root)
        estilo.theme_use("clam")
        estilo.configure("Treeview", rowheight=31, font=("Segoe UI", 10),
                         background=BRANCO, fieldbackground=BRANCO, foreground=TINTA, borderwidth=0)
        estilo.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"), background=FUNDO,
                         foreground=NEUTRO, padding=7, relief="flat")
        estilo.map("Treeview", background=[("selected", "#d8f0e5")], foreground=[("selected", TINTA)])
        estilo.configure("TNotebook", background=BRANCO, borderwidth=0)
        estilo.configure("TNotebook.Tab", font=("Segoe UI", 10, "bold"), padding=(12, 8), background=BRANCO)
        estilo.map("TNotebook.Tab", background=[("selected", "#e3f1ec")], foreground=[("selected", VERDE)])
        topo = tk.Frame(root, bg=TINTA, padx=24, pady=12)
        topo.pack(fill="x")
        marca = tk.Canvas(topo, width=35, height=32, bg=TINTA, highlightthickness=0)
        marca.pack(side="left")
        marca.create_polygon(0, 2, 12, 10, 17, 6, 22, 10, 34, 2, 30, 19, 17, 31, 4, 19, fill=MENTA)
        for x in (1, -1):
            marca.create_polygon(17+x*12, 10, 17+x, 17, 17, 26, 17+x*5, 19, 17+x*10, 17, fill=TINTA)
        _texto(topo, "W O L F", 14, BRANCO, True).pack(side="left", padx=10)
        _texto(topo, "AGENT  ENGINE", 9, "#aac3c1").pack(side="left")
        self.projeto = tk.Button(topo, bg=TINTA, fg=MENTA, bd=0, cursor="hand2",
                                 command=self.projetos, font=("Segoe UI", 10, "bold"))
        self.projeto.pack(side="right")
        def menu(rotulo, comando):
            botao = tk.Button(topo, text=rotulo, bg=TINTA, fg=BRANCO, bd=0, padx=9,
                              cursor="hand2", command=comando, font=("Segoe UI", 10))
            botao.pack(side="right")
            return botao
        self.contas = menu("Acessos", self.acessos)
        self.backup = menu("Cópias", self.copias)
        self.rodadas = menu("Revisões", self.revisoes)
        self.equipes = menu("Equipes", self.configurar_times)
        barra = tk.Frame(root, bg=FUNDO, padx=24, pady=16)
        barra.pack(fill="x")
        _texto(barra, "Central de missões", 20, TINTA, True).pack(side="left")
        self.operacoes = [_botao(barra, "Importar CSV", self.importar, True),
                          _botao(barra, "Novo exemplo", self.nova), _botao(barra, "Rodar fila", self.rodada),
                          _botao(barra, "Processar seleção", self.lote)]
        for i, botao in enumerate(self.operacoes):
            botao.pack(side="right", padx=(8 if i + 1 < len(self.operacoes) else 0, 0))
        self.resumo = tk.Frame(root, bg=FUNDO)
        self.resumo.pack(fill="x", padx=24, pady=(0, 16))
        self.totais = []
        for i, titulo in enumerate(("MISSÕES", "AGUARDAM DECISÃO", "CONCLUÍDAS", "LEITURAS")):
            self.resumo.columnconfigure(i, weight=1, uniform="k")
            b = tk.Frame(self.resumo, bg=BRANCO, padx=15, pady=9)
            b.grid(row=0, column=i, sticky="ew", padx=(0 if not i else 8, 0))
            _texto(b, titulo, 9, NEUTRO, True).pack(anchor="w")
            v = _texto(b, "0", 18, VERDE, True)
            v.pack(anchor="w")
            self.totais.append(v)
        self.rodape = _texto(root, "Dados locais · Sem serviços externos", 9, NEUTRO)
        self.rodape.pack(side="bottom", fill="x", padx=24, pady=10)
        corpo = tk.Frame(root, bg=FUNDO)
        corpo.pack(fill="both", padx=24, expand=True)
        esquerda = tk.Frame(corpo, bg=BRANCO, padx=14, pady=12, width=360)
        esquerda.pack(side="left", fill="y", padx=(0, 12))
        esquerda.pack_propagate(False)
        linha = tk.Frame(esquerda, bg=BRANCO)
        linha.pack(fill="x", pady=(0, 10))
        _texto(linha, "Fila do projeto", 13, TINTA, True).pack(side="left")
        _botao(linha, "Atualizar", self.atualizar).pack(side="right")
        self.lista = _tabela(esquerda, [("Missão", 134), ("Estado", 101), ("Itens", 69)], 8)
        self.lista.bind("<<TreeviewSelect>>", self._selecionar)
        self.detalhe = tk.Frame(corpo, bg=BRANCO, padx=18, pady=15)
        self.detalhe.pack(side="left", fill="both", expand=True)
        self.atualizar()
        self.verificacao = self.root.after(3000, self._vigiar)

    def permite(self, permissao):
        return bool(self.identidade and (not self.identidade["protegido"]
                    or self.identidade["papel"] in PERMISSOES[permissao]))

    def configurar_times(self):
        from apps.desktop import painel_times
        if not self.ocupada and self.permite("ler"):
            return painel_times.abrir(self)

    def coleta(self, codigo):
        from apps.desktop import painel_coleta
        if not self.ocupada and self.permite("ler") and self.selecionada == codigo:
            return painel_coleta.abrir(self, codigo)

    def lote(self):
        from apps.desktop import painel_lote
        if not self.ocupada and self.permite("operar"):
            return painel_lote.abrir(self)

    def acessos(self):
        from apps.desktop import operadores
        if not self.ocupada:
            if not self.permite("ler"):
                if operadores.entrar(self.root, self.fila):
                    self.rodape.config(text="Sessão iniciada.")
                    self.atualizar()
            else:
                return operadores.abrir(self)

    def _vigiar(self):
        try:
            if not self.ocupada and self.permite("ler") and self.fila.identidade() != self.identidade:
                self.bloquear()
        except WorkerBusy:
            pass
        except ERROS:
            self.bloquear()
        finally:
            self.verificacao = self.root.after(3000, self._vigiar)

    def _limpar(self):
        if self.timer:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.selecionada = self.atual = None
        self.lista.delete(*self.lista.get_children())
        for total in self.totais:
            total.config(text="—")
        for filho in self.detalhe.winfo_children():
            filho.destroy()

    def bloquear(self):
        self.fila.sair()
        self.identidade = None
        self._limpar()
        for janela in self.root.winfo_children():
            if isinstance(janela, tk.Toplevel):
                janela.destroy()
        for botao in [*self.operacoes, self.rodadas, self.backup, self.equipes]:
            botao.config(state="disabled")
        self.contas.config(text="Entrar")
        self.rodape.config(text="Sessão encerrada.")
        _texto(self.detalhe, "Projeto protegido", 17, TINTA, True).pack(anchor="w", pady=(30, 10))
        _texto(self.detalhe, "Entre com sua conta deste projeto para consultar a fila.", 11, NEUTRO).pack(anchor="w")
        _botao(self.detalhe, "Iniciar sessão", self.acessos, True).pack(anchor="w", pady=18)

    def fechar(self):
        if self.ocupada:
            self.rodape.config(text="Espere a etapa terminar antes de fechar.")
            return
        self.pool.shutdown(wait=False)
        self.root.after_cancel(self.verificacao)
        self.fila.sair()
        self.root.destroy()

    def erro(self, e):
        msg = str(e) if isinstance(e, (ValueError, WorkerBusy)) or (
            isinstance(e, PermissionError) and e.errno is None) else (
            "Escolha outro nome. O destino já existe." if isinstance(e, FileExistsError)
            else "Não foi possível acessar o arquivo ou o banco de dados.")
        messagebox.showerror("WOLF", msg, parent=self.root)

    def executar(self, funcao, mensagem, *, pausavel=False):
        if self.ocupada:
            return
        self.ocupada = True
        self.pausa.clear()
        if pausavel:
            self.progresso = SimpleQueue()
            def solicitar():
                self.pausa.set()
                self.rodape.config(text="Pausa solicitada. Aguardando a confirmação do item atual.")
            parar = _botao(self.detalhe, "Pausar após este item", solicitar, True)
            parar.pack(side="bottom", before=self.abas)
        self.rodape.config(text="Processando a etapa local…")
        tarefa = self.pool.submit(funcao)

        def verificar():
            if not tarefa.done():
                if pausavel and not self.pausa.is_set():
                    ultimo = None
                    try:
                        while True:
                            ultimo = self.progresso.get_nowait()
                    except Empty:
                        pass
                    if ultimo:
                        n, total = ultimo
                        self.rodape.config(text=f"{n} de {total} itens confirmados · {100 * n // total}%")
                self.root.after(80, verificar)
                return
            self.ocupada = False
            try:
                tarefa.result()
                self.rodape.config(text=mensagem)
            except ERROS as exc:
                self.erro(exc)
            self.atualizar()

        verificar()

    def atualizar(self):
        if self.ocupada:
            return
        laboratorio = "  ·  Laboratório Hermes" if self.fila.hermes_disponivel else ""
        self.root.title("WOLF  ·  Central de missões" + laboratorio)
        self.projeto.config(text="Projeto    " + "   /   ".join(self.fila.escopo) + "    ▾")
        try:
            self.identidade = self.fila.identidade()
            if not self.permite("ler"):
                self.bloquear()
                return
            linhas = self.fila.listar()
        except ERROS as exc:
            self._limpar()
            self.erro(exc)
            return
        self.contas.config(text="Acessos" + (f' · {self.identidade["papel"]}' if self.identidade["papel"] else ""))
        self.rodadas.config(state="normal")
        self.equipes.config(state="normal")
        self.backup.config(state="normal" if self.permite("copiar") else "disabled")
        for botao in self.operacoes:
            botao.config(state="normal" if self.permite("operar") else "disabled")
        numeros = (len(linhas), sum(r["dono"] == "supervisor" and not r["bloqueio"] for r in linhas),
                   sum(r["estado"] == "concluida" for r in linhas), sum(r["leituras"] for r in linhas))
        for label, valor in zip(self.totais, numeros):
            label.config(text=valor)
        self.lista.delete(*self.lista.get_children())
        for r in linhas:
            nome = r["codigo"]
            estado = "Bloqueada" if r["bloqueio"] else ESTADOS[r["estado"]]
            self.lista.insert("", "end", iid=nome, values=(nome, estado, f'{r["confirmados"]}/{r["total"]}'))
        if self.selecionada not in self.lista.get_children():
            self.selecionada = linhas[0]["codigo"] if linhas else None
        if self.selecionada:
            self.lista.selection_set(self.selecionada)
            self.lista.see(self.selecionada)
        self.mostrar()

    def _selecionar(self, _):
        if self.lista.selection() and not self.ocupada:
            nome = self.lista.selection()[0]
            if nome != self.selecionada:
                self.selecionada = nome
                self.mostrar()

    def mostrar(self):
        if self.timer:
            self.root.after_cancel(self.timer)
            self.timer = None
        for filho in self.detalhe.winfo_children():
            filho.destroy()
        if not self.selecionada:
            if not self.permite("operar"):
                _texto(self.detalhe, "Fila vazia", 17, TINTA, True).pack(anchor="w", pady=(30, 10))
                _texto(self.detalhe, "Use uma conta de operador para criar uma missão.", 11, NEUTRO).pack(anchor="w")
                return
            _texto(self.detalhe, "Comece com uma consulta", 17, TINTA, True).pack(anchor="w", pady=(30, 10))
            _texto(self.detalhe, "Importe um CSV com as colunas item e valor.\nOu crie um exemplo para testar falhas e delegação.",
                   11, NEUTRO).pack(anchor="w")
            _botao(self.detalhe, "Criar exemplo", self.nova, True).pack(anchor="w", pady=20)
            return
        try:
            s = self.fila.ver(self.selecionada)
        except ERROS as exc:
            self.erro(exc)
            return
        self.atual = s
        titulo = tk.Frame(self.detalhe, bg=BRANCO)
        titulo.pack(fill="x")
        _botao(titulo, "Coleta", lambda: self.coleta(s["codigo"])).pack(side="right")
        _texto(titulo, f'{s["codigo"]}   ·   {ESTADOS[s["estado"]]}', 15, TINTA, True).pack(side="left")
        origem = "Arquivo local" if s["fonte"] == "arquivo" else "Exemplo sintético"
        _texto(self.detalhe, f'{origem}    /    {s["dono"] or "encerrada"}    /    '
               f'{s["leituras"]} leituras    /    {s["chamadas"] if s["chamadas"] is not None else "?"} chamadas simuladas',
               10, NEUTRO).pack(anchor="w")
        cor = "#97531a" if s.get("leitura_recuperavel") else VERDE
        _texto(self.detalhe, _explicar(s), 10, cor, True, wraplength=540).pack(anchor="w", pady=(8, 13))
        barra = tk.Frame(self.detalhe, bg=BRANCO)
        barra.pack(side="bottom", fill="x", pady=(14, 0))
        acoes = s["acoes"].copy()
        if "avancar" in acoes:
            acoes.insert(0, "processar")
        for i, acao in enumerate(acoes):
            _botao(barra, ACOES[acao], lambda a=acao: self.acao(a), i == 0 and acao != "cancelar").pack(
                side="left", padx=(0, 5))
        if s["estado"] == "concluida":
            if self.permite("exportar"):
                _botao(barra, "Exportar CSV", self.exportar, True).pack(side="left")
            _botao(barra, "Comparar", self.comparar).pack(side="left", padx=6)
            if s["fonte"] != "arquivo" and self.permite("operar"):
                _botao(barra, "Equipe simulada", self.equipe).pack(side="left", padx=8)
        instante = {"espera": s["proximo"], "aprovacao": s.get("validade")}.get(s["estado"])
        if instante and instante > s["relogio"]:
            self.timer = self.root.after((instante - s["relogio"]) * 1000 + 100, self.atualizar)
        self.abas = ttk.Notebook(self.detalhe)
        self.abas.pack(fill="both", expand=True)
        linhas = [(r["item"], ROTULOS[r["quality"]], "—" if r["value"] is None else r["value"])
                  for r in s["resultados"]]
        self._aba("Evidências", [("Item", 185), ("Qualidade", 155), ("Valor", 110)], linhas)
        revisoes = [(r["item"], f'P{r["prioridade"]}', ROTULOS[r["motivo"]]) for r in s["propostas"]]
        self._aba("Propostas", [("Item", 165), ("Ordem", 90), ("Motivo", 200)], revisoes)
        historico = [(datetime.fromtimestamp(e["time"]).strftime("%H:%M:%S"),
                      e.get("usuario", "—"), e.get("item", "—"), e.get("attempt", "—"),
                      ROTULOS.get(e.get("outcome"), e.get("acao", ""))) for e in s["trilha"]]
        self._aba("Histórico", [("Hora", 75), ("Conta", 95), ("Referência", 95),
                                 ("Tentativa", 78), ("Evento", 145)], historico)

    def _aba(self, titulo, colunas, linhas):
        conteudo = tk.Frame(self.abas, bg=BRANCO)
        self.abas.add(conteudo, text=f"{titulo}  ·  {len(linhas)}")
        t = _tabela(conteudo, colunas, 6)
        for linha in linhas:
            t.insert("", "end", values=linha, tags=("aviso",) if linha[1] in ("Ausente", "Falha") else ())

    def acao(self, nome):
        if self.ocupada:
            return
        s = self.atual
        if nome in ("processar", "avancar") and s.get("leitura_recuperavel"):
            if not messagebox.askyesno("Leitura sem confirmação",
                                       f'{_explicar(s)}\n\n{ACOES[nome]} · {s["codigo"]} sem recuperar a leitura?',
                                       parent=self.root, default=messagebox.NO):
                return
            if self.atual is not s or not self.permite("operar"):
                return
        if nome in ("aprovar", "cancelar") and not messagebox.askyesno(
                "WOLF", f'{ACOES[nome]} · {s["codigo"]}?', parent=self.root):
            return

        def agir():
            if nome == "processar":
                return self.fila.processar(s["codigo"], s["pedido"], pausa=self.pausa.is_set,
                                           progresso=lambda n, total: self.progresso.put((n, total)))
            return self.fila.agir(s["codigo"], nome, s["pedido"])

        self.executar(agir, "Etapa registrada. Confira o estado atual da missão.", pausavel=nome == "processar")

    def copias(self):
        if self.ocupada:
            return
        from packages.memory.copia import salvar, restaurar
        from packages.security.cifra import disponivel
        from packages.security.cofre import salvar_cifrada, restaurar_cifrada
        tela = self._dialogo("Cópias do projeto")
        _texto(tela, "Uma cópia contém todos os dados deste projeto.\nUse uma pasta local protegida.",
               10, NEUTRO).pack(anchor="w", pady=(0, 12))

        def segredo(novo):
            aviso = "Senha exclusiva da cópia, com pelo menos 15 caracteres." if novo else "Senha da cópia"
            valor = simpledialog.askstring("Cópia cifrada", aviso, parent=tela, show="*")
            if valor is not None and novo:
                confirmar = simpledialog.askstring("Cópia cifrada", "Repita a senha", parent=tela, show="*")
                if confirmar is None:
                    return
                if valor != confirmar or len(valor) < 15 or len(valor.encode("utf-8")) > 256:
                    self.erro(ValueError("Confira as senhas. Use ao menos 15 caracteres e até 256 bytes."))
                    return
            return valor

        def salvar_copia(cifrada=False):
            pai = filedialog.askdirectory(parent=tela, title="Onde salvar a cópia?")
            if pai:
                nome = datetime.now().strftime("wolf-copia-%Y%m%d-%H%M%S")
                if cifrada:
                    senha = segredo(True)
                    if senha is None:
                        return
                    nome += ".wolf"
                    tela.destroy()
                    self.executar(lambda: salvar_cifrada(self.fila, Path(pai) / nome, senha),
                                  f"Cópia cifrada criada · {nome}")
                    return
                tela.destroy()
                self.executar(lambda: salvar(self.fila, Path(pai) / nome), f"Cópia criada · {nome}")

        def restaurar_copia(cifrada=False):
            origem = (filedialog.askopenfilename(parent=tela, filetypes=[("Cópia WOLF", "*.wolf")])
                      if cifrada else filedialog.askdirectory(parent=tela, title="Cópia com manifesto.json"))
            if origem:
                senha = segredo(False) if cifrada else None
                if cifrada and senha is None:
                    return
                destino = filedialog.askdirectory(parent=tela, title="Selecione uma pasta vazia para recuperar")
                if destino:
                    tela.destroy()
                    def abrir():
                        escopo = self.fila.escopo
                        if cifrada:
                            restaurar_cifrada(Path(origem), Path(destino), *escopo, senha)
                        else:
                            restaurar(Path(origem), Path(destino), *escopo)
                        nova = Fila(destino, *escopo)
                        self.fila.sair()
                        self._hermes = None
                        self.raiz, self.fila = Path(destino), nova
                        self.selecionada = None
                    self.executar(abrir, "Cópia restaurada nesta sessão. Reabra com --janela --pasta na nova raiz.")
        if disponivel():
            _texto(tela, "Arquivo .wolf · Guarde a senha separadamente. Não há recuperação de senha.",
                   10, VERDE).pack(anchor="w")
            linha = tk.Frame(tela, bg=BRANCO)
            linha.pack(anchor="w", pady=(8, 12))
            _botao(linha, "Salvar cifrada", lambda: salvar_copia(True), True).pack(side="left")
            _botao(linha, "Restaurar cifrada", lambda: restaurar_copia(True)).pack(side="left", padx=8)
        elif self.identidade["protegido"]:
            _texto(tela, "Cópia cifrada indisponível neste sistema.", 10, NEUTRO).pack(anchor="w")
        if not self.identidade["protegido"]:
            _texto(tela, "Pasta sem criptografia", 10, NEUTRO).pack(anchor="w", pady=(0, 8))
            _botao(tela, "Salvar cópia", salvar_copia).pack(side="left")
            _botao(tela, "Restaurar em pasta vazia", restaurar_copia).pack(side="left", padx=8)
        return tela

    def rodada(self):
        self.executar(self.fila.rodada, "Rodada concluída. Uma etapa por missão disponível.")

    def exportar(self):
        if self.ocupada:
            return
        nome = filedialog.asksaveasfilename(parent=self.root, defaultextension=".csv",
            filetypes=[("Relatório CSV", "*.csv")], initialfile=self.selecionada + "-resultado.csv")
        if nome:
            s = self.atual
            self.executar(lambda: self.fila.exportar(s["codigo"], nome, pedido=s["pedido"]),
                          "Relatório exportado. O arquivo de entrada foi preservado.")

    def revisoes(self):
        if self.ocupada:
            return
        from apps.desktop.mesa import listar
        return listar(self)

    def comparar(self):
        if self.ocupada:
            return
        atual = self.atual["codigo"]
        try:
            nomes = [r["codigo"] for r in self.fila.listar() if r["estado"] == "concluida"
                     and r["codigo"] != atual and (r["fonte"] == "arquivo") == (self.atual["fonte"] == "arquivo")]
        except ERROS as exc:
            self.erro(exc)
            return
        if not nomes:
            messagebox.showinfo("Comparação", "Aprove uma segunda missão da mesma modalidade neste projeto.",
                                parent=self.root)
            return
        janela = self._dialogo("Comparar com " + atual)
        _texto(janela, "Escolha o relatório anterior. A consulta usa os resultados salvos.").pack(anchor="w")
        selecao = ttk.Combobox(janela, values=nomes, state="readonly", width=34)
        selecao.pack(anchor="w", pady=9)
        selecao.current(0)
        resumo = _texto(janela, "", 10, VERDE, True)
        resumo.pack(anchor="w", pady=6)
        def analisar():
            from apps.desktop.mesa import abrir
            anterior = selecao.get()
            janela.destroy()
            abrir(self, anterior, atual)
        _botao(janela, "Analisar em equipe", analisar, True).pack(side="bottom", anchor="e", pady=(10, 0))
        t = _tabela(janela, [("Item", 172), ("Alteração", 120), ("Antes", 100), ("Depois", 100)], 10)

        def atualizar(_=None):
            t.delete(*t.get_children())
            try:
                d = self.fila.comparar(selecao.get(), atual)
            except ERROS as exc:
                self.erro(exc)
                return
            resumo.config(text=f'{len(d["alteracoes"])} alterações   /   {d["iguais"]} iguais   /   {d["total"]} itens')
            for r in d["alteracoes"]:
                valores = ["—" if r[k] is None else r[k] for k in ("antes", "depois")]
                t.insert("", "end", values=(r["item"], r["tipo"].replace("_", " ").capitalize(), *valores))
        selecao.bind("<<ComboboxSelected>>", atualizar)
        atualizar()
        return janela

    def importar(self):
        if not self.ocupada:
            arquivo = filedialog.askopenfilename(parent=self.root, title="Importar CSV com colunas item e valor",
                                                 filetypes=[("Dados CSV", "*.csv")])
            if arquivo:
                self.nova(arquivo)

    def _dialogo(self, titulo):
        janela = tk.Toplevel(self.root, bg=BRANCO, padx=22, pady=18)
        janela.transient(self.root)
        janela.title(titulo)
        janela.resizable(False, False)
        janela.grab_set()
        janela.bind("<Escape>", lambda _: janela.destroy())
        _texto(janela, titulo, 15, TINTA, True).pack(anchor="w", pady=(0, 10))
        return janela

    def _formulario(self, titulo, campos, salvar, campos_comuns=()):
        if self.ocupada:
            return
        janela = self._dialogo(titulo)
        controles = {}
        for nome, legenda, padrao, opcoes in (*campos, *campos_comuns):
            linha = tk.Frame(janela, bg=BRANCO)
            linha.pack(fill="x", pady=4)
            _texto(linha, legenda, 10, NEUTRO, width=24).pack(side="left")
            valor = tk.StringVar(janela, value=padrao)
            controles[nome] = valor
            if opcoes:
                entrada = ttk.Combobox(linha, textvariable=valor, width=27, values=opcoes, state="readonly")
            else:
                entrada = ttk.Entry(linha, textvariable=valor, width=29)
            entrada.pack(side="right")

        def confirmar():
            try:
                salvar({k: v.get() for k, v in controles.items()})
            except ERROS as exc:
                self.erro(exc)
                return
            janela.destroy()
            self.atualizar()

        _botao(janela, "Confirmar", confirmar, True).pack(anchor="e", pady=(14, 0))
        return janela

    def projetos(self):
        def trocar(v):
            escopo = (v["org"], v["projeto"])
            raiz = self.raiz.resolve()
            canal = self._hermes if (raiz, escopo) == self._laboratorio else None
            nova = Fila(raiz, *escopo, hermes=canal)
            self.fila.sair()
            self.fila = nova
            self._limpar()
        org, projeto = self.fila.escopo
        return self._formulario("Abrir ou criar projeto", [
            ("org", "Organização", org, ()), ("projeto", "Projeto", projeto, ())], trocar)

    def nova(self, arquivo=None):
        if self.ocupada:
            return
        usados = set(self.lista.get_children())
        proximo = next(i for i in range(1, len(usados) + 2) if f"lote-{i:03}" not in usados)
        campos = [("codigo", "Código da missão", f"lote-{proximo:03}", ()),
                  ("prioridade", "Prioridade", "2", ("1", "2", "3")),
                  ("depende", "Aguardar missão", "Nenhuma", ("Nenhuma", *self.lista.get_children())),
                  ("perfil", "Triagem", "qualidade", ("qualidade", "disponibilidade"))]
        if arquivo is None:
            campos.extend([
                ("fonte", "Falha da fonte", "transitoria", ("nenhuma", "transitoria", "permanente")),
                ("modo", "Conferência", "deterministico", ("deterministico", "central", "delegado")),
                ("adaptador", "Coleta", "direto", ("direto", "eventos")),
                ("rota", "Revisão simulada", "direto", ("direto", "eventos", "direto / eventos", "eventos / direto")),
                ("teto", "Teto de unidades", "3", ("0", "1", "2", "3"))])
            opcoes = [f"{p} / {m}" for p in ("direto", "eventos") for m in ("sim-a", "sim-b")]
            for nome, perfil in PERFIS.items():
                campos.append((nome, f"Agente · {nome}", f'{perfil["provedor"]} / {perfil["modelo"]}', opcoes))

        def criar(v):
            entrada = dict(arquivo=arquivo, perfil=v["perfil"], prioridade=int(v["prioridade"]),
                           depende=None if v["depende"] == "Nenhuma" else v["depende"])
            if arquivo is None:
                rota = v["rota"].split(" / ")
                perfis = {k: dict(zip(("provedor", "modelo"), v[k].split(" / "))) for k in PERFIS}
                entrada.update(fonte=v["fonte"], modo=v["modo"], adaptador=v["adaptador"],
                               provedor=rota[0], alternativa=rota[1] if len(rota) == 2 else None,
                               teto=int(v["teto"]), perfis=perfis)
            self.selecionada = self.fila.nova(v["codigo"], **entrada)["codigo"]

        return self._formulario("Importar arquivo local" if arquivo else "Nova missão sintética", campos, criar)

    def equipe(self):
        if self.ocupada:
            return
        codigo = self.selecionada
        try:
            s = self.fila.equipe(codigo)
        except ERROS as exc:
            self.erro(exc)
            return
        tela = self._dialogo("Equipe simulada · " + codigo)
        caixa = tk.Frame(tela, bg=BRANCO)
        caixa.pack(fill="both", expand=True)

        def aplicar(acao, nome, pedido, destino=None):
            try:
                mostrar(self.fila.equipe(codigo, acao, nome, pedido, destino))
            except ERROS as exc:
                self.erro(exc)

        def mostrar(e):
            for widget in caixa.winfo_children():
                widget.destroy()
            met = e["metricas"]
            _texto(caixa, f'{met["mensagens"]} mensagens   /   {met["chamadas_simuladas"]} chamadas simuladas'
                   f'   /   {met["unidades"]} unidades sintéticas   /   {met["leituras"]} leituras', 10, VERDE).pack(
                       anchor="w", pady=(4, 14))
            for nome, etapa in e["etapas"].items():
                linha = tk.Frame(caixa, bg=FUNDO, padx=10, pady=9)
                linha.pack(fill="x", pady=4)
                dono, pedido = etapa["dono"], etapa["pedido"]
                perfil = e["perfis"][dono]
                _texto(linha, f'{nome.capitalize()} · {ESTADOS[etapa["estado"]]}\n'
                       f'{dono} / {perfil["provedor"]} / {perfil["modelo"]}', 10).pack(side="left")
                if etapa["estado"] == "pronta":
                    _botao(linha, "Concluir", lambda n=nome, p=pedido: aplicar("concluir", n, p), True).pack(side="right")
                    if nome != "consolidacao":
                        dest = "reserva" if dono != "reserva" else DONOS[nome]
                        _botao(linha, "Transferir", lambda n=nome, p=pedido, d=dest: aplicar(
                            "transferir", n, p, d)).pack(side="right", padx=6)
            _texto(caixa, "Mensagens entregues", 11, TINTA, True).pack(anchor="w", pady=(12, 6))
            tabela = _tabela(caixa, [("Etapa", 130), ("Origem", 120), ("Destino", 120), ("Referências", 145)], 5)
            for msg in e["mensagens"]:
                tabela.insert("", "end", values=(msg["etapa"], msg["de"], msg["para"],
                                               ", ".join(msg["referencias"]) or "—"))
            if e["estado"] == "ativa":
                nome = next(n for n, t in e["etapas"].items() if t["estado"] == "pronta")
                _botao(caixa, "Cancelar equipe", lambda: aplicar(
                    "cancelar", nome, e["etapas"][nome]["pedido"])).pack(anchor="e", pady=(10, 0))

        mostrar(s)
        return tela


def iniciar(raiz, org, projeto, *, hermes=None):
    root = tk.Tk()
    try:
        Janela(root, raiz, org, projeto, hermes=hermes)
    except ERROS:
        messagebox.showerror("WOLF", "Confira o projeto e a pasta de dados. Nenhuma missão foi reiniciada.",
                             parent=root)
        root.destroy()
        return 2
    root.mainloop()
    return 0
