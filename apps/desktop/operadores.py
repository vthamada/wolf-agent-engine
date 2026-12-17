"""Telas de acesso local. A fila valida a identidade e cada permissão."""

from datetime import datetime
import sqlite3


_PAPEIS = ("operador", "supervisor", "auditor", "gestor")
_COMANDOS = {
    "analise_criar": "Criar revisão", "analise_reiniciar": "Reiniciar revisão",
    "analise_passo": "Um passo", "analise_processar": "Processar",
}
_MARCOS = {
    "reserva_integridade": ("Reserva · Integridade", "Reservada"),
    "reserva_variacao": ("Reserva · Variação", "Reservada"),
    "parecer_integridade": ("Parecer · Integridade", "Registrado"),
    "parecer_variacao": ("Parecer · Variação", "Registrado"),
    "consolidacao": ("Consolidação", "Registrada"),
}
_ERROS = (ValueError, OSError, sqlite3.Error, RuntimeError, KeyError, TypeError, OverflowError)
_PROTECAO = (
    "Ativar a proteção é irreversível neste projeto. O aplicativo passará a exigir acesso. "
    "Bancos e cópias anteriores continuam em claro. Novas cópias exigem Windows com CNG.\n\n"
    "Guarde a senha do gestor inicial. Depois crie um operador e um supervisor em contas distintas."
)


def _acoes(identidade):
    if identidade.get("protegido") is False:
        return ("proteger",)
    papel = identidade.get("papel")
    if identidade.get("protegido") is not True or not identidade.get("nome") or papel not in _PAPEIS:
        return ()
    acoes = ("senha", "sair")
    if papel in ("gestor", "auditor"):
        acoes += ("trilha",)
    if papel == "gestor":
        acoes += ("criar", "suspender", "reativar", "redefinir")
    return acoes


def _validar_senha(senha, confirmacao):
    if type(senha) is not str or not 15 <= len(senha) <= 256 or len(senha.encode("utf-8")) > 256:
        raise ValueError("Use pelo menos 15 caracteres e no máximo 256 bytes em UTF-8.")
    if senha != confirmacao:
        raise ValueError("As duas senhas devem coincidir.")


def _alterar(fila, sessao, acao, nome, *, papel=None, senha=None, confirmacao=None, confirmado=False):
    """Retorna True quando a troca da própria senha exige nova entrada."""
    if acao not in _acoes(sessao) or sessao != fila.identidade():
        raise PermissionError("Ação indisponível nesta sessão.")
    if acao in ("criar", "proteger", "senha", "redefinir"):
        _validar_senha(senha, confirmacao)
    if acao == "proteger" and confirmado is True:
        fila.proteger(nome, senha)
    elif acao == "criar" and papel in _PAPEIS:
        fila.operador("criar", nome, papel=papel, senha=senha)
    elif acao in ("suspender", "reativar") and nome != sessao["nome"] and confirmado is True:
        fila.operador(acao, nome)
    elif (acao == "senha" and nome == sessao["nome"]) or (acao == "redefinir" and nome != sessao["nome"]):
        fila.operador("senha", nome, senha=senha)
        return acao == "senha"
    else:
        raise PermissionError("Escolha uma operação disponível e confirme.")
    return False


def _instante(valor):
    return datetime.fromtimestamp(valor).strftime("%d/%m/%Y %H:%M:%S") if valor is not None else "—"


