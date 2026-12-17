"""Revisão local com base histórica opcional. Só a thread principal atualiza o Tk."""

from datetime import datetime
from pathlib import Path

from extensions.local.analistas import ROTULOS
from wolf_engine import WorkerBusy
from packages.core import VERSAO_EXECUTOR, execucao
from apps.desktop import painel_conferencia
from packages.agents.analise import PADRAO as _PADRAO
from packages.agents.times import usa_hermes

_ETAPAS = {"integridade": "Integridade", "variacao": "Variação", "consolidacao": "Consolidação"}
_PROVEDORES = {"local": "No aplicativo", "processo": "Processo separado", "acp": "ACP simulado",
               "hermes": "Hermes ACP"}
_MODELOS = {"integridade": {"cobertura": "Cobertura", "cadastro": "Cadastro"},
            "variacao": {"robusto": "Robusto", "limiar": "Limiar"}}
_BOTOES = {"criar": "Criar revisão", "passo": "Um passo", "processar": "Processar",
           "aprovar": "Aprovar revisão", "cancelar": "Cancelar revisão",
           "reiniciar": "Iniciar rodada", "renovar": "Renovar", "exportar": "Exportar CSV",
           "resolver": "Resolver reserva"}
_HISTORICO = {"criar": "Rodada criada", "confirmar": "Etapa concluída", "renovar": "Prazo renovado",
              "cancelar": "Rodada cancelada", "aprovar": "Revisão aprovada",
              "incluir": "Inclusão manual", "retirar": "Inclusão desfeita",
              "marcar-alta": "Prioridade alta", "marcar-normal": "Prioridade normal",
              "desmarcar": "Marca desfeita",
              "reservar": "Tentativa reservada", "falhar": "Tentativa sem entrega",
              "resolver": "Reserva encerrada"}
_EXECUTORES = {"wolf-local": "WOLF local", "wolf-processo": "Processo WOLF",
               "wolf-acp": "WOLF ACP", "hermes-acp": "Hermes ACP"}
_TRIAGEM = {None: "Desativada", "regra:impacto": "Regra de impacto",
            "bayes:padrao": "Bayes · Padrão", "bayes:cauteloso": "Bayes · Cauteloso",
            "vizinhos:k3": "Vizinhos · k=3", "vizinhos:k5": "Vizinhos · k=5"}
_PRIORIDADES = {None: "Sem triagem", "alta": "Alta", "normal": "Normal"}
_SEM_TRIAGEM = {"falha": "Falha na triagem", "tempo": "Prazo da triagem esgotado"}
_MIGRACAO = ("Guarde uma cópia antes da primeira reserva de equipe no WOLF 0.13. "
             "Depois, este projeto exigirá a versão 0.13 ou posterior.")
_SEM_HERMES = "Canal Hermes desativado. Abra o laboratório Hermes para executar esta equipe."
_SEM_BASE = "A equipe usa Hermes ACP. Escolha uma base histórica aprovada para iniciar a rodada."
_PREPARANDO = "O WOLF está preparando a sessão Hermes ACP. A nova tentativa ainda não foi reservada."
_FALHAS = {"rejeitada": "O parecer foi recusado.",
           "omitida": "Faltou parte do resultado solicitado.",
           "interrompida": "O fluxo terminou sem confirmar o parecer.",
           "turno_cancelado": "O agente confirmou o cancelamento do turno. A rodada continua aberta.",
           "teto": "O saldo não cobre todos os pareceres pendentes.",
           "tentativas": "O especialista atingiu duas tentativas.",
           "sem_alternativa": "Prazo excedido e nenhum provedor alternativo configurado."}
_SITUACOES = {"reservada": "Sem recibo", "incerta": "Incerta", "confirmada": "Confirmada",
              "tempo": "Prazo excedido", "rejeitada": "Recusada", "cancelada": "Rodada cancelada",
              "omitida": "Resposta omitida", "interrompida": "Fluxo interrompido",
              "turno_cancelado": "Turno cancelado"}
_MUDANCAS = {"entrou": "Novo item", "saiu": "Item fora do lote", "ausente": "Sem valor",
             "falhou": "Falha", "recuperado": "Valor recuperado", "ficou_zero": "Passou a zero",
             "aumentou": "Aumento", "diminuiu": "Redução"}
_CONSULTAS = {"pendente": "Pendente", "sem_base": "Sem referência",
              "respondida": "Respondida", "cancelada": "Cancelada"}


def _metodo(perfil):
    rotulo = _TRIAGEM[perfil.get("triagem")]
    if "treino" in perfil:
        rotulo += f' · Treino {perfil["treino"]}'
    return rotulo


def _restricao_treino(perfis, treinos, par, base):
    """A fila também confere o conteúdo das fontes, inclusive relatórios reimportados."""
    fontes = set(par)
    if base:
        fontes.add(base)
    for etapa, perfil in perfis.items():
        if "treino" not in perfil:
            continue
        numero = perfil["treino"]
        origem = treinos.get(numero)
        if not origem:
            return "Treino indisponível. Atualize as equipes deste projeto."
        if fontes.intersection((origem["anterior"], origem["atual"], origem.get("base"))):
            return (f'{_ETAPAS[etapa]} usa o treino {numero}. Escolha relatórios diferentes dos usados '
                    "no treino, inclusive a base histórica, ou selecione outra equipe.")
    return None


def _pode_treinar(s):
    c = s and s.get("conferencia")
    return bool(c and s["estado"] == "concluida" and not c["pendentes"] and c["altas"] and c["normais"])


def _aviso_treino(s):
    origem = f'{s["anterior"]} → {s["atual"]}   ·   Rodada {s["rodada"]}'
    if s.get("base"):
        origem += f'\nBase histórica · {s["base"]}'
    return (f"{origem}\n\n"
            "O treino usa as prioridades humanas aprovadas para os achados dos especialistas. "
            "Inclusões manuais ficam de fora. Ao menos um especialista precisa ter exemplos "
            "de prioridade alta e normal.\n\n"
            "A amostra ficará fixa neste projeto. Para usá-la, publique uma versão da equipe com Bayes "
            "ou Vizinhos e escolha outros relatórios para a revisão.\n\n"
            "Guarde uma cópia antes de continuar. Criar o primeiro treino exige WOLF 0.12 ou posterior.\n\n"
            "Criar treino local?")


def _restricao_hermes(fila, perfis, base):
    if not usa_hermes(perfis):
        return None
    if fila.hermes_disponivel is not True:
        return _SEM_HERMES
    return None if base else _SEM_BASE


def _restricao_passo(fila, s, acao):
    if not s.get("proximo_provedor") or not usa_hermes(s.get("perfis", {})):
        return None
    if fila.hermes_disponivel is not True:
        if s["proximo_provedor"] == "hermes":
            if s.get("alternativa_disponivel"):
                return "Canal Hermes desativado. A supervisão pode escolher a alternativa antes da reserva."
            return _SEM_HERMES
        if (acao == "processar" and s.get("etapas", {}).get("integridade", "pronta") == "pronta"
                and s["perfis"]["variacao"]["provedor"] == "hermes"):
            return "Canal Hermes desativado. Use Um passo para avançar a etapa local."
    return None


def _editavel(s):
    return bool(s and s["estado"] == "revisao" and not s.get("expirou"))


