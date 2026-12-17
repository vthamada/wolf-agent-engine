"""Exercita pelo Tk oculto a demonstração empacotada em uma pasta descartável."""

import os
from argparse import ArgumentParser
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch
from zipfile import ZipFile


def verificar():
    """O processo filho só recebe o verificador e a demonstração recém-gerada."""
    import tkinter as tk
    from tkinter import ttk

    pasta = Path("amostra").resolve()
    programa = pasta / "WOLF.pyzw"
    sys.path.insert(0, str(programa))
    from wolf_engine import LocalConnector
    from packages.core import VERSAO
    from packages.agents import analise
    from packages.orchestration.fila import Fila
    from apps.desktop.janela import Janela

    assert Path(analise.__file__).is_relative_to(programa)

    class Oculta(tk.Toplevel):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.withdraw()

    def controles(pai, tipo):
        for filho in pai.winfo_children():
            if isinstance(filho, tipo):
                yield filho
            yield from controles(filho, tipo)

    def tela():
        abertas = [w for w in raiz.winfo_children() if isinstance(w, Oculta)]
        return abertas[-1] if abertas else raiz

    def aguardar():
        fim = time.monotonic() + 90
        raiz.update()
        while app.ocupada and not falhas and time.monotonic() < fim:
            time.sleep(0.01)
            raiz.update()
        assert not falhas and not app.ocupada, falhas
        assert not tela().winfo_ismapped()

    def clicar(nome):
        botao, = [b for b in controles(tela(), tk.Button) if b["text"] == nome]
        assert botao["state"] == "normal", nome
        botao.invoke()
        aguardar()

    def selecionar(prova, estado):
        tabela, = controles(tela(), ttk.Treeview)
        linhas = tabela.get_children()
        assert len(linhas) == 3
        ref, = [i for i in linhas if tabela.set(i, "Anterior") == prova + "-anterior"]
        assert tabela.set(ref, "Atual") == prova + "-atual"
        assert tabela.set(ref, "Base") == prova + "-base"
        assert tabela.set(ref, "Rodada") == "1" and tabela.set(ref, "Estado") == estado
        tabela.focus(ref)
        tabela.selection_set(ref)
        aguardar()

    def aba(nome):
        abas, = controles(tela(), ttk.Notebook)
        ref, = [i for i in abas.tabs() if abas.tab(i, "text") == nome]
        abas.select(ref)
        aguardar()
        tabela, = controles(abas.nametowidget(ref), ttk.Treeview)
        return tabela

    def confirmar_recibos(tentativas):
        tabela = aba("Tentativas")
        for ref, t in zip(tabela.get_children(), tentativas, strict=True):
            assert tabela.set(ref, "Resultado") == "Confirmada"
            tabela.focus(ref)
            tabela.selection_set(ref)
            aguardar()
            assert any("Recibo " + t["recibo"][:12] in l["text"] and "Treino 1" in l["text"]
                       for l in controles(tela(), tk.Label))

    dados = pasta / "dados"
    par_a = ("prova-a-anterior", "prova-a-atual")
    par_b = ("prova-b-anterior", "prova-b-atual")
    falhas = []
    raiz = tk.Tk()
    raiz.withdraw()
    raiz.report_callback_exception = lambda tipo, erro, trace: falhas.append(tipo.__name__)
    with (patch.object(tk, "Toplevel", Oculta),
          patch("tkinter.messagebox.showerror", side_effect=AssertionError),
          patch("tkinter.messagebox.askyesno", side_effect=AssertionError),
          patch.object(LocalConnector, "call", side_effect=AssertionError) as conector,
          patch.object(analise, "despachar", wraps=analise.despachar) as despacho):
        app = Janela(raiz, dados, "local", "treino")
        try:
            aguardar()
            assert len(app.lista.get_children()) == 9
            treino, = app.fila.treinos()
            aprovada = app.fila.analise(*par_a)
            pendente = app.fila.analise(*par_b)
            primeiro, = pendente["tentativas"]
            assert primeiro["etapa"] == "integridade" and pendente["saldo"] == 2
            clicar("Revisões")
            selecionar("prova-a", "Concluída")
            clicar("Abrir rodada")
            assert len(aba("Achados").get_children()) == 42
            confirmar_recibos(aprovada["tentativas"])
            clicar("Fechar")
            clicar("Revisões")
            selecionar("prova-a", "Concluída")
            clicar("Avaliar métodos")
            tabela, = controles(tela(), ttk.Treeview)
            linhas = [tabela.item(i, "values") for i in tabela.get_children()]
            assert len(linhas) == 38 and linhas[0][0] == "Original"
            assert linhas[1] == ("Gravada", "Bayes padrão · T1", "Bayes padrão · T1",
                                 "10", "14", "0", "0", "0", "0")
            assert len({l[1:3] for l in linhas[2:]}) == 36
            assert all("T1" not in metodo for l in linhas[2:] for metodo in l[1:3])
            clicar("Voltar")
            selecionar("prova-b", "Pronta")
            clicar("Abrir rodada")
            confirmar_recibos([primeiro])
            despacho.assert_not_called()
            clicar("Processar")
            despacho.assert_called_once()
            assert despacho.call_args.args[:3] == ("local", "variacao", "limiar")
            fim = app.fila.analise(*par_b)
            anterior, nova = fim["tentativas"]
            assert anterior == primeiro and anterior["recibo"] != nova["recibo"]
            assert anterior["triagem"] == "bayes:padrao" and nova["triagem"] == "vizinhos:k3"
            assert fim["estado"] == "revisao" and fim["saldo"] == 1 and fim["leituras"] == 0
            assert all(t["treino"] == 1 and t["resumo_treino"] == treino["resumo"]
                       and t["estado_triagem"] == "confirmada" for t in fim["tentativas"])
            confirmar_recibos(fim["tentativas"])
            triagem = aba("Triagem")
            assert len(triagem.get_children()) == 42
            assert all("Treino 1" in triagem.set(i, "Método local") for i in triagem.get_children())
            conferencia = aba("Conferência")
            assert len(conferencia.get_children()) == 42
            assert all(conferencia.set(i, "Supervisão") == "Pendente" for i in conferencia.get_children())
            clicar("Fechar")
            clicar("Revisões")
            selecionar("prova-b", "Sob revisão")
            clicar("Fechar")
            versao_tk = raiz.tk.call("package", "provide", "Tk")
        finally:
            app.fechar()
        reaberta = Fila(dados, "local", "treino")
        assert reaberta.analise(*par_a) == aprovada and reaberta.analise(*par_b) == fim
        assert reaberta.treinos() == [treino]
        despacho.assert_called_once()
        conector.assert_not_called()
    print(f"WOLF {VERSAO} | Python {sys.version.split()[0]} | Tk {versao_tk}")
    print("OK | prova A | 42 achados | Gravada T1 | 36 pares de metodos padrao")
    print("OK | prova B | 1 despacho | 2 recibos | 42 pendentes | 0 releituras")


