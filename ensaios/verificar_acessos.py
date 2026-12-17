"""Exercita o controle de acessos da janela com dados sintéticos e contas efêmeras."""

from pathlib import Path
from secrets import token_urlsafe
import sys
from tempfile import TemporaryDirectory
import time
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from packages.security.cifra import disponivel
from apps.desktop.janela import Janela


class Oculta(tk.Toplevel):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.withdraw()


def conferir(ok):
    if not ok:
        raise RuntimeError("Falha no fluxo de acessos da janela.")


def controles(pai):
    for filho in pai.winfo_children():
        yield filho
        yield from controles(filho)


def verificar(pasta):
    root = tk.Tk()
    root.withdraw()
    falhas = []
    root.report_callback_exception = lambda tipo, erro, trace: falhas.append(tipo.__name__)
    app = Janela(root, pasta / "original")

    def modal():
        tela, = [x for x in root.winfo_children() if isinstance(x, tk.Toplevel)]
        return tela

    def clicar(rotulo):
        botao, = [x for x in controles(modal()) if isinstance(x, tk.Button) and x["text"] == rotulo]
        botao.invoke()
        fim = time.monotonic() + 60
        while app.ocupada and time.monotonic() < fim:
            root.update()
            time.sleep(0.01)
        conferir(not falhas and not app.ocupada)

    def preencher(*valores):
        campos = [x for x in controles(modal()) if type(x) is ttk.Entry]
        conferir(len(campos) == len(valores))
        for i, (campo, valor) in enumerate(zip(campos, valores)):
            conferir(bool(campo["show"]) == (i > 0))
            campo.insert(0, valor)

    def bloqueada():
        conferir(not app.fila.identidade()["nome"] and app.identidade is None)
        conferir(not app.lista.get_children() and not app.selecionada and not app.atual)
        conferir(all(total["text"] == "—" for total in app.totais))
        conferir(not any(isinstance(x, tk.Toplevel) for x in root.winfo_children()))
        conferir(all(b["state"] == "disabled" for b in [*app.operacoes, app.backup, app.rodadas]))

    def entrada(nome=None, senha=None):
        def responder():
            if nome:
                preencher(nome, senha)
                clicar("Entrar")
            else:
                clicar("Cancelar")

        def expirar():
            falhas.append("tempo")
            app.bloquear()

        root.after(1, responder)
        limite = root.after(15000, expirar)
        app.acessos()
        root.after_cancel(limite)
        conferir(not falhas and app.fila.identidade()["nome"] == nome)

    def copia():
        segredo = token_urlsafe(20)
        destino = pasta / "recuperada"
        destino.mkdir()
        with patch("tkinter.simpledialog.askstring", side_effect=[segredo] * 3) as pedir:
            app.copias()
            botoes = {x["text"] for x in controles(modal()) if isinstance(x, tk.Button)}
            conferir(botoes == {"Salvar cifrada", "Restaurar cifrada"})
            with patch("tkinter.filedialog.askdirectory", return_value=str(pasta)):
                clicar("Salvar cifrada")
            arquivo, = pasta.glob("wolf-copia-*.wolf")
            app.copias()
            with patch("tkinter.filedialog.askopenfilename", return_value=str(arquivo)), \
                    patch("tkinter.filedialog.askdirectory", return_value=str(destino)):
                clicar("Restaurar cifrada")
            conferir(pedir.call_count == 3 and all(c.kwargs["show"] == "*" for c in pedir.call_args_list))
        conferir(app.raiz == destino and app.fila.identidade()["protegido"])
        bloqueada()

    try:
        cifra = disponivel()
        with patch("tkinter.Toplevel", Oculta), patch("tkinter.messagebox.askyesno", return_value=True), \
                patch("tkinter.messagebox.showerror", side_effect=AssertionError("Erro da janela")):
            gestor, operador = token_urlsafe(20), token_urlsafe(20)
            app.fila.nova("rascunho")
            app.atualizar()
            app.acessos()
            clicar("Ativar proteção")
            preencher("admin", gestor, gestor)
            clicar("Ativar proteção")
            conferir(app.identidade["papel"] == "gestor")
            clicar("Criar acesso")
            preencher("teste", operador, operador)
            clicar("Salvar")
            conferir(len(app.fila.operadores()) == 2)
            clicar("Trilha do projeto")
            conferir(any(isinstance(t, ttk.Treeview) and len(t.get_children()) >= 2 for t in controles(modal())))
            clicar("Voltar")
            clicar("Encerrar sessão")
            bloqueada()
            entrada()
            bloqueada()
            if cifra:
                entrada("admin", gestor)
                copia()
            entrada("teste", operador)
            conferir(app.identidade["papel"] == "operador" and app.selecionada == "rascunho")
            conferir(app.backup["state"] == "disabled")
            tela = app.acessos()
            botoes = {x["text"] for x in controles(tela) if isinstance(x, tk.Button)}
            conferir(botoes == {"Trocar minha senha", "Encerrar sessão", "Fechar"})
            vencimento = app.identidade["validade"]
            app.fila.relogio = lambda: vencimento
            root.after_cancel(app.verificacao)
            app._vigiar()
            bloqueada()
            conferir(not falhas and not tela.winfo_exists())
    finally:
        app.fechar()
    print("OK · ativar, criar, auditar, encerrar, cancelar, entrar, expirar e limpar")
    print("OK · salvar e restaurar cópia cifrada" if cifra else "Cópia cifrada indisponível. Etapa omitida.")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="wolf-acessos-") as tmp:
        verificar(Path(tmp))