def _acoes(s):
    if s is None:
        return ("criar",)
    if s["estado"] == "revisao" and s.get("expirou"):
        return ("renovar", "cancelar")
    if s["estado"] == "revisao" and s.get("conferencia", {}).get("pendentes"):
        return ("cancelar",)
    return {"pronta": ("processar", "passo", "cancelar"), "revisao": ("aprovar", "cancelar"),
            "preparando": (), "executando": (), "incerta": ("resolver", "cancelar"), "bloqueada": ("cancelar",),
            "concluida": ("exportar", "reiniciar"), "cancelada": ("reiniciar",)}[s["estado"]]


def _exibir(valor, qualidade):
    if valor is not None:
        return str(valor).replace(".", ",")
    return {"missing": "Ausente", "failed": "Falha", "fora": "Sem registro"}[qualidade]


def _valor(achado, lado):
    return _exibir(achado[lado], achado["qualidade_" + lado])


def _consulta(r):
    resposta = "—"
    if r["estado"] == "respondida":
        resposta = "Sem alerta" if r["motivo"] == "sem_alerta" else ROTULOS[r["motivo"]]
    return (r["item"], _exibir(r["valor_base"], r["qualidade_base"]), _exibir(None, r["origem"]),
            _exibir(r["depois"], "known"), _CONSULTAS[r["estado"]], resposta)


def _executor(registro):
    # O modo ACP por si só não identifica o programa que recebeu a tentativa.
    return _EXECUTORES.get(registro.get("executor"), "Não registrado")


def _situacao(rodada, tentativa):
    if rodada["estado"] == "executando" and tentativa["estado"] == "reservada":
        return "Em execução"
    return _SITUACOES[tentativa["estado"]]


def _detalhe_execucao(registro):
    nome = _executor(registro)
    if registro.get("executor") in _EXECUTORES:
        modelo = registro.get("modelo_ia")
        hermes = registro["executor"] == "hermes-acp"
        triagem = registro.get("triagem") or (None if hermes else modelo)
        if triagem and triagem in _TRIAGEM:
            ia = f"Triagem local · {_metodo(dict(registro, triagem=triagem))}"
            if registro.get("classificados") is not None:
                ia += f'   ·   {registro["altas"]} de {registro["classificados"]} com prioridade alta'
            else:
                ia += "   ·   " + _SEM_TRIAGEM.get(registro.get("estado_triagem"), "Sem classificação confirmada")
            for estado, rotulo in _SEM_TRIAGEM.items():
                total = registro.get("triagens", {}).get(estado)
                if total:
                    ia += f"   ·   {rotulo} ({total})"
            if hermes:
                ia = f"Modelo do executor · {modelo} (simulado)\n{ia}"
        else:
            ia = f"Modelo do executor · {modelo}" if modelo else "Sem modelo de IA"
            if hermes:
                ia += " (simulado)"
        descricao = f'{nome}   ·   Revisão {registro["revisao_executor"]}   ·   {ia}'
    else:
        modo = _PROVEDORES[registro["provedor"]]
        descricao = f"Modo {modo}   ·   Executor, revisão e modelo de IA sem registro."
    if "desfechos" in registro:
        desfechos = registro["desfechos"]
        totais = [f"{rotulo} ({desfechos[k]})" for k, rotulo in _SITUACOES.items() if desfechos.get(k)]
        if totais:
            descricao += "\n" + "   ·   ".join(totais)
    elif registro.get("reserva"):
        recibo = registro.get("recibo")
        descricao += f'\nReserva {registro["reserva"][:12]}…   ·   '
        descricao += f"Recibo {recibo[:12]}…" if recibo else "Sem recibo"
    return descricao


def _rolagem_horizontal(painel, tabela):
    from tkinter import ttk
    barra = ttk.Scrollbar(painel, orient="horizontal", command=tabela.xview)
    barra.pack(side="bottom", fill="x", before=tabela.master)
    tabela.configure(xscrollcommand=barra.set)
    for coluna in tabela["columns"]:
        tabela.column(coluna, minwidth=tabela.column(coluna, "width"))


def _detalhar_selecao(painel, tabela, registros):
    """Mostra a revisão completa sem exigir colunas largas ou outra janela."""
    from apps.desktop.janela import NEUTRO, _texto

    detalhe = _texto(painel, "", 9, NEUTRO, wraplength=700)
    detalhe.pack(side="bottom", fill="x", before=tabela.master, padx=6, pady=4)
    detalhe.bind("<Configure>", lambda e: detalhe.configure(wraplength=max(250, e.width - 10)))
    _rolagem_horizontal(painel, tabela)

    def selecionar(_=None):
        selecao = tabela.selection()
        detalhe.config(text=_detalhe_execucao(registros[int(selecao[0])]) if selecao else "")

    tabela.bind("<<TreeviewSelect>>", selecionar)
    tabela.focus("0")
    tabela.selection_set("0")
    selecionar()


def _aviso_pronta(s, bloqueio=None):
    if not s.get("proximo_provedor"):
        return "Processar avança até a decisão humana."
    texto = bloqueio or "Próxima execução · " + _PROVEDORES[s["proximo_provedor"]]
    if not bloqueio and s.get("redirecionamentos"):
        texto += "    ·    Executor previsto · " + _executor(execucao.identidade(s["proximo_provedor"]))
    if (s.get("etapas", {}).get("integridade") == "pronta"
            and s.get("perfis", {}).get("variacao", {}).get("alternativa") and not bloqueio):
        texto += "\nUse Um passo para decidir a rota de Variação antes da reserva."
    if not s.get("redirecionamentos") and not any(
            t.get("revisao_executor") == VERSAO_EXECUTOR for t in s["tentativas"]):
        texto += "\n" + _MIGRACAO
    return texto


def _alternativa(s):
    if not s or s["estado"] != "pronta" or not s.get("equipe") or not s.get("vigente", True):
        return None
    rota = s.get("alternativa_disponivel")
    if not rota:
        return None
    etapa = next((e for e in ("integridade", "variacao") if s["etapas"][e] == "pronta"), None)
    if not etapa or rota["etapa"] != etapa or any(t["etapa"] == etapa for t in s["tentativas"]):
        return None
    perfil = s["perfis"][etapa]
    if (rota["de"] == s["proximo_provedor"] == perfil["provedor"]
            and rota["para"] == perfil["alternativa"] and rota["para"] in _PROVEDORES
            and rota["modelo"] == perfil["modelo"] and rota["timeout"] == perfil["timeout"]):
        return rota
    return None


def _restricao_rota(fila, s, rota):
    if rota["para"] == "hermes":
        if fila.hermes_disponivel is not True:
            return "Alternativa indisponível. O canal Hermes está desativado."
        if not s.get("base"):
            return _SEM_BASE
    return None


def _aviso_rota(s, rota):
    etapa = rota["etapa"]
    executor = _executor(execucao.identidade(rota["para"]))
    base = f'    ·    Base {s["base"]}' if s.get("base") else ""
    return (f'{s["anterior"]} → {s["atual"]}    ·    Rodada {s["rodada"]}{base}\n'
            f'{s["equipe"]} v{s["versao"]}    ·    {_ETAPAS[etapa]}\n\n'
            f'{_PROVEDORES[rota["de"]]} → {_PROVEDORES[rota["para"]]}\n'
            f'Executor previsto · {executor}\n'
            f'Regra preservada · {_MODELOS[etapa][rota["modelo"]]}    ·    Prazo de {rota["timeout"]} s\n'
            f'Triagem · {_metodo(s["perfis"][etapa])}\n\n'
            "A decisão da supervisão é irreversível nesta rodada. A mudança não inicia o especialista "
            f'nem consome tentativa. Saldo atual · {s["saldo"]} de {s["teto"]}.\n'
            "Se o prazo de execução vencer, a rodada ficará bloqueada.\n\n"
            "Guarde uma cópia. A primeira troca exige o WOLF 0.18 ou posterior para reabrir o projeto.\n\n"
            "Usar a alternativa publicada?")


