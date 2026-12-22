"""Cadastro de perfis de revisão. Publicar uma versão não dispara uma análise."""

from datetime import datetime

from extensions.local.analistas import MODELOS
from packages.agents.analise import PADRAO
from packages.core.identidade import validar_identificador
from apps.desktop.mesa import _ETAPAS, _MODELOS, _PROVEDORES, _TRIAGEM
from packages.agents.times import usa_hermes

_ATIVACAO = (
    "A primeira publicação torna o catálogo de equipes obrigatório para novas rodadas. "
    "As rodadas anteriores continuarão acessíveis."
)


def _confirmacao(perfis, primeira):
    avisos = [_ATIVACAO] if primeira else []
    selecoes = [f'{_ETAPAS[etapa]} · treino {p["treino"]}' for etapa, p in perfis.items() if "treino" in p]
    hermes = usa_hermes(perfis)
    if hermes:
        avisos.append("Esta equipe usa o servidor Hermes ACP do laboratório com o modelo simulado "
                      "custom:synthetic. Cada rodada precisa de uma base histórica aprovada e do canal Hermes, "
                      "inclusive quando ele está configurado como alternativa. Guarde uma cópia antes de publicar. "
                      "O canal requer o WOLF 0.10 ou posterior.")
    if selecoes:
        avisos.append("\n".join(selecoes) + "\n\nAs prioridades são sugestões locais. Use outros relatórios "
                      "para a revisão e a base histórica. O treino exige WOLF 0.12 ou posterior.")
    elif not hermes and any(p.get("triagem") for p in perfis.values()):
        avisos.append("A triagem local sugere prioridades sem alterar os achados. Guarde uma cópia do projeto "
                      "antes de publicar. A partir desta publicação, o projeto exige o WOLF 0.8 ou posterior.")
    elif primeira and not hermes:
        avisos.append("A publicação exige a central 0.5 ou mais recente. A primeira tentativa no WOLF 0.13 "
                      "passará a exigir a versão 0.13 ou posterior.")
    if avisos:
        return "\n\n".join([*avisos, "Publicar agora?"])


def _opcoes(etapa, *, hermes=False):
    provedores = {k: v for k, v in _PROVEDORES.items() if k != "hermes" or hermes is True}
    return {
        "provedor": provedores,
        "modelo": _MODELOS[etapa],
        "alternativa": {None: "Nenhuma", **provedores},
    }


def _numero(texto, minimo, maximo):
    if (type(texto) is str and 1 <= len(texto) <= 2 and texto.isascii() and texto.isdecimal()
            and minimo <= int(texto) <= maximo):
        return int(texto)
    raise ValueError("Limite fora da faixa permitida.")


def _amostras(treinos, etapa):
    opcoes = {None: "Sem treino do projeto"}
    for treino in treinos:
        c = treino["etapas"][etapa]
        if c["altas"] and c["normais"]:
            opcoes[treino["treino"]] = f'Treino {treino["treino"]} · {c["altas"] + c["normais"]} exemplos'
    return opcoes


def _origem(treino, etapa):
    c = treino["etapas"][etapa]
    base = f' · Base {treino["base"]}' if treino.get("base") else ""
    return (f'{_ETAPAS[etapa]} · Treino {treino["treino"]} · '
            f'{treino["anterior"]} → {treino["atual"]} · Rodada {treino["rodada"]}{base} · '
            f'{c["altas"]} altas e {c["normais"]} normais')


def _dados(nome, campos, teto, *, hermes=False, treinos=()):
    """Traduz somente escolhas do formulário. Nada do rascunho altera uma versão salva."""
    validar_identificador(nome)
    if campos.keys() != MODELOS.keys():
        raise ValueError("Configure os dois especialistas.")
    perfis = {}
    for etapa, valores in campos.items():
        opcoes = _opcoes(etapa, hermes=hermes)
        if valores.keys() - {"triagem", "treino"} != opcoes.keys() | {"timeout"}:
            raise ValueError("Confira os campos do especialista.")
        if "triagem" in valores:
            opcoes["triagem"] = _TRIAGEM
        if "treino" in valores:
            opcoes["treino"] = _amostras(treinos, etapa)
        perfil = {"timeout": _numero(valores["timeout"], 1, 60)}
        for campo, rotulos in opcoes.items():
            por_rotulo = {v: k for k, v in rotulos.items()}
            if type(valores[campo]) is not str or valores[campo] not in por_rotulo:
                raise ValueError("Escolha um perfil disponível.")
            if campo in ("triagem", "treino") and por_rotulo[valores[campo]] is None:
                continue
            perfil[campo] = por_rotulo[valores[campo]]
        if perfil["provedor"] == perfil["alternativa"]:
            raise ValueError("A alternativa deve ser diferente da execução principal.")
        if "treino" in perfil:
            metodo = perfil.get("triagem")
            if metodo in (None, "regra:impacto"):
                raise ValueError(f'{_ETAPAS[etapa]} precisa usar Bayes ou Vizinhos para aplicar o treino.')
            treino = next(t for t in treinos if t["treino"] == perfil["treino"])
            c = treino["etapas"][etapa]
            minimo = {"vizinhos:k3": 3, "vizinhos:k5": 5}.get(metodo, 2)
            if c["altas"] + c["normais"] < minimo:
                raise ValueError(f'{_ETAPAS[etapa]} precisa de pelo menos {minimo} exemplos para este método.')
        perfis[etapa] = perfil
    return nome, perfis, _numero(teto, 2, 4)


