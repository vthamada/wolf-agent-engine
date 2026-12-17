"""Cobertura das mudanças até a rodada escolhida, com inclusão manual sob confirmação."""

from apps.desktop import mesa
from apps.desktop import painel_rodadas
from apps.desktop.painel_lote import _conferir_sessao, _SessaoEncerrada


_PAGINA = 100
_FILTROS = {"Sem alerta em nenhuma rodada": "sem_alerta", "Só em rodadas anteriores": "anterior",
            "Manuais nesta rodada": "manual", "Dos agentes nesta rodada": "automatica",
            "Todas as mudanças": None}
_SITUACOES = {"sem_alerta": "Sem alerta", "anterior": "Só em anteriores",
              "manual": "Manual", "automatica": "Dos agentes"}


def disponivel(s):
    return bool(s and s["estado"] in ("revisao", "concluida"))


def _filtrar(linhas, filtro):
    situacao = _FILTROS[filtro]
    return [l for l in linhas if situacao is None or l["situacao"] == situacao]


def _itens(s, selecao):
    """Sem seleção implícita ou inclusão parcial de uma seleção mista."""
    if not mesa._editavel(s) or not 1 <= len(selecao) <= _PAGINA:
        return []
    if any(not l["incluivel"] or l["situacao"] not in ("sem_alerta", "anterior") for l in selecao):
        return []
    itens = [l["item"] for l in selecao]
    return itens if len(set(itens)) == len(itens) else []


def _linha(l):
    variacao = l["variacao"]
    delta = "—" if variacao is None else ("+" if variacao > 0 else "") + mesa._exibir(variacao, "known")
    return (l["item"], mesa._MUDANCAS[l["motivo"]], mesa._valor(l, "antes"), mesa._valor(l, "depois"),
            delta, _SITUACOES[l["situacao"]], len(l["historico"]))


def _historico(l, rodadas):
    ocorrencias = {a["rodada"]: a for a in l["historico"]}
    for n in rodadas:
        a = ocorrencias.get(n)
        equipe = "—"
        if a:
            equipe = f'{a["equipe"]} v{a["versao"]}' if a["equipe"] else "Perfis individuais"
        yield (n, equipe, (a["base"] or "Sem base") if a else "—",
               painel_rodadas._achado(a), painel_rodadas._prioridades(a))


def _resumo(s):
    r = s["resumo"]
    return (f'Itens · {r["itens"]}    |    Estáveis · {r["estaveis"]}    |    Mudanças · {r["mudancas"]}'
            f'    |    Disponíveis para inclusão · {r["disponiveis"]}\n'
            f'Sem alerta · {r["sem_alerta"]}    |    Só em anteriores · {r["anteriores"]}'
            f'    |    Manuais · {r["manuais"]}    |    Dos agentes · {r["automaticas"]}')


def _mensagem(s, itens):
    nomes = ", ".join(itens[:4])
    if len(itens) > 4:
        nomes += f" e mais {len(itens) - 4}"
    quantidade = "1 mudança selecionada" if len(itens) == 1 else f"{len(itens)} mudanças selecionadas"
    return (f'{s["anterior"]} → {s["atual"]}    ·    Rodada {s["rodada"]}\n\n{nomes}\n\n'
            "Cada inclusão será manual, sem prioridade. A rodada continuará em revisão.\n\n"
            f"Incluir {quantidade}?")


