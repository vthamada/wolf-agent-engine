"""Compara pareceres gravados e permite encaminhar uma omissão para conferência."""

from apps.desktop import mesa
from apps.desktop.painel_lote import _conferir_sessao, _SessaoEncerrada


_FILTROS = ("Só divergências", "Altas ausentes", "Todos os achados")
_SITUACOES = {"so_referencia": "Só na referência", "so_candidata": "Só na candidata",
              "diferente": "Diferente", "igual": "Igual"}
_PAGINA = 100


def referencias(candidata, revisoes):
    if not candidata or candidata["estado"] not in ("revisao", "concluida"):
        return []
    anteriores = (s for s in revisoes if s["estado"] == "concluida" and s["rodada"] < candidata["rodada"]
                  and s["anterior"] == candidata["anterior"] and s["atual"] == candidata["atual"])
    return sorted(anteriores, key=lambda s: s["rodada"], reverse=True)


def _filtrar(linhas, filtro):
    if filtro == _FILTROS[0]:
        return [l for l in linhas if l["divergente"]]
    if filtro == _FILTROS[1]:
        return [l for l in linhas if l["alta_ausente"]]
    return linhas


def _achado(a):
    if a is None:
        return "Sem achado"
    if a["etapa"] == "supervisor":
        return "Manual · " + mesa._MUDANCAS[a["motivo"]]
    return mesa._ETAPAS[a["etapa"]] + " · " + mesa.ROTULOS[a["motivo"]]


def _prioridades(a):
    if not a:
        return "—"
    return " / ".join({"alta": "Alta", "normal": "Normal", None: "—"}[a.get(chave)]
                      for chave in ("prioridade", "prioridade_humana"))


def _linha(l):
    return (l["item"], "Alta ausente" if l["alta_ausente"] else _SITUACOES[l["situacao"]],
            _achado(l["referencia"]), _prioridades(l["referencia"]),
            _achado(l["candidata"]), _prioridades(l["candidata"]))


def _detalhe(l):
    dados = [f'{l["item"]}    ·    {mesa._valor(l, "antes")} → {mesa._valor(l, "depois")}']
    for chave, rotulo in (("referencia", "Referência"), ("candidata", "Candidata")):
        a = l[chave]
        texto = _achado(a)
        if a and a.get("base"):
            texto += f'    ·    Base {a["base"]} com {mesa._exibir(a["valor_base"], "known")}'
        dados.append(f"{rotulo}    ·    {texto}")
    return "\n".join(dados)


def _perfil(s):
    equipe = f'{s["equipe"]} v{s["versao"]}' if s["equipe"] else "Perfis individuais"
    tempo = "Sem medição" if s["duracao_ms"] is None else f'{s["duracao_ms"]} ms'
    if s["sem_tempo"]:
        tempo += f'    ·    Sem medição em {s["sem_tempo"]}'
    tentativas = ("Sem registro" if s["tentativas"] is None
                  else f'{s["tentativas"]} de {s["teto"]}    ·    Saldo {s["saldo"]}')
    linhas = [("Equipe", equipe), ("Base histórica", s["base"] or "Sem base"),
              ("Achados", f'{s["automaticos"]} dos agentes    ·    {s["manuais"]} manuais'),
              ("Tentativas", tentativas), ("Tempo medido", tempo)]
    for etapa in ("integridade", "variacao"):
        nome, p = mesa._ETAPAS[etapa], s["perfis"][etapa]
        efetivo = mesa._PROVEDORES.get(s["provedores"].get(etapa), "Sem registro")
        linhas.extend([(f"{nome} · Regra", mesa._MODELOS[etapa][p["modelo"]]),
                       ("Provedor configurado", mesa._PROVEDORES[p["provedor"]]),
                       ("Provedor efetivo", efetivo), ("Triagem", mesa._metodo(p))])
    return linhas


def _pode_incluir(s, l):
    return bool(s and mesa._editavel(s) and l and l["incluivel"] and l["candidata"] is None)


