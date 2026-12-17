"""Planejamento e acompanhamento de uma seleção local de missões autorizadas."""

from collections import deque
from datetime import datetime
import re
from threading import Event


_MOTIVOS = {
    "concluida": "Processamento concluído. Confira as decisões pendentes na fila.",
    "limite": "Limite de espera atingido. Atualize a lista para continuar.",
    "interrompida": "Processamento interrompido. Retome as missões pausadas na fila.",
    "bloqueada": "Há uma restrição. Confira a missão na fila antes de continuar.",
    "alterada": "Outra operação alterou uma missão. Confira o estado atual antes de continuar.",
}


def _pedidos(plano, selecionadas):
    codigos = set(selecionadas)
    if not 1 <= len(codigos) <= 100 or len(codigos) != len(selecionadas):
        raise ValueError("Selecione de 1 a 100 missões.")
    if any(plano.get(c, {}).get("leitura_recuperavel") for c in codigos):
        raise ValueError("Abra Coleta na fila e confira a leitura interrompida antes de incluí-la na seleção.")
    if any(c not in plano or not plano[c]["elegivel"] for c in codigos):
        raise ValueError("Selecione somente missões disponíveis para processamento.")
    return {c: m["pedido"] for c, m in plano.items() if c in codigos}


def _segundos(texto):
    valor = texto.strip()
    if not re.fullmatch("[0-9]{1,3}", valor) or int(valor) > 300:
        raise ValueError("Informe um número inteiro de 0 a 300 segundos.")
    return int(valor)


def _hora(instante):
    return "—" if instante is None else datetime.fromtimestamp(instante).strftime("%d/%m %H:%M:%S")


def _andamento(evento):
    posicao = f'{evento["codigo"]}    ·    {evento["confirmados"]} de {evento["total"]} resultados'
    if evento["fase"] == "espera":
        return f'{posicao}    ·    Aguardando até {_hora(evento["proximo"])}'
    return f"{posicao}    ·    Processando"


def _resumo(resultado):
    segundos = f'{resultado["espera_ms"] / 1000:.2f}'.replace(".", ",")
    aprovacao = sum(m["estado"] == "aprovacao" for m in resultado["missoes"])
    return (f'{_MOTIVOS[resultado["motivo"]]}\n'
            f'Etapas executadas · {resultado["passos"]}     Espera · {segundos} s     '
            f'Relatórios para aprovação · {aprovacao}')


class _SessaoEncerrada(PermissionError):
    pass


def _conferir_sessao(fila, identidade, operacao):
    # Uma seleção obsoleta também produz PermissionError. Só invalidar a janela
    # inteira se a identidade mudou. Nunca devolver o resumo de uma sessão vencida.
    if fila.identidade() != identidade:
        raise _SessaoEncerrada()
    try:
        return operacao()
    finally:
        if fila.identidade() != identidade:
            raise _SessaoEncerrada()


