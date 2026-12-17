"""Confere no Tk oculto a cobertura, a inclusão em lote e os limites da supervisão."""

from contextlib import ExitStack
from pathlib import Path
from secrets import token_urlsafe
import sys
from tempfile import TemporaryDirectory
import time
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verificar_rodadas import Oculta, controles, Fila, Janela
from wolf_engine import LocalConnector
from packages.agents.analise import Revisao


PAR = ("antes", "depois")


def preparar(fila, pasta):
    for nome, valor, extra in (("antes", 10, "Z;2\n"), ("depois", 11, "Z;0\nN;1\n")):
        caminho = pasta / (nome + ".csv")
        dados = "".join(f"M{i:03};{valor}\n" for i in range(102))
        caminho.write_text("item;valor\nE;4\n" + extra + dados, encoding="utf8")
        s = fila.nova(nome, arquivo=caminho)
        s = fila.agir(nome, "autorizar", s["pedido"])
        s = fila.processar(nome, s["pedido"])
        assert fila.agir(nome, "aprovar", s["pedido"])["estado"] == "concluida"
    p = {"integridade": dict(provedor="local", modelo="cadastro", alternativa=None, timeout=10),
         "variacao": dict(provedor="local", modelo="limiar", alternativa=None, timeout=10)}
    fila.configurar_time("dupla", p, 3)
    s = fila.analise(*PAR, "criar", equipe="dupla", versao=1)
    for acao, opcoes in (("processar", {}), ("marcar-alta", dict(item="N")),
                         ("marcar-normal", dict(item="Z")), ("aprovar", {})):
        s = fila.analise(*PAR, acao, pedido=s["pedido"], **opcoes)
    p["integridade"]["modelo"] = "cobertura"
    fila.configurar_time("dupla", p, 3, versao=1)
    b = fila.analise(*PAR, "reiniciar", pedido=s["pedido"], equipe="dupla", versao=2)
    return s, b


