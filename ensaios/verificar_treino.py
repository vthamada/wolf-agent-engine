"""Roteiro Tk oculto de treinamento, publicação e triagem sobre relatórios sintéticos distintos."""

from pathlib import Path
from secrets import token_urlsafe
import sys
from tempfile import TemporaryDirectory
import time
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from apps.desktop import mesa
from apps.desktop.janela import Janela


class Oculta(tk.Toplevel):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.withdraw()


def controles(pai, tipo):
    for filho in pai.winfo_children():
        if type(filho) is tipo:
            yield filho
        yield from controles(filho, tipo)


def verificar(pasta):
    if not __debug__:
        raise RuntimeError("Ative as verificações do Python.")
    root = tk.Tk()
    root.withdraw()
    falhas = []
    root.report_callback_exception = lambda tipo, erro, trace: falhas.append(tipo.__name__)
    app = Janela(root, pasta / "dados")
    fila = app.fila

    def aguardar():
        fim = time.monotonic() + 60
        root.update()
        while app.ocupada and not falhas and time.monotonic() < fim:
            root.update()
            time.sleep(0.01)
        root.update()
        assert not falhas and not app.ocupada, falhas

    def widgets(tipo):
        return list(controles(root.winfo_children()[-1], tipo))

    def texto(trecho):
        return any(trecho in l["text"] for l in widgets(tk.Label))

    def botao(nome):
        b, = [b for b in widgets(tk.Button) if b["text"] == nome]
        return b

    def clicar(nome):
        b = botao(nome)
        assert b["state"] == "normal", nome
        b.invoke()
        aguardar()

    def importar(nome, prefixo, valores):
        arquivo = pasta / (nome + ".csv")
        linhas = [f"{prefixo}-{i};{v}" for i, v in enumerate(valores, 1)]
        arquivo.write_text("item;valor\n" + "\n".join(linhas) + "\n", encoding="utf8")
        s = fila.nova(nome, arquivo=arquivo)
        s = fila.agir(nome, "autorizar", s["pedido"])
        s = fila.processar(nome, s["pedido"])
        fila.agir(nome, "aprovar", s["pedido"])

    def aprovar(par, prefixo, s):
        for acao, grupo in (("marcar-alta", (1, 4)), ("marcar-normal", (2, 3, 5))):
            s = fila.analise(*par, acao, pedido=s["pedido"], itens=[f"{prefixo}-{i}" for i in grupo])
        return fila.analise(*par, "aprovar", pedido=s["pedido"])

    def escolher(campo, valor):
        assert valor in campo["values"]
        campo.set(valor)
        campo.event_generate("<<ComboboxSelected>>")
        root.update()

    origem, destino = ("origem-a", "origem-b"), ("lote-a", "lote-b")
    try:
        for par, prefixo in ((origem, "EX"), (destino, "LT")):
            importar(par[0], prefixo, (10, 10, 10, 10, 10))
            importar(par[1], prefixo, (0, 3, 20, ""))
        perfis = {"integridade": dict(provedor="local", modelo="cobertura"),
                  "variacao": dict(provedor="local", modelo="limiar")}
        s = fila.analise(*origem, "criar", perfis=perfis)
        s = fila.analise(*origem, "processar", pedido=s["pedido"])
        assert len(s["achados"]) == 5
        aprovar(origem, "EX", s)
        app.revisoes()
        aguardar()
        with patch("tkinter.messagebox.askyesno", side_effect=[False, True]) as confirmar:
            clicar("Criar treino")
            assert not fila.treinos() and confirmar.call_args.kwargs["default"] == "no"
            assert all(x in confirmar.call_args.args[1] for x in ("0.12", "cópia", "origem-a", "origem-b"))
            clicar("Criar treino")
        treino, = fila.treinos()
        assert texto("Treino 1 disponível em Equipes") and treino["treino"] == 1
        clicar("Fechar")
        app.configurar_times()
        clicar("Nova equipe")
        widgets(ttk.Entry)[0].insert(0, "analistas")
        campos = widgets(ttk.Combobox)
        _, _, _, _, provedor, regra, _, ia, ib, ta, tb = campos
        escolher(provedor, "No aplicativo")
        escolher(regra, "Limiar")
        escolher(ta, "Treino 1 · 2 exemplos")
        escolher(tb, "Treino 1 · 3 exemplos")
        assert texto("origem-a → origem-b")
        clicar("Salvar equipe")
        assert texto("Bayes ou Vizinhos") and not fila.times()
        escolher(ia, "Bayes · Padrão")
        escolher(ib, "Vizinhos · k=5")
        clicar("Salvar equipe")
        assert texto("pelo menos 5 exemplos") and not fila.times()
        escolher(ib, "Vizinhos · k=3")
        with patch("tkinter.messagebox.askyesno", return_value=True):
            clicar("Salvar equipe")
        equipe, = fila.times()
        assert all(p["treino"] == 1 for p in equipe["perfis"].values())
        assert texto("origem-a → origem-b")
        clicar("Editar")
        assert all(c.get().startswith("Treino 1") for c in widgets(ttk.Combobox)[-2:])
        clicar("Cancelar")
        clicar("Fechar")
        mesa.abrir(app, *origem)
        aguardar()
        clicar("Nova rodada")
        assert botao("Iniciar rodada")["state"] == "disabled" and texto("usa o treino 1")
        clicar("Fechar")
        mesa.abrir(app, *destino)
        aguardar()
        _, base = widgets(ttk.Combobox)
        escolher(base, origem[0])
        assert botao("Criar revisão")["state"] == "disabled" and texto("usa o treino 1")
        escolher(base, "Sem base")
        clicar("Criar revisão")
        clicar("Processar")
        s = fila.analise(*destino)
        assert s["estado"] == "revisao" and s["saldo"] == 0 and s["leituras"] == 0
        assert all(t["treino"] == 1 and t["resumo_treino"] == treino["resumo"]
                   and t["estado_triagem"] == "confirmada" for t in s["tentativas"])
        tabela, = [t for t in widgets(ttk.Treeview) if "Método local" in t["columns"]]
        assert len(tabela.get_children()) == 5
        assert all("Treino 1" in tabela.set(i, "Método local") for i in tabela.get_children())
        assert texto("Treino 1") and texto("Reserva ")
        clicar("Fechar")
        aprovar(destino, "LT", s)
        fila.proteger("gestor", token_urlsafe(20))
        senha = token_urlsafe(20)
        fila.operador("criar", "leitor", papel="auditor", senha=senha)
        app.bloquear()
        fila.entrar("leitor", senha)
        app.atualizar()
        app.revisoes()
        aguardar()
        assert all(b["text"] != "Criar treino" for b in widgets(tk.Button))
        clicar("Consumo")
        assert texto("Treino 1")
        clicar("Voltar às rodadas")
        tabela, = [t for t in widgets(ttk.Treeview) if "Rodada" in t["columns"]]
        ref, = [i for i in tabela.get_children() if tabela.set(i, "Anterior") == destino[0]]
        tabela.focus(ref)
        tabela.selection_set(ref)
        aguardar()
        clicar("Avaliar métodos")
        assert texto("Variação com treino 1")
        resultados, = widgets(ttk.Treeview)
        linhas = [resultados.item(i, "values") for i in resultados.get_children()]
        assert len(linhas) == 38 and linhas[1][0] == "Gravada"
        assert all("T1" in campo for campo in linhas[1][1:3])
        assert all("T1" not in campo for linha in linhas[2:] for campo in linha[1:3])
        clicar("Voltar")
        clicar("Fechar")
        assert len(fila.treinos()) == 1 and not falhas
    finally:
        app.fechar()
    print("OK · treino explícito, dois métodos, recusa de fontes repetidas e revisão independente")
    print("OK · cinco sugestões, dois recibos, auditor sem criação, consumo e avaliação")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="wolf-treino-") as tmp, patch("tkinter.Toplevel", Oculta):
        verificar(Path(tmp))