def _rota_etapa(s, etapa):
    """Distingue a rota prevista de uma tentativa já registrada."""
    perfil = s["perfis"][etapa]
    troca = next((r for r in s.get("redirecionamentos", []) if r["etapa"] == etapa), None)
    usadas = [t for t in s["tentativas"] if t["etapa"] == etapa]
    atual = next((e for e in ("integridade", "variacao") if s["etapas"][e] in ("pronta", "preparando")), None)
    if etapa == atual and s.get("proximo_provedor"):
        provedor = s["proximo_provedor"]
    elif usadas:
        provedor = usadas[-1]["provedor"]
    else:
        provedor = troca["para"] if troca else perfil["provedor"]
    if troca:
        return provedor, f'Supervisão · {_PROVEDORES[troca["de"]]} → {_PROVEDORES[provedor]}'
    if provedor != perfil["provedor"]:
        return provedor, "Alternativa após tentativa"
    return provedor, None


def _motivo_bloqueio(s):
    motivo = s.get("impedimento")
    if motivo == "sem_alternativa" and any(
            r["etapa"] == s["tentativas"][-1]["etapa"] for r in s.get("redirecionamentos", [])):
        return "A alternativa escolhida excedeu o prazo. O provedor principal não será usado nesta rodada."
    return _FALHAS.get(motivo, "")


def _acao_historico(e):
    if e["acao"] == "redirecionar":
        return f'Supervisão · {_PROVEDORES[e["de"]]} → {_PROVEDORES[e["para"]]}'
    return (_HISTORICO.get(e["acao"], "Registro")
            + (f' ({e["quantidade"]})' if "quantidade" in e else "")
            + (" · " + e["referencia"] if "referencia" in e else ""))


def _achado(r, com_base):
    manual = r["etapa"] == "supervisor"
    motivo = (_MUDANCAS if manual else ROTULOS)[r["motivo"]]
    inicio = (r["item"], motivo, "Supervisão" if manual else _ETAPAS[r["etapa"]])
    if com_base:
        inicio += (_exibir(r["valor_base"], "known") if "base" in r else "—",)
    return (*inicio, _valor(r, "antes"), _valor(r, "depois"))


def _triagem(s):
    """A prioridade só muda a ordem nesta aba. Preserva a posição relativa nos dois grupos."""
    from packages.orchestration.prioridades import ordenar

    achados = s["achados"]
    altas = sum(a.get("prioridade") == "alta" for a in achados)
    classificados = sum(a.get("prioridade") is not None for a in achados)
    legenda = (f"{altas} de {classificados} com prioridade alta   ·   {len(achados) - classificados} sem triagem\n"
               "Confira todos os achados antes de aprovar. A triagem local apenas sugere por onde começar.")
    for tentativa in s["tentativas"]:
        falha = _SEM_TRIAGEM.get(tentativa.get("estado_triagem"))
        if falha:
            legenda += f'\n{_ETAPAS[tentativa["etapa"]]} · {falha}. O parecer foi preservado.'
    linhas = []
    for pos, r in enumerate(ordenar(achados), 1):
        item, motivo, etapa, *_ = _achado(r, False)
        perfil = s["perfis"].get(r["etapa"], {})
        linhas.append((pos, item, _PRIORIDADES[r.get("prioridade")], etapa, motivo,
                       _metodo(perfil) if r.get("prioridade") is not None else "—"))
    return linhas, legenda


def _opcoes(fila, par):
    equipes = fila.times()
    return equipes, fila.bases(*par) if equipes else []


def _operar(fila, par, acao, s, perfis=None, destino=None, item=None, equipe=None, base=None, itens=None):
    if base is not None and (equipe is None or acao not in ("criar", "reiniciar")):
        raise PermissionError("A base histórica exige uma nova rodada com equipe publicada.")
    if acao == "atualizar":
        return fila.analise(*par)
    if acao in painel_conferencia.MARCAS and _editavel(s):
        return fila.analise(*par, acao, pedido=s["pedido"], itens=itens)
    if acao in ("incluir", "retirar") and _editavel(s):
        return fila.analise(*par, acao, pedido=s["pedido"], item=item)
    if acao == "redirecionar":
        rota = _alternativa(s)
        if (not rota or item != rota["etapa"] or _restricao_rota(fila, s, rota)
                or any(v is not None for v in (perfis, destino, equipe, itens))):
            raise PermissionError("A alternativa não está disponível para esta etapa.")
        return fila.analise(*par, acao, pedido=s["pedido"], rodada=s["rodada"], item=item)
    if acao not in _acoes(s):
        raise PermissionError("Ação indisponível.")
    if equipe is not None:
        if acao not in ("criar", "reiniciar") or perfis is not None:
            raise PermissionError("A equipe fica fixa durante a rodada.")
        restricao = _restricao_hermes(fila, equipe.get("perfis", {}), base)
        if restricao:
            raise PermissionError(restricao)
        return fila.analise(*par, acao, pedido=s["pedido"] if s else None,
                            equipe=equipe["nome"], versao=equipe["versao"], base=base)
    if acao == "criar":
        return fila.analise(*par, acao, perfis=perfis)
    if acao in ("processar", "passo"):
        restricao = _restricao_passo(fila, s, acao)
        if restricao:
            raise PermissionError(restricao)
    if acao == "exportar":
        atual = fila.analise(*par)
        if not atual or atual["pedido"] != s["pedido"] or atual["estado"] != "concluida":
            raise PermissionError("Relatório alterado.")
        fila.exportar_analise(*par, destino, rodada=s["rodada"], pedido=s["pedido"])
        return atual
    opcoes = {"perfis": perfis} if acao == "reiniciar" else {}
    return fila.analise(*par, acao, pedido=s["pedido"], **opcoes)


def _despachar(app, tela, executar, receber):
    """Uma única solicitação por vez. Somente a operação recebe a fila no executor."""
    if app.ocupada:
        return
    app.ocupada = True

    def verificar():
        if not futuro.done():
            tela.after(75, verificar)
            return
        app.ocupada = False
        if tela.winfo_exists():
            erro = RuntimeError() if futuro.cancelled() else futuro.exception()
            receber(None if erro else futuro.result(), erro)

    try:
        futuro = app.pool.submit(executar)
    except RuntimeError as exc:
        app.ocupada = False
        receber(None, exc)
        return
    tela.after(25, verificar)