def verificar(pasta):
    root = tk.Tk()
    root.withdraw()
    falhas = []
    root.report_callback_exception = lambda tipo, erro, trace: falhas.append(tipo.__name__)
    app = Janela(root, pasta / "dados")
    fila = app.fila
    agora = int(time.time()) + 10
    fila.relogio = lambda: agora

    def aguardar():
        fim = time.monotonic() + 90
        root.update()
        while app.ocupada and not falhas and time.monotonic() < fim:
            time.sleep(0.01)
            root.update()
        root.update()
        assert not falhas and not app.ocupada, falhas

    def tela():
        t, = controles(root, Oculta)
        return t

    def botao(nome):
        b, = (b for b in controles(tela(), tk.Button) if b["text"] == nome)
        return b

    def clicar(nome):
        b = botao(nome)
        assert b.winfo_manager() and b["state"] == "normal", nome
        b.invoke()
        aguardar()

    def texto(trecho):
        return any(trecho in l["text"] for l in controles(tela(), tk.Label))

    def tabela(coluna="Item"):
        t, = (t for t in controles(tela(), ttk.Treeview) if coluna in t["columns"])
        return t

    def selecionar(*valores, coluna="Item"):
        t = tabela(coluna)
        ids = [i for i in t.get_children() if t.set(i, coluna) in valores]
        assert len(ids) == len(valores)
        t.focus(ids[0])
        t.selection_set(ids)
        aguardar()

    def filtro(nome):
        c, = controles(tela(), ttk.Combobox)
        assert nome in c["values"]
        c.set(nome)
        c.event_generate("<<ComboboxSelected>>")
        aguardar()
        assert not tabela().selection()

    def abrir(nome, senha):
        fila.entrar(nome, senha)
        app.atualizar()
        app.revisoes()
        aguardar()
        selecionar("2", coluna="Rodada")
        clicar("Cobertura")

    def ids():
        t = tabela()
        return [t.set(i, "Item") for i in t.get_children()]

    try:
        a, pronta = preparar(fila, pasta)
        app.atualizar()
        app.revisoes()
        aguardar()
        selecionar("2", coluna="Rodada")
        assert not botao("Cobertura").winfo_manager()
        selecionar("1", coluna="Rodada")
        clicar("Cobertura")
        assert texto("Rodada aprovada") and texto("Sem alerta · 102")
        filtro("Dos agentes nesta rodada")
        selecionar("N")
        h = tabela("Rodada")
        assert len(h.get_children()) == 1
        assert all(b["text"] != "Incluir seleção" for b in controles(tela(), tk.Button))
        clicar("Voltar às revisões")
        clicar("Fechar")
        b = fila.analise(*PAR, "processar", pedido=pronta["pedido"])
        fontes = fila.listar()
        assert sum(s["leituras"] for s in fontes) == 209
        leitura, decisao = token_urlsafe(24), token_urlsafe(24)
        fila.proteger("gestor", token_urlsafe(24))
        fila.operador("criar", "leitor", "auditor", leitura)
        fila.operador("criar", "revisor", "supervisor", decisao)
        with ExitStack() as pilha:
            for objeto, nome in ((LocalConnector, "call"), (Revisao, "_parecer")):
                pilha.enter_context(patch.object(objeto, nome, side_effect=AssertionError))
            confirmar = pilha.enter_context(patch("tkinter.messagebox.askyesno", return_value=False))
            abrir("leitor", leitura)
            assert texto("Apenas consulta") and texto("Estáveis · 1") and texto("Mudanças · 104")
            assert all(c["text"] != "Incluir seleção" for c in controles(tela(), tk.Button))
            assert len(ids()) == 100 and ids()[0] == "M000"
            selecionar("M000")
            clicar("Próxima")
            assert ids() == ["M100", "M101"] and not tabela().selection()
            filtro("Só em rodadas anteriores")
            assert ids() == ["N"]
            selecionar("N")
            abas, = controles(tela(), ttk.Notebook)
            abas.select(1)
            aguardar()
            h = tabela("Rodada")
            assert [h.set(i, "Prioridade") for i in h.get_children()] == ["— / Alta", "—"]
            clicar("Voltar às revisões")
            for nome in ("Cobertura", "Comparar rodadas"):
                assert botao(nome).winfo_manager()
            clicar("Consumo")
            assert not botao("Cobertura").winfo_manager()
            clicar("Voltar às rodadas")
            clicar("Fechar")
            print("OK | historico da primeira rodada | auditor | 102 sem alerta | 2 paginas", flush=True)

            abrir("revisor", decisao)
            assert not tabela().selection() and botao("Incluir seleção")["state"] == "disabled"
            filtro("Todas as mudanças")
            clicar("Próxima")
            selecionar("M100", "Z")
            assert botao("Incluir seleção")["state"] == "disabled"
            selecionar("M100", "N")
            clicar("Incluir seleção")
            confirmar.assert_called_once()
            assert "M100, N" in confirmar.call_args.args[1] and fila.analise(*PAR) == b
            confirmar.return_value = True
            clicar("Incluir seleção")
            assert texto("Inclusões manuais · 2") and texto("Disponíveis para inclusão · 101")
            filtro("Manuais nesta rodada")
            assert set(ids()) == {"M100", "N"}
            selecionar("N")
            h = tabela("Rodada")
            assert [h.set(i, "Prioridade") for i in h.get_children()] == ["— / Alta", "— / —"]
            filtro("Sem alerta em nenhuma rodada")
            assert len(ids()) == 100
            tabela().selection_set(tabela().get_children())
            aguardar()
            clicar("Incluir seleção")
            assert "100 mudanças" in confirmar.call_args.args[1] and ids() == ["M101"]
            clicar("Voltar às revisões")
            assert tabela("Rodada").set(tabela("Rodada").focus(), "Achados") == "103"
            clicar("Cobertura")
            assert ids() == ["M101"] and texto("Manuais · 102")
            outro = Fila(pasta / "dados", *fila.escopo, relogio=fila.relogio)
            outro.entrar("revisor", decisao)
            s = outro.analise(*PAR)
            assert s["estado"] == "revisao" and s["tentativas"] == b["tentativas"] and s["saldo"] == 1
            assert len(s["achados"]) == 103 and all("prioridade_humana" not in r for r in s["achados"])
            assert outro.analise(*PAR, rodada=1) == a and outro.listar() == fontes
            print("OK | cancelamento | lotes de 2 e 100 | 102 manuais sem marca | mesma fila", flush=True)

            selecionar("M101")
            novo = outro.analise(*PAR, "retirar", item="M100", pedido=s["pedido"])
            clicar("Incluir seleção")
            assert texto("Volte às revisões") and not ids() and not tabela("Rodada").get_children()
            assert fila.analise(*PAR) == novo
            clicar("Voltar às revisões")
            clicar("Cobertura")
            selecionar("M101")

            def expirar_prazo(*args, **kwargs):
                nonlocal agora
                agora = novo["validade"]
                return True

            confirmar.side_effect = expirar_prazo
            clicar("Incluir seleção")
            assert texto("Prazo vencido") and texto("Disponíveis para inclusão · 0")
            assert botao("Incluir seleção")["state"] == "disabled"
            assert fila.analise(*PAR)["achados"] == novo["achados"]
            clicar("Voltar às revisões")
            consulta = fila.cobertura

            def expirar_sessao(*args, **kwargs):
                nonlocal agora
                r = consulta(*args, **kwargs)
                agora = app.identidade["validade"]
                return r

            with patch.object(fila, "cobertura", expirar_sessao):
                clicar("Cobertura")
            assert not app.identidade and not list(controles(root, Oculta)) and not app.lista.get_children()
            print("OK | pedido obsoleto | prazo vencido | acesso encerrado sem dados visiveis")
    finally:
        if app.ocupada:
            app.pool.shutdown(wait=True)
            app.ocupada = False
        app.fechar()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Execute com as verificações ativas.")
    with TemporaryDirectory(prefix="wolf-cobertura-") as tmp, patch("tkinter.Toplevel", Oculta), \
            patch("tkinter.messagebox.showerror", side_effect=AssertionError):
        verificar(Path(tmp))