def _eventos(eventos):
    # A fila fornece os eventos mais recentes primeiro, inclusive no mesmo segundo.
    linhas, encerrados = [], set()
    for e in sorted(eventos, key=lambda e: e["instante"], reverse=True)[:100]:
        acao, alvo, resultado = e["acao"], e["alvo"] or "—", e["resultado"]
        if acao in _COMANDOS or acao in _MARCOS:
            par, _, comando = alvo.rpartition("@")
            if comando.isdecimal():
                par, _, rodada = par.partition("#")
                alvo = f"@{comando} " + (f"· R{rodada} " if rodada else "") + f"· {par}"
            if acao in _COMANDOS:
                chave = e["usuario"], acao, e["alvo"]
                if resultado == "iniciada":
                    # Não deduzir interrupção nem associar comandos antigos sem identificador.
                    resultado = "Sem desfecho" if comando.isdecimal() and chave not in encerrados else "Iniciado"
                else:
                    encerrados.add(chave)
                    resultado = {"concluida": "Finalizado", "negada": "Negado", "erro": "Erro"}.get(resultado, resultado)
                acao = _COMANDOS[acao]
            else:
                acao, salvo = _MARCOS[acao]
                resultado = {"concluida": salvo, "erro": "Falhou"}.get(resultado, resultado)
        linhas.append((_instante(e["instante"]), e["usuario"], acao, alvo, resultado))
    return linhas


def _campo(pai, titulo, *, oculto=False, opcoes=()):
    from tkinter import Frame, ttk
    from apps.desktop.janela import NEUTRO, _texto

    linha = Frame(pai, bg=pai["bg"])
    linha.pack(fill="x", pady=4)
    _texto(linha, titulo, 10, NEUTRO, width=22).pack(side="left")
    if opcoes:
        entrada = ttk.Combobox(linha, values=opcoes, state="readonly", width=32)
        entrada.current(0)
    else:
        entrada = ttk.Entry(linha, width=34, show="*" if oculto else "", exportselection=False)
    entrada.pack(side="right", fill="x", expand=True)
    return entrada


def _ler_senha(entrada):
    try:
        return entrada.get()
    finally:
        entrada.delete(0, "end")


def _autenticar(fila, nome, campo):
    try:
        sucesso = fila.entrar(nome, _ler_senha(campo))
        return sucesso is not False and fila.identidade()["nome"] == nome
    except _ERROS:
        return False


def entrar(root, fila) -> bool:
    """Solicita uma sessão para este projeto. Cancelar mantém o acesso bloqueado."""
    from tkinter import Frame, Toplevel
    from apps.desktop.janela import BRANCO, NEUTRO, _botao, _texto

    ok = False
    tela = Toplevel(root, bg=BRANCO, padx=22, pady=18)
    if root.winfo_viewable():
        tela.transient(root)
    tela.title("Entrar · WOLF")
    tela.resizable(False, False)
    _texto(tela, "Entrar no projeto", 15, negrito=True).pack(anchor="w")
    _texto(tela, " / ".join(fila.escopo), 10, NEUTRO).pack(anchor="w", pady=(2, 14))
    nome = _campo(tela, "Nome de acesso")
    senha = _campo(tela, "Senha", oculto=True)
    aviso = _texto(tela, "", 10, "#97531a", wraplength=400)
    aviso.pack(anchor="w", pady=8)

    def enviar(_=None):
        nonlocal ok
        ok = _autenticar(fila, nome.get().strip(), senha)
        if ok:
            tela.destroy()
        else:
            aviso.config(text="Acesso recusado. Confira os dados ou aguarde para tentar novamente.")
            senha.focus_set()

    barra = Frame(tela, bg=BRANCO)
    barra.pack(fill="x")
    _botao(barra, "Entrar", enviar, True).pack(side="right")
    _botao(barra, "Cancelar", tela.destroy).pack(side="right", padx=8)
    tela.bind("<Escape>", lambda _: tela.destroy())
    tela.bind("<Return>", enviar)
    tela.grab_set()
    nome.focus_set()
    root.wait_window(tela)
    return ok


