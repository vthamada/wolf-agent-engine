"""Leitura das prioridades humanas aprovadas e dos resultados de métodos locais."""

_NOMES = {None: "Desativada", "regra:impacto": "Impacto", "bayes:padrao": "Bayes padrão",
          "bayes:cauteloso": "Bayes cauteloso", "vizinhos:k3": "3 vizinhos", "vizinhos:k5": "5 vizinhos"}


def _linha(tipo, r):
    def nome(etapa):
        titulo = _NOMES[r[etapa]]
        treino = r.get("treinos", {}).get(etapa)
        return f"{titulo} · T{treino}" if treino is not None else titulo

    return (tipo, nome("integridade"), nome("variacao"), r["altas_no_topo"], r["acertos_altas"],
            r["falsos_positivos"], r["falsos_negativos"], r["altas_sem_classe"], r["sem_classe"])


def _legenda(s):
    from apps.desktop.mesa import _ETAPAS
    origens = {t["etapa"]: t["treino"] for t in s.get("tentativas", [])
               if "treino" in t and t["estado"] == "confirmada"}
    metodos = " · ".join(f'{_ETAPAS[etapa]} com treino {numero}' for etapa, numero in origens.items())
    gravada = "Gravada usa os recibos." + (f" {metodos}." if origens else "")
    return ("Original mantém a ordem dos achados. " + gravada +
            " As 36 combinações usam os métodos padrão, sem treino do projeto.")


def _detalhe(r):
    if r["falhas"]:
        return "Resultado incompleto. Houve falha na etapa " + ", ".join(r["falhas"]) + "."
    return (f'{r["classificados"]} classificados. Entre eles, {r["falsos_positivos"]} normais marcados como altos '
            f'e {r["falsos_negativos"]} altos marcados como normais. '
            f'Outros {r["altas_sem_classe"]} altos ficaram sem sugestão.')


def abrir(app, origem, s):
    from tkinter import Frame, StringVar, ttk
    from apps.desktop.janela import BRANCO, NEUTRO, TINTA, VERDE, _botao, _tabela, _texto
    from apps.desktop.mesa import _despachar, _rolagem_horizontal

    fila = app.fila
    tela = app._dialogo("Avaliar métodos de triagem")
    tela.transient(origem)
    tela.resizable(True, True)
    tela.geometry(f"{min(1080, tela.winfo_screenwidth()-40)}x{min(640, tela.winfo_screenheight()-90)}")
    tela.minsize(750, 445)
    cabecalho = Frame(tela, bg=BRANCO)
    cabecalho.pack(fill="x")
    _texto(cabecalho, f'{s["anterior"]} → {s["atual"]}   ·   Rodada {s["rodada"]}', 11, TINTA, True,
           wraplength=380).pack(side="left")

    def fechar(_=None):
        if not app.ocupada:
            tela.destroy()
            if origem.winfo_exists():
                origem.grab_set()
                origem.focus_set()
        return "break"

    def selecionar(_=None):
        ref = tabela.focus()
        if ref in dados:
            r = dados[ref]
            detalhe.config(text=_detalhe(r), fg="#97531a" if r["falhas"] else TINTA)

    def calcular():
        if app.ocupada:
            return
        n = limite.get()
        if not n.isascii() or not n.isdigit() or len(n) > 5 or not 1 <= int(n) <= 10000:
            aviso.config(text="Use um número inteiro entre 1 e 10000.", fg="#97531a")
            return
        recalcular.config(state="disabled")
        campo.config(state="disabled")
        aviso.config(text="Conferindo as prioridades da rodada aprovada…", fg=NEUTRO)
        tabela.delete(*tabela.get_children())
        dados.clear()
        detalhe.config(text="")
        _despachar(app, tela, lambda: fila.avaliar_triagem(s["anterior"], s["atual"], s["rodada"],
                                                          limite=int(n), pedido=s["pedido"]), preencher)

    def preencher(resultado, erro):
        recalcular.config(state="normal")
        campo.config(state="normal")
        if erro:
            aviso.config(text="Não foi possível avaliar. Confira a aprovação, o acesso e a sessão.", fg="#97531a")
            return
        aviso.config(text=f'{resultado["altas_humanas"]} prioridades altas entre {resultado["total"]} achados. '
                     f'Topo considera os primeiros {resultado["topo"]}. '
                     f'Inclusões manuais sem sugestão do agente: {resultado["manuais"]}.', fg=VERDE)
        linhas = [("Original", resultado["original"]), ("Gravada", resultado["registrada"])]
        linhas.extend((str(i), r) for i, r in enumerate(resultado["combinacoes"], 1))
        for nome, r in linhas:
            tags = ("aviso",) if r["falhas"] else ("ok",) if nome == "Gravada" else ()
            ref = tabela.insert("", "end", values=_linha(nome, r), tags=tags)
            dados[ref] = r
        ref = tabela.get_children()[1]
        tabela.focus(ref)
        tabela.selection_set(ref)
        selecionar()

    recalcular = _botao(cabecalho, "Recalcular", calcular, True)
    recalcular.pack(side="right")
    limite = StringVar(tela, value=str(max(1, min(10, s["achados"] // 2))))
    campo = ttk.Spinbox(cabecalho, from_=1, to=10000, textvariable=limite, width=6)
    campo.pack(side="right", padx=10)
    campo.bind("<Return>", lambda _: calcular())
    _texto(cabecalho, "Tamanho do topo", 10, NEUTRO).pack(side="right")
    aviso = _texto(tela, "", 10, VERDE, True, wraplength=700)
    aviso.pack(fill="x", pady=8)
    barra = Frame(tela, bg=BRANCO)
    barra.pack(side="bottom", fill="x", pady=(10, 0))
    _botao(barra, "Voltar", fechar).pack(side="right")
    _texto(barra, _legenda(s), 10, NEUTRO, wraplength=585).pack(side="left")
    detalhe = _texto(tela, "", 10, TINTA, wraplength=690)
    detalhe.pack(side="bottom", fill="x", pady=(8, 0))
    dados = {}
    painel = Frame(tela, bg=BRANCO)
    painel.pack(fill="both", expand=True)
    tabela = _tabela(painel, [("Ordem", 77), ("Integridade", 165), ("Variação", 165), ("Altas no topo", 108),
                             ("Altas certas", 104), ("Falsos altos", 100), ("Altas perdidas", 112),
                             ("Altas sem classe", 129), ("Sem classe", 97)], 12)
    _rolagem_horizontal(painel, tabela)
    tabela.bind("<<TreeviewSelect>>", selecionar)
    tela.protocol("WM_DELETE_WINDOW", fechar)
    tela.bind("<Escape>", fechar)
    calcular()
    return tela