def listar(app, *, foco=None):
    """Retoma a rodada vigente ou exporta uma decisão histórica específica."""
    from tkinter import Frame, filedialog, messagebox
    from apps.desktop.janela import ESTADOS, NEUTRO, VERDE, _botao, _tabela, _texto
    from apps.desktop import painel_cobertura, painel_rodadas

    tela = app._dialogo("Revisões do projeto")
    tela.resizable(True, True)
    tela.geometry(f"{min(960, tela.winfo_screenwidth()-50)}x{min(555, tela.winfo_screenheight()-100)}")
    tela.minsize(740, 420)
    fila = app.fila
    topo = Frame(tela, bg=tela["bg"])
    topo.pack(fill="x", pady=(0, 10))
    acoes = Frame(topo, bg=tela["bg"])
    acoes.pack(side="right", padx=(6, 0))
    aviso = _texto(topo, "Conferindo relatórios e histórico…", 10, NEUTRO, wraplength=400)
    aviso.pack(side="left", fill="x", expand=True)
    aviso.bind("<Configure>", lambda e: aviso.configure(wraplength=max(220, e.width - 8)))
    barra = Frame(tela, bg=tela["bg"])
    barra.pack(side="bottom", fill="x", pady=(10, 0))
    lista = Frame(tela, bg=tela["bg"])
    lista.pack(fill="both", expand=True)
    colunas = [("Anterior", 120), ("Atual", 120), ("Rodada", 75),
               ("Estado", 120), ("Achados", 80), ("Atualização", 150)]
    tabela = _tabela(lista, [*colunas, ("Base", 120), ("Respostas", 100)], 11)
    tabela.configure(displaycolumns=[nome for nome, _ in colunas])
    registros = {}

    def fechar(_=None):
        if not app.ocupada:
            tela.destroy()
        return "break"

    def selecionada():
        return registros.get(tabela.focus())

    def retomar():
        s = selecionada()
        if s and s["vigente"] and not app.ocupada:
            fechar()
            abrir(app, s["anterior"], s["atual"])

    def exportar():
        s = selecionada()
        if not s or s["estado"] != "concluida" or app.ocupada:
            return
        nome = filedialog.asksaveasfilename(parent=tela, defaultextension=".csv",
                                           filetypes=[("Revisão CSV", "*.csv")],
                                           initialfile=f"revisao-{s['atual']}-{s['rodada']}.csv")
        if not nome:
            return

        def pronto(info, erro):
            if erro:
                aviso.config(text="Exportação recusada. Confira o destino e a rodada selecionada.", fg="#97531a")
            else:
                aviso.config(text=f"Rodada {info['rodada']} exportada com {info['exportados']} achados.", fg=VERDE)

        _despachar(app, tela, lambda: fila.exportar_analise(s["anterior"], s["atual"], nome,
                                                          rodada=s["rodada"], pedido=s["pedido"]), pronto)

    def avaliar():
        from apps.desktop.painel_avaliacao import abrir as mostrar_avaliacao
        s = selecionada()
        if s and "conferencia" in s and s["estado"] == "concluida" and not app.ocupada:
            mostrar_avaliacao(app, tela, s)

    def comparar():
        s = selecionada()
        if app.ocupada or not lista.winfo_manager() or fila is not app.fila or not app.permite("ler"):
            return
        referencias = painel_rodadas.referencias(s, registros.values())
        if referencias:
            fechar()
            painel_rodadas.abrir(app, s, referencias)

    def cobertura():
        s = selecionada()
        if (not app.ocupada and lista.winfo_manager() and fila is app.fila and app.permite("ler")
                and painel_cobertura.disponivel(s)):
            fechar()
            painel_cobertura.abrir(app, s)

    def treinar():
        s = selecionada()
        if (app.ocupada or app.fila is not fila or not app.permite("configurar")
                or not lista.winfo_manager() or not _pode_treinar(s)):
            return
        if not messagebox.askyesno("Treino de triagem", _aviso_treino(s), parent=tela, default=messagebox.NO):
            return
        if (not tela.winfo_exists() or app.fila is not fila or not app.permite("configurar")
                or s is not selecionada() or app.ocupada):
            return
        criar.config(state="disabled")
        aviso.config(text="Conferindo a rodada e preparando os exemplos locais…", fg=NEUTRO)

        def concluir(treino, erro):
            habilitar()
            if erro:
                aviso.config(text="Treino não confirmado. Confira o acesso e se um especialista tem achados "
                             "de prioridade alta e normal. Inclusões manuais ficam de fora.", fg="#97531a")
            else:
                resumo = "   ·   ".join(f'{_ETAPAS[e]} {c["altas"]} altas e {c["normais"]} normais'
                                      for e, c in treino["etapas"].items())
                aviso.config(text=f'Treino {treino["treino"]} disponível em Equipes.\n{resumo}', fg=VERDE)

        _despachar(app, tela, lambda: fila.treinar(s["anterior"], s["atual"], s["rodada"],
                                                   pedido=s["pedido"]), concluir)

    def habilitar(_=None):
        s = selecionada()
        if lista.winfo_manager() and painel_cobertura.disponivel(s):
            cobertura_botao.pack(side="left")
        else:
            cobertura_botao.pack_forget()
        if lista.winfo_manager() and painel_rodadas.referencias(s, registros.values()):
            comparar_botao.pack(side="right", padx=(6, 0))
        else:
            comparar_botao.pack_forget()
        if criar:
            ativo = _pode_treinar(s) and lista.winfo_manager() and app.permite("configurar")
            criar.config(state="normal" if ativo else "disabled")
        metodos.config(state="normal" if s and "conferencia" in s and s["estado"] == "concluida" else "disabled")
        entrar.config(state="normal" if s and s["vigente"] else "disabled")
        salvar.config(state="normal" if s and s["estado"] == "concluida" and app.permite("exportar") else "disabled")
        if s and lista.winfo_manager():
            mensagem = "Abra a rodada vigente ou exporte uma aprovação anterior."
            if "base" in s:
                mensagem = (f'Base histórica {s["base"]}   ·   Respostas de Variação '
                            f'{s["respondidas"]} de {s["consultas"]} pedidos de Integridade.')
            if "conferencia" in s:
                c = s["conferencia"]
                mensagem = (f'Conferidos {c["conferidos"]}/{c["total"]}   ·   '
                            f'Altas {c["altas"]}   ·   Divergências {c["divergencias"]}.')
            if criar and s["estado"] == "concluida" and not _pode_treinar(s):
                mensagem += "\nPara treinar, aprove uma rodada com conferência completa e prioridades altas e normais."
            if s["estado"] == "preparando":
                mensagem = _PREPARANDO + " Abra a rodada para acompanhar."
            elif s["estado"] == "executando":
                mensagem = "Um especialista está trabalhando. Abra a rodada para acompanhar o andamento."
            aviso.config(text=mensagem, fg=NEUTRO)

    def preencher(linhas, erro):
        if erro:
            aviso.config(text="Não foi possível verificar as revisões deste projeto.", fg="#97531a")
            return
        if any("base" in s for s in linhas):
            tabela.configure(displaycolumns="#all")
        for s in linhas:
            instante = datetime.fromtimestamp(s["atualizado"]).strftime("%d/%m/%Y %H:%M")
            estado = "Renovar" if s["expirou"] else ESTADOS[s["estado"]]
            respostas = f'{s["respondidas"]}/{s["consultas"]}' if "base" in s else "—"
            ref = tabela.insert("", "end", values=(s["anterior"], s["atual"], s["rodada"], estado,
                                                   s["achados"], instante, s.get("base", "—"), respostas))
            registros[ref] = s
        if linhas:
            if any(s.get("tentativas") for s in linhas):
                alternar.config(state="normal")
            primeiro = next((ref for ref, linha in registros.items()
                             if (linha["anterior"], linha["atual"], linha["rodada"]) == foco),
                            next(iter(registros)))
            tabela.focus(primeiro)
            tabela.selection_set(primeiro)
            habilitar()
        else:
            aviso.config(text="Para começar, compare dois relatórios aprovados e escolha Analisar em equipe.")

    def trocar():
        from packages.agents.roteamento import consumo
        if app.ocupada:
            return
        if lista.winfo_manager():
            lista.pack_forget()
            cobertura_botao.pack_forget()
            comparar_botao.pack_forget()
            uso.pack(fill="both", expand=True)
            alternar.config(text="Voltar às rodadas")
            entrar.config(state="disabled")
            salvar.config(state="disabled")
            metodos.config(state="disabled")
            if criar:
                criar.config(state="disabled")
            aviso.config(text="Selecione uma linha para ver a revisão e os resultados. O tempo inclui só as tentativas medidas.")
            if not uso.winfo_children():
                gastos = _tabela(uso, [("Equipe", 120), ("Agente", 98), ("Executor", 138), ("Regra", 92),
                                      ("Reservas", 80), ("Confirmadas", 110), ("Falhas", 62),
                                      ("Sem recibo", 95), ("Tempo", 95)], 9)
                grupos = consumo(registros.values())
                for i, g in enumerate(grupos):
                    duracao = "—" if not g["medidas"] else f'{g["duracao_ms"]} ms'
                    gastos.insert("", "end", iid=str(i), values=(f'{g["equipe"]} v{g["versao"]}', _ETAPAS[g["etapa"]],
                                  _executor(g), _MODELOS[g["etapa"]][g["modelo"]],
                                  g["reservas"], g["confirmadas"], g["falhas"], g["sem_recibo"], duracao))
                if grupos:
                    _detalhar_selecao(uso, gastos, grupos)
        else:
            uso.pack_forget()
            lista.pack(fill="both", expand=True)
            alternar.config(text="Consumo")
            habilitar()

    uso = Frame(tela, bg=tela["bg"])
    cobertura_botao = _botao(acoes, "Cobertura", cobertura)
    comparar_botao = _botao(acoes, "Comparar rodadas", comparar)
    tela.protocol("WM_DELETE_WINDOW", fechar)
    tela.bind("<Escape>", fechar)
    entrar = _botao(barra, "Abrir rodada", retomar, True)
    entrar.pack(side="left")
    salvar = _botao(barra, "Exportar rodada", exportar)
    salvar.pack(side="left", padx=8)
    metodos = _botao(barra, "Avaliar métodos", avaliar)
    metodos.pack(side="left", padx=(0, 8))
    criar = None
    if app.permite("configurar"):
        criar = _botao(barra, "Criar treino", treinar)
        criar.pack(side="left", padx=(0, 8))
    alternar = _botao(barra, "Consumo", trocar)
    alternar.config(state="disabled")
    alternar.pack(side="left")
    _botao(barra, "Fechar", fechar).pack(side="right")
    tabela.bind("<<TreeviewSelect>>", habilitar)
    tabela.bind("<Double-1>", lambda _: retomar())
    habilitar()
    _despachar(app, tela, fila.revisoes, preencher)
    return tela


