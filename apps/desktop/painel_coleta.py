"""Consulta local de tentativas e recuperação supervisionada de uma leitura."""

from datetime import datetime
import re

_POR_PAGINA = 100
_RESULTADOS = {None: "—", "known": "Conhecido", "missing": "Ausente", "failed": "Falha"}
_LEITURAS = {None: "Sem registro", "known": "Conhecido", "missing": "Ausente", "rate_limited": "HTTP 429"}
_COTAS = {None: "—", "pendente": "Pendente", "incerta": "Incerta", "429": "HTTP 429", "ok": "OK"}
_SITUACOES = {"confirmada": "Confirmada", "limitada": "Limitada", "pendente": "Pendente",
              "incerta": "Incerta", "esgotada": "Esgotada"}
_FILTROS = {
    "Todas": lambda t: True,
    "Cota pendente": lambda t: t["cota"] == "pendente",
    "Incertezas": lambda t: t["situacao"] == "incerta",
    "Sem leitura registrada": lambda t: t["leitura"] is None,
    "HTTP 429": lambda t: t["leitura"] == "rate_limited",
    "Novas tentativas": lambda t: t["numero"] > 1,
    "Dado ausente": lambda t: t["resultado"] == "missing",
    "Falha final": lambda t: t["resultado"] == "failed",
}


def _hora(instante):
    if instante is None:
        return "—"
    return datetime.fromtimestamp(instante).strftime("%d/%m %H:%M:%S")


def _linha(t, limite):
    if not re.fullmatch(r"i[0-9]{2,5}", t["item"]):
        raise ValueError("Referência interna inválida.")
    return (t["item"], f'{t["numero"]}/{limite}', _hora(t["inicio"]),
            "Sim" if t["reserva"] else "Só cota", _LEITURAS[t["leitura"]], _RESULTADOS[t["resultado"]],
            _COTAS[t["cota"]], _hora(t["proximo"]), _SITUACOES[t["situacao"]])


def _resumo(s):
    def contar(chave, singular, plural):
        n = s[chave]
        return f"{n} {singular if n == 1 else plural}"

    return (f'Resultados gravados em {s["confirmados"]} de {s["total"]} itens     ·     '
            + contar("reservas", "reserva", "reservas") + "     ·     "
            + contar("leituras", "leitura observada", "leituras observadas") + "\n"
            + contar("pendentes", "cota pendente", "cotas pendentes") + "     ·     "
            + contar("incertas", "tentativa incerta", "tentativas incertas")
            + f'     ·     Limite de {s["limite"]} tentativas por item')


def _aviso(s):
    agora = s["relogio"]
    texto = f'Posição em {_hora(agora)}. '
    r = _opcao(s, s["tentativas"][-1], True) if s.get("tentativas") else None
    if r and r.get("origem") == "antes_cota":
        return texto + "A resposta tem comprovante. A supervisão pode usar Recuperar leitura para concluir a cota pendente."
    if r and r.get("origem") == "arquivo":
        return texto + "A supervisão pode recuperar a leitura da cópia importada do CSV."
    if s["pendentes"]:
        return texto + "A supervisão precisa verificar a reserva em Reconciliar cota."
    if s["proximo"] is not None and s["proximo"] > agora:
        return texto + f'Espera até {_hora(s["proximo"])}. Faltavam {s["proximo"] - agora} s na consulta.'
    if not s["tentativas"]:
        return texto + "Nenhuma tentativa registrada."
    return texto + "Atualize para consultar novamente. A coleta permanece no estado atual."


def _detalhe(t):
    if t["resultado"] == "failed":
        return "Limite esgotado. O relatório registra uma falha e o valor continua desconhecido."
    if t["resultado"] is not None:
        return ("A consulta confirmou a ausência do dado." if t["resultado"] == "missing"
                else "O valor foi confirmado. Um valor igual a zero também é conhecido.")
    if not t["reserva"]:
        return "A cota foi reservada. Ainda falta o registro da tentativa no executor."
    if t["leitura"] is None:
        return "A reserva consome uma tentativa. Sem registro de leitura, o envio continua incerto."
    if t["leitura"] == "rate_limited":
        return "A fonte devolveu HTTP 429. A tentativa consumiu orçamento e ficou sem resultado final."
    return "A leitura foi observada, mas a tentativa ficou sem resultado confirmado."


def _opcao(dados, t, pode_decidir):
    """Só associar a autorização da fila à tentativa exibida, sem inferi-la da leitura."""
    r = dados.get("recuperavel")
    if not pode_decidir or not r or "proximo" not in r or not t or t["resultado"] is not None:
        return None
    if not t["reserva"] or any(t[k] != r.get(k) for k in ("item", "numero", "leitura")):
        return None
    if not re.fullmatch(r"i[0-9]{2,5}", t["item"]):
        return None
    if not all(isinstance(h, str) and re.fullmatch("[0-9a-f]{64}", h)
               for h in (dados.get("pedido"), r.get("comprovante"))):
        return None
    if r["leitura"] in ("known", "missing") and r["proximo"] is None:
        cota = "ok"
    elif r["leitura"] == "rate_limited" and type(r["proximo"]) is int:
        cota = "429"
    else:
        return None
    situacao = "incerta"
    if r.get("origem") == "arquivo" and cota == "ok":
        cota = None
    elif r.get("origem") == "antes_cota":
        situacao = cota = "pendente"
    elif "origem" in r:
        return None
    return r if (t["situacao"], t["cota"]) == (situacao, cota) else None