def abrir(app, selecionada):
    from tkinter import Frame, messagebox, ttk
    from apps.desktop.janela import BRANCO, NEUTRO, TINTA, VERDE, _botao, _tabela, _texto

    fila, identidade = app.fila, app.identidade
    par = selecionada["anterior"], selecionada["atual"]
    rodada = selecionada["rodada"]
    tela = app._dialogo("Cobertura das mudanças")
    tela.resizable(True, True)
    tela.geometry(f"{min(1100, tela.winfo_screenwidth()-40)}x{min(700, tela.winfo_screenheight()-80)}")
    tela.minsize(800, 525)
    resultado = None
    filtradas = []
    pagina = 0
    timer = None

    def voltar(_=None):
        if not app.ocupada:
            tela.destroy()
            if app.fila is fila and app.identidade == identidade and app.permite("ler"):
                mesa.listar(app, foco=(*par, rodada))
        return "break"

    def selecao():
        if resultado and not app.ocupada:
            return [filtradas[int(i)] for i in tabela.selection()]
        return []

    def editar():
        return (mesa._editavel(resultado) and not app.ocupada and app.fila is fila
                and app.identidade == identidade and app.permite("decidir")
                and fila.relogio() < resultado["validade"])

    def verificar_prazo():
        nonlocal timer
        if not mesa._editavel(resultado):
            return
        falta = resultado["validade"] - fila.relogio()
        if falta <= 0:
            consultar(resultado["pedido"])
        else:
            timer = tela.after(int(falta * 1000) + 50, verificar_prazo)

    def selecionar(_=None):
        linhas = selecao()
        historico.delete(*historico.get_children())
        instrucao = "Selecione uma mudança para ver o histórico do item."
        if len(linhas) == 1:
            l = linhas[0]
            instrucao = (f'{l["item"]}    ·    {mesa._valor(l, "antes")} → {mesa._valor(l, "depois")}'
                         f'    ·    {mesa._MUDANCAS[l["motivo"]]}')
            for valores in _historico(l, resultado["rodadas"]):
                historico.insert("", "end", values=valores)
        item.config(text=instrucao)
        dica = instrucao
        if incluir:
            pode = editar() and _itens(resultado, linhas)
            incluir.config(state="normal" if pode else "disabled")
            if editar():
                if not linhas:
                    dica = "Selecione até 100 mudanças com Ctrl ou Shift. Trocar de página ou filtro limpa a seleção."
                elif not pode:
                    dica = "Selecione somente mudanças sem achado nesta rodada."
                else:
                    dica = f'{len(linhas)} na seleção' + (f'    ·    {linhas[0]["item"]}' if len(linhas) == 1 else "")
        detalhe.config(text=dica)

    def mostrar(n):
        nonlocal pagina
        pagina = n
        inicio = pagina * _PAGINA
        fim = min(len(filtradas), inicio + _PAGINA)
        tabela.delete(*tabela.get_children())
        for i in range(inicio, fim):
            l = filtradas[i]
            tabela.insert("", "end", iid=str(i), values=_linha(l), tags=("ok",) if l["incluivel"] else ())
        tabela.yview_moveto(0)
        posicao.config(text=f"{inicio+1}–{fim} de {len(filtradas)}" if fim else "Nenhuma mudança neste filtro")
        anterior.config(state="normal" if inicio else "disabled")
        proxima.config(state="normal" if fim < len(filtradas) else "disabled")
        selecionar()

    def filtrar(_=None):
        nonlocal filtradas
        filtradas = _filtrar(resultado["linhas"], filtro.get()) if resultado else []
        mostrar(0)

    def consultar(pedido, itens=None):
        nonlocal resultado, timer
        if app.ocupada or app.fila is not fila or app.identidade != identidade:
            return
        if timer is not None:
            tela.after_cancel(timer)
            timer = None
        resultado = None
        filtro.config(state="disabled")
        resumo.config(text="")
        aviso.config(text="Conferindo as mudanças e os achados…", fg=NEUTRO)
        filtrar()

        def executar():
            atual = pedido
            if itens:
                s = fila.analise(*par, "incluir-lote", pedido=pedido, itens=itens)
                atual = s["pedido"]
            return fila.cobertura(*par, rodada, pedido=atual)

        def concluido(r, erro):
            nonlocal resultado
            if fila is not app.fila or identidade != app.identidade or isinstance(erro, _SessaoEncerrada):
                app.bloquear()
                return
            if erro:
                aviso.config(text="Volte às revisões e confira a rodada, o prazo e o acesso antes de continuar.",
                             fg="#97531a")
                return
            resultado = r
            resumo.config(text=_resumo(r))
            if r["estado"] == "concluida":
                texto = "Rodada aprovada. Apenas consulta."
            elif r["expirou"]:
                texto = "Prazo vencido. Abra a rodada e use Renovar para incluir mudanças."
            elif not app.permite("decidir"):
                texto = "Apenas consulta. A inclusão manual exige permissão de decisão."
            elif itens:
                texto = f"Inclusões manuais · {len(itens)}. Confira as prioridades na rodada."
            else:
                texto = "Para incluir, escolha mudanças sem achado nesta rodada."
            aviso.config(text=texto, fg="#97531a" if r["expirou"] else VERDE)
            filtro.config(state="readonly")
            filtrar()
            verificar_prazo()

        mesa._despachar(app, tela, lambda: _conferir_sessao(fila, identidade, executar), concluido)

    def confirmar():
        origem = resultado
        itens = _itens(origem, selecao())
        if not itens or not editar():
            return
        if not messagebox.askyesno("Incluir seleção", _mensagem(origem, itens), parent=tela, default=messagebox.NO):
            return
        if not tela.winfo_exists() or origem is not resultado:
            return
        if not editar():
            if fila.relogio() >= origem["validade"]:
                verificar_prazo()
            return
        if itens == _itens(resultado, selecao()):
            consultar(origem["pedido"], itens)

    _texto(tela, f"{par[0]} → {par[1]}    ·    Até a rodada {rodada}", 11, TINTA, True,
           wraplength=720).pack(fill="x")
    resumo = _texto(tela, "", 10, TINTA, True, wraplength=740)
    resumo.pack(fill="x", pady=(6, 4))
    aviso = _texto(tela, "", 10, NEUTRO, wraplength=740)
    aviso.pack(fill="x", pady=(0, 8))
    _botao(tela, "Voltar às revisões", voltar).pack(side="bottom", anchor="e", pady=(8, 0))
    abas = ttk.Notebook(tela)
    abas.pack(fill="both", expand=True)
    mudancas, painel = (Frame(abas, bg=BRANCO, padx=8, pady=8) for _ in range(2))
    abas.add(mudancas, text="Mudanças")
    abas.add(painel, text="Histórico do item")
    item = _texto(painel, "", 10, TINTA, True, wraplength=710)
    item.pack(fill="x")
    _texto(painel, "Rodada selecionada e anteriores aprovadas. Prioridade do agente / marca humana.",
           10, NEUTRO, wraplength=710).pack(fill="x", pady=(4, 8))
    historico = _tabela(painel, [("Rodada", 80), ("Equipe", 165), ("Base", 150),
                                 ("Achado", 300), ("Prioridade", 154)], 10)
    mesa._rolagem_horizontal(painel, historico)
    barra = Frame(mudancas, bg=BRANCO)
    barra.pack(fill="x", pady=(0, 6))
    filtro = ttk.Combobox(barra, values=list(_FILTROS), width=31, state="readonly")
    filtro.current(0)
    filtro.pack(side="left")
    filtro.bind("<<ComboboxSelected>>", filtrar)
    proxima = _botao(barra, "Próxima", lambda: mostrar(pagina + 1))
    proxima.pack(side="right")
    anterior = _botao(barra, "Anterior", lambda: mostrar(pagina - 1))
    anterior.pack(side="right", padx=6)
    posicao = _texto(barra, "", 10, NEUTRO)
    posicao.pack(side="right", padx=6)
    rodape = Frame(mudancas, bg=BRANCO)
    rodape.pack(side="bottom", fill="x", pady=(6, 0))
    incluir = None
    if app.permite("decidir") and selecionada["estado"] == "revisao":
        incluir = _botao(rodape, "Incluir seleção", confirmar, True)
        incluir.pack(side="right", padx=(8, 0))
    detalhe = _texto(rodape, "", 10, NEUTRO, wraplength=565)
    detalhe.pack(side="left", fill="x", expand=True)
    tabela = _tabela(mudancas, [("Item", 145), ("Mudança", 150), ("Antes", 118), ("Depois", 118),
                               ("Diferença", 100), ("Cobertura", 148), ("Achados", 85)], 9)
    tabela.configure(selectmode="extended" if incluir else "browse")
    mesa._rolagem_horizontal(mudancas, tabela)
    tabela.bind("<<TreeviewSelect>>", selecionar)
    tela.protocol("WM_DELETE_WINDOW", voltar)
    tela.bind("<Escape>", voltar)
    consultar(selecionada["pedido"])
    return tela