def abrir(app):
    from tkinter import Frame, StringVar, messagebox, ttk
    from apps.desktop.janela import BRANCO, ESTADOS, NEUTRO, TINTA, VERDE, _botao, _tabela, _texto
    from apps.desktop.mesa import _despachar, _rolagem_horizontal

    fila, identidade = app.fila, app.identidade
    tela = app._dialogo("Processar seleção")
    tela.resizable(True, True)
    tela.geometry(f"{min(1020, tela.winfo_screenwidth()-40)}x{min(600, tela.winfo_screenheight()-95)}")
    tela.minsize(800, 460)
    plano = {}
    parada = Event()
    monitor = None

    def fechar(_=None):
        if not app.ocupada:
            tela.destroy()
            app.atualizar()
        return "break"

    def desenhar(linhas):
        tabela.delete(*tabela.get_children())
        for m in linhas:
            estado = "Aguarda aprovação" if m["estado"] == "aprovacao" else ESTADOS[m["estado"]]
            if m.get("leitura_recuperavel"):
                estado = "Conferir coleta"
            valores = (m["codigo"], f'P{m["prioridade"]}', estado,
                       f'{m["confirmados"]}/{m["total"]}', m["leituras"], _hora(m["proximo"]),
                       "Sim" if m["elegivel"] else "Não", m.get("passos", "—"))
            tabela.insert("", "end", iid=m["codigo"], values=valores,
                          tags=("ok",) if m["elegivel"] else ())

    def selecionar(_=None):
        if not plano or app.ocupada:
            return
        codigos = tabela.selection()
        try:
            pedidos = _pedidos(plano, codigos)
        except ValueError as erro:
            iniciar.config(state="disabled")
            selecao.config(text=str(erro), fg="#97531a" if codigos else NEUTRO)
        else:
            iniciar.config(state="normal")
            selecao.config(text=f"Selecionadas · {len(pedidos)} de 100", fg=VERDE)

    def preparar():
        nonlocal monitor
        plano.clear()
        parada.clear()
        monitor = None
        for w in (atualizar, iniciar, fechar_botao, campo):
            w.config(state="disabled")
        tabela.configure(selectmode="none")
        selecao.config(text="")

    def receber(resultado, erro):
        if monitor is not None:
            tela.after_cancel(monitor)
        if fila is not app.fila or isinstance(erro, _SessaoEncerrada):
            app.bloquear()
            return
        parar.config(state="disabled")
        fechar_botao.config(state="normal")
        atualizar.config(state="normal")
        if erro:
            desenhar([])
            aviso.config(text=("A seleção mudou ou perdeu autorização. Atualize a lista."
                              if isinstance(erro, PermissionError)
                              else "Não foi possível concluir. Confira a fila antes de tentar novamente."), fg="#97531a")
        elif isinstance(resultado, list):
            plano.update((m["codigo"], m) for m in resultado)
            desenhar(resultado)
            campo.config(state="normal")
            tabela.configure(selectmode="extended")
            n = sum(m["elegivel"] for m in resultado)
            aviso.config(text=f"Disponíveis para processamento · {n} de {len(resultado)}", fg=NEUTRO)
            selecionar()
        else:
            # Mostrar apenas o resultado daquela execução. Uma nova seleção
            # depende de nova consulta, inclusive após uma parada.
            desenhar(resultado["missoes"])
            aviso.config(text=_resumo(resultado), fg=VERDE if resultado["motivo"] == "concluida" else TINTA)

    def consultar():
        if app.ocupada:
            return
        preparar()
        desenhar([])
        aviso.config(text="Conferindo missões do projeto…", fg=NEUTRO)
        _despachar(app, tela, lambda: _conferir_sessao(fila, identidade, fila.planejar_lote), receber)

    def interromper():
        parada.set()
        parar.config(state="disabled")
        aviso.config(text="Parada solicitada. Aguardando o encerramento da etapa atual.", fg=NEUTRO)

    def executar():
        nonlocal monitor
        if app.ocupada or not plano:
            return
        try:
            pedidos = _pedidos(plano, tabela.selection())
            espera = _segundos(valor.get())
        except ValueError as erro:
            aviso.config(text=str(erro), fg="#97531a")
            return
        nomes = ", ".join(list(pedidos)[:5])
        if len(pedidos) > 5:
            nomes += f" e mais {len(pedidos) - 5}"
        if not messagebox.askyesno(
                "Processar seleção", f'Projeto · {" / ".join(fila.escopo)}\n'
                f'Missões selecionadas · {len(pedidos)}\n{nomes}\n\n'
                f'Espera total permitida · {espera} s\n'
                "A execução para antes de decisões humanas. Continuar?", parent=tela):
            return
        if not tela.winfo_exists() or app.ocupada or fila is not app.fila:
            return
        selecionadas = [plano[c] for c in pedidos]
        preparar()
        desenhar(selecionadas)
        parar.config(state="normal")
        aviso.config(text="Iniciando processamento…", fg=VERDE)
        eventos = deque(maxlen=1)

        def acompanhar():
            nonlocal monitor
            if eventos and not parada.is_set():
                aviso.config(text=_andamento(eventos.pop()), fg=VERDE)
            monitor = tela.after(100, acompanhar)

        def processar():
            return fila.executar_lote(pedidos, espera=espera, parar=parada.is_set, informar=eventos.append)

        acompanhar()
        _despachar(app, tela, lambda: _conferir_sessao(fila, identidade, processar), receber)

    _texto(tela, "Use Ctrl ou Shift para escolher missões disponíveis. A fila segue a prioridade do projeto.",
           10, NEUTRO, wraplength=740).pack(fill="x")
    _texto(tela, "A espera vale para toda a seleção. Use zero para parar quando não houver trabalho pronto.",
           10, NEUTRO, wraplength=740).pack(fill="x", pady=(0, 10))
    opcoes = Frame(tela, bg=BRANCO)
    opcoes.pack(fill="x", pady=(0, 12))
    _texto(opcoes, "Espera total em segundos").pack(side="left")
    valor = StringVar(tela, value="0")
    campo = ttk.Spinbox(opcoes, from_=0, to=300, textvariable=valor, width=5)
    campo.pack(side="left", padx=8)
    selecao = _texto(opcoes, "", 10, NEUTRO)
    selecao.pack(side="left", padx=8)
    barra = Frame(tela, bg=BRANCO)
    barra.pack(side="bottom", fill="x", pady=(12, 0))
    atualizar = _botao(barra, "Atualizar lista", consultar)
    atualizar.pack(side="left")
    fechar_botao = _botao(barra, "Fechar", fechar)
    fechar_botao.pack(side="right")
    parar = _botao(barra, "Parar", interromper)
    parar.config(state="disabled")
    parar.pack(side="right", padx=8)
    iniciar = _botao(barra, "Iniciar seleção", executar, True)
    iniciar.pack(side="right")
    aviso = _texto(tela, "", 10, NEUTRO, True, wraplength=730, height=2)
    aviso.pack(side="bottom", fill="x", pady=(9, 0))
    lista = Frame(tela, bg=BRANCO)
    lista.pack(fill="both", expand=True)
    tabela = _tabela(lista, [("Missão", 210), ("Ordem", 68), ("Estado", 150), ("Resultados", 94),
                             ("Leituras", 78), ("Espera até", 134), ("Disponível", 98), ("Etapas", 66)], 10)
    _rolagem_horizontal(lista, tabela)
    tabela.bind("<<TreeviewSelect>>", selecionar)
    tela.protocol("WM_DELETE_WINDOW", fechar)
    tela.bind("<Escape>", fechar)
    consultar()
    return tela
