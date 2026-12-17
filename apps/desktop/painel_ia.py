"""Configuração e simulação locais. A tela não abre clientes nem pede credenciais."""

from datetime import datetime
import re
from uuid import uuid4

from packages.security.acesso import PERMISSOES


_AGENTES = {"integridade": "Integridade", "variacao": "Variação"}
_NOMES = {
    "codex": "Codex", "claude-code": "Claude Code", "antigravity": "Antigravity",
    "openai": "OpenAI", "anthropic": "Anthropic", "gemini": "Gemini",
}
_ALERTA = "#97531a"


def _usd(micros):
    if type(micros) is not int or micros < 0:
        raise ValueError("Valor monetário inválido.")
    return f"{micros // 1_000_000},{micros % 1_000_000:06d}"


def _limite(texto, assinatura=False):
    """Usa inteiros nas duas modalidades. Um turno não tem cotação em dinheiro."""
    formato = r"[0-9]{1,4}" if assinatura else r"[0-9]{1,3}(?:[.,][0-9]{1,6})?"
    if type(texto) is str and re.fullmatch(formato, texto):
        if assinatura and int(texto) <= 1000:
            return int(texto)
        if not assinatura:
            inteiro, _, fracao = texto.replace(",", ".").partition(".")
            micros = int(inteiro) * 1_000_000 + int(fracao.ljust(6, "0"))
            if micros <= 100_000_000:
                return micros
    raise ValueError("Confira o limite.")


def _opcoes(catalogo):
    opcoes = {}
    for provedor, nome in _NOMES.items():
        if provedor in catalogo:
            modo = {"assinatura": "Assinatura", "api": "API empresarial"}[catalogo[provedor]["modo"]]
            opcoes[f"{modo} · {nome}"] = provedor
    return opcoes


def _dados(teto, valores, catalogo):
    if valores.keys() != _AGENTES.keys():
        raise ValueError("Informe os dois especialistas.")
    perfis = {}
    for agente, (provedor, texto) in valores.items():
        if provedor not in _NOMES or provedor not in catalogo:
            raise ValueError("Escolha um provedor disponível.")
        assinatura = catalogo[provedor]["modo"] == "assinatura"
        perfis[agente] = dict(provedor=provedor, teto=_limite(texto, assinatura))
    return _limite(teto), perfis


def _salvos(painel):
    return painel["teto"], {a: dict(provedor=p["provedor"], teto=p["teto"]) for a, p in painel["perfis"].items()}


def _saldo(registro, assinatura=False):
    unidade = ("turno" if registro["saldo"] == 1 else "turnos") if assinatura else "USD"
    valor = str if assinatura else _usd
    return (f'Gasto {valor(registro["gasto"])}   ·   Reservado {valor(registro["reservado"])}\n'
            f'Saldo {valor(registro["saldo"])} {unidade}')


def _consumo(perfil, assinatura):
    texto = "Simulação · " + _saldo(perfil, assinatura)
    if perfil["provedor"] == "codex":
        externo = perfil["externo"]
        texto += (f'\nSonda real no terminal · saldo {externo["disponivel"]} de {externo["teto"]}'
                  f' · reservado {externo["reservado"]}')
    elif assinatura:
        texto += "\nSonda externa bloqueada · excedentes não verificados"
    return texto


def _disponivel(painel, agente, catalogo, *, cooperacao=False):
    perfil = painel["perfis"][agente]
    ref = catalogo[perfil["provedor"]]
    if (not painel["revisao"] or perfil["teto"] == 0 or perfil["reservado"]
            or perfil.get("externo", {}).get("reservado")):
        return False
    if ref["modo"] == "assinatura":
        return perfil["saldo"] >= 1 and (cooperacao or not perfil.get("encaminhamento") or perfil["saldo"] > 1)
    return painel["teto"] > 0 and min(perfil["saldo"], painel["saldo"]) >= ref["reserva"]