def abrir(app):
    """Usa uma janela modal. As contas e os eventos pertencem apenas ao projeto atual."""
    from tkinter import Frame, messagebox
    from apps.desktop.janela import BRANCO, NEUTRO, VERDE, _botao, _tabela, _texto

    if app.ocupada:
        return
    fila = app.fila
    tela = app._dialogo("Acessos")
    _texto(tela, " / ".join(fila.escopo), 10, NEUTRO).pack(anchor="w")
    painel = Frame(tela, bg=BRANCO)
    painel.pack(fill="both", expand=True, pady=(10, 0))

    def sair():
        tela.destroy()
        app.bloquear()

    def pagina(titulo):
        for filho in painel.winfo_children():
            filho.destroy()
        _texto(painel, titulo, 12, VERDE, True).pack(anchor="w", pady=(0, 10))

    def barra():
        linha = Frame(painel, bg=BRANCO)
        linha.pack(fill="x", pady=(12, 0))
        return linha

    def falha():
        if tela.winfo_exists():
            messagebox.showerror("Acessos", "Operação indisponível. Confira a sessão e os dados de acesso.", parent=tela)

    def aplicar(sessao, acao, nome, **dados):
        if not tela.winfo_exists():
            return
        try:
            bloquear = _alterar(fila, sessao, acao, nome, **dados)
        except _ERROS:
            falha()
            return
        if bloquear:
            sair()
            return
        app.atualizar()
        if tela.winfo_exists():
            inicio("Alteração salva.")

    def formulario(sessao, acao, nome=None):
        titulos = {"proteger": "Gestor inicial", "criar": "Criar acesso", "senha": "Trocar minha senha",
                   "redefinir": "Redefinir senha"}
        pagina(titulos[acao])
        if acao == "proteger":
            _texto(painel, _PROTECAO, 10, NEUTRO, wraplength=480).pack(anchor="w", pady=(0, 12))
        if nome is None:
            conta = _campo(painel, "Nome de acesso")
            _texto(painel, "Use até 32 caracteres (a–z, 0–9 e hífen). Comece com letra ou número.",
                   9, NEUTRO).pack(anchor="w", pady=(0, 6))
        else:
            _texto(painel, f"Conta · {nome}", 10, negrito=True).pack(anchor="w")
        papel = _campo(painel, "Papel", opcoes=_PAPEIS) if acao == "criar" else None
        a = _campo(painel, "Nova senha", oculto=True)
        b = _campo(painel, "Confirmar senha", oculto=True)
        _texto(painel, "Use ao menos 15 caracteres e até 256 bytes em UTF-8.", 10, NEUTRO).pack(anchor="w", pady=6)
        if acao == "senha":
            _texto(painel, "A troca encerra esta sessão.", 10, NEUTRO).pack(anchor="w")
        aviso = _texto(painel, "", 10, "#97531a")
        aviso.pack(anchor="w")

        def salvar():
            alvo = conta.get().strip() if nome is None else nome
            senha, repetir = _ler_senha(a), _ler_senha(b)
            if not alvo:
                aviso.config(text="Preencha o nome de acesso.")
                return
            try:
                _validar_senha(senha, repetir)
            except ValueError:
                aviso.config(text="Confira o tamanho e digite a mesma senha nos dois campos.")
                a.focus_set()
                return
            if acao == "proteger" and not messagebox.askyesno(
                    "Ativar proteção permanente?", _PROTECAO + "\n\nAtivar agora?", default="no", parent=tela):
                return
            aplicar(sessao, acao, alvo, papel=papel.get() if papel else None,
                    senha=senha, confirmacao=repetir, confirmado=acao == "proteger")

        botoes = barra()
        _botao(botoes, "Voltar", inicio).pack(side="left")
        _botao(botoes, "Ativar proteção" if acao == "proteger" else "Salvar", salvar, True).pack(side="right")
        (conta if nome is None else a).focus_set()

    def trilha():
        try:
            eventos = _eventos(fila.auditoria())
        except _ERROS:
            falha()
            return
        pagina("Trilha do projeto · últimos 100 eventos")
        _texto(painel, "Compare o número do comando (@) e a rodada (R). Uma reserva pode estar sem parecer. "
               "Finalizar o comando não aprova a revisão. Se faltar o desfecho, confira Revisões → Tentativas.",
               10, NEUTRO, wraplength=800).pack(anchor="w", pady=(0, 8))
        tabela = _tabela(painel, [("Data e hora", 157), ("Usuário", 120), ("Ação", 170),
                                  ("Alvo", 245), ("Resultado", 115)], 10)
        registros = {}
        for linha in eventos:
            aviso = linha[-1] in ("Sem desfecho", "Falhou", "Negado", "Erro", "negada", "erro")
            registros[tabela.insert("", "end", values=linha, tags=("aviso",) if aviso else ())] = linha
        detalhe = _texto(painel, "Selecione uma linha para ler o registro completo.", 10, NEUTRO, wraplength=800)
        detalhe.pack(anchor="w", pady=(6, 0))

        def selecionar(_):
            selecao = tabela.selection()
            if selecao:
                detalhe.config(text=" · ".join(registros[selecao[0]]))

        tabela.bind("<<TreeviewSelect>>", selecionar)
        botoes = barra()
        _botao(botoes, "Voltar", inicio).pack(side="left")
        _botao(botoes, "Atualizar", trilha).pack(side="right")

    def contas(sessao):
        linhas = fila.operadores()
        _texto(painel, "Crie um operador e um supervisor em contas distintas.", 10, NEUTRO).pack(
            anchor="w", pady=(0, 10))
        tabela = _tabela(painel, [("Nome", 220), ("Papel", 162), ("Situação", 140)], 6)
        registros = {}
        for r in linhas:
            chave = tabela.insert("", "end", values=(r["nome"], r["papel"], "Ativo" if r["ativo"] else "Suspenso"))
            registros[chave] = r
        botoes = barra()
        _botao(botoes, "Criar acesso", lambda: formulario(sessao, "criar"), True).pack(side="left")
        estado = _botao(botoes, "Suspender", None)
        estado.pack(side="left", padx=6)
        redefinir = _botao(botoes, "Redefinir senha", None)
        redefinir.pack(side="left")

        def selecionar(_=None):
            selecao = tabela.selection()
            alvo = registros.get(selecao[0]) if selecao else None
            if not alvo or alvo["nome"] == sessao["nome"]:
                estado.config(state="disabled")
                redefinir.config(state="disabled")
                return
            nome = alvo["nome"]
            acao = "suspender" if alvo["ativo"] else "reativar"

            def confirmar():
                if messagebox.askyesno("Acessos", f"{acao.capitalize()} a conta {nome}?", parent=tela, default="no"):
                    aplicar(sessao, acao, nome, confirmado=True)

            estado.config(text=acao.capitalize(), state="normal", command=confirmar)
            redefinir.config(state="normal", command=lambda: formulario(sessao, "redefinir", nome))

        tabela.bind("<<TreeviewSelect>>", selecionar)
        selecionar()

    def inicio(mensagem=""):
        try:
            sessao = fila.identidade()
            opcoes = _acoes(sessao)
            if not opcoes:
                sair()
                return
            if "proteger" in opcoes:
                pagina("Projeto sem controle de acesso")
                _texto(painel, _PROTECAO, 10, NEUTRO, wraplength=470).pack(anchor="w")
                botoes = barra()
                _botao(botoes, "Ativar proteção", lambda: formulario(sessao, "proteger"), True).pack(side="left")
            else:
                pagina(f'{sessao["nome"]}  ·  {sessao["papel"]}')
                _texto(painel, "Sessão válida até " + _instante(sessao["validade"]), 10, NEUTRO).pack(
                    anchor="w", pady=(0, 8))
                if "criar" in opcoes:
                    contas(sessao)
                botoes = barra()
                _botao(botoes, "Trocar minha senha", lambda: formulario(sessao, "senha", sessao["nome"])).pack(
                    side="left")
                if "trilha" in opcoes:
                    _botao(botoes, "Trilha do projeto", trilha).pack(side="left", padx=6)
                _botao(botoes, "Encerrar sessão", sair).pack(side="left", padx=6)
            _botao(botoes, "Fechar", tela.destroy).pack(side="right", padx=(16, 0))
            if mensagem:
                _texto(painel, mensagem, 10, VERDE, True).pack(anchor="w", pady=(8, 0))
        except _ERROS:
            falha()
            tela.destroy()

    inicio()
    return tela