def abrir(app, candidata, anteriores):
    from tkinter import Frame, messagebox, ttk
    from apps.desktop.janela import BRANCO, NEUTRO, TINTA, VERDE, _botao, _tabela, _texto

    fila, identidade = app.fila, app.identidade
    par = candidata["anterior"], candidata["atual"]
    rodada = candidata["rodada"]
    tela = app._dialogo("Comparar rodadas")
    tela.resizable(True, True)
    tela.geometry(f"{min(1150, tela.winfo_screenwidth()-40)}x{min(715, tela.winfo_screenheight()-80)}")
    tela.minsize(840, 550)
    resultado = None
    pedido = candidata["pedido"]
    filtradas = []
    pagina = 0

    def voltar(_=None):
        if not app.ocupada:
            tela.destroy()
            if app.fila is fila and app.permite("ler"):
                mesa.listar(app, foco=(*par, rodada))
        return "break"

    def selecionada():
        ids = tabela.selection()
        if ids and resultado and not app.ocupada:
            return filtradas[int(ids[0])]

    def selecionar(_=None):
        l = selecionada()
        detalhe.config(text=_detalhe(l) if l else "")
        if incluir:
            pode = resultado and app.permite("decidir") and _pode_incluir(resultado["candidata"], l)
            incluir.config(state="normal" if pode else "disabled")

    def mostrar(n=0):
        nonlocal pagina
        pagina = n
        inicio = pagina * _PAGINA
        fim = min(len(filtradas), inicio + _PAGINA)
        tabela.delete(*tabela.get_children())
        for i in range(inicio, fim):
            l = filtradas[i]
            tabela.insert("", "end", iid=str(i), values=_linha(l), tags=("aviso",) if l["alta_ausente"] else ())
        if inicio < fim:
            tabela.focus(str(inicio))
            tabela.selection_set(str(inicio))
        selecionar()
        posicao.config(text=f"{inicio + 1}–{fim} de {len(filtradas)}" if fim else "Sem achados neste filtro")
        anterior.config(state="normal" if inicio else "disabled")
        seguinte.config(state="normal" if fim < len(filtradas) else "disabled")

    def filtrar(_=None):
        filtradas.clear()
        if resultado:
            filtradas.extend(_filtrar(resultado["linhas"], filtro.get()))
        mostrar()

    def consultar(item=None):
        nonlocal resultado
        if app.ocupada or app.fila is not fila:
            return
        ref = anteriores[referencia.current()]
        resultado = None
        referencia.config(state="disabled")
        filtro.config(state="disabled")
        perfis.delete(*perfis.get_children())
        filtrar()
        aviso.config(text="Conferindo as duas rodadas…", fg=NEUTRO)
        resumo.config(text="")

        def executar():
            atual = pedido
            if item is not None:
                s = fila.analise(*par, "incluir", pedido=pedido, item=item)
                atual = s["pedido"]
            return fila.comparar_rodadas(*par, ref["rodada"], rodada, pedido_referencia=ref["pedido"],
                                         pedido_candidata=atual)

        def concluido(r, erro):
            nonlocal resultado, pedido
            if fila is not app.fila or identidade != app.identidade or isinstance(erro, _SessaoEncerrada):
                app.bloquear()
                return
            if erro:
                aviso.config(text="Volte às revisões e confira os pedidos, o prazo e o acesso antes de continuar.",
                             fg="#97531a")
                return
            resultado = r
            a, b, totais = r["referencia"], r["candidata"], r["resumo"]
            pedido = b["pedido"]
            referencia.config(state="readonly")
            filtro.config(state="readonly")
            resumo.config(text=f'Divergências · {totais["divergentes"]}    |    Só na referência · '
                          f'{totais["so_referencia"]}    |    Só na candidata · {totais["so_candidata"]}    |    '
                          f'Altas ausentes · {totais["altas_ausentes"]}')
            mensagens = []
            if item is not None:
                mensagens.append("Inclusão manual registrada. Confira a prioridade na rodada.")
            if not r["mesma_base"]:
                mensagens.append("Bases diferentes. O histórico também pode alterar os achados.")
            if b["expirou"]:
                mensagens.append("Prazo vencido. Renove na rodada para incluir.")
            elif b["estado"] == "concluida":
                mensagens.append("Rodada aprovada. Apenas consulta.")
            aviso.config(text=" ".join(mensagens) or "Confira os achados antes de decidir na rodada.",
                         fg="#97531a" if not r["mesma_base"] or b["expirou"] else VERDE)
            for (campo, valor), (_, outro) in zip(_perfil(a), _perfil(b)):
                perfis.insert("", "end", values=(campo, valor, outro))
            filtrar()

        mesa._despachar(app, tela, lambda: _conferir_sessao(fila, identidade, executar), concluido)

    def confirmar():
        l = selecionada()
        if not resultado or not app.permite("decidir") or not _pode_incluir(resultado["candidata"], l):
            return
        mensagem = (f'{par[0]} → {par[1]}    ·    Rodada {rodada}\n\n{_detalhe(l)}\n\n'
                    "Incluir esta mudança como achado manual, sem copiar o parecer ou a prioridade da referência?")
        if not messagebox.askyesno("Incluir na rodada", mensagem, parent=tela, default=messagebox.NO):
            return
        if tela.winfo_exists() and app.permite("decidir") and selecionada() is l:
            consultar(l["item"])

    topo = Frame(tela, bg=BRANCO)
    topo.pack(fill="x")
    _texto(topo, f"{par[0]} → {par[1]}    ·    Candidata {rodada}", 11, TINTA, True, wraplength=465).pack(side="left")
    referencia = ttk.Combobox(topo, width=15, state="readonly",
                              values=[f'Rodada {s["rodada"]}' for s in anteriores])
    referencia.current(0)
    referencia.pack(side="right")
    _texto(topo, "Referência aprovada", 10, NEUTRO).pack(side="right", padx=8)
    referencia.bind("<<ComboboxSelected>>", lambda _: consultar())
    resumo = _texto(tela, "", 10, TINTA, True)
    resumo.pack(fill="x", pady=(10, 4))
    aviso = _texto(tela, "", 10, NEUTRO, wraplength=750)
    aviso.pack(fill="x", pady=(0, 10))
    _botao(tela, "Voltar às revisões", voltar).pack(side="bottom", anchor="e", pady=(10, 0))
    abas = ttk.Notebook(tela)
    abas.pack(fill="both", expand=True)
    achados, equipe = (Frame(abas, bg=BRANCO, padx=8, pady=8) for _ in range(2))
    abas.add(achados, text="Achados")
    abas.add(equipe, text="Equipes e consumo")
    _texto(equipe, "Somente tentativas com duração registrada entram na soma. O tempo não estima o preço.",
           10, NEUTRO, wraplength=725).pack(anchor="w", pady=(0, 6))
    perfis = _tabela(equipe, [("Indicador", 190), ("Referência", 345), ("Candidata", 345)], 12)
    mesa._rolagem_horizontal(equipe, perfis)
    barra = Frame(achados, bg=BRANCO)
    barra.pack(fill="x", pady=(0, 6))
    filtro = ttk.Combobox(barra, values=_FILTROS, state="readonly", width=20)
    filtro.current(0)
    filtro.bind("<<ComboboxSelected>>", filtrar)
    filtro.pack(side="left")
    seguinte = _botao(barra, "Próxima", lambda: mostrar(pagina + 1))
    seguinte.pack(side="right")
    anterior = _botao(barra, "Anterior", lambda: mostrar(pagina - 1))
    anterior.pack(side="right", padx=6)
    posicao = _texto(barra, "", 10, NEUTRO)
    posicao.pack(side="right", padx=8)
    incluir = None
    if app.permite("decidir"):
        incluir = _botao(barra, "Incluir na rodada", confirmar, True)
        incluir.pack(side="left", padx=8)
    detalhe = _texto(achados, "", 10, TINTA, wraplength=740)
    detalhe.pack(side="bottom", fill="x", pady=(7, 0))
    _texto(achados, "Prioridade em cada rodada    ·    Sugestão do agente / marca humana    ·    Travessão indica ausência.",
           10, NEUTRO, wraplength=730).pack(side="bottom", fill="x", pady=(5, 0))
    tabela = _tabela(achados, [("Item", 118), ("Situação", 120), ("Referência", 258), ("Prioridade ref.", 122),
                               ("Candidata", 258), ("Prioridade cand.", 137)], 8)
    mesa._rolagem_horizontal(achados, tabela)
    tabela.bind("<<TreeviewSelect>>", selecionar)
    tela.protocol("WM_DELETE_WINDOW", voltar)
    tela.bind("<Escape>", voltar)
    consultar()
    return tela