def _resultado(agente, retorno):
    nome = _AGENTES[agente]
    if retorno["estado"] != "confirmada":
        return (f"{nome} · Resultado incerto. Confira a reserva antes de repetir."
                if retorno["estado"] == "incerta" else f"{nome} · Resposta inválida. Confira o consumo.")
    custo = retorno["custo"]
    if custo is None:
        return f"{nome} · Simulação concluída. Um turno local usado. A franquia contratada não foi consultada."
    return (f'{nome} · Simulação concluída. {_usd(custo)} USD · '
            f'{retorno["entrada"]} tokens de entrada e {retorno["saida"]} de saída.')


def _medicao(r):
    if r["modo"] == "assinatura" and not r["real"]:
        return "Simulação de assinatura sem consulta ao plano."
    entrada, saida = r["entrada"], r["saida"]
    if entrada is None or saida is None:
        return "Medição indisponível. O débito local preserva a reserva."
    if any(type(x) is not int or x <= 0 for x in (entrada, saida)):
        raise ValueError("Medição inválida.")
    origem = "Cliente oficial" if r["real"] else "Simulação"
    return f"{origem} · {entrada} tokens de entrada e {saida} de saída."


def _historico(equipe, recibos):
    linhas = []
    estados = {"confirmada": "Confirmada", "incerta": "Incerta",
               "invalida": "Inválida", "conciliada": "Conciliada"}
    for r in recibos[:100]:
        if r["equipe"] != equipe or not re.fullmatch("[a-f0-9]{32}", r["pedido"]):
            raise ValueError("Registro de outra equipe ou inválido.")
        valor = r["reserva"] if r["estado"] == "incerta" else r["consumo"]
        if type(valor) is not int or valor < 0 or r["modo"] not in ("assinatura", "api"):
            raise ValueError("Consumo inválido.")
        uso = f"{valor} turno" if r["modo"] == "assinatura" else f"{_usd(valor)} USD"
        origem = {0: "Simulação", 1: "Terminal real"}[r["real"]]
        instante = datetime.fromtimestamp(r["instante"]).strftime("%d/%m/%y %H:%M:%S")
        linhas.append((r["pedido"], (instante, r["revisao"], _AGENTES[r["agente"]], _NOMES[r["provedor"]],
                                      origem, estados[r["estado"]], uso)))
    return linhas


def _permite(sessao, acao):
    return sessao.get("protegido") is False or (
        sessao.get("protegido") is True and bool(sessao.get("nome")) and sessao.get("papel") in PERMISSOES[acao])


def _exigir(app, fila, sessao, acao):
    if app.ocupada or app.fila is not fila or not _permite(sessao, acao) or fila.identidade() != sessao:
        raise PermissionError("Ação indisponível.")


def _simular(app, fila, sessao, h, painel, agente, dados, catalogo):
    _exigir(app, fila, sessao, "operar")
    if dados != _salvos(painel) or not _disponivel(painel, agente, catalogo):
        raise PermissionError("Confira a configuração e o saldo.")
    return h.simular(painel["equipe"], painel["versao"], painel["revisao"], agente, uuid4().hex)


