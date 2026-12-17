"""Teste de aceitação do aplicativo gráfico, com projeto e arquivos descartáveis."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from apps.desktop.janela import Janela


def botoes(pai, texto):
    for filho in pai.winfo_children():
        if isinstance(filho, tk.Button) and filho["text"] == texto:
            yield filho
        yield from botoes(filho, texto)


def conferir(condicao):
    if not condicao:
        raise RuntimeError("Falha no fluxo da janela")


def tabelas(pai):
    for f in pai.winfo_children():
        if isinstance(f, ttk.Treeview):
            yield f
        yield from tabelas(f)


def verificar(pasta, observar=None, observar_mesa=None):
    root = tk.Tk()
    root.withdraw()
    falhas = []
    root.report_callback_exception = lambda tipo, erro, trace: falhas.append(tipo.__name__)
    app = Janela(root, pasta)

    def clicar(rotulo, janela=None):
        botao = next(botoes(janela or root, rotulo))
        botao.invoke()
        limite = time.monotonic() + 60
        while app.ocupada and time.monotonic() < limite:
            root.update()
            time.sleep(0.01)
        root.update()
        conferir(not falhas and not app.ocupada)

    try:
        with patch("tkinter.messagebox.showerror", side_effect=AssertionError("erro na janela")), \
                patch("tkinter.messagebox.askyesno", return_value=True):
            form = app.nova(ROOT / "fixtures/catalogo-exemplo.csv")
            clicar("Confirmar", form)
            codigo = app.selecionada
            conferir(app.atual["estado"] == "autorizacao")
            clicar("Autorizar leitura")
            clicar("Processar")
            conferir(app.atual["estado"] == "aprovacao")
            clicar("Aprovar relatório")
            conferir(len(app.atual["propostas"]) == 3)
            destino = pasta / "entrega.csv"
            with patch("tkinter.filedialog.asksaveasfilename", return_value=str(destino)):
                clicar("Exportar CSV")
            conferir(len(destino.read_text(encoding="utf-8-sig").splitlines()) == 11)
            segundo = app.nova(ROOT / "fixtures/catalogo-revisao.csv")
            clicar("Confirmar", segundo)
            clicar("Autorizar leitura")
            clicar("Processar")
            clicar("Aprovar relatório")
            par = (codigo, app.selecionada)
            diferencas = app.comparar()
            conferir(diferencas is not None)
            clicar("Analisar em equipe", diferencas)
            mesa, = [f for f in root.winfo_children() if isinstance(f, tk.Toplevel)]
            clicar("Criar revisão", mesa)
            clicar("Um passo", mesa)
            conferir(app.fila.analise(*par)["pareceres"] == 1)
            clicar("Fechar", mesa)
            clicar("Revisões")
            resumo, = [f for f in root.winfo_children() if isinstance(f, tk.Toplevel)]
            clicar("Abrir rodada", resumo)
            mesa, = [f for f in root.winfo_children() if isinstance(f, tk.Toplevel)]
            clicar("Processar", mesa)
            pendente = app.fila.analise(*par)
            conferir(pendente["estado"] == "revisao" and len(pendente["achados"]) == 4)
            if observar_mesa:
                observar_mesa(mesa)
            def selecionar_linha(aba, posicao):
                lista = list(tabelas(mesa))[aba]
                linha = lista.get_children()[posicao]
                lista.focus(linha)
                lista.selection_set(linha)
                root.update()
            selecionar_linha(1, 0)
            clicar("Incluir nos achados", mesa)
            conferir(app.fila.analise(*par)["inclusoes"] == 1)
            selecionar_linha(0, -1)
            clicar("Desfazer inclusão", mesa)
            conferir(app.fila.analise(*par)["inclusoes"] == 0)
            clicar("Aprovar revisão", mesa)
            arquivo = pasta / "analise.csv"
            with patch("tkinter.filedialog.asksaveasfilename", return_value=str(arquivo)):
                clicar("Exportar CSV", mesa)
            conferir(len(arquivo.read_text(encoding="utf-8-sig").splitlines()) == 5)
            clicar("Nova rodada", mesa)
            clicar("Iniciar rodada", mesa)
            clicar("Cancelar revisão", mesa)
            clicar("Fechar", mesa)
            clicar("Revisões")
            resumo, = [f for f in root.winfo_children() if isinstance(f, tk.Toplevel)]
            rodadas, = list(tabelas(resumo))
            primeira = rodadas.get_children()[1]
            rodadas.focus(primeira)
            rodadas.selection_set(primeira)
            root.update()
            anterior = pasta / "rodada-1.csv"
            with patch("tkinter.filedialog.asksaveasfilename", return_value=str(anterior)):
                clicar("Exportar rodada", resumo)
            conferir(anterior.read_bytes() == arquivo.read_bytes())
            clicar("Fechar", resumo)
            s = app.fila.nova("controle", fonte="nenhuma", modo="delegado")
            app.selecionada = s["codigo"]
            app.atualizar()
            clicar("Autorizar leitura")
            clicar("Um passo")
            conferir(app.atual["estado"] == "delegada")
            clicar("Pausar")
            clicar("Retomar")
            clicar("Processar")
            clicar("Aprovar relatório")
            equipe = app.equipe()
            clicar("Transferir", equipe)
            for _ in range(3):
                clicar("Concluir", equipe)
            conferir(app.fila.equipe("controle")["estado"] == "concluida")
            equipe.destroy()
            app.fila.nova("conferencia", depende="controle")
            app.fila.nova("revisao", depende="conferencia")
            app.selecionada = codigo
            app.atualizar()
            if observar:
                observar(app)
            original = app.fila.listar()
            with patch("tkinter.filedialog.askdirectory", return_value=str(pasta)):
                clicar("Salvar cópia", app.copias())
            copia, = pasta.glob("wolf-copia-*")
            destino = pasta / "restaurada"
            destino.mkdir()
            with patch("tkinter.filedialog.askdirectory", side_effect=[str(copia), str(destino)]):
                clicar("Restaurar em pasta vazia", app.copias())
            conferir(app.raiz == destino and app.fila.listar() == original)
            conferir(app.fila.equipe("controle")["estado"] == "concluida")
            conferir(not falhas)
    finally:
        app.fechar()
    # Reabrir a área de trabalho sem depender do processo ou de uma sessão de modelo.
    root = tk.Tk()
    root.withdraw()
    app = Janela(root, destino)
    try:
        conferir(app.fila.ver(codigo)["leituras"] == 10 and len(app.fila.listar()) == 5)
        conferir(app.fila.ver("revisao")["bloqueio"] == "conferencia")
        conferir(app.fila.analise(*par, rodada=1)["estado"] == "concluida")
        conferir(app.fila.analise(*par)["estado"] == "cancelada")
    finally:
        app.fechar()
    print("OK: importar, aprovar, exportar, comparar, analisar em equipe, retomar, aprovar e cancelar rodadas, "
          "pausar, transferir, consolidar, copiar, restaurar, reabrir")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="wolf-janela-") as tmp:
        verificar(Path(tmp))
