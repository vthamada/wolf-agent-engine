"""Percorre a janela de coleta com dados sintéticos e relógio controlado no Tk oculto."""

from pathlib import Path
from secrets import token_urlsafe
import sys
from tempfile import TemporaryDirectory
import time
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from wolf_engine import LocalConnector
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
    instante = int(time.time()) + 10
    fila.relogio = lambda: instante

    def aguardar():
        fim = time.monotonic() + 60
        root.update()
        while app.ocupada and not falhas and time.monotonic() < fim:
            root.update()
            time.sleep(0.01)
        root.update()
        assert not falhas and not app.ocupada, falhas

    def tela():
        atual, = controles(root, Oculta)
        return atual

    def clicar(nome, grupo=None):
        b, = [b for b in controles(grupo or tela(), tk.Button) if b["text"] == nome]
        assert b["state"] == "normal", nome
        b.invoke()
        aguardar()

    def texto(trecho):
        return any(trecho in l["text"] for l in controles(tela(), tk.Label))

    def abrir(codigo):
        app.selecionada = codigo
        app.atualizar()
        aguardar()
        clicar("Coleta", app.detalhe)
        resultado, = controles(tela(), ttk.Treeview)
        return resultado

    def linhas(tabela):
        return [tabela.item(i, "values") for i in tabela.get_children()]

    def filtrar(filtro):
        campo, = controles(tela(), ttk.Combobox)
        assert filtro in campo["values"]
        campo.set(filtro)
        campo.event_generate("<<ComboboxSelected>>")
        aguardar()

    def nova(codigo, **opcoes):
        s = fila.nova(codigo, **opcoes)
        return fila.agir(codigo, "autorizar", s["pedido"])

    def cortar(fase, item, *_):
        if fase == "before_call" and item == "i05":
            raise InterruptedError

    try:
        s = nova("a", fonte="nenhuma")
        with patch.object(LocalConnector, "call", side_effect=AssertionError):
            tabela = abrir("a")
            assert not linhas(tabela) and texto("Nenhuma tentativa registrada")
            clicar("Fechar")
        try:
            fila.agir("a", "avancar", s["pedido"], corte=cortar)
        except InterruptedError:
            pass
        else:
            raise AssertionError("Reserva não interrompida.")
        antes = fila.ver("a")
        with patch.object(LocalConnector, "call", side_effect=AssertionError):
            tabela = abrir("a")
            assert texto("5 reservas") and texto("4 leituras observadas")
            assert texto("Reconciliar cota") and len(linhas(tabela)) == 5
            filtrar("Cota pendente")
            t, = linhas(tabela)
            assert t[0] == "i05" and t[3:7] == ("Sim", "Sem registro", "—", "Pendente")
            assert texto("envio continua incerto")
            clicar("Atualizar coleta")
            assert linhas(tabela) == [t] and fila.ver("a") == antes
            clicar("Fechar")
        s = fila.agir("a", "reconciliar_cota", antes["pedido"])
        tabela = abrir("a")
        assert texto("Faltavam 3 s")
        filtrar("Incertezas")
        assert linhas(tabela)[0][6] == "Incerta"
        clicar("Fechar")
        instante += 3
        s = fila.processar("a", s["pedido"])
        tabela = abrir("a")
        assert texto("11 reservas") and texto("10 leituras observadas")
        entrada, = controles(tela(), ttk.Entry)
        entrada.insert(0, "i05")
        clicar("Filtrar")
        antiga, nova_linha = linhas(tabela)
        assert antiga[-1] == "Incerta" and nova_linha[1] == "2/3" and nova_linha[-1] == "Confirmada"
        clicar("Limpar")
        filtrar("Dado ausente")
        assert linhas(tabela)[0][0] == "i06" and linhas(tabela)[0][5] == "Ausente"
        clicar("Fechar")

        instante += 10
        s = nova("b", fonte="permanente")
        for _ in range(3):
            s = fila.processar("b", s["pedido"])
            instante += 3
        # O terceiro 429 pode manter a cota compartilhada em espera antes de i06.
        if s["estado"] == "espera":
            s = fila.processar("b", s["pedido"])
        with patch.object(LocalConnector, "call", side_effect=AssertionError):
            tabela = abrir("b")
            filtrar("HTTP 429")
            assert [r[1] for r in linhas(tabela)] == ["1/3", "2/3", "3/3"]
            filtrar("Falha final")
            t, = linhas(tabela)
            assert t[0] == "i05" and t[4:6] == ("HTTP 429", "Falha") and texto("Limite esgotado")
            clicar("Fechar")
        assert s["coleta"] == "partial"

        # Mesma leitura observada e cota consumida. Só o segundo corte deixa o resultado.
        for codigo, fase, qualidade, estado, total in (
                ("antes", "before_commit", "—", "Incerta", 11),
                ("depois", "after_commit", "Conhecido", "Confirmada", 10)):
            instante += 10
            s = nova(codigo, fonte="nenhuma")

            def interromper(ponto, item, *_):
                if ponto == fase and item == "i05":
                    raise InterruptedError

            try:
                fila.agir(codigo, "avancar", s["pedido"], corte=interromper)
            except InterruptedError:
                pass
            else:
                raise AssertionError("Commit não interrompido.")
            antes = fila.ver(codigo)
            with patch.object(LocalConnector, "call", side_effect=AssertionError):
                tabela = abrir(codigo)
                assert texto("5 reservas") and texto("5 leituras observadas")
                t = linhas(tabela)[-1]
                assert t[0] == "i05" and t[4:7] == ("Conhecido", qualidade, "OK") and t[-1] == estado
                tabela.selection_set(tabela.get_children()[-1])
                aguardar()
                assert texto("sem resultado confirmado" if estado == "Incerta" else "O valor foi confirmado")
                clicar("Fechar")
                assert fila.ver(codigo) == antes
            s = fila.processar(codigo, antes["pedido"])
            if s["estado"] == "espera":
                instante = s["proximo"]
                s = fila.processar(codigo, s["pedido"])
            assert len(s["resultados"]) == 10 and s["leituras"] == total
            tabela = abrir(codigo)
            filtrar("Novas tentativas")
            assert [r[0] for r in linhas(tabela)] == (["i05"] if total == 11 else [])
            clicar("Fechar")

        arquivo = pasta / "entrada.csv"
        arquivo.write_text("item;valor\n" + "".join(f"externo-{i};563209\n" for i in range(204)), encoding="utf8")
        s = nova("lote", arquivo=arquivo)
        s = fila.processar("lote", s["pedido"])
        assert len(s["resultados"]) == 204
        fila.proteger("gestor", token_urlsafe(24))
        senha = token_urlsafe(24)
        fila.operador("criar", "consulta", "auditor", senha)
        fila.sair()
        fila.entrar("consulta", senha)
        with patch.object(LocalConnector, "call", side_effect=AssertionError):
            tabela = abrir("lote")
            assert len(linhas(tabela)) == 100 and texto("Página 1 de 3")
            conjunto = linhas(tabela)
            for numero in (2, 3):
                clicar("Próxima")
                assert texto(f"Página {numero} de 3")
                conjunto.extend(linhas(tabela))
            assert [r[0] for r in conjunto] == [f"i{n:05}" for n in range(1, 205)]
            assert all(dado not in str(conjunto) and not texto(dado) for dado in ("externo-", "563209"))
            clicar("Anterior")
            assert texto("Página 2 de 3")
            instante = fila.identidade()["validade"]
            clicar("Atualizar coleta")
            assert not list(controles(root, Oculta)) and not app.permite("ler")
            assert not app.lista.get_children() and not falhas
    finally:
        app.fechar()
    print("OK | reserva pendente | 11 reservas, 10 leituras | ausencia | tres 429 e falha final")
    print("OK | cortes antes e depois do commit | 11 e 10 leituras | 10 resultados nos dois casos")
    print("OK | auditor | 204 referencias em 3 paginas | sessao expirada sem dados visiveis")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="wolf-coleta-") as tmp, patch("tkinter.Toplevel", Oculta):
        verificar(Path(tmp))