def abrir(app, anterior, atual):
    """Abre a mesa no projeto atual e devolve o Toplevel ao controlador."""
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    from apps.desktop.janela import BRANCO, ESTADOS, FUNDO, NEUTRO, TINTA, VERDE, _botao, _tabela, _texto
    from apps.desktop.painel_lote import _conferir_sessao, _SessaoEncerrada

    fila, par = app.fila, (anterior, atual)
    identidade = app.identidade
    tela = app._dialogo("Revisão em equipe")
    tela.resizable(True, True)
    tela.geometry(f"{min(930, tela.winfo_screenwidth()-50)}x{min(610, tela.winfo_screenheight()-100)}")
    tela.minsize(790, 480)
    nomes = f"{anterior}   →   {atual}"
    origem = _texto(tela, nomes, 11, NEUTRO, True, wraplength=720)
    origem.pack(anchor="w")
    barra = tk.Frame(tela, bg=BRANCO)
    barra.pack(side="bottom", fill="x", pady=(12, 0))
    aviso = _texto(tela, "", 10, VERDE, True, wraplength=720)
    aviso.pack(side="bottom", fill="x", pady=(8, 0))
    corpo = tk.Frame(tela, bg=BRANCO)
    corpo.pack(fill="both", expand=True, pady=(10, 0))

    def fechar(_=None):
        if app.ocupada:
            aviso.config(text="Aguarde o término desta etapa para fechar.")
        else:
            tela.destroy()
            app.atualizar()
        return "break"

    tela.protocol("WM_DELETE_WINDOW", fechar)
    tela.bind("<Escape>", fechar)

    def rodape():
        for widget in barra.winfo_children():
            widget.destroy()
        _botao(barra, "Fechar", fechar).pack(side="right")
        _botao(barra, "Atualizar", lambda: agir("atualizar", None)).pack(side="right", padx=6)

    def agir(acao, s, perfis=None, item=None, equipe=None, base=None, itens=None):
        if app.ocupada or fila is not app.fila:
            return
        destino = None
        if base:
            numero = s["rodada"] + 1 if s else 1
            uso = ("Hermes ACP usará o modelo simulado custom:synthetic. A publicação já exige o WOLF 0.10."
                   if usa_hermes(equipe["perfis"]) else "O primeiro uso da base exige o WOLF 0.6 ou posterior.")
            alerta = (f"Rodada {numero}   ·   Base histórica {base}\n\n"
                      f"Confira a ordem dos dados e a unidade dos três relatórios.\n"
                      f"{base} → {anterior} → {atual}\n\n"
                      f"{uso}\n{_MIGRACAO}\n\n"
                      "O histórico anterior será preservado. Iniciar a rodada com essa base?")
            if not messagebox.askyesno("WOLF", alerta, parent=tela, default=messagebox.NO):
                return
        elif acao == "redirecionar":
            rota = _alternativa(s)
            if (not rota or rota["etapa"] != item or _restricao_rota(fila, s, rota)
                    or not app.permite("decidir") or app.identidade != identidade):
                return
            if not messagebox.askyesno("Usar alternativa", _aviso_rota(s, rota), parent=tela,
                                       default=messagebox.NO):
                return
            if (not tela.winfo_exists() or app.ocupada or app.fila is not fila or app.identidade != identidade
                    or not app.permite("decidir") or _alternativa(s) != rota):
                return
        elif acao in painel_conferencia.MARCAS:
            alerta = painel_conferencia.confirmar(s, acao, itens)
            if alerta and not messagebox.askyesno("Conferência da rodada", alerta, parent=tela, default=messagebox.NO):
                return
        elif acao in ("aprovar", "cancelar", "reiniciar", "resolver"):
            contexto = f"{anterior} → {atual}  ·  Rodada {s['rodada']}"
            if acao != "reiniciar" and s.get("base"):
                contexto += f'\nBase histórica · {s["base"]}'
            if acao == "reiniciar" and equipe:
                contexto += "\n\n" + _MIGRACAO
            if acao == "aprovar" and s.get("conferencia"):
                contexto += "\n" + painel_conferencia._resumo(s)
            alerta = {"aprovar": (f"Aprovar a revisão com {len(s['achados'])} achado(s)?\n"
                                 f"Mudanças fora da seleção: {len(s['outras_mudancas'])}"),
                      "cancelar": "Cancelar esta revisão sem alterar os relatórios de origem?",
                      "resolver": ("Fechar a tentativa como incerta e conservar seu custo?\n"
                                    "O operador poderá tentar de novo se houver saldo e limite disponíveis."),
                      "reiniciar": "Iniciar uma nova rodada e manter o histórico da anterior?"}
            if not messagebox.askyesno("WOLF", contexto + "\n\n" + alerta[acao], parent=tela,
                                       default=messagebox.NO):
                return
        if acao == "exportar":
            nome = filedialog.asksaveasfilename(parent=tela, defaultextension=".csv",
                                                filetypes=[("Revisão CSV", "*.csv")],
                                                initialfile=f"revisao-{atual}-{s['rodada']}.csv")
            if not nome:
                return
            destino = Path(nome)
        for botao in barra.winfo_children():
            botao.config(state="disabled")
        com_hermes = acao in ("passo", "processar") and usa_hermes(s.get("perfis", {}))
        if acao in ("redirecionar", "atualizar") or com_hermes:
            # A rota da consulta anterior não pode continuar disponível durante o turno.
            for w in corpo.winfo_children():
                w.destroy()
        andamento = {"redirecionar": "Registrando a alternativa…", "atualizar": "Consultando a rodada…"}
        if com_hermes:
            _texto(corpo, f'Rodada {s["rodada"]}   ·   Aguardando o especialista', 12, TINTA, True).pack(pady=(45, 12))
            progresso = ttk.Progressbar(corpo, mode="indeterminate", length=320)
            progresso.pack()
            progresso.start()
            andamento[acao] = "Para acompanhar em outra janela, abra Revisões e selecione a rodada."
        aviso.config(text=andamento.get(acao, "Processando a etapa local…"), fg=VERDE)

        def receber(resultado, erro):
            if com_hermes:
                progresso.stop()
                for w in corpo.winfo_children():
                    w.destroy()
            if app.fila is not fila or app.identidade != identidade or isinstance(erro, _SessaoEncerrada):
                app.bloquear()
                return
            if erro:
                rodape()
                msg = ("O destino já existe. Escolha outro nome." if isinstance(erro, FileExistsError)
                       else "Há outra operação em andamento. Use Atualizar para conferir a rodada."
                       if isinstance(erro, WorkerBusy)
                       else "Confira a equipe e use relatórios com conteúdo diferente do treino, inclusive a base."
                       if equipe and any("treino" in p for p in equipe["perfis"].values())
                       else "A operação não foi confirmada. Atualize a revisão antes de decidir.")
                aviso.config(text=msg, fg="#97531a")
                return
            rodada, falha_preparo = resultado
            mostrar(rodada, alvo=itens[0] if itens else None)
            if falha_preparo and rodada and rodada["estado"] == "pronta":
                aviso.config(text=falha_preparo, fg="#97531a")
            elif acao == "exportar":
                aviso.config(text="Revisão exportada para o arquivo escolhido.")

        def executar():
            try:
                return _operar(fila, par, acao, s, perfis, destino, item, equipe, base, itens), None
            except execucao.PreparoIndisponivel as falha:
                # Processar pode já ter confirmado outra etapa. Nunca reenviar o pedido.
                return fila.analise(*par), str(falha)

        _despachar(app, tela, lambda: _conferir_sessao(fila, identidade, executar), receber)

    def configurar(s):
        if app.ocupada or fila is not app.fila:
            return
        origem.config(text=nomes)
        aviso.config(text="Conferindo as equipes e os relatórios disponíveis…", fg=VERDE)

        def receber(opcoes, erro):
            if erro or fila is not app.fila or not app.permite("operar"):
                aviso.config(text="Não foi possível conferir as opções. Atualize a revisão.", fg="#97531a")
                return
            formulario(s, *opcoes)

        def consultar():
            equipes, bases = _opcoes(fila, par)
            usa_treino = any("treino" in p for e in equipes for p in e["perfis"].values())
            treinos = {t["treino"]: t for t in fila.treinos()} if usa_treino else {}
            return equipes, bases, treinos

        _despachar(app, tela, consultar, receber)

    def formulario(s, equipes, bases, treinos):
        perfis = s["perfis"] if s else _PADRAO
        numero = s["rodada"] + 1 if s else 1
        acao = "reiniciar" if s else "criar"
        if equipes:
            selecao = tk.Frame(corpo, bg=BRANCO)
            selecao.pack(fill="x", pady=(0, 8))
            selecao.columnconfigure(0, weight=1)
            _texto(selecao, f"Rodada {numero}  ·  Equipe publicada", 12, TINTA, True).grid(row=0, column=0, sticky="w")
            combo = ttk.Combobox(selecao, state="readonly", width=40, values=[
                f'{e["nome"]}   ·   versão {e["versao"]}' for e in equipes])
            combo.current(next((i for i, e in enumerate(equipes) if s and e["nome"] == s.get("equipe")), 0))
            combo.grid(row=1, column=0, sticky="ew", pady=(8, 0))
            if bases:
                selecao.columnconfigure(1, weight=1)
                titulo_base = _texto(selecao, "", 12, TINTA, True)
                titulo_base.grid(row=0, column=1, sticky="w", padx=(18, 0))
                referencia = ttk.Combobox(selecao, state="readonly", width=32, values=["Sem base", *bases])
                referencia.current(0)
                referencia.grid(row=1, column=1, sticky="ew", padx=(18, 0), pady=(8, 0))
                guia_base = _texto(selecao, "", 10, NEUTRO)
                guia_base.grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))
            resumo = tk.Frame(corpo, bg=BRANCO)
            resumo.pack(fill="x")

            def conferir_selecao(_=None):
                equipe = equipes[combo.current()]
                hermes = usa_hermes(equipe["perfis"])
                if bases:
                    titulo_base.config(text="Base histórica (obrigatória)" if hermes else "Base histórica (opcional)")
                    guia_base.config(text=("Hermes ACP usa o modelo simulado custom:synthetic no laboratório."
                                           if hermes else "O primeiro uso de uma base exige o WOLF 0.6 ou posterior."))
                base = referencia.get() if bases and referencia.current() > 0 else None
                bloqueio = (_restricao_hermes(fila, equipe["perfis"], base)
                            or _restricao_treino(equipe["perfis"], treinos, par, base))
                botao_iniciar.config(state="disabled" if bloqueio else "normal")
                mensagem = ("Para usar o Hermes, aprove um terceiro relatório do mesmo tipo como base histórica."
                            if bloqueio == _SEM_BASE and not bases else bloqueio)
                dica = ("Confira a ordem dos dados e a unidade dos três relatórios." if bases else
                        "A versão escolhida fica fixa até o fim desta rodada. Nenhuma chamada externa.")
                aviso.config(text=mensagem or dica, fg="#97531a" if bloqueio else VERDE)

            def detalhar(_=None):
                for w in resumo.winfo_children():
                    w.destroy()
                equipe = equipes[combo.current()]
                for etapa in _MODELOS:
                    perfil = equipe["perfis"][etapa]
                    linha = tk.Frame(resumo, bg=FUNDO, padx=15, pady=10)
                    linha.pack(fill="x", pady=4)
                    triagem = _metodo(perfil)
                    _texto(linha, f'{_ETAPAS[etapa]}  ·  {_MODELOS[etapa][perfil["modelo"]]}  ·  Triagem {triagem}',
                           11, TINTA, True).pack(anchor="w")
                    alt = _PROVEDORES.get(perfil["alternativa"], "nenhuma")
                    _texto(linha, f'{_PROVEDORES[perfil["provedor"]]}   ·   Alternativa {alt}   ·   '
                           f'Prazo de {perfil["timeout"]} s', 10, NEUTRO).pack(anchor="w")
                _texto(resumo, f'Limite da rodada  ·  {equipe["teto"]} tentativas locais, até duas por especialista.',
                       10, VERDE, True).pack(anchor="w", pady=10)
                conferir_selecao()

            def iniciar():
                indice = referencia.current() if bases else 0
                if combo.current() < 0 or indice < 0:
                    aviso.config(text="Confira a equipe e a base histórica.", fg="#97531a")
                    return
                agir(acao, s, equipe=equipes[combo.current()], base=bases[indice-1] if indice else None)

            botao_iniciar = _botao(barra, _BOTOES[acao], iniciar, True)
            botao_iniciar.pack(side="left")
            combo.bind("<<ComboboxSelected>>", detalhar)
            if bases:
                referencia.bind("<<ComboboxSelected>>", conferir_selecao)
            detalhar()
            return
        _texto(corpo, f"Rodada {numero}  ·  Perfis dos especialistas", 13, TINTA, True).pack(anchor="w")
        _texto(corpo, "Escolha onde executar cada análise e qual regra aplicar aos dados salvos.",
               10, NEUTRO).pack(anchor="w", pady=(4, 14))
        opcoes = {}
        for etapa, modelos in _MODELOS.items():
            linha = tk.Frame(corpo, bg=FUNDO, padx=15, pady=12)
            linha.pack(fill="x", pady=4)
            _texto(linha, _ETAPAS[etapa], 11, TINTA, True, width=14).pack(side="left")
            livres = {k: _PROVEDORES[k] for k in ("local", "processo")}
            for campo, legenda, itens in (("provedor", "Execução", livres), ("modelo", "Regra", modelos)):
                _texto(linha, legenda, 10, NEUTRO).pack(side="left", padx=(12, 6))
                seletor = ttk.Combobox(linha, values=list(itens.values()), width=19, state="readonly")
                seletor.current(list(itens).index(perfis[etapa][campo]))
                seletor.pack(side="left")
                opcoes[etapa, campo] = seletor, list(itens)

        _texto(corpo, "Cobertura sinaliza saídas, ausências e falhas. Cadastro inclui também as entradas com valor.\n"
               "Limiar usa 50% de variação. Robusto compara cada variação com o padrão do lote.",
               10, NEUTRO, wraplength=730).pack(anchor="w", pady=10)

        def criar():
            novos = {e: {} for e in _MODELOS}
            for (etapa, campo), (seletor, nomes) in opcoes.items():
                novos[etapa][campo] = nomes[seletor.current()]
            agir(acao, s, novos)

        _botao(barra, _BOTOES[acao], criar, True).pack(side="left")
        aviso.config(text="Os dois especialistas usam regras locais, sem chamadas a modelos de IA.")

    def tabela(abas, titulo, colunas, dados, converter, botao=None, alterar=None, legenda=None, tentativas=False):
        painel = tk.Frame(abas, bg=BRANCO)
        abas.add(painel, text=titulo if abas.compactas else f"{titulo}  ·  {len(dados)}")
        if legenda:
            _texto(painel, legenda, 10, NEUTRO, wraplength=700).pack(anchor="w", padx=8, pady=4)
        if not dados:
            _texto(painel, "Nenhum registro nesta etapa.", 10, NEUTRO).pack(pady=20)
            return
        nav = tk.Frame(painel, bg=BRANCO)
        if len(dados) > 100:
            nav.pack(side="bottom", fill="x")
        if alterar:
            def selecionar():
                if t.selection():
                    alterar(dados[int(t.selection()[0])])
                else:
                    aviso.config(text="Selecione uma linha da tabela.", fg="#97531a")
            _botao(painel, botao, selecionar).pack(side="bottom", anchor="w", pady=3)
        t = _tabela(painel, colunas, 4)

        def pagina(inicio):
            t.delete(*t.get_children())
            for pos, registro in enumerate(dados[inicio:inicio+100], inicio):
                t.insert("", "end", iid=str(pos), values=converter(registro))
            for w in nav.winfo_children():
                w.destroy()
            if inicio:
                _botao(nav, "Anterior", lambda: pagina(inicio - 100)).pack(side="left")
            if inicio + 100 < len(dados):
                _botao(nav, "Próxima", lambda: pagina(inicio + 100)).pack(side="right")
            if len(dados) > 100:
                _texto(nav, f"{inicio+1}–{min(inicio+100, len(dados))} de {len(dados)}", 9, NEUTRO).pack()
        pagina(0)
        if tentativas:
            t.configure(displaycolumns=("Nº", "Etapa", "Executor", "Resultado", "Regra", "Tempo", "Conta", "Execução"))
            _detalhar_selecao(painel, t, dados)
        elif titulo == "Triagem" or (titulo == "Histórico" and any(e["acao"] == "redirecionar" for e in dados)):
            _rolagem_horizontal(painel, t)

    def mostrar(s, alvo=None):
        from packages.orchestration.fila import _ANALISE
        rodape()
        aviso.config(fg=VERDE)
        for w in corpo.winfo_children():
            w.destroy()
        if s is None:
            if app.permite("operar"):
                configurar(s)
            else:
                aviso.config(text="O operador ainda não criou a revisão deste par.")
            return
        com_base = bool(s.get("base"))
        origem.config(text=nomes + (f'   ·   Base histórica {s["base"]}' if com_base else ""))
        titulo = f"Rodada {s['rodada']}   ·   {ESTADOS[s['estado']]}   ·   {s['leituras']} novas leituras"
        if "equipe" in s:
            titulo = (f'{s["equipe"]} v{s["versao"]}   ·   Rodada {s["rodada"]}   ·   '
                      f'{ESTADOS[s["estado"]]}   ·   {len(s["tentativas"])}/{s["teto"]} tentativas')
        _texto(corpo, titulo, 11, VERDE, True).pack(anchor="w", pady=(0, 8))
        etapas = tk.Frame(corpo, bg=BRANCO)
        etapas.pack(fill="x", pady=(0, 10))
        for i, (nome, rotulo) in enumerate(_ETAPAS.items()):
            etapas.columnconfigure(i, weight=1, uniform="etapas")
            bloco = tk.Frame(etapas, bg=FUNDO, padx=10, pady=9)
            bloco.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0))
            _texto(bloco, f'{rotulo} · {ESTADOS[s["etapas"][nome]]}', 10, TINTA, True).pack(anchor="w")
            perfil = s["perfis"].get(nome)
            motivo = None
            detalhe = "Reúne os dois pareceres"
            if perfil:
                provedor = perfil["provedor"]
                if "equipe" in s:
                    provedor, motivo = _rota_etapa(s, nome)
                detalhe = f'{_PROVEDORES[provedor]} / {_MODELOS[nome][perfil["modelo"]]}'
            _texto(bloco, detalhe, 9, NEUTRO).pack(anchor="w")
            if motivo:
                _texto(bloco, motivo, 9, VERDE, wraplength=210).pack(anchor="w")
            if perfil and perfil.get("triagem"):
                _texto(bloco, f'Triagem · {_metodo(perfil)}', 9, VERDE, wraplength=220).pack(anchor="w")
        rota = _alternativa(s)
        if rota and app.permite("decidir"):
            faixa = tk.Frame(corpo, bg=BRANCO)
            faixa.pack(fill="x", pady=(0, 8))
            etapa = rota["etapa"]
            trocar = _botao(faixa, "Usar alternativa", lambda: agir("redirecionar", s, item=etapa))
            trocar.pack(side="right", padx=(8, 0))
            restricao = _restricao_rota(fila, s, rota)
            if restricao:
                trocar.config(state="disabled")
            texto = (f'{_ETAPAS[etapa]}    ·    {_PROVEDORES[rota["de"]]} → {_PROVEDORES[rota["para"]]}'
                     f'    ·    Regra {_MODELOS[etapa][rota["modelo"]]}\n'
                     + (restricao or "Escolha antes da primeira reserva. A troca não consome tentativa."))
            _texto(faixa, texto, 10, "#97531a" if restricao else TINTA, wraplength=550).pack(side="left")
        com_triagem = any(p.get("triagem") for p in s["perfis"].values())
        conferencia = s.get("conferencia")
        conferir = bool(conferencia or (s["estado"] == "revisao" and s["achados"]))
        if conferir:
            ttk.Style(tela).configure("Mesa.TNotebook.Tab", font=("Segoe UI", 9, "bold"), padding=(7, 7))
        abas = ttk.Notebook(corpo, style="Mesa.TNotebook" if conferir else "TNotebook")
        abas.compactas = com_triagem or conferir
        abas.pack(fill="both", expand=True)
        editar = _editavel(s) and app.permite("decidir")
        def retirar(r):
            if r["etapa"] == "supervisor" and r.get("prioridade_humana"):
                aviso.config(text="Desmarque a prioridade em Conferência antes de desfazer a inclusão.", fg="#97531a")
            elif r["etapa"] == "supervisor":
                agir("retirar", s, item=r["item"])
            else:
                aviso.config(text="Somente inclusões manuais podem ser desfeitas.", fg="#97531a")

        colunas = [("Item", 165), ("Motivo", 215), ("Etapa", 128), ("Antes", 109), ("Depois", 109)]
        legenda = None
        if com_base:
            colunas = [("Item", 130), ("Motivo", 238), ("Etapa", 100), ("Base", 95), ("Anterior", 95), ("Atual", 95)]
            legenda = "Nas linhas com valor em Base, Variação comparou a base histórica com o relatório atual."
        tabela(abas, "Achados", colunas, s["achados"], lambda r: _achado(r, com_base),
               "Desfazer inclusão", retirar if editar and s["inclusoes"] else None, legenda)
        if com_triagem:
            linhas, resumo = _triagem(s)
            tabela(abas, "Triagem", [("Nº", 42), ("Item", 115), ("Prioridade", 103), ("Etapa", 98),
                   ("Motivo", 203), ("Método local", 225)], linhas, lambda r: r, legenda=resumo)
        if com_base:
            tabela(abas, "Consultas", [("Item", 130), ("Base", 100), ("Anterior", 95), ("Atual", 95),
                   ("Situação", 120), ("Resposta", 238)], s["consultas"], _consulta,
                   legenda="Integridade → Variação   ·   Conferir os valores recuperados com a base histórica.")
        if s["etapas"]["consolidacao"] == "concluida":
            tabela(abas, "Outras mudanças", [("Item", 175), ("Alteração", 195), ("Antes", 153), ("Depois", 153)],
                   s["outras_mudancas"], lambda r: (r["item"], _MUDANCAS[r["motivo"]],
                                                    _valor(r, "antes"), _valor(r, "depois")),
                   "Incluir nos achados", (lambda r: agir("incluir", s, item=r["item"])) if editar else None)
        if conferir:
            painel = painel_conferencia.montar(abas, s, editar, agir, alvo)
            if alvo or (conferencia and conferencia["pendentes"] and s["estado"] == "revisao"):
                abas.select(painel)
        largura = 365 if s.get("redirecionamentos") else 190
        tabela(abas, "Histórico", [("Instante", 170), ("Conta", 120), ("Etapa", 160), ("Ação", largura)], s["historico"],
               lambda e: (datetime.fromtimestamp(e["instante"]).strftime("%d/%m/%Y %H:%M:%S"),
                          e.get("usuario", "—"), _ETAPAS.get(e["etapa"], "Supervisão"), _acao_historico(e)))
        if "equipe" in s:
            tabela(abas, "Tentativas", [("Nº", 40), ("Etapa", 98), ("Execução", 135), ("Regra", 90),
                   ("Conta", 100), ("Tempo", 85), ("Resultado", 151), ("Executor", 133)], s["tentativas"],
                   lambda t: (t["numero"], _ETAPAS[t["etapa"]], _PROVEDORES[t["provedor"]],
                              _MODELOS[t["etapa"]][t["modelo"]], t["usuario"] or "—",
                              "—" if t["duracao_ms"] is None else f'{t["duracao_ms"]} ms', _situacao(s, t),
                              _executor(t)), tentativas=True)
        aviso.config(text={"pronta": _aviso_pronta(s),
                           "preparando": _PREPARANDO + " Use Atualizar para consultar o andamento.",
                           "executando": "O especialista está trabalhando. Use Atualizar para consultar o andamento.",
                           "incerta": "Tentativa sem recibo. A supervisão precisa resolver a reserva ou cancelar.",
                           "bloqueada": _motivo_bloqueio(s) + " Cancele para abrir outra rodada.",
                           "revisao": ("O prazo de cinco minutos venceu. Renove e confira os achados."
                                       if s.get("expirou") else "Confira também as outras mudanças antes de aprovar. Prazo de cinco minutos."),
                           "concluida": "Revisão aprovada. O relatório pode ser exportado.",
                           "cancelada": "Rodada cancelada. Os relatórios de origem permanecem disponíveis."}[s["estado"]])
        pendente = _editavel(s) and conferencia and conferencia["pendentes"]
        if pendente:
            aviso.config(text=f'{pendente} pendente(s) em Conferência. Marque a prioridade de cada achado para aprovar.')
            if editar:
                botao = _botao(barra, _BOTOES["aprovar"], lambda: None)
                botao.config(state="disabled")
                botao.pack(side="left", padx=(0, 6))
        if (s["estado"] in ("revisao", "concluida")
                and any(t.get("estado_triagem") in _SEM_TRIAGEM for t in s.get("tentativas", []))):
            aviso.config(text="Triagem incompleta. Confira a aba Triagem. " + aviso["text"], fg="#97531a")
        if s["estado"] in ("incerta", "bloqueada"):
            aviso.config(fg="#97531a")
        if s["estado"] == "pronta":
            bloqueio = _restricao_passo(fila, s, "processar")
            if bloqueio:
                aviso.config(text=_aviso_pronta(s, bloqueio), fg="#97531a")
        for i, acao in enumerate(a for a in _acoes(s) if app.permite(_ANALISE.get(a, "exportar"))):
            if acao == "reiniciar":
                _botao(barra, "Nova rodada", lambda: mostrar_configuracao(s)).pack(side="left", padx=5)
            else:
                botao = _botao(barra, _BOTOES[acao], lambda a=acao: agir(a, s), i == 0 and acao != "cancelar")
                if acao in ("passo", "processar") and _restricao_passo(fila, s, acao):
                    botao.config(state="disabled")
                botao.pack(side="left", padx=(0, 6))

    def mostrar_configuracao(s):
        for w in corpo.winfo_children():
            w.destroy()
        rodape()
        configurar(s)

    agir("atualizar", None)
    return tela
