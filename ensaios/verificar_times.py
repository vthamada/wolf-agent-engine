"""Exercita equipes e consulta durante uma execução em uma janela oculta descartável."""

from concurrent.futures import ThreadPoolExecutor
import gc
from pathlib import Path
from secrets import token_urlsafe
import sys
from tempfile import TemporaryDirectory
from threading import Event
import time
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from extensions.local.analistas import analisar
from packages.core import VERSAO_EXECUTOR
from apps.desktop import mesa
from packages.orchestration.fila import Fila
from apps.desktop.janela import Janela


class Oculta(tk.Toplevel):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.withdraw()


def conferir(ok):
    if not ok:
        raise RuntimeError("Falha no cadastro de equipes.")


def controles(pai):
    for filho in pai.winfo_children():
        yield filho
        yield from controles(filho)


def verificar(pasta, *, laboratorio=False, disputa=False):
    # As janelas reabertas no ensaio preservam o interpretador Tcl até o fim do
    # cenário. Libere os ciclos anteriores na thread principal, antes de outro pool.
    gc.collect()
    falhas, chamadas, raizes = [], [], []

    def canal(etapa, modelo, linhas, fim, *, consulta=None):
        # Simula o transporte em memória. O ensaio do servidor Hermes é independente.
        chamadas.append((etapa, modelo, len(consulta), fim > time.monotonic()))
        return analisar(etapa, modelo, linhas, consulta=consulta)

    def iniciar(ativo):
        root = tk.Tk()
        raizes.append(root)
        root.withdraw()
        root.report_callback_exception = lambda tipo, erro, trace: falhas.append(tipo.__name__)
        return root, Janela(root, pasta, hermes=canal if ativo else None)

    root, app = iniciar(laboratorio)

    def obter(tipo):
        tela, = [x for x in root.winfo_children() if isinstance(x, tk.Toplevel)]
        return [x for x in controles(tela) if type(x) is tipo]

    def aguardar():
        fim = time.monotonic() + 90
        while app.ocupada and not falhas and time.monotonic() < fim:
            root.update()
            time.sleep(0.01)
        root.update()
        conferir(not falhas and not app.ocupada)

    def botao(rotulo):
        botao, = [b for b in obter(tk.Button) if b["text"] == rotulo]
        return botao

    def clicar(rotulo):
        conferir(botao(rotulo)["state"] == "normal")
        botao(rotulo).invoke()
        aguardar()

    def abrir():
        app.equipes.invoke()
        root.update()
        conferir(not falhas and len(obter(ttk.Treeview)) == 1)

    def selecionar(nome):
        tabela, = obter(ttk.Treeview)
        linha, = [k for k in tabela.get_children() if tabela.item(k, "values")[0] == nome]
        tabela.selection_set(linha)
        root.update()
        conferir(not falhas)

    par = ("exemplo", "revisao")

    def importar(nome):
        s = app.fila.nova(nome, arquivo=ROOT / "fixtures" / f"catalogo-{nome}.csv")
        s = app.fila.agir(nome, "autorizar", s["pedido"])
        s = app.fila.processar(nome, s["pedido"])
        s = app.fila.agir(nome, "aprovar", s["pedido"])
        conferir(s["estado"] == "concluida")

    def trocar(org, projeto, ativo):
        app.projetos()
        for campo, valor in zip(obter(ttk.Entry), (org, projeto), strict=True):
            campo.delete(0, "end")
            campo.insert(0, valor)
        clicar("Confirmar")
        conferir(app.fila.escopo == (org, projeto) and app.fila.hermes_disponivel is ativo)
        conferir(("Laboratório Hermes" in root.title()) is ativo)

    def verificar_disputa():
        for nome in (*par, "base"):
            importar(nome)

        iniciou, liberar = Event(), Event()

        def aguardar_resposta(*args, **kwargs):
            iniciou.set()
            if not liberar.wait(45):
                raise RuntimeError("Tempo insuficiente para verificar a janela.")
            return canal(*args, **kwargs)

        def interromper(fase, etapa):
            if fase == "apos_retorno" and etapa == "variacao":
                raise InterruptedError()

        executor = Fila(pasta, *app.fila.escopo, hermes=aguardar_resposta)
        perfis = {"integridade": dict(provedor="local", modelo="cobertura", alternativa=None, timeout=60),
                  "variacao": dict(provedor="hermes", modelo="robusto", alternativa="local", timeout=60)}
        executor.configurar_time("revisores", perfis, 3)
        with ThreadPoolExecutor(max_workers=1) as pool:
            opcoes = dict(equipe="revisores", versao=1, base="base")
            s = executor.analise(*par, "criar", **opcoes)
            for corte in (None, interromper):
                iniciou.clear()
                liberar.clear()
                futuro = pool.submit(executor.analise, *par, "processar", pedido=s["pedido"], corte=corte)
                try:
                    conferir(iniciou.wait(25))
                    app.revisoes()
                    aguardar()
                    lista, = obter(ttk.Treeview)
                    conferir(lista.set(lista.focus(), "Estado") == "Em execução")
                    clicar("Abrir rodada")
                    conferir(any("Variação · Em execução" in l["text"] for l in obter(tk.Label)))
                    conferir(any("Use Atualizar" in l["text"] for l in obter(tk.Label)))
                    tabela, = [t for t in obter(ttk.Treeview) if "Executor" in t["columns"]]
                    conferir([tabela.set(i, "Resultado") for i in tabela.get_children()]
                             == ["Confirmada", "Em execução"])
                    clicar("Atualizar")
                    conferir({b["text"] for b in obter(tk.Button)} == {"Fechar", "Atualizar"})
                    viva = app.fila.analise(*par)
                    conferir(viva["estado"] == "executando" and viva["saldo"] == 1)
                finally:
                    liberar.set()
                try:
                    futuro.result(timeout=45)
                    conferir(corte is None)
                except InterruptedError:
                    conferir(corte is interromper)
                clicar("Atualizar")
                atual = app.fila.analise(*par)
                conferir(atual["saldo"] == 1 and atual["tentativas"][0] == viva["tentativas"][0])
                if corte is None:
                    conferir(atual["estado"] == "revisao" and atual["pareceres"] == 2)
                    conferir(botao("Aprovar revisão")["state"] == "normal")
                    clicar("Aprovar revisão")
                    clicar("Fechar")
                    aprovada = executor.analise(*par)
                    s = executor.analise(*par, "reiniciar", pedido=aprovada["pedido"], **opcoes)
                else:
                    conferir(atual["estado"] == "incerta" and atual["pedido"] == viva["pedido"])
                    conferir(botao("Resolver reserva")["state"] == "normal")
                    clicar("Resolver reserva")
                    clicar("Processar")
                    final = app.fila.analise(*par)
                    conferir(final["estado"] == "revisao" and final["saldo"] == 0)
                    conferir([t["estado"] for t in final["tentativas"]] == ["confirmada", "incerta", "confirmada"])
                    clicar("Fechar")
        conferir(chamadas == [("variacao", "robusto", 1, True)] * 2)
        print("OK · consulta em andamento, atualização após recibo, interrupção e alternativa com saldo preservado")

    def verificar_hermes():
        nonlocal root, app
        trocar("local", "beta", False)
        trocar("outra", "alpha", False)
        trocar("local", "alpha", True)
        abrir()
        clicar("Nova equipe")
        obter(ttk.Entry)[0].insert(0, "mista")
        opcoes = ("3", "No aplicativo", "Cobertura", "Hermes ACP", "Hermes ACP", "Robusto",
                  "No aplicativo", "Bayes · Padrão", "Vizinhos · k=3")
        for campo, valor in zip(obter(ttk.Combobox), opcoes, strict=True):
            conferir(valor in campo["values"])
            campo.set(valor)
        with patch("tkinter.messagebox.askyesno", return_value=False) as confirmar:
            clicar("Salvar equipe")
            conferir(app.fila.times() == [] and confirmar.call_args.kwargs["default"] == "no")
            conferir("custom:synthetic" in confirmar.call_args.args[1] and "0.10" in confirmar.call_args.args[1])
        clicar("Salvar equipe")
        clicar("Fechar")
        for nome in par:
            importar(nome)
        mesa.abrir(app, *par)
        aguardar()
        conferir(botao("Criar revisão")["state"] == "disabled")
        conferir(any("terceiro relatório" in l["text"] for l in obter(tk.Label)))
        clicar("Fechar")
        importar("base")
        mesa.abrir(app, *par)
        aguardar()
        _, base = obter(ttk.Combobox)
        conferir(botao("Criar revisão")["state"] == "disabled")
        base.current(1)
        base.event_generate("<<ComboboxSelected>>")
        root.update()
        with patch("tkinter.messagebox.askyesno", return_value=True) as confirmar:
            clicar("Criar revisão")
            conferir(all(t in confirmar.call_args.args[1] for t in ("0.10", "0.13", "cópia")))
        conferir(app.fila.analise(*par)["base"] == "base" and not chamadas)
        conferir(any("0.13" in l["text"] for l in obter(tk.Label)))
        clicar("Fechar")
        app.fechar()

        # Reabrir o mesmo banco no kit padrão permite somente o próximo passo local.
        root, app = iniciar(False)
        abrir()
        selecionar("mista")
        conferir(any("Canal Hermes desativado" in l["text"] for l in obter(tk.Label)))
        clicar("Editar")
        conferir(tuple(c.get() for c in obter(ttk.Combobox)) == opcoes)
        conferir(all("Hermes ACP" not in c["values"] for c in obter(ttk.Combobox)))
        clicar("Salvar nova versão")
        conferir(app.fila.times()[0]["versao"] == 1)
        clicar("Cancelar")
        clicar("Fechar")
        mesa.abrir(app, *par)
        aguardar()
        conferir(botao("Processar")["state"] == "disabled")
        conferir(any("Um passo" in l["text"] and "0.13" in l["text"] for l in obter(tk.Label)))
        clicar("Um passo")
        conferir(all(botao(t)["state"] == "disabled" for t in ("Processar", "Um passo")))
        rodada = app.fila.analise(*par)
        conferir(rodada["proximo_provedor"] == "hermes" and len(rodada["tentativas"]) == 1 and not chamadas)
        rodada_local, = rodada["tentativas"]
        clicar("Fechar")
        app.fechar()

        root, app = iniciar(True)
        mesa.abrir(app, *par)
        aguardar()
        clicar("Processar")
        rodada = app.fila.analise(*par)
        conferir(rodada["estado"] == "revisao" and chamadas == [("variacao", "robusto", 1, True)])
        local, hermes = rodada["tentativas"]
        conferir(local == rodada_local and local["revisao_executor"] == VERSAO_EXECUTOR)
        conferir(hermes["provedor"] == "hermes" and hermes["executor"] == "hermes-acp")
        conferir(hermes["modelo_ia"] == "custom:synthetic" and hermes["triagem"] == "vizinhos:k3")
        tabela, = [t for t in obter(ttk.Treeview) if "Executor" in t["columns"]]
        tabela.selection_set("1")
        root.update()
        conferir(any("custom:synthetic" in l["text"] and "Vizinhos · k=3" in l["text"] for l in obter(tk.Label)))
        clicar("Fechar")

        # A cópia recuperada conserva as evidências. A raiz nova fica sem o canal.
        with patch("tkinter.filedialog.askdirectory", return_value=str(pasta)):
            app.copias()
            clicar("Salvar cópia")
        copia, = pasta.glob("wolf-copia-*")
        destino = pasta / "restaurada"
        destino.mkdir()
        with patch("tkinter.filedialog.askdirectory", side_effect=[str(copia), str(destino)]):
            app.copias()
            clicar("Restaurar em pasta vazia")
        conferir(app.raiz == destino and not app.fila.hermes_disponivel)
        trocar("local", "alpha", False)
        mesa.abrir(app, *par)
        aguardar()
        clicar("Aprovar revisão")
        conferir(app.fila.analise(*par)["estado"] == "concluida" and len(chamadas) == 1)
        clicar("Nova rodada")
        conferir(botao("Iniciar rodada")["state"] == "disabled")
        clicar("Fechar")
        print("OK · Hermes simulado em memória, equipe mista, base obrigatória e retomada no mesmo banco")
        print("OK · canal limitado ao projeto inicial, cópia sem canal e aprovação sem repetir a execução")

    def revisar(outra, gestor):
        mesa.abrir(app, *par)
        aguardar()
        escolha, = obter(ttk.Combobox)
        indice, = [i for i, valor in enumerate(escolha["values"]) if valor.startswith("revisores ")]
        escolha.current(indice)
        escolha.event_generate("<<ComboboxSelected>>")
        clicar("Criar revisão")
        rodada = app.fila.analise(*par)
        conferir(rodada["equipe"] == "revisores" and rodada["versao"] == 3 and not rodada["tentativas"])
        conferir([p["triagem"] for p in rodada["perfis"].values()] == ["bayes:cauteloso", "vizinhos:k5"])
        # Atualizar a equipe fora da mesa não pode alterar os perfis da rodada em andamento.
        outra.entrar("admin", gestor)
        try:
            controle, revisores = outra.times()
            outra.configurar_time("revisores", controle["perfis"], 4, versao=revisores["versao"])
        finally:
            outra.sair()
        clicar("Processar")
        rodada = app.fila.analise(*par)
        conferir(rodada["estado"] == "revisao" and rodada["versao"] == 3 and rodada["saldo"] == 0)
        conferir(rodada["pareceres"] == 2 and rodada["leituras"] == rodada["chamadas_externas"] == 0)
        abas, = obter(ttk.Notebook)
        aba, = [a for a in abas.tabs() if abas.tab(a, "text").startswith("Tentativas")]
        abas.select(aba)
        root.update()
        tabela, = [t for t in controles(root.nametowidget(aba)) if isinstance(t, ttk.Treeview)]
        linhas = [tabela.item(i, "values") for i in tabela.get_children()]
        conferir([tuple(l[:5]) for l in linhas] == [
            ("1", "Integridade", "ACP simulado", "Cadastro", "operador"),
            ("2", "Variação", "No aplicativo", "Limiar", "operador"),
        ])
        conferir(all(l[5].endswith(" ms") and l[6] == "Confirmada" for l in linhas))
        conferir(all(t["estado_triagem"] == "confirmada" for t in rodada["tentativas"]))
        for i, rotulo in enumerate(("Bayes · Cauteloso", "Vizinhos · k=5")):
            tabela.selection_set(str(i))
            root.update()
            conferir(any("Triagem local · " + rotulo in l["text"] for l in obter(tk.Label)))
        aba, = [a for a in abas.tabs() if abas.tab(a, "text").startswith("Triagem")]
        abas.select(aba)
        root.update()
        tabela, = [t for t in controles(root.nametowidget(aba)) if isinstance(t, ttk.Treeview)]
        linhas = [tabela.item(i, "values") for i in tabela.get_children()]
        conferir(len(linhas) == len(rodada["achados"]) == 5)
        conferir({l[-1] for l in linhas} == {"Bayes · Cauteloso", "Vizinhos · k=5"})
        conferir([l[2] for l in linhas] == sorted(l[2] for l in linhas))
        clicar("Fechar")

    try:
        if laboratorio or disputa:
            with patch("tkinter.Toplevel", Oculta), patch("tkinter.messagebox.showerror", side_effect=AssertionError), \
                    patch("tkinter.messagebox.askyesno", return_value=True):
                if disputa:
                    verificar_disputa()
                else:
                    verificar_hermes()
            return
        with patch("tkinter.Toplevel", Oculta), patch("tkinter.messagebox.showerror", side_effect=AssertionError), \
                patch("tkinter.messagebox.askyesno", side_effect=[False, True, False, True, True]) as confirmar:
            abrir()
            clicar("Nova equipe")
            obter(ttk.Entry)[0].insert(0, "revisores")
            campos = obter(ttk.Combobox)
            conferir(all("Hermes ACP" not in c["values"] for c in campos))
            opcoes = ("4", "ACP simulado", "Cadastro", "Processo separado", "No aplicativo", "Limiar", "ACP simulado",
                      "Desativada", "Desativada")
            conferir(all(c.get() == "Desativada" and c.instate(["readonly"]) for c in campos[-2:]))
            for campo, valor in zip(campos, opcoes, strict=True):
                conferir(valor in campo["values"])
                campo.set(valor)
            prazo1, prazo2 = obter(ttk.Spinbox)
            prazo1.set("60")
            prazo2.set("1")
            clicar("Salvar equipe")
            conferir(app.fila.times() == [] and confirmar.call_args.kwargs["default"] == "no")
            clicar("Salvar equipe")
            inicial, = app.fila.times()
            conferir(inicial["versao"] == 1 and inicial["teto"] == 4 and inicial["perfis"] == {
                "integridade": dict(provedor="acp", modelo="cadastro", alternativa="processo", timeout=60),
                "variacao": dict(provedor="local", modelo="limiar", alternativa="acp", timeout=1),
            })
            clicar("Editar")
            conferir(obter(ttk.Entry)[0].instate(["readonly"]))
            conferir(tuple(x.get() for x in obter(ttk.Combobox)) == opcoes)
            obter(ttk.Combobox)[0].set("3")
            obter(ttk.Combobox)[-2].set("Bayes · Cauteloso")
            obter(ttk.Combobox)[-1].set("Vizinhos · k=5")
            clicar("Salvar nova versão")
            conferir("0.8 ou posterior" in confirmar.call_args.args[1] and confirmar.call_args.kwargs["default"] == "no")
            conferir(app.fila.times() == [inicial])
            clicar("Salvar nova versão")
            vigente, = app.fila.times()
            conferir(vigente["versao"] == 2 and vigente["teto"] == 3)
            conferir(vigente["perfis"] == {
                "integridade": dict(inicial["perfis"]["integridade"], triagem="bayes:cauteloso"),
                "variacao": dict(inicial["perfis"]["variacao"], triagem="vizinhos:k5")})

            clicar("Editar")
            conferir(tuple(c.get() for c in obter(ttk.Combobox)[-2:]) == ("Bayes · Cauteloso", "Vizinhos · k=5"))
            outra = Fila(pasta, *app.fila.escopo)
            nova = outra.configurar_time("revisores", vigente["perfis"], 2, versao=2)
            clicar("Salvar nova versão")
            conferir(app.fila.times() == [nova] and any("Cancele" in l["text"] for l in obter(tk.Label)))
            clicar("Cancelar")
            clicar("Fechar")

            for nome in par:
                importar(nome)
            senha, gestor, operador = (token_urlsafe(20) for _ in range(3))
            app.fila.proteger("admin", gestor)
            app.fila.operador("criar", "leitor", papel="auditor", senha=senha)
            app.fila.operador("criar", "operador", papel="operador", senha=operador)
            app.atualizar()
            abrir()
            clicar("Nova equipe")
            obter(ttk.Entry)[0].insert(0, "controle")
            clicar("Salvar equipe")
            segunda, primeira = app.fila.times()
            conferir(segunda["usuario"] == "admin" and segunda["versao"] == 1 and primeira == nova)
            conferir(confirmar.call_count == 5)
            clicar("Fechar")
            app.bloquear()
            conferir(app.equipes["state"] == "disabled")
            app.fila.entrar("leitor", senha)
            app.atualizar()
            abrir()
            conferir({b["text"] for b in obter(tk.Button)} == {"Atualizar", "Fechar"})
            selecionar("revisores")
            clicar("Atualizar")
            conferir({"ACP simulado", "Bayes · Cauteloso", "Vizinhos · k=5"} <= {x["text"] for x in obter(tk.Label)})
            selecionar("controle")
            conferir("Robusto" in {x["text"] for x in obter(tk.Label)})
            clicar("Fechar")
            app.bloquear()
            app.fila.entrar("operador", operador)
            app.atualizar()
            revisar(outra, gestor)
        app.revisoes()
        aguardar()
        clicar("Consumo")
        uso, = [t for t in obter(ttk.Treeview) if "Reservas" in t["columns"]]
        conferir(len(uso.get_children()) == 2)
        for linha in uso.get_children():
            valores = uso.item(linha, "values")
            conferir(valores[0] == "revisores v3" and valores[4:8] == ("1", "1", "0", "0"))
            uso.selection_set(linha)
            root.update()
            modelo = "Bayes · Cauteloso" if valores[1] == "Integridade" else "Vizinhos · k=5"
            conferir(any(modelo in l["text"] and "com prioridade alta" in l["text"] for l in obter(tk.Label)))
        clicar("Voltar às rodadas")
        clicar("Fechar")
    finally:
        app.fechar()
    print("OK · ativação, perfis, versões, conflito de edição, nova equipe e consulta pelo auditor")
    print("OK · rodada na versão escolhida, ACP simulado, processamento e duas tentativas confirmadas")
    print("OK · recusa da migração, dois classificadores, fila ordenada e totais no consumo")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="wolf-equipes-") as tmp:
        verificar(Path(tmp))
        verificar(Path(tmp) / "laboratorio", laboratorio=True)
        verificar(Path(tmp) / "disputa", disputa=True)