def _pergunta(codigo, r, limite):
    if r.get("origem") == "arquivo":
        efeito = "A recuperação usa a cópia importada do CSV."
    elif r.get("origem") == "antes_cota":
        efeito = "A recuperação usa o comprovante da resposta e conclui a cota pendente."
    else:
        efeito = "A recuperação usa o registro existente."
    texto = (f'Recuperar a leitura de {r["item"]} na missão {codigo}?\n'
             f'Tentativa {r["numero"]}/{limite} · {_LEITURAS[r["leitura"]]}\n\n'
             f'{efeito} Não consulta a fonte, '
             'não consome outra tentativa e não aprova o relatório.')
    if r["leitura"] == "rate_limited":
        texto += f'\nO prazo do HTTP 429 será mantido até {_hora(r["proximo"])}.'
        if r["numero"] == limite:
            texto += " O limite foi atingido e o item ficará com falha."
    return texto


def _pagina(tentativas, filtro, referencia, pagina, alvo=None):
    teste = _FILTROS[filtro]
    termo = referencia.strip().lower()
    linhas = [t for t in tentativas if teste(t) and (not termo or t["item"] == termo)]
    total = len(linhas)
    paginas = max(1, (total + _POR_PAGINA - 1) // _POR_PAGINA)
    atual = max(1, min(paginas, pagina))
    if alvo:
        for i, t in enumerate(linhas):
            if (t["item"], t["numero"]) == alvo:
                atual = 1 + i // _POR_PAGINA
                break
    inicio = (atual - 1) * _POR_PAGINA
    return linhas[inicio:inicio + _POR_PAGINA], total, atual, paginas


def abrir(app, codigo):
    from tkinter import Frame, messagebox, ttk
    from apps.desktop.janela import BRANCO, NEUTRO, TINTA, VERDE, _botao, _tabela, _texto
    from apps.desktop.mesa import _despachar, _rolagem_horizontal
    from apps.desktop.painel_lote import _conferir_sessao, _SessaoEncerrada

    fila, identidade = app.fila, app.identidade
    tela = app._dialogo("Coleta   ·   " + codigo)
    tela.resizable(True, True)
    tela.geometry(f"{min(1100, tela.winfo_screenwidth()-40)}x{min(660, tela.winfo_screenheight()-95)}")
    tela.minsize(820, 450)
    dados = None
    atual = 1
    visiveis = []

    def fechar(_=None):
        if not app.ocupada:
            tela.destroy()
            app.atualizar()
        return "break"

    def escolhida():
        indices = tabela.selection()
        if indices and int(indices[0]) < len(visiveis):
            return visiveis[int(indices[0])]

    def confirmar():
        origem = dados
        if app.ocupada or origem is None:
            return
        r = _opcao(origem, escolhida(), app.permite("decidir"))
        if not r or not messagebox.askyesno("Recuperar leitura", _pergunta(codigo, r, origem["limite"]),
                                            parent=tela, default=messagebox.NO):
            return
        if not tela.winfo_exists() or dados is not origem:
            return
        if app.fila is not fila or app.identidade != identidade:
            app.bloquear()
            return
        if app.selecionada == codigo and _opcao(dados, escolhida(), app.permite("decidir")) is r:
            carregar((origem["pedido"], r["comprovante"]))

    def selecionar(_=None):
        t = escolhida()
        if t:
            detalhe.config(text=_detalhe(t))
        if t and _opcao(dados, t, app.permite("decidir")):
            if not acao.winfo_children():
                _botao(acao, "Recuperar leitura", confirmar, True).pack()
        else:
            for filho in acao.winfo_children():
                filho.destroy()

    def exibir(numero=None, alvo=None):
        nonlocal atual, visiveis
        if dados is None:
            return
        if numero is None and alvo is None and dados["tentativas"]:
            r = _opcao(dados, dados["tentativas"][-1], app.permite("decidir"))
            if r:
                alvo = (r["item"], r["numero"])
        visiveis, total, atual, paginas = _pagina(dados["tentativas"], filtro.get(), campo.get(), numero or 1, alvo)
        tabela.delete(*tabela.get_children())
        foco = "0"
        for i, t in enumerate(visiveis):
            tags = {"confirmada": ("ok",), "limitada": ()}.get(t["situacao"], ("aviso",))
            tabela.insert("", "end", iid=str(i), values=_linha(t, dados["limite"]), tags=tags)
            if (t["item"], t["numero"]) == alvo:
                foco = str(i)
        pagina.config(text=f"{total} tentativas   ·   Página {atual} de {paginas}")
        anterior.config(state="normal" if atual > 1 else "disabled")
        seguinte.config(state="normal" if atual < paginas else "disabled")
        if visiveis:
            tabela.focus(foco)
            tabela.selection_set(foco)
            tabela.see(foco)
        else:
            detalhe.config(text="Nenhuma tentativa corresponde aos filtros." if dados["tentativas"] else "")
        selecionar()

    def receber(resultado, erro, alvo):
        nonlocal dados
        if (fila is not app.fila or app.identidade != identidade or isinstance(erro, _SessaoEncerrada)
                or alvo is None and isinstance(erro, PermissionError)):
            app.bloquear()
            return
        atualizar.config(state="normal")
        if erro:
            texto = ("Não foi possível confirmar a recuperação. Atualize a coleta e confira a tentativa."
                     if alvo else "Não foi possível consultar a coleta. Verifique o projeto e atualize.")
            aviso.config(text=texto, fg="#97531a")
            return
        dados = resultado
        resumo.config(text=_resumo(dados))
        prefixo = "Leitura recuperada. " if alvo else ""
        aviso.config(text=prefixo + _aviso(dados), fg="#97531a" if dados["pendentes"] else NEUTRO)
        exibir(None if dados.get("recuperavel") else atual, alvo)

    def carregar(recuperacao=None):
        nonlocal dados, visiveis
        if app.ocupada:
            return
        t = escolhida() if recuperacao else None
        alvo = (t["item"], t["numero"]) if t else None
        dados = None
        visiveis = []
        tabela.delete(*tabela.get_children())
        selecionar()
        for rotulo in (resumo, pagina, detalhe):
            rotulo.config(text="")
        for botao in (atualizar, anterior, seguinte):
            botao.config(state="disabled")
        aviso.config(text="Recuperando leitura…" if recuperacao else "Consultando as tentativas da missão…", fg=NEUTRO)

        def executar():
            if recuperacao:
                fila.recuperar_leitura(codigo, *recuperacao)
            return fila.coleta(codigo)

        _despachar(app, tela, lambda: _conferir_sessao(fila, identidade, executar),
                   lambda r, e: receber(r, e, alvo))

    topo = Frame(tela, bg=BRANCO)
    topo.pack(fill="x")
    atualizar = _botao(topo, "Atualizar coleta", carregar, True)
    atualizar.pack(side="right")
    resumo = _texto(topo, "", 10, VERDE, True)
    resumo.pack(side="left")
    aviso = _texto(tela, "", 10, NEUTRO, wraplength=730)
    aviso.pack(fill="x", pady=8)
    filtros = Frame(tela, bg=BRANCO)
    filtros.pack(fill="x", pady=(0, 9))
    _texto(filtros, "Mostrar").pack(side="left")
    filtro = ttk.Combobox(filtros, values=tuple(_FILTROS), state="readonly", width=24)
    filtro.current(0)
    filtro.pack(side="left", padx=(8, 24))
    filtro.bind("<<ComboboxSelected>>", lambda _: exibir())
    _texto(filtros, "Referência interna").pack(side="left")
    campo = ttk.Entry(filtros, width=11)
    campo.pack(side="left", padx=8)
    campo.bind("<Return>", lambda _: exibir())
    _botao(filtros, "Filtrar", exibir).pack(side="left")

    def limpar():
        campo.delete(0, "end")
        filtro.current(0)
        exibir()

    _botao(filtros, "Limpar", limpar).pack(side="left", padx=6)
    barra = Frame(tela, bg=BRANCO)
    barra.pack(side="bottom", fill="x", pady=(10, 0))
    _botao(barra, "Fechar", fechar).pack(side="right")
    anterior = _botao(barra, "Anterior", lambda: exibir(atual - 1))
    anterior.pack(side="left")
    pagina = _texto(barra, "", 10, NEUTRO)
    pagina.pack(side="left", padx=12)
    seguinte = _botao(barra, "Próxima", lambda: exibir(atual + 1))
    seguinte.pack(side="left")
    rodape = Frame(tela, bg=BRANCO)
    rodape.pack(side="bottom", fill="x", pady=(8, 0))
    acao = Frame(rodape, bg=BRANCO)
    acao.pack(side="right")
    detalhe = _texto(rodape, "", 10, TINTA, wraplength=540)
    detalhe.pack(side="left", fill="x", expand=True)
    painel = Frame(tela, bg=BRANCO)
    painel.pack(fill="both", expand=True)
    tabela = _tabela(painel, [("Referência", 100), ("Tentativa", 85), ("Início", 130), ("Reserva", 82),
                             ("Leitura", 130), ("Resultado", 108), ("Cota", 97), ("Espera até", 130),
                             ("Situação", 105)], 11)
    _rolagem_horizontal(painel, tabela)
    tabela.bind("<<TreeviewSelect>>", selecionar)
    tela.protocol("WM_DELETE_WINDOW", fechar)
    tela.bind("<Escape>", fechar)
    carregar()
    return tela