def executar(*, compactar=False):
    if not __debug__:
        raise RuntimeError("Ative as verificações do Python.")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from preparar_treino import gerar

    with TemporaryDirectory(prefix="wolf-demo-treino-") as tmp:
        pasta = Path(tmp)
        destino = pasta / ("treino.zip" if compactar else "amostra")
        gerar(destino, compactar=compactar)
        if compactar:
            with ZipFile(destino) as pacote:
                assert pacote.testzip() is None and len(set(pacote.namelist())) == 45
                base = pasta / "amostra"
                for nome in pacote.namelist():
                    alvo = base / nome
                    assert alvo.resolve().is_relative_to(base)
                    alvo.parent.mkdir(parents=True, exist_ok=True)
                    with alvo.open("xb") as f:
                        f.write(pacote.read(nome))
        try:
            gerar(destino, compactar=compactar)
        except FileExistsError:
            pass
        else:
            raise AssertionError("Demonstração existente sobrescrita.")
        shutil.copyfile(__file__, pasta / "verificar.py")
        env = {k: tmp for k in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TMP", "TEMP", "TMPDIR")}
        if os.name == "nt":
            env["SystemRoot"] = os.environ["SystemRoot"]
        comando = "import runpy;runpy.run_path('verificar.py')['verificar']()"
        subprocess.run([sys.executable, "-I", "-B", "-S", "-c", comando], cwd=tmp, env=env,
                       stdin=subprocess.DEVNULL, timeout=240, check=True)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--zip", action="store_true", help="testa uma nova demonstração após extrair o ZIP")
    executar(compactar=parser.parse_args().zip)
