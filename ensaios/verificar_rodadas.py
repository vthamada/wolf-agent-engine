"""Compara três rodadas no Tk oculto. Gera apenas dados e identidades descartáveis."""

from pathlib import Path
from secrets import token_urlsafe
import sys
from tempfile import TemporaryDirectory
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
        raise RuntimeError("Execute com as verificações ativas.")
    root = tk.Tk()
    root.withdraw()
    falhas = []
    root.report_callback_exception = lambda tipo, erro, trace: falhas.append(tipo.__name__)
    app = Janela(root, pasta / "dados")
    fila = app.fila
    instante = int(time.time()) + 10
    fila.relogio = lambda: instante
    par = "anterior", "atual"

    def aguardar():
        fim = time.monotonic() + 90
        root.update()
        while app.ocupada and not falhas and time.monotonic() < fim:
            root.update()
            time.sleep(0.01)
        root.update()
        assert not falhas and not app.ocupada, falhas

    def tela():
        t, = controles(root, Oculta)
        return t

    def texto(trecho):
        return any(trecho in str(l["text"]) for l in controles(tela(), tk.Label))

    def botao(nome):
        b, = (b for b in controles(tela(), tk.Button) if b["text"] == nome)
        return b

    def clicar(nome):
        b = botao(nome)
        assert b["state"] == "normal" and b.winfo_manager(), nome
        b.invoke()
        aguardar()

    def tabela(coluna):
        t, = (t for t in controles(tela(), ttk.Treeview) if coluna in t["columns"])
        return t

    def selecionar_rodada(numero):
        t = tabela("Rodada")
        i, = (ref for ref in t.get_children() if t.set(ref, "Rodada") == str(numero))
        t.focus(i)
        t.selection_set(i)
        aguardar()

    def escolher(valor):
        c, = (c for c in controles(tela(), ttk.Combobox) if valor in c["values"])
        assert str(c["state"]) == "readonly"
        c.set(valor)
        c.event_generate("<<ComboboxSelected>>")
        aguardar()

    def importar(nome, valores):
        arquivo = pasta / f"{nome}.csv"
        arquivo.write_text("item;valor\n" + "".join(f"I{i:03};{v}\n" for i, v in enumerate(valores, 1)),
                           encoding="utf8")
        s = fila.nova(nome, arquivo=arquivo)
        s = fila.agir(nome, "autorizar", s["pedido"])
        s = fila.processar(nome, s["pedido"])
        assert fila.agir(nome, "aprovar", s["pedido"])["estado"] == "concluida"

    def revisar(acao, s, **opcoes):
        return fila.analise(*par, acao, pedido=s["pedido"], **opcoes)

    try:
        importar("base", [8, 4])
        importar("anterior", ["", 4])
        importar("atual", [2, 0] + [4] * 101)
        perfis = {"integridade": dict(provedor="local", modelo="cadastro", alternativa=None, timeout=10),
                  "variacao": dict(provedor="local", modelo="limiar", alternativa=None, timeout=10)}
        fila.configurar_time("dupla", perfis, 2)
        primeira = dict(equipe="dupla", versao=1, base="base")
        s = revisar("processar", fila.analise(*par, "criar", **primeira))
        s = revisar("marcar-alta", s, item="I001")
        s = revisar("marcar-normal", s, itens=[f"I{i:03}" for i in range(2, 104)])
        aprovada = revisar("aprovar", s)
        s = revisar("reiniciar", aprovada, **primeira)
        s = revisar("aprovar", revisar("processar", s))
        perfis["integridade"]["modelo"] = "cobertura"
        fila.configurar_time("dupla", perfis, 2, versao=1)
        s = revisar("reiniciar", s, equipe="dupla", versao=2)
        candidata = revisar("processar", s)
        assert len(candidata["achados"]) == 1
        fila.proteger("gestor", token_urlsafe(24))
        leitura, decisao = token_urlsafe(24), token_urlsafe(24)
        fila.operador("criar", "leitor", "auditor", leitura)
        fila.operador("criar", "revisor", "supervisor", decisao)
        fila.entrar("leitor", leitura)
        app.atualizar()
        app.revisoes()
        aguardar()
        selecionar_rodada(1)
        assert not botao("Comparar rodadas").winfo_manager()
        selecionar_rodada(2)
        clicar("Comparar rodadas")
        assert texto("Rodada aprovada") and texto("Sem achados neste filtro")
        assert all(b["text"] != "Incluir na rodada" for b in controles(tela(), tk.Button))
        escolher("Todos os achados")
        assert len(tabela("Item").get_children()) == 100
        clicar("Próxima")
        assert len(tabela("Item").get_children()) == 3
        clicar("Voltar às revisões")
        assert tabela("Rodada").set(tabela("Rodada").focus(), "Rodada") == "2"
        selecionar_rodada(3)
        clicar("Comparar rodadas")
        assert texto("Bases diferentes") and texto("Altas ausentes · 0")
        escolher("Rodada 1")
        assert texto("Altas ausentes · 1") and texto("Base base com 8")
        assert all(b["text"] != "Incluir na rodada" for b in controles(tela(), tk.Button))
        escolher("Altas ausentes")
        assert len(tabela("Item").get_children()) == 1
        assert tabela("Item").set("0", "Item") == "I001"
        custos = tabela("Indicador")
        equipe = custos.get_children()[0]
        assert custos.set(equipe, "Referência") == "dupla v1"
        assert custos.set(equipe, "Candidata") == "dupla v2"
        clicar("Voltar às revisões")
        clicar("Fechar")
        print("OK | auditor | 103 achados | 2 paginas | base distinta | alta sem alerta", flush=True)

        fila.entrar("revisor", decisao)
        app.atualizar()
        app.revisoes()
        aguardar()
        b = botao("Comparar rodadas")
        assert b.winfo_manager() and b.master.winfo_reqwidth() <= tela().minsize()[0] - 44
        print("Tk", root.tk.call("info", "patchlevel"), "dpi", round(root.winfo_fpixels("1i")),
              "largura cabecalho", b.master.winfo_reqwidth(), flush=True)
        clicar("Comparar rodadas")
        escolher("Rodada 1")
        with patch("tkinter.messagebox.askyesno", return_value=False) as confirmar:
            clicar("Incluir na rodada")
            assert confirmar.call_count == 1 and "I001" in confirmar.call_args.args[1]
        assert fila.analise(*par) == candidata

        outro = Fila(pasta / "dados", *fila.escopo, relogio=fila.relogio)
        outro.entrar("revisor", decisao)
        outro.analise(*par, "incluir", pedido=candidata["pedido"], item="I003")
        clicar("Incluir na rodada")
        assert texto("Volte às revisões") and not tabela("Item").get_children()
        assert botao("Incluir na rodada")["state"] == "disabled"
        assert [a["item"] for a in fila.analise(*par)["achados"]] == ["I002", "I003"]
        clicar("Voltar às revisões")
        clicar("Comparar rodadas")
        escolher("Rodada 1")
        clicar("Incluir na rodada")
        assert texto("Inclusão manual registrada") and texto("Altas ausentes · 0")
        s = fila.analise(*par)
        a, = (a for a in s["achados"] if a["item"] == "I001")
        assert a["etapa"] == "supervisor" and a["motivo"] == "recuperado" and "prioridade_humana" not in a
        assert s["estado"] == "revisao" and s["tentativas"] == candidata["tentativas"]
        assert fila.analise(*par, rodada=1) == aprovada
        assert sum(m["leituras"] for m in fila.listar()) == 107
        clicar("Voltar às revisões")
        assert tabela("Rodada").set(tabela("Rodada").focus(), "Achados") == "3"
        print("OK | cancelamento | pedido obsoleto | inclusao manual sem marca ou aprovacao", flush=True)

        instante += 301
        clicar("Comparar rodadas")
        assert texto("Prazo vencido") and botao("Incluir na rodada")["state"] == "disabled"
        comparar = fila.comparar_rodadas

        def expirar(*args, **kwargs):
            nonlocal instante
            dados = comparar(*args, **kwargs)
            instante = app.identidade["validade"]
            return dados

        with patch.object(fila, "comparar_rodadas", side_effect=expirar):
            escolher("Rodada 1")
        assert not app.identidade and not list(controles(root, Oculta)) and not app.lista.get_children()
        print("OK | prazo vencido | sessao expirada sem dados visiveis")
    finally:
        if app.ocupada:
            app.pool.shutdown(wait=True)
            app.ocupada = False
        app.fechar()


if __name__ == "__main__":
    with TemporaryDirectory(prefix="wolf-rodadas-") as tmp, patch("tkinter.Toplevel", Oculta), \
            patch("tkinter.messagebox.askyesno", return_value=True), \
            patch("tkinter.messagebox.showerror", side_effect=AssertionError):
        verificar(Path(tmp))
