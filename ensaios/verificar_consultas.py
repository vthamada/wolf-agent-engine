"""Valida no Tk oculto a seleção de base, a troca de pareceres e a retomada."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from packages.core import VERSAO_EXECUTOR
from apps.desktop import mesa
from apps.desktop.janela import Janela


class Oculta(tk.Toplevel):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.attributes("-alpha", 0.0)


def conferir(condicao):
    if not condicao:
        raise RuntimeError("Falha no painel de consultas.")


def controles(pai, tipo):
    for filho in pai.winfo_children():
        if isinstance(filho, tipo):
            yield filho
        yield from controles(filho, tipo)


def preparar(fila, pasta):
    lotes = {
        "base": "SKU-01;8\nSKU-02;5\nSKU-03;\nSKU-04;0\nSKU-05;7\n",
        "anterior": "SKU-01;\nSKU-02;\nSKU-03;\nSKU-04;\nSKU-05;7\nSKU-06;\n",
        "atual": "SKU-01;2\nSKU-02;5\nSKU-03;0\nSKU-04;1\nSKU-05;3\nSKU-06;4\n",
    }
    for codigo, dados in lotes.items():
        arquivo = pasta / (codigo + ".csv")
        arquivo.write_text("item;valor\n" + dados, encoding="utf8")
        s = fila.nova(codigo, arquivo=arquivo)
        s = fila.agir(codigo, "autorizar", s["pedido"])
        s = fila.processar(codigo, s["pedido"])
        s = fila.agir(codigo, "aprovar", s["pedido"])
        conferir(s["estado"] == "concluida")
    fila.configurar_time("revisores", {
        "integridade": dict(provedor="local", modelo="cobertura", alternativa=None, timeout=10),
        "variacao": dict(provedor="acp", modelo="limiar", alternativa="local", timeout=30),
    }, 3)


def verificar(pasta, observar=None, *, demonstracao=False):
    root = tk.Tk()
    root.withdraw()
    falhas = []
    root.report_callback_exception = lambda tipo, erro, trace: falhas.append(tipo.__name__)
    app = Janela(root, pasta, projeto="demonstracao" if demonstracao else "alpha")
    par = ("exemplo", "revisao") if demonstracao else ("anterior", "atual")

    def aguardar():
        limite = time.monotonic() + 90
        while app.ocupada and not falhas and time.monotonic() < limite:
            root.update()
            time.sleep(0.01)
        root.update()
        conferir(not falhas and not app.ocupada)

    def tela():
        janela, = controles(root, tk.Toplevel)
        return janela

    def habilitado(rotulo):
        botao, = [b for b in controles(tela(), tk.Button) if b["text"] == rotulo]
        return botao["state"] == "normal"

    def clicar(rotulo, origem=None):
        botao, = [b for b in controles(origem or tela(), tk.Button) if b["text"] == rotulo]
        conferir(botao["state"] == "normal")
        botao.invoke()
        aguardar()

    def base():
        equipe, escolha = controles(tela(), ttk.Combobox)
        conferir(equipe.get().startswith("revisores ") and escolha.instate(["readonly"]))
        conferir(escolha["values"] == ("Sem base", "base") and escolha.current() == 0)
        return escolha

    def obter_tabela(titulo):
        abas, = controles(tela(), ttk.Notebook)
        aba, = [a for a in abas.tabs() if abas.tab(a, "text").startswith(titulo)]
        abas.select(aba)
        root.update()
        tabela, = controles(root.nametowidget(aba), ttk.Treeview)
        return tabela

    def linhas(titulo):
        tabela = obter_tabela(titulo)
        return [tabela.item(i, "values") for i in tabela.get_children()]

    def conferir_detalhe(tabela, linha, executor, total=None, triagem=None):
        tabela.selection_set(linha)
        root.update()
        rotulos = [l["text"] for l in controles(tabela.master.master, tk.Label)]
        detalhe, = [texto for texto in rotulos if f"Revisão {VERSAO_EXECUTOR}" in texto]
        metodo = "Triagem local · " + triagem if triagem else "Sem modelo de IA"
        conferir(executor in detalhe and metodo in detalhe)
        if total is not None:
            conferir(f"Confirmada ({total})" in detalhe)
        else:
            conferir("Reserva " in detalhe and "Recibo " in detalhe)

    def conferir_prioridades():
        def supervisionar():
            abas, = controles(tela(), ttk.Notebook)
            conferir(abas.tab(abas.select(), "text") == "Conferência")
            return obter_tabela("Conferência")

        def selecionar(tabela, *nomes):
            ids = [i for i in tabela.get_children() if tabela.set(i, "Item") in nomes]
            conferir(len(ids) == len(nomes))
            tabela.focus(ids[0])
            tabela.selection_set(ids)
            root.update()

        tabela = obter_tabela("Conferência")
        manual, = [tabela.set(i, "Item") for i in tabela.get_children()
                   if tabela.set(i, "Sugestão") == "Sem triagem"]
        selecionar(tabela, "SKU-01")
        conferir(tabela.set(tabela.focus(), "Sugestão") == "Alta")
        conferir(tabela.set(tabela.focus(), "Supervisão") == "Pendente")
        antes = app.fila.analise(*par)
        with patch("tkinter.messagebox.askyesno", side_effect=[False, True, False, True, True]) as aceitar, \
                patch("extensions.local.triagem.classificar", side_effect=AssertionError("triagem repetida")), \
                patch("packages.providers.acp.despachar", side_effect=AssertionError("parecer repetido")):
            clicar("Normal")
            conferir(aceitar.call_args.kwargs["default"] == "no" and "0.9" in aceitar.call_args.args[1])
            conferir(app.fila.analise(*par) == antes)
            clicar("Normal")
            tabela = supervisionar()
            conferir(tabela.set(tabela.focus(), "Supervisão") == "Normal")
            conferir(not habilitado("Normal") and not habilitado("Aprovar revisão"))
            estado = app.fila.analise(*par)
            conferir(estado["conferencia"] == dict(total=4, conferidos=1, pendentes=3, altas=0, normais=1,
                                                   divergencias=1))
            clicar("Próximo pendente")
            conferir(tabela.set(tabela.focus(), "Supervisão") == "Pendente")
            clicar("Fechar")
            mesa.abrir(app, *par)
            aguardar()
            tabela = supervisionar()
            conferir(tabela.set(tabela.focus(), "Supervisão") == "Pendente")
            selecionar(tabela, *(tabela.set(i, "Item") for i in tabela.get_children()))
            clicar("Normal")
            conferir("3 achados" in aceitar.call_args.args[1] and aceitar.call_args.kwargs["default"] == "no")
            conferir(app.fila.analise(*par) == estado)
            clicar("Normal")
            tabela = supervisionar()
            conferir(habilitado("Aprovar revisão"))
            selecionar(tabela, manual)
            clicar("Desmarcar")
            conferir(not habilitado("Aprovar revisão"))
            tabela = supervisionar()
            conferir(tabela.set(tabela.focus(), "Item") == manual)
            clicar("Alta")
            selecionar(supervisionar(), "SKU-01")
            clicar("Alta")
            atual = app.fila.analise(*par)
            conferir(atual["conferencia"] == dict(total=4, conferidos=4, pendentes=0, altas=2, normais=2,
                                                  divergencias=0))
            conferir(atual["tentativas"] == antes["tentativas"] and atual["estado"] == "revisao")
            clicar("Aprovar revisão")
            conferir(aceitar.call_count == 5 and app.fila.analise(*par)["estado"] == "concluida")
            conferir(len(linhas("Conferência")) == 4)
            conferir(not any(b["text"] in ("Normal", "Alta", "Desmarcar") for b in controles(tela(), tk.Button)))

    def conferir_paginas():
        from apps.desktop.painel_conferencia import montar

        achados = [dict(item=f"SKU-{n:03}", motivo="queda", etapa="variacao", antes=8, depois=2,
                        qualidade_antes="known", qualidade_depois="known", prioridade_humana="alta")
                   for n in range(204)]
        for n in (4, 203):
            del achados[n]["prioridade_humana"]
        rodada = dict(achados=achados, conferencia=dict(total=204, conferidos=202, pendentes=2, altas=202,
                                                       normais=0, divergencias=0))
        janela = tk.Toplevel(root)
        abas = ttk.Notebook(janela)
        abas.pack(fill="both", expand=True)
        envios = []
        montar(abas, rodada, True, lambda acao, s, itens: envios.append((acao, itens)))
        root.update()
        tabela = obter_tabela("Conferência")
        conferir(tabela.selection() == ("4",) and len(tabela.get_children()) == 100)
        clicar("Próximo pendente")
        conferir(tabela.selection() == ("203",) and len(tabela.get_children()) == 4)
        clicar("Alta")
        conferir(envios == [("marcar-alta", ["SKU-203"])])
        clicar("Próximo pendente")
        conferir(tabela.selection() == ("4",))
        clicar("Página seguinte")
        conferir(tabela.selection() == ("100",))
        clicar("Página anterior")
        conferir(tabela.selection() == ("0",))
        janela.destroy()

    def conferir_avaliacao():
        origem = tela()
        rodadas, = controles(origem, ttk.Treeview)
        primeira, = [i for i in rodadas.get_children() if rodadas.set(i, "Rodada") == "1"]
        conferir(not habilitado("Avaliar métodos"))
        rodadas.focus(primeira)
        rodadas.selection_set(primeira)
        root.update()
        antes = app.fila.analise(*par, rodada=1)
        conferir(antes["estado"] == "concluida" and antes["conferencia"]["conferidos"] == 4)
        clicar("Avaliar métodos")
        avaliacao, = [j for j in controles(root, tk.Toplevel) if j is not origem]
        tabela, = controles(avaliacao, ttk.Treeview)
        limite, = controles(avaliacao, ttk.Spinbox)
        for topo in (2, 1):
            if topo == 1:
                limite.set("1")
                clicar("Recalcular", avaliacao)
            conferir(limite.get() == str(topo))
            conferir(any(f"Topo considera os primeiros {topo}." in l["text"] for l in controles(avaliacao, tk.Label)))
            dados = [tabela.item(i, "values") for i in tabela.get_children()]
            conferir(len(dados) == 38 and len({r[1:3] for r in dados[2:]}) == 36)
            conferir(dados[0][:3] == ("Original", "Desativada", "Desativada"))
            conferir(dados[1][:3] == ("Gravada", "Bayes padrão", "3 vizinhos"))
            conferir(all(0 <= int(r[3]) <= topo for r in dados))
            conferir(tabela.set(tabela.focus(), "Ordem") == "Gravada")
        clicar("Voltar", avaliacao)
        conferir(tela() is origem and app.fila.analise(*par, rodada=1) == antes)

    def conferir_treino():
        app.atualizar()
        with patch("tkinter.Toplevel", Oculta), patch("tkinter.messagebox.showerror", side_effect=AssertionError), \
                patch("wolf_engine.LocalConnector.call", side_effect=AssertionError("releitura")), \
                patch("packages.providers.acp.despachar", side_effect=AssertionError("reenvio")):
            app.revisoes()
            aguardar()
            clicar("Abrir rodada")
            conferir(linhas("Consultas") == [("SKU-006", "8", "Ausente", "2", "Pendente", "—")])
            tentativas = obter_tabela("Tentativas")
            inicial, = tentativas.get_children()
            conferir_detalhe(tentativas, inicial, "WOLF ACP", triagem="Bayes · Padrão")
            clicar("Processar")
            s = app.fila.analise(*par)
            conferir((s["rodada"], s["estado"], s["saldo"], s["pareceres"]) == (2, "revisao", 1, 2))
            conferir(s["consultas"][0]["motivo"] == "queda" and len(linhas("Achados")) == 5)
            tentativas = obter_tabela("Tentativas")
            conferir_detalhe(tentativas, tentativas.get_children()[1], "Processo WOLF", triagem="Vizinhos · k=3")
            triagem = linhas("Triagem")
            conferir(len(triagem) == 5 and [r[2] for r in triagem] == sorted(r[2] for r in triagem))
            conferir({r[-1] for r in triagem} == {"Bayes · Padrão", "Vizinhos · k=3"})
            conferir([r[0] for r in linhas("Achados")] == [a["item"] for a in s["achados"]])
            clicar("Fechar")
            app.revisoes()
            aguardar()
            conferir_avaliacao()
            clicar("Consumo")
            gastos, = [t for t in controles(tela(), ttk.Treeview) if "Reservas" in t["columns"]]
            totais = {gastos.set(i, "Executor"): gastos.set(i, "Confirmadas") for i in gastos.get_children()}
            conferir(totais == {"WOLF ACP": "2", "Processo WOLF": "2"})
            clicar("Voltar às rodadas")
            clicar("Fechar")

    try:
        if demonstracao:
            return conferir_treino()
        preparar(app.fila, pasta)
        app.atualizar()
        with patch("tkinter.Toplevel", Oculta), patch("tkinter.messagebox.showerror", side_effect=AssertionError), \
                patch("tkinter.messagebox.askyesno", side_effect=[False, True, True, True, True, True]) as confirmar, \
                patch("wolf_engine.LocalConnector.call", side_effect=AssertionError("Releitura da fonte")):
            conferir_paginas()
            mesa.abrir(app, *par)
            aguardar()
            base().current(1)
            clicar("Criar revisão")
            conferir(app.fila.analise(*par) is None and confirmar.call_args.kwargs["default"] == "no")
            conferir("0.6" in confirmar.call_args.args[1] and "base → anterior → atual" in confirmar.call_args.args[1])
            conferir("0.13" in confirmar.call_args.args[1] and "cópia" in confirmar.call_args.args[1])
            clicar("Criar revisão")
            conferir(any("0.13" in l["text"] for l in controles(tela(), tk.Label)))
            clicar("Um passo")
            pedidos = linhas("Consultas")
            conferir(pedidos == [
                ("SKU-01", "8", "Ausente", "2", "Pendente", "—"),
                ("SKU-02", "5", "Ausente", "5", "Pendente", "—"),
                ("SKU-03", "Ausente", "Ausente", "0", "Sem referência", "—"),
                ("SKU-04", "0", "Ausente", "1", "Pendente", "—"),
                ("SKU-06", "Sem registro", "Ausente", "4", "Sem referência", "—"),
            ])
            clicar("Fechar")
            app.revisoes()
            aguardar()
            rodadas, = controles(tela(), ttk.Treeview)
            conferir(rodadas.item(rodadas.get_children()[0], "values")[-2:] == ("base", "0/5"))
            clicar("Abrir rodada")
            conferir(linhas("Consultas") == pedidos)
            clicar("Processar")
            s = app.fila.analise(*par)
            conferir(s["base"] == "base" and s["estado"] == "revisao" and s["saldo"] == 1)
            conferir(s["leituras"] == s["chamadas_externas"] == 0 and s["pareceres"] == 2)
            conferir([r["provedor"] for r in s["tentativas"]] == ["local", "acp"])
            tentativas = obter_tabela("Tentativas")
            for linha, executor in zip(tentativas.get_children(), ("WOLF local", "WOLF ACP"), strict=True):
                conferir(tentativas.set(linha, "Executor") == executor)
                conferir(tentativas.set(linha, "Resultado") == "Confirmada")
                conferir_detalhe(tentativas, linha, executor)
            conferir(sorted(linhas("Achados")) == [
                ("SKU-01", "Queda de pelo menos 50%", "Variação", "8", "Ausente", "2"),
                ("SKU-04", "Deixou de ser zero", "Variação", "0", "Ausente", "1"),
                ("SKU-05", "Queda de pelo menos 50%", "Variação", "—", "7", "3"),
            ])
            respostas = linhas("Consultas")
            conferir([r[-2:] for r in respostas] == [
                ("Respondida", "Queda de pelo menos 50%"), ("Respondida", "Sem alerta"),
                ("Sem referência", "—"), ("Respondida", "Deixou de ser zero"), ("Sem referência", "—"),
            ])
            if observar:
                observar(tela())
            clicar("Aprovar revisão")
            conferir(app.fila.analise(*par)["estado"] == "concluida")
            clicar("Nova rodada")
            base().current(1)
            clicar("Iniciar rodada")
            clicar("Um passo")
            clicar("Cancelar revisão")
            conferir([r[-2] for r in linhas("Consultas")].count("Cancelada") == 3)
            clicar("Nova rodada")
            base()
            clicar("Iniciar rodada")
            clicar("Processar")
            conferir(len(linhas("Achados")) == 1)
            abas, = controles(tela(), ttk.Notebook)
            conferir(not any(abas.tab(a, "text").startswith(("Consultas", "Triagem")) for a in abas.tabs()))
            conferir(app.fila.analise(*par, rodada=1)["consultas"] == s["consultas"])
            conferir(confirmar.call_count == 6)
            clicar("Fechar")
            app.revisoes()
            aguardar()
            rodadas, = controles(tela(), ttk.Treeview)
            dados = [rodadas.item(i, "values") for i in rodadas.get_children()]
            conferir({r[2]: r[-2:] for r in dados} == {"1": ("base", "3/5"), "2": ("base", "0/5"), "3": ("—", "—")})
            clicar("Consumo")
            gastos, = [t for t in controles(tela(), ttk.Treeview) if "Reservas" in t["columns"]]
            ids = {gastos.set(i, "Executor"): i for i in gastos.get_children()}
            conferir(len(gastos.get_children()) == len(ids) == 2)
            for executor, total in (("WOLF ACP", 2), ("WOLF local", 3)):
                conferir(int(gastos.set(ids[executor], "Confirmadas")) == total)
                conferir_detalhe(gastos, ids[executor], executor, total)
            clicar("Voltar às rodadas")
            clicar("Fechar")
            anterior = app.fila.analise(*par)
            anterior = app.fila.analise(*par, "cancelar", pedido=anterior["pedido"])
            perfis = anterior["perfis"]
            perfis["variacao"]["triagem"] = "regra:impacto"
            app.fila.configurar_time("revisores", perfis, 3, versao=1)

            def reiniciar():
                rodada = app.fila.analise(*par)
                app.fila.analise(*par, "reiniciar", equipe="revisores", versao=2,
                                 base="base", pedido=rodada["pedido"])
                mesa.abrir(app, *par)
                aguardar()

            reiniciar()
            clicar("Processar")
            atual = app.fila.analise(*par)
            conferir([r[0] for r in linhas("Achados")] == [a["item"] for a in atual["achados"]])
            conferencia = linhas("Triagem")
            conferir([(r[1], r[2]) for r in conferencia] == [
                ("SKU-01", "Alta"), ("SKU-05", "Normal"), ("SKU-04", "Normal")])
            conferir(all(r[-1] == "Regra de impacto" for r in conferencia))
            tabela = obter_tabela("Outras mudanças")
            tabela.selection_set(tabela.get_children()[0])
            clicar("Incluir nos achados")
            conferir(linhas("Triagem")[-1][2:4] == ("Sem triagem", "Supervisão"))
            conferir_prioridades()
            clicar("Fechar")
            reiniciar()
            with patch("extensions.local.triagem.classificar", side_effect=TimeoutError()):
                clicar("Processar")
            atual = app.fila.analise(*par)
            conferir(atual["estado"] == "revisao" and len(linhas("Achados")) == 3)
            conferir(all(r[2] == "Sem triagem" for r in linhas("Triagem")))
            conferir(any("Prazo da triagem esgotado" in l["text"] for l in controles(tela(), tk.Label)))
            conferir(any("Triagem incompleta" in l["text"] for l in controles(tela(), tk.Label)))
            clicar("Fechar")
    finally:
        app.fechar()
    print("OK · cinco consultas, três respostas, dois alertas históricos, nenhuma releitura")
    print("OK · recusa, retomada, aprovação, cancelamento e nova rodada sem base")
    print("OK · revisão por executor e cinco tentativas confirmadas no consumo")
    print("OK · ordem de prioridade, inclusão manual e preservação do parecer após perda do prazo da triagem")
    print("OK · conferência, edição em lote, reabertura, correção e aprovação sem reenvio")
    print("OK · navegação entre 204 achados simulados em três páginas")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="wolf-consultas-") as tmp:
        verificar(Path(tmp))