def _salvar(app, fila, anterior, dados):
    """Nunca troca a versão exibida pela mais recente sem mostrar a mudança."""
    if app.ocupada or app.fila is not fila or not app.permite("configurar"):
        raise PermissionError("Publicação indisponível.")
    if anterior is not None and anterior["nome"] != dados[0]:
        raise PermissionError("Nome de equipe alterado.")
    if usa_hermes(dados[1]) and fila.hermes_disponivel is not True:
        raise PermissionError("O laboratório Hermes está desativado.")
    versao = 0 if anterior is None else anterior["versao"]
    return fila.configurar_time(*dados, versao=versao)


def abrir(app):
    from tkinter import Frame, messagebox, ttk
    from apps.desktop.janela import BRANCO, ERROS, FUNDO, NEUTRO, VERDE, _botao, _tabela, _texto

    if app.ocupada or not app.permite("ler"):
        return None
    fila = app.fila
    tela = app._dialogo("Equipes")
    treinos = []
    _texto(tela, " / ".join(fila.escopo) + "    ·    Especialistas de revisão", 10, NEUTRO).pack(anchor="w")
    corpo = Frame(tela, bg=BRANCO)
    corpo.pack(fill="both", expand=True, pady=(12, 0))

    def limpar(pai):
        for filho in pai.winfo_children():
            filho.destroy()

    def barra():
        linha = Frame(corpo, bg=BRANCO)
        linha.pack(fill="x", pady=(12, 0))
        return linha

    def grade(pai, perfis, editar=False):
        bloco = Frame(pai, bg=FUNDO, padx=10, pady=8)
        bloco.pack(fill="x")
        for coluna, titulo in enumerate(("Especialista", "Execução", "Regra", "Alternativa", "Prazo (s)")):
            bloco.columnconfigure(coluna, weight=1)
            _texto(bloco, titulo, 9, NEUTRO, True).grid(row=0, column=coluna, sticky="w", padx=6)
        campos = {}
        for i, etapa in enumerate(MODELOS, 1):
            campos[etapa] = {}
            perfil = perfis[etapa]
            _texto(bloco, _ETAPAS[etapa], 10, negrito=True).grid(row=i, column=0, sticky="w", padx=6, pady=6)
            for j, (campo, rotulos) in enumerate(_opcoes(etapa, hermes=fila.hermes_disponivel).items(), 1):
                # Um perfil salvo continua legível mesmo com o canal indisponível nesta sessão.
                valor = _PROVEDORES["hermes"] if perfil.get(campo) == "hermes" else rotulos[perfil.get(campo)]
                if editar:
                    controle = ttk.Combobox(bloco, values=list(rotulos.values()), state="readonly",
                                            width=13 if campo == "modelo" else 20)
                    controle.set(valor)
                    campos[etapa][campo] = controle
                else:
                    controle = _texto(bloco, valor)
                controle.grid(row=i, column=j, sticky="w", padx=6, pady=5)
            prazo = perfil.get("timeout", 15)
            if editar:
                controle = ttk.Spinbox(bloco, from_=1, to=60, width=7)
                controle.set(prazo)
                campos[etapa]["timeout"] = controle
            else:
                controle = _texto(bloco, str(prazo))
            controle.grid(row=i, column=4, sticky="w", padx=6, pady=5)
        # Compartilha a largura da grade de cima mesmo em telas menores.
        faixa = Frame(bloco, bg=FUNDO)
        faixa.grid(row=3, column=0, columnspan=5, sticky="ew", pady=(6, 2))
        _texto(faixa, "Triagem local", 9, NEUTRO, True).pack(side="left", padx=6)
        for etapa in MODELOS:
            _texto(faixa, _ETAPAS[etapa], 9).pack(side="left", padx=(12, 6))
            escolha = _TRIAGEM[perfis[etapa].get("triagem")]
            if editar:
                controle = ttk.Combobox(faixa, values=list(_TRIAGEM.values()), width=19, state="readonly")
                controle.set(escolha)
                campos[etapa]["triagem"] = controle
            else:
                controle = _texto(faixa, escolha, 9, VERDE, True)
            controle.pack(side="left", fill="x", expand=True, padx=(0, 6))
        if treinos:
            indice = {t["treino"]: t for t in treinos}
            legenda = _texto(bloco, "", 9, NEUTRO, wraplength=685)

            def mostrar_origens(_=None):
                fontes = []
                for etapa in MODELOS:
                    if editar:
                        opcao = campos[etapa]["treino"].get()
                        numero = next((k for k, v in escolhas[etapa].items() if v == opcao), None)
                    else:
                        numero = perfis[etapa].get("treino")
                    if numero is not None:
                        fontes.append(_origem(indice[numero], etapa))
                legenda.config(text="\n".join(fontes) or
                               "Sem treino do projeto, Bayes e Vizinhos usam os exemplos sintéticos do WOLF.")

            if editar:
                faixa = Frame(bloco, bg=FUNDO)
                faixa.grid(row=4, column=0, columnspan=5, sticky="ew", pady=(6, 2))
                _texto(faixa, "Treino local", 9, NEUTRO, True).pack(side="left", padx=6)
                escolhas = {etapa: _amostras(treinos, etapa) for etapa in MODELOS}
                for etapa, rotulos in escolhas.items():
                    _texto(faixa, _ETAPAS[etapa], 9).pack(side="left", padx=(12, 6))
                    treino = ttk.Combobox(faixa, values=list(rotulos.values()), width=24,
                                          state="readonly" if len(rotulos) > 1 else "disabled")
                    treino.set(rotulos[perfis[etapa].get("treino")])
                    treino.pack(side="left", fill="x", expand=True, padx=(0, 6))
                    treino.bind("<<ComboboxSelected>>", mostrar_origens)
                    campos[etapa]["treino"] = treino
            legenda.grid(row=5, column=0, columnspan=5, sticky="w", padx=6, pady=3)
            mostrar_origens()
        return campos

    def formulario(anterior=None, *, primeira=False):
        if not app.permite("configurar"):
            return
        limpar(corpo)
        titulo = "Nova equipe" if anterior is None else f'Editar {anterior["nome"]}  ·  versão {anterior["versao"]}'
        _texto(corpo, titulo, 13, VERDE, True).pack(anchor="w")
        linha = barra()
        _texto(linha, "Nome da equipe").pack(side="left")
        nome = ttk.Entry(linha, width=34)
        nome.pack(side="left", padx=(10, 24))
        if anterior:
            nome.insert(0, anterior["nome"])
            nome.config(state="readonly")
        else:
            nome.focus_set()
        _texto(linha, "Teto por rodada").pack(side="left")
        teto = ttk.Combobox(linha, values=("2", "3", "4"), state="readonly", width=4)
        teto.set(anterior["teto"] if anterior else 2)
        teto.pack(side="left", padx=10)
        _texto(linha, "tentativas").pack(side="left")
        dica = ("A nova versão fica disponível para as próximas rodadas." if anterior else
                "Use até 32 caracteres (a–z, 0–9 e hífen). Comece com letra ou número.")
        _texto(corpo, dica, 10, NEUTRO).pack(anchor="w", pady=(6, 14))
        campos = grade(corpo, anterior["perfis"] if anterior else PADRAO, editar=True)
        if fila.hermes_disponivel:
            dica = "Hermes ACP usa o modelo simulado custom:synthetic e exige uma base aprovada e WOLF 0.10."
        elif anterior and usa_hermes(anterior["perfis"]):
            dica = "Canal Hermes desativado. Para publicar nesta sessão, substitua as escolhas Hermes ACP."
        else:
            dica = ("O treino requer Bayes ou Vizinhos e exemplos de ambas as prioridades por especialista."
                    if treinos else "Para treinar Bayes ou Vizinhos, use Revisões → Criar treino após a conferência.")
        _texto(corpo, "Antes da primeira reserva de cada etapa, a supervisão pode escolher a alternativa. A regra fica fixa.\n"
               "Prazo de 1 a 60 segundos. Com 2 tentativas, há uma por etapa. Com 3 ou 4, há saldo para repetir.\n"
               "ACP simulado usa o agente WOLF local.\n"
               f"{dica}\nGuarde uma cópia antes de publicar.",
               10, NEUTRO, wraplength=700).pack(anchor="w", pady=10)
        aviso = _texto(corpo, "", 10, "#97531a", wraplength=680)
        aviso.pack(anchor="w")

        def salvar():
            valores = {e: {k: campo.get() for k, campo in grupo.items()} for e, grupo in campos.items()}
            try:
                dados = _dados(nome.get(), valores, teto.get(), hermes=fila.hermes_disponivel, treinos=treinos)
            except ValueError as erro:
                aviso.config(text=str(erro))
                return
            alerta = _confirmacao(dados[1], primeira)
            if alerta and not messagebox.askyesno("Publicar equipe?", alerta, parent=tela, default="no"):
                return
            if not tela.winfo_exists():
                return
            try:
                registro = _salvar(app, fila, anterior, dados)
            except ERROS:
                aviso.config(text="Não foi possível confirmar a gravação. Cancele e confira a versão e as permissões.")
                return
            listar(registro["nome"], f'Equipe {registro["nome"]} salva na versão {registro["versao"]}.')

        botoes = barra()
        _botao(botoes, "Cancelar", lambda: listar(anterior and anterior["nome"])).pack(side="left")
        rotulo = "Salvar nova versão" if anterior else "Salvar equipe"
        _botao(botoes, rotulo, salvar, True).pack(side="right")

    def listar(nome=None, mensagem=""):
        limpar(corpo)
        try:
            registros = fila.times()
            treinos[:] = fila.treinos()
        except ERROS:
            _texto(corpo, "Não foi possível consultar as equipes do projeto.", 10, "#97531a").pack(anchor="w")
            botoes = barra()
            _botao(botoes, "Atualizar", listar).pack(side="left")
            _botao(botoes, "Fechar", tela.destroy).pack(side="right")
            return
        pode_editar = app.permite("configurar")
        cabecalho = "Versões atuais" if pode_editar else "Versões atuais  ·  Somente consulta"
        _texto(corpo, cabecalho, 12, VERDE, True).pack(anchor="w", pady=(0, 8))
        tabela = _tabela(corpo, [("Equipe", 202), ("Versão", 72), ("Tentativas", 84),
                                 ("Publicação", 158), ("Responsável", 190)], 5)
        indice = {}
        for r in registros:
            instante = datetime.fromtimestamp(r["instante"]).strftime("%d/%m/%Y %H:%M")
            chave = tabela.insert("", "end", values=(r["nome"], r["versao"], r["teto"],
                                                     instante, r["usuario"] or "Projeto aberto"))
            indice[chave] = r
        detalhe = Frame(corpo, bg=BRANCO)
        detalhe.pack(fill="x", pady=(12, 0))
        if mensagem:
            _texto(corpo, mensagem, 10, VERDE, True).pack(anchor="w", pady=(8, 0))
        botoes = barra()

        def selecionada():
            selecao = tabela.selection()
            return indice.get(selecao[0]) if selecao else None

        def exibir(_=None):
            registro = selecionada()
            limpar(detalhe)
            if pode_editar:
                editar.config(state="normal" if registro else "disabled")
            if registro:
                _texto(detalhe, f'{registro["nome"]}  ·  versão {registro["versao"]}  ·  '
                       f'{registro["usuario"] or "Projeto aberto"}', 10, VERDE, True,
                       wraplength=690).pack(anchor="w", pady=(0, 6))
                grade(detalhe, registro["perfis"])
                dica = "A alternativa mantém a regra. Sem APIs externas."
                if usa_hermes(registro["perfis"]):
                    dica = ("Hermes ACP com modelo simulado. Base histórica obrigatória." if fila.hermes_disponivel
                            else "Canal Hermes desativado. Use o laboratório para iniciar esta equipe.")
                _texto(detalhe, f'Até {registro["teto"]} tentativas por rodada. {dica}', 10, NEUTRO,
                       wraplength=680).pack(anchor="w", pady=(8, 0))
            else:
                aviso = "Escolha uma equipe na lista." if registros else "Nenhuma equipe cadastrada neste projeto."
                _texto(detalhe, aviso, 10, NEUTRO).pack(anchor="w", pady=6)

        if pode_editar:
            _botao(botoes, "Nova equipe", lambda: formulario(primeira=not registros), True).pack(side="left")
            editar = _botao(botoes, "Editar", lambda: formulario(selecionada()))
            editar.pack(side="left", padx=6)
        _botao(botoes, "Atualizar", lambda: listar((selecionada() or {}).get("nome"))).pack(side="left")
        _botao(botoes, "Fechar", tela.destroy).pack(side="right")
        if registros:
            chave = next((k for k, r in indice.items() if r["nome"] == nome), next(iter(indice)))
            tabela.focus(chave)
            tabela.selection_set(chave)
            tabela.see(chave)
        tabela.bind("<<TreeviewSelect>>", exibir)
        exibir()

    listar()
    return tela