def abrir(app):
    from tkinter import Frame, StringVar, messagebox, ttk
    from packages.providers.ia import CATALOGO, ErroIA, Homologacao
    from apps.desktop.janela import BRANCO, ERROS, FUNDO, NEUTRO, VERDE, _botao, _tabela, _texto

    if app.ocupada or not app.permite("ler"):
        return None
    fila = app.fila
    tela = app._dialogo("Provedores e custos")
    _texto(tela, " / ".join(fila.escopo) + "    ·    Homologação local", 10, VERDE, True).pack(anchor="w")
    _texto(tela, "Esta tela não acessa contas nem inicia chamadas externas. Os limites de simulação são "
           "independentes dos turnos reais. Salvar uma nova configuração exige autorizar a equipe de novo. "
           "Zero bloqueia o uso.",
           10, NEUTRO, wraplength=740).pack(anchor="w", pady=(4, 10))
    corpo = Frame(tela, bg=BRANCO)
    corpo.pack(fill="both", expand=True)
    opcoes = _opcoes(CATALOGO)

    def limpar():
        for filho in corpo.winfo_children():
            filho.destroy()

    def falha(erro):
        texto = str(erro) if isinstance(erro, ErroIA) else "Confira o acesso, a versão da equipe e os limites."
        messagebox.showerror("Provedores e custos", texto, parent=tela)

    def carregar(nome=None, mensagem=""):
        limpar()
        try:
            sessao = fila.identidade()
            _exigir(app, fila, sessao, "ler")
            equipes = {e["nome"]: e["versao"] for e in fila.times()}
            if not equipes:
                vazio(sessao)
                return
            nome = nome if nome is not None else next(iter(equipes))
            h = Homologacao(fila)
            painel = h.painel(nome)
            if painel["equipe"] != nome or painel["versao"] != equipes[nome]:
                raise PermissionError()
            desenhar(h, painel, sessao, equipes, mensagem)
        except (ErroIA, *ERROS) as erro:
            limpar()
            falha(erro)
            _botao(corpo, "Atualizar", carregar).pack(side="left")
            _botao(corpo, "Fechar", tela.destroy).pack(side="right")

    def vazio(sessao):
        _texto(corpo, "Publique uma equipe em Equipes para definir os provedores de cada especialista.",
               10, negrito=True).pack(anchor="w", pady=8)

        def criar():
            if not messagebox.askyesno("Criar equipe piloto", "A equipe piloto usará duas regras locais. "
                                       "A primeira publicação exigirá escolher uma equipe nas novas revisões. "
                                       "As anteriores serão preservadas. Publicar agora?", parent=tela):
                return
            try:
                _exigir(app, fila, sessao, "configurar")
                locais = {a: dict(provedor="local", modelo=m, timeout=15, alternativa=None)
                          for a, m in (("integridade", "cobertura"), ("variacao", "robusto"))}
                fila.configurar_time("piloto", locais, 2, versao=0)
            except (ErroIA, *ERROS) as erro:
                falha(erro)
                return
            carregar("piloto")

        if _permite(sessao, "configurar"):
            _botao(corpo, "Criar equipe piloto", criar, True).pack(side="left", padx=(0, 8))
        _botao(corpo, "Atualizar", carregar).pack(side="left")
        _botao(corpo, "Fechar", tela.destroy).pack(side="right")

    def historico(h, nome, sessao):
        try:
            _exigir(app, fila, sessao, "ler")
            recibos = h.historico(nome)
            linhas = _historico(nome, recibos)
            medidas = {r["pedido"]: _medicao(r) for r in recibos}
        except (ErroIA, *ERROS) as erro:
            falha(erro)
            return
        limpar()
        _texto(corpo, f"Equipe {nome} · Até 100 provas, com as incertas primeiro", 11, VERDE, True).pack(anchor="w")
        _texto(corpo, "O uso de uma prova incerta mostra o valor reservado. A conciliação mantém esse débito.",
               10, NEUTRO).pack(anchor="w", pady=(4, 10))
        tabela = _tabela(corpo, [("Data e hora", 140), ("Config.", 60), ("Agente", 90), ("Provedor", 98),
                                  ("Origem", 100), ("Estado", 90), ("Uso local", 118)], 10)
        pedidos = {}
        for pedido, valores in linhas:
            tags = ("aviso",) if valores[-2] in ("Incerta", "Inválida") else ()
            pedidos[tabela.insert("", "end", values=valores, tags=tags)] = pedido
        barra = Frame(corpo, bg=BRANCO)
        barra.pack(fill="x", pady=(10, 0))
        _botao(barra, "Voltar", lambda: carregar(nome)).pack(side="left")
        if pedidos:
            _texto(barra, "Pedido selecionado", 9, NEUTRO).pack(side="left", padx=8)
            valor = StringVar(tela)
            ttk.Entry(barra, width=38, state="readonly", textvariable=valor).pack(side="left")
            medicao = _texto(corpo, "", 10, VERDE, True)
            medicao.pack(anchor="w", pady=(8, 0))

            def selecionar(_):
                selecao = tabela.selection()
                valor.set(pedidos[selecao[0]] if selecao else "")
                medicao.config(text=medidas.get(valor.get(), ""))

            tabela.bind("<<TreeviewSelect>>", selecionar)
            tabela.selection_set(next(iter(pedidos)))
            selecionar(None)
        else:
            _texto(barra, "Nenhuma prova registrada.", 10, NEUTRO).pack(side="left", padx=8)
        _botao(barra, "Atualizar", lambda: historico(h, nome, sessao)).pack(side="right")

    def turnos(h, nome, sessao):
        try:
            _exigir(app, fila, sessao, "ler")
            painel = h.painel(nome)
            resumo = h.consumo(nome)
            atual = resumo["projeto"]
            if atual != painel["externo"]:
                raise ErroIA("O consumo mudou. Atualize o painel.")
        except (ErroIA, *ERROS) as erro:
            falha(erro)
            return
        limpar()
        _texto(corpo, f'Turnos reais do projeto · política {atual["politica"]}', 12, VERDE, True).pack(anchor="w")
        _texto(corpo, f'Teto {atual["teto"]}   ·   Debitados {atual["gasto"]}   ·   Reservados '
               f'{atual["reservado"]}   ·   Saldo {atual["saldo"]}', 11, negrito=True).pack(anchor="w", pady=6)
        _texto(corpo, "Todas as equipes e versões. Tokens apenas das tentativas medidas. "
               "A conciliação consome a reserva sem confirmar a resposta. Valores da fatura não verificados.",
               10, NEUTRO, wraplength=740).pack(anchor="w", pady=(0, 8))
        tabela = _tabela(corpo, [("Equipe", 109), ("Agente", 97), ("Certas", 61), ("Inválidas", 75),
                                  ("Conciliadas", 96), ("Incertas", 74), ("Sem uso medido", 123),
                                  ("Tokens ent. / saída", 145)], 6)
        for g in resumo["grupos"]:
            tokens = ("—" if g["entrada_medida"] is None else
                      f'{g["entrada_medida"]} / {g["saida_medida"]}')
            tabela.insert("", "end", values=(g["equipe"], _AGENTES[g["agente"]], g["confirmadas"],
                          g["invalidas"], g["conciliadas"], g["incertas"], g["sem_medicao"], tokens))
        if not resumo["grupos"]:
            _texto(corpo, "Nenhum turno real registrado.", 10, NEUTRO).pack(anchor="w")
        barra = Frame(corpo, bg=BRANCO)
        barra.pack(side="bottom", fill="x", pady=(10, 0))
        _botao(barra, "Voltar", lambda: carregar(nome)).pack(side="left")
        if _permite(sessao, "configurar") and painel["revisao"]:
            _texto(corpo, f'Limites acumulados · equipe {nome} · configuração {painel["revisao"]}',
                   11, VERDE, True).pack(anchor="w", pady=(12, 4))
            linha = Frame(corpo, bg=FUNDO, padx=10, pady=8)
            linha.pack(fill="x")
            campos = {}
            for chave, titulo in {"projeto": "Projeto inteiro", **_AGENTES}.items():
                agente = painel["perfis"].get(chave)
                ativo = not agente or agente["provedor"] == "codex"
                limite = agente.get("externo", {}).get("teto", 0) if agente else atual["teto"]
                _texto(linha, titulo, 10, negrito=True).pack(side="left", padx=6)
                campos[chave] = StringVar(tela, str(limite))
                ttk.Entry(linha, textvariable=campos[chave], width=7,
                          state="normal" if ativo else "disabled").pack(side="left", padx=(0, 12))
            _texto(corpo, "Somente Codex aceita turnos reais. Aumentar o teto do projeto pode liberar "
                   "saldo para outras equipes já autorizadas. Cada pedido exige confirmação no terminal.",
                   10, _ALERTA, wraplength=740).pack(anchor="w", pady=(8, 0))

            def aplicar():
                try:
                    valores = {k: _limite(v.get(), True) for k, v in campos.items()}
                    if not messagebox.askyesno("Revisar limites reais",
                            f'Projeto inteiro · {valores["projeto"]} turnos\nEquipe {nome}\n'
                            f'Integridade · {valores["integridade"]}\nVariação · {valores["variacao"]}\n\n'
                            "Aplicar os tetos acumulados, preservando os débitos?", parent=tela):
                        return
                    _exigir(app, fila, sessao, "configurar")
                    h.limitar(nome, painel["versao"], painel["revisao"], atual["politica"], **valores)
                except (ErroIA, *ERROS) as erro:
                    falha(erro)
                    return
                carregar(nome, "Política de turnos reais salva. Nenhuma chamada enviada.")

            _botao(barra, "Aplicar limites reais", aplicar, True).pack(side="right")

    def dupla(h, nome, sessao):
        try:
            _exigir(app, fila, sessao, "ler")
            painel = h.painel(nome)
            estado = h.dialogo(nome, painel["revisao"])
        except (ErroIA, *ERROS) as erro:
            falha(erro)
            return
        limpar()
        _texto(corpo, f'Cooperação simulada  ·  {nome}  ·  configuração {painel["revisao"]}',
               12, VERDE, True).pack(anchor="w")
        _texto(corpo, "Os especialistas usam os dez itens fictícios do estudo 001. O primeiro verifica "
               "a qualidade e encaminha os itens recuperados. O segundo compara apenas valores conhecidos. "
               "Cada etapa usa um turno simulado. Nenhum dado sai do WOLF.",
               10, NEUTRO, wraplength=720).pack(anchor="w", pady=(6, 12))
        for indice, (agente, titulo) in enumerate(_AGENTES.items(), 1):
            caixa = Frame(corpo, bg=FUNDO, padx=12, pady=10)
            caixa.pack(fill="x", pady=(0, 8))
            perfil = painel["perfis"][agente]
            passo = estado["passos"].get(agente)
            detalhe = "Aguardando a etapa anterior." if agente == "variacao" else "Pronto para conferir o lote."
            if passo:
                parecer = passo["parecer"]
                if not parecer:
                    detalhe = "Sem parecer confirmado. Consulte o histórico de custos antes de prosseguir."
                elif agente == "integridade":
                    detalhe = (f'{parecer["conhecidos"]} valores conhecidos, incluindo {parecer["zeros"]} zeros. '
                               f'Ausentes: {", ".join(x["ref"] for x in parecer["achados"])}.\n'
                               f'Encaminhamento para Variação: {", ".join(parecer["pedidos"])}.')
                else:
                    detalhe = "\n".join(f'{r["ref"]} · ' + ("Sem alerta na comparação com a base."
                                          if r["motivo"] == "sem_alerta" else "Conferir variação.")
                                          for r in parecer["respostas"])
            elif estado["proximo"] == agente and agente == "variacao":
                detalhe = "Encaminhamento recebido. A comparação usará a última base conhecida."
            _texto(caixa, f'{indice}   {titulo}  ·  {_NOMES[perfil["provedor"]]}', 11, VERDE, True).pack(anchor="w")
            _texto(caixa, detalhe, 10, wraplength=690).pack(anchor="w", pady=(4, 0))

        proximo = estado["proximo"]
        mensagem = ""
        if estado["estado"] == "concluida":
            mensagem = "Rodada concluída. Os dois pareceres estão salvos."
        elif estado["estado"] == "bloqueada":
            mensagem = "Rodada bloqueada. Uma reserva conciliada não substitui um parecer."
        elif not _permite(sessao, "operar"):
            mensagem = "Somente operadores podem executar esta etapa."
        elif any(CATALOGO[p["provedor"]]["modo"] != "assinatura" for p in painel["perfis"].values()):
            mensagem = "Escolha dois perfis de assinatura para esta simulação."
        elif not all(_disponivel(painel, a, CATALOGO, cooperacao=True) for a in _AGENTES if a not in estado["passos"]):
            mensagem = "Confira os limites simulados e as reservas antes de iniciar as etapas restantes."
        _texto(corpo, mensagem or "A etapa confirmada pode ser consultada sem novo débito.",
               10, VERDE if not proximo else NEUTRO, wraplength=710).pack(anchor="w", pady=8)

        def executar():
            try:
                _exigir(app, fila, sessao, "operar")
                h.cooperar(nome, painel["versao"], painel["revisao"], proximo)
            except (ErroIA, *ERROS) as erro:
                falha(erro)
            dupla(h, nome, sessao)

        rodape = Frame(corpo, bg=BRANCO)
        rodape.pack(fill="x")
        _botao(rodape, "Voltar", lambda: carregar(nome)).pack(side="left")
        _botao(rodape, "Atualizar", lambda: dupla(h, nome, sessao)).pack(side="left", padx=8)
        if proximo and not mensagem:
            _botao(rodape, "Executar " + _AGENTES[proximo], executar, True).pack(side="right")

    def desenhar(h, painel, sessao, equipes, mensagem):
        nome, versao, revisao = (painel[chave] for chave in ("equipe", "versao", "revisao"))
        editar, operar = (_permite(sessao, acao) for acao in ("configurar", "operar"))
        topo = Frame(corpo, bg=BRANCO)
        topo.pack(fill="x")
        _texto(topo, "Equipe", 10, negrito=True).pack(side="left")
        selecao = ttk.Combobox(topo, values=list(equipes), state="readonly", width=23)
        selecao.set(nome)
        selecao.pack(side="left", padx=8)
        rotulo = f"Configuração {revisao}" if revisao else "Sugestões ainda não salvas"
        _texto(topo, f"Versão {versao}   ·   {rotulo}", 10, NEUTRO).pack(side="left")
        caixa = Frame(corpo, bg=FUNDO, padx=10, pady=8)
        caixa.pack(fill="x", pady=10)
        _texto(caixa, "Teto acumulado de APIs do projeto (USD)", negrito=True).pack(side="left")
        teto = StringVar(tela, _usd(painel["teto"]))
        estado = "normal" if editar else "readonly"
        ttk.Entry(caixa, textvariable=teto, width=13, state=estado).pack(side="left", padx=10)
        _texto(caixa, _saldo(painel), 9, NEUTRO).pack(side="right")
        grade = Frame(corpo, bg=BRANCO)
        grade.pack(fill="x")
        campos, botoes = {}, {}
        aviso = _texto(corpo, "", 10, NEUTRO, wraplength=745)
        aviso.pack(anchor="w", pady=10)
        rodape = Frame(corpo, bg=BRANCO)
        rodape.pack(fill="x")

        def dados():
            return _dados(teto.get(), {a: (opcoes[p.get()], v.get()) for a, (p, v) in campos.items()}, CATALOGO)

        def atualizar(*_, texto=""):
            try:
                alterado = dados() != _salvos(painel)
            except (ValueError, KeyError):
                alterado = True
                texto = "Informe de 0 a 1.000 turnos inteiros ou de 0 a 100 USD com até seis casas decimais."
            if not texto:
                if not revisao or alterado:
                    texto = "Salve os limites antes de simular." if editar else "O gestor precisa salvar os limites."
                elif painel["perfis"]["variacao"].get("encaminhamento"):
                    texto = "Abra Cooperação para responder ao pedido de Integridade com Variação."
                elif operar and not any(_disponivel(painel, a, CATALOGO) for a in _AGENTES):
                    texto = "Simulação indisponível. Confira os limites e as reservas pendentes."
                else:
                    texto = "Somente os operadores simulam em projetos protegidos." if not operar else (
                        "Cada simulação usa a configuração salva e atualiza o saldo local.")
            aviso.config(text=texto, fg=_ALERTA if alterado else NEUTRO)
            for a, botao in botoes.items():
                ativo = not alterado and _disponivel(painel, a, CATALOGO)
                botao.config(state="normal" if ativo else "disabled")

        def salvar():
            try:
                _exigir(app, fila, sessao, "configurar")
                if painel["perfis"]["variacao"].get("encaminhamento") and not messagebox.askyesno(
                        "Cooperação pendente", "Salvar arquiva esta rodada sem a resposta de Variação. Continuar?",
                        parent=tela):
                    return
                h.salvar(nome, versao, revisao, *dados(), topo=painel["topo"])
            except (ErroIA, *ERROS) as erro:
                falha(erro)
                return
            carregar(nome, "Configuração de simulação salva. A execução das revisões permanece inalterada.")

        def simular(agente):
            try:
                r = _simular(app, fila, sessao, h, painel, agente, dados(), CATALOGO)
                texto = _resultado(agente, r)
            except (ErroIA, *ERROS) as erro:
                falha(erro)
                texto = "Confira o estado e o saldo antes de iniciar outra simulação."
            carregar(nome, texto)

        def cartao(coluna, agente):
            perfil = painel["perfis"][agente]
            atual = perfil["provedor"]
            unidade = CATALOGO[atual]["modo"]
            quadro = Frame(grade, bg=FUNDO, padx=12, pady=10)
            grade.columnconfigure(coluna, weight=1, uniform="agentes")
            quadro.grid(row=0, column=coluna, sticky="nsew", padx=(6, 0) if coluna else (0, 6))
            _texto(quadro, _AGENTES[agente], 12, VERDE, True).pack(anchor="w")
            provedor = ttk.Combobox(quadro, values=list(opcoes), state="readonly" if editar else "disabled", width=35)
            provedor.set({v: k for k, v in opcoes.items()}[atual])
            provedor.pack(fill="x", pady=6)
            descricao = _texto(quadro, "", 9, NEUTRO, wraplength=335)
            descricao.pack(anchor="w")
            linha = Frame(quadro, bg=FUNDO)
            linha.pack(fill="x", pady=8)
            titulo = _texto(linha, "", 10, negrito=True)
            titulo.pack(side="left")
            limite = StringVar(tela, str(perfil["teto"]) if unidade == "assinatura" else _usd(perfil["teto"]))
            ttk.Entry(linha, textvariable=limite, width=13, state=estado).pack(side="right")
            campos[agente] = provedor, limite
            saldo = _texto(quadro, "", 9, NEUTRO, wraplength=345)
            saldo.pack(anchor="w")
            if operar:
                botoes[agente] = _botao(quadro, "Simular " + _AGENTES[agente], lambda: simular(agente))
                botoes[agente].pack(anchor="w", pady=(8, 0))

            modo_anterior = unidade

            def escolher(evento=None):
                nonlocal modo_anterior
                ref = CATALOGO[opcoes[provedor.get()]]
                assinatura = ref["modo"] == "assinatura"
                tarifa = ("Franquia da assinatura\nReserva por prova de 1 turno local" if assinatura else
                          f'USD por mil tokens · {_usd(ref["entrada"])} entrada / {_usd(ref["saida"])} saída\n'
                          f'Reserva máxima por prova de {_usd(ref["reserva"])} USD')
                descricao.config(text=f'{ref["modelo"]}\n{tarifa}')
                titulo.config(text="Simulação (turnos)" if assinatura else "Teto acumulado (USD)")
                mesma_unidade = ref["modo"] == unidade
                saldo.config(text=_consumo(perfil, assinatura) if opcoes[provedor.get()] == atual
                             else "Saldo disponível após salvar.")
                if modo_anterior != ref["modo"]:
                    modo_anterior = ref["modo"]
                    valor = perfil["teto"] if mesma_unidade else 0
                    limite.set(str(valor) if assinatura else _usd(valor))
                if evento:
                    atualizar()

            escolher()
            provedor.bind("<<ComboboxSelected>>", escolher)
            observar(limite)

        def observar(variavel):
            registro = variavel.trace_add("write", atualizar)
            rodape.bind("<Destroy>", lambda _: variavel.trace_remove("write", registro), add="+")

        for coluna, agente in enumerate(_AGENTES):
            cartao(coluna, agente)
        observar(teto)

        def navegar(destino):
            try:
                alterado = dados() != _salvos(painel)
            except (ValueError, KeyError):
                alterado = True
            if alterado and not messagebox.askyesno("Configuração em edição",
                                                   "Descartar as alterações ainda não salvas?", parent=tela):
                selecao.set(nome)
                return
            destino()

        selecao.bind("<<ComboboxSelected>>", lambda _: navegar(lambda: carregar(selecao.get())))
        if editar:
            _botao(rodape, "Salvar configuração", salvar, True).pack(side="left", padx=(0, 8))
        _botao(rodape, "Atualizar", lambda: navegar(lambda: carregar(nome))).pack(side="left")
        _botao(rodape, "Histórico de custos", lambda: navegar(lambda: historico(h, nome, sessao))).pack(
            side="left", padx=8)
        _botao(rodape, "Turnos reais", lambda: navegar(lambda: turnos(h, nome, sessao))).pack(side="left")
        if revisao:
            _botao(rodape, "Cooperação", lambda: navegar(lambda: dupla(h, nome, sessao)), True).pack(
                side="left", padx=8)
        _botao(rodape, "Fechar", tela.destroy).pack(side="right")
        atualizar(texto=mensagem)

    carregar()
    return tela
