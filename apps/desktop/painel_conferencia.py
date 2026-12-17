"""Conferência opcional dos achados. O controlador decide o que pode ser gravado."""

from datetime import datetime

from packages.orchestration.conferencia import ACOES as MARCAS

_TAMANHO = 100
_ROTULOS = {"alta": "Alta", "normal": "Normal", None: "Pendente"}


def _resumo(s):
    c = s.get("conferencia")
    if not c:
        return "Opcional   ·   Ao marcar o primeiro achado, todos precisarão de conferência antes da aprovação."
    return (f'Conferidos {c["conferidos"]}/{c["total"]}   ·   Pendentes {c["pendentes"]}   ·   '
            f'Altas {c["altas"]}   ·   Normais {c["normais"]}   ·   Divergências {c["divergencias"]}')


def confirmar(s, acao, itens):
    """Pedir confirmação na ativação ou em uma modificação em lote."""
    ativar = not s.get("conferencia")
    if not ativar and len(itens) == 1:
        return None
    if ativar:
        aviso = ("Guarde uma cópia antes de continuar. A primeira marcação exige o WOLF 0.9 ou "
                 "posterior para reabrir o projeto.\n\n"
                 "Todos os achados desta rodada precisarão de uma prioridade humana antes da aprovação, "
                 "mesmo se você desmarcar algum depois.\n\n")
    else:
        aviso = ""
    if acao == "desmarcar":
        return f"Voltar a deixar {len(itens)} achados pendentes de conferência?"
    quem = itens[0] if len(itens) == 1 else f"{len(itens)} achados"
    return aviso + f"Marcar {quem} com prioridade {MARCAS[acao]}?"


def _pendente(achados, depois=-1):
    """Encontra a próxima pendência em todas as páginas, voltando ao início."""
    for i in range(1, len(achados) + 1):
        pos = (depois + i) % len(achados)
        if achados[pos].get("prioridade_humana") is None:
            return pos
    return None


def _alterados(selecao, acao):
    return [r["item"] for r in selecao if r.get("prioridade_humana") != MARCAS[acao]]


def _linha(r, com_base):
    from apps.desktop.mesa import _achado, _PRIORIDADES

    item, motivo, _, *valores = _achado(r, com_base)
    return item, motivo, *valores, _PRIORIDADES[r.get("prioridade")], _ROTULOS[r.get("prioridade_humana")]


def montar(abas, s, editar, agir, alvo=None):
    """Exibe os achados originais e mantém a sugestão ao lado da prioridade humana."""
    import tkinter as tk
    from apps.desktop.janela import BRANCO, NEUTRO, VERDE, _botao, _tabela, _texto
    from apps.desktop.mesa import _rolagem_horizontal

    achados = s["achados"]
    painel = tk.Frame(abas, bg=BRANCO)
    abas.add(painel, text="Conferência")
    _texto(painel, _resumo(s), 10, VERDE, True, wraplength=710).pack(anchor="w", padx=6, pady=4)
    barra = tk.Frame(painel, bg=BRANCO)
    barra.pack(side="bottom", fill="x", pady=3)
    nav = tk.Frame(painel, bg=BRANCO)
    if len(achados) > _TAMANHO:
        nav.pack(side="bottom", fill="x")
    com_base = "base" in s
    colunas = [("Item", 135), ("Motivo", 196)]
    if com_base:
        colunas.append(("Base", 82))
    colunas.extend([("Antes", 85), ("Depois", 85), ("Sugestão", 105), ("Supervisão", 115)])
    tabela = _tabela(painel, colunas, 4)
    tabela.configure(selectmode="extended" if editar else "browse")
    _rolagem_horizontal(painel, tabela)
    botoes = {}
    info = _texto(barra, "", 9, NEUTRO)
    info.pack(side="right", padx=5)

    def selecao():
        return [achados[int(i)] for i in tabela.selection()]

    def atualizar(_=None):
        selecionados = selecao()
        for acao, botao in botoes.items():
            alterados = _alterados(selecionados, acao)
            botao.config(state="normal" if alterados else "disabled")
        if len(selecionados) == 1 and "conferido_em" in selecionados[0]:
            r = selecionados[0]
            hora = datetime.fromtimestamp(r["conferido_em"]).strftime("%d/%m/%Y %H:%M")
            texto = f'{r.get("conferido_por", "Sem conta")}   ·   {hora}'
        elif editar:
            texto = (f"{len(selecionados)} selecionados" if len(selecionados) != 1
                     else "Ctrl ou Shift para selecionar mais")
        else:
            texto = "Somente leitura"
        info.config(text=texto)

    def exibir(pos):
        inicio = pos // _TAMANHO * _TAMANHO
        fim = min(len(achados), inicio + _TAMANHO)
        if not tabela.exists(str(pos)):
            tabela.delete(*tabela.get_children())
            for indice in range(inicio, fim):
                r = achados[indice]
                decidida = r.get("prioridade_humana")
                if decidida and r.get("prioridade") and decidida != r["prioridade"]:
                    tags = ("aviso",)
                else:
                    tags = ("ok",) if decidida else ()
                tabela.insert("", "end", iid=str(indice), values=_linha(r, com_base), tags=tags)
            for w in nav.winfo_children():
                w.destroy()
            if inicio:
                _botao(nav, "Página anterior", lambda: exibir(inicio - _TAMANHO)).pack(side="left")
            if fim < len(achados):
                _botao(nav, "Página seguinte", lambda: exibir(fim)).pack(side="right")
            if len(achados) > _TAMANHO:
                _texto(nav, f"{inicio+1}–{fim} de {len(achados)}", 9, NEUTRO).pack()
        tabela.focus(str(pos))
        tabela.selection_set(str(pos))
        tabela.see(str(pos))
        atualizar()

    def proximo():
        pos = _pendente(achados, int(tabela.focus() or -1))
        if pos is not None:
            exibir(pos)

    def alterar(acao):
        itens = _alterados(selecao(), acao)
        if itens:
            agir(acao, s, itens=itens)

    if editar:
        for acao, valor in MARCAS.items():
            titulo = _ROTULOS[valor] if valor else "Desmarcar"
            botao = _botao(barra, titulo, lambda a=acao: alterar(a))
            botao.pack(side="left", padx=(0, 5))
            botoes[acao] = botao
    pendente = _pendente(achados)
    if pendente is not None:
        _botao(barra, "Próximo pendente", proximo).pack(side="left")
    tabela.bind("<<TreeviewSelect>>", atualizar)
    if achados:
        pos = next((i for i, r in enumerate(achados) if r["item"] == alvo), pendente)
        exibir(0 if pos is None else pos)
    else:
        atualizar()
    return painel
