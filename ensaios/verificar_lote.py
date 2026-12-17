"""Percorre o processamento de seleções com Tk oculto e missões sintéticas."""

from pathlib import Path
from secrets import token_urlsafe
import sys
from tempfile import TemporaryDirectory
from threading import Event
import time
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from packages.orchestration.fila import Fila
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
        raise RuntimeError("Execute com as verificações habilitadas.")
    root = tk.Tk()
    root.withdraw()
    falhas = []
    root.report_callback_exception = lambda tipo, erro, trace: falhas.append(tipo.__name__)
    app = Janela(root, pasta)
    fila = app.fila
    instante = int(time.time()) + 10
    fila.relogio = lambda: instante

    def aguardar(pronto=lambda: not app.ocupada):
        fim = time.monotonic() + 90
        root.update()
        while not pronto() and not falhas and time.monotonic() < fim:
            root.update()
            time.sleep(0.01)
        root.update()
        assert not falhas and pronto(), falhas

    def tela():
        atual, = controles(root, Oculta)
        return atual

    def botao(nome):
        grupo = root if nome == "Processar seleção" else tela()
        b, = (b for b in controles(grupo, tk.Button) if b["text"] == nome)
        return b

    def clicar(nome, concluir=True):
        b = botao(nome)
        assert b["state"] == "normal", nome
        b.invoke()
        if concluir:
            aguardar()

    def texto(trecho):
        return any(trecho in str(l["text"]) for l in controles(tela(), tk.Label))

    def tabela():
        t, = controles(tela(), ttk.Treeview)
        return t

    def selecionar(*codigos, espera=0):
        t = tabela()
        t.selection_set(*codigos)
        campo, = controles(tela(), ttk.Spinbox)
        campo.set(str(espera))
        root.update()

    def pronta(codigo, fonte="nenhuma", prioridade=2):
        s = fila.nova(codigo, fonte=fonte, prioridade=prioridade)
        return fila.agir(codigo, "autorizar", s["pedido"])

    liberar = Event()
    try:
        pronta("primeira", prioridade=1)
        pronta("segunda", prioridade=3)
        pronta("fora")
        fila.nova("pendente")
        app.atualizar()
        clicar("Processar seleção")
        assert not tabela().selection() and botao("Iniciar seleção")["state"] == "disabled"
        selecionar("primeira", "pendente")
        assert botao("Iniciar seleção")["state"] == "disabled"
        selecionar("primeira", "segunda", espera=301)
        clicar("Iniciar seleção")
        assert texto("0 a 300")
        selecionar("primeira", "segunda")
        with patch("tkinter.messagebox.askyesno", return_value=False) as confirmar:
            clicar("Iniciar seleção")
            assert confirmar.call_count == 1 and "primeira, segunda" in confirmar.call_args.args[1]
        assert fila.ver("primeira")["leituras"] == 0

        # O segundo processo muda a seleção entre exibir e confirmar.
        outro = Fila(pasta, *fila.escopo, relogio=fila.relogio)
        s = outro.ver("segunda")
        pausada = outro.agir("segunda", "pausar", s["pedido"])
        clicar("Iniciar seleção")
        assert texto("seleção mudou") and fila.ver("primeira")["leituras"] == 0
        assert not tabela().get_children() and botao("Iniciar seleção")["state"] == "disabled"
        outro.agir("segunda", "retomar", pausada["pedido"])
        clicar("Atualizar lista")
        selecionar("segunda", "primeira")
        clicar("Iniciar seleção")
        assert texto("Relatórios para aprovação · 2")
        assert tabela().get_children() == ("primeira", "segunda")
        for codigo in ("primeira", "segunda"):
            assert tabela().set(codigo, "Estado") == "Aguarda aprovação"
            assert tabela().set(codigo, "Resultados") == "10/10"
            assert fila.ver(codigo)["estado"] == "aprovacao" and fila.ver(codigo)["leituras"] == 10
        assert fila.ver("fora")["leituras"] == fila.ver("pendente")["leituras"] == 0
        assert botao("Iniciar seleção")["state"] == "disabled"
        clicar("Fechar")
        print("OK | selecao explicita | revisao obsoleta recusada | 2 relatorios sem aprovacao", flush=True)

        instante += 20
        pronta("esperar", "transitoria")
        clicar("Processar seleção")
        selecionar("esperar")
        clicar("Iniciar seleção")
        assert texto("Limite de espera") and fila.ver("esperar")["leituras"] == 5
        clicar("Atualizar lista")
        selecionar("esperar", espera=20)
        clicar("Iniciar seleção", concluir=False)
        aguardar(lambda: texto("Aguardando até"))
        assert app.ocupada and botao("Fechar")["state"] == "disabled"
        clicar("Parar")
        assert texto("Processamento interrompido") and fila.ver("esperar")["leituras"] == 5
        clicar("Atualizar lista")
        selecionar("esperar", espera=20)
        clicar("Iniciar seleção", concluir=False)
        aguardar(lambda: texto("Aguardando até"))
        instante += 3
        aguardar()
        assert texto("Processamento concluído")
        antes = fila.coleta("esperar")
        assert antes["confirmados"] == 10 and antes["leituras"] == 11
        assert [t["inicio"] for t in antes["tentativas"] if t["item"] == "i05"] == [instante - 3, instante]
        clicar("Fechar")
        print("OK | espera zero | parada durante a espera | HTTP 429 | 11 leituras", flush=True)

        # Segurar o observador após o primeiro commit para clicar em Parar
        # sem depender da velocidade de leitura ou de renderização da máquina.
        instante += 20
        pronta("pausa")
        clicar("Processar seleção")
        selecionar("pausa")
        executar = fila.executar_lote

        def observado(pedidos, *, informar, **opcoes):
            def acompanhar(e):
                informar(e)
                if e["fase"] == "progresso":
                    assert liberar.wait(60)
            return executar(pedidos, informar=acompanhar, **opcoes)

        with patch.object(fila, "executar_lote", observado):
            clicar("Iniciar seleção", concluir=False)
            aguardar(lambda: texto("1 de 10 resultados"))
            clicar("Parar", concluir=False)
            liberar.set()
            aguardar()
        assert texto("Processamento interrompido")
        s = fila.ver("pausa")
        assert s["estado"] == "pausada" and len(s["resultados"]) == s["leituras"] == 1
        clicar("Fechar")
        fila.agir("pausa", "retomar", s["pedido"])
        clicar("Processar seleção")
        selecionar("pausa")
        clicar("Iniciar seleção")
        assert fila.ver("pausa")["leituras"] == 10 and fila.ver("pausa")["estado"] == "aprovacao"
        clicar("Fechar")
        print("OK | parada apos o primeiro item | retomada sem releitura", flush=True)

        instante += 20
        pronta("protegida", "transitoria")
        senha = token_urlsafe(24)
        fila.proteger("gestor", token_urlsafe(24))
        fila.operador("criar", "leitor", "operador", senha)
        app.atualizar()
        assert botao("Processar seleção")["state"] == "disabled" and app.lote() is None
        fila.entrar("leitor", senha)
        app.atualizar()
        clicar("Processar seleção")
        selecionar("protegida", espera=30)
        validade = app.identidade["validade"]
        clicar("Iniciar seleção", concluir=False)
        aguardar(lambda: texto("Aguardando até"))
        instante = validade
        aguardar()
        assert not app.identidade and not list(controles(root, Oculta))
        assert not app.lista.get_children() and botao("Processar seleção")["state"] == "disabled"
        fila.entrar("leitor", senha)
        assert fila.ver("protegida")["leituras"] == 5
        print("OK | acesso de operador | expiracao durante espera sem dados visiveis")
    finally:
        liberar.set()
        if app.ocupada:
            app.pool.shutdown(wait=True)
            app.ocupada = False
        app.fechar()


if __name__ == "__main__":
    with TemporaryDirectory(prefix="wolf-lote-") as tmp, patch("tkinter.Toplevel", Oculta), \
            patch("tkinter.messagebox.askyesno", return_value=True), \
            patch("tkinter.messagebox.showerror", side_effect=AssertionError):
        verificar(Path(tmp))
