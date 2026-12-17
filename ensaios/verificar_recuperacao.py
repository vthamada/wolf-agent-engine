"""Decisão de recuperação em janela oculta do WOLF.pyzw e dados locais descartáveis."""

from hashlib import sha256
import os
from pathlib import Path
from secrets import token_urlsafe
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from traceback import extract_tb
from unittest.mock import patch


ACAO = "Recuperar leitura"


def prova(grupo):
    import tkinter as tk
    from tkinter import ttk

    programa = Path("WOLF.pyzw").resolve()
    sys.path.insert(0, str(programa))
    from wolf_engine import LocalConnector
    from packages.core import VERSAO
    from apps.desktop import painel_coleta
    from packages.orchestration.fila import Fila
    from apps.desktop.janela import Janela

    assert VERSAO == "0.22.0" and Path(painel_coleta.__file__).is_relative_to(programa)

    class Oculta(tk.Toplevel):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.withdraw()

    def controles(pai, tipo):
        for w in pai.winfo_children():
            if type(w) is tipo:
                yield w
            yield from controles(w, tipo)

    pasta = Path(grupo)
    agora = int(time.time()) + 10
    falhas = []
    root = tk.Tk()
    root.withdraw()
    root.report_callback_exception = lambda tipo, erro, trace: falhas.append(tipo.__name__)
    app = Janela(root, pasta)
    fila = app.fila
    fila.relogio = lambda: agora

    def aguardar():
        fim = time.monotonic() + 60
        root.update()
        while app.ocupada and not falhas and time.monotonic() < fim:
            time.sleep(0.01)
            root.update()
        root.update()
        assert not app.ocupada and not falhas

    def tela():
        t, = controles(root, Oculta)
        return t

    def botoes(grupo=None):
        return {b["text"]: b for b in controles(grupo or tela(), tk.Button)}

    def clicar(nome, grupo=None):
        b = botoes(grupo)[nome]
        assert b["state"] == "normal"
        b.invoke()
        aguardar()

    def texto(grupo):
        return "\n".join(w["text"] for w in controles(grupo, tk.Label))

    def selecionar(codigo):
        app.selecionada = codigo
        app.atualizar()
        aguardar()
        assert app.atual["codigo"] == codigo

    def abrir(codigo):
        selecionar(codigo)
        clicar("Coleta", app.detalhe)
        tabela, = controles(tela(), ttk.Treeview)
        return tabela

    def interromper(codigo, item, fase="before_commit", fonte="nenhuma", numero=1, **opcoes):
        nonlocal agora
        agora += 15
        s = fila.nova(codigo, fonte=fonte, **opcoes)
        s = fila.agir(codigo, "autorizar", s["pedido"])
        for _ in range(1, numero):
            s = fila.processar(codigo, s["pedido"])
            agora = s["proximo"]

        def corte(ponto, referencia, tentativa, *_):
            if (ponto, referencia, tentativa) == (fase, item, numero):
                raise InterruptedError

        try:
            fila.agir(codigo, "avancar", s["pedido"], corte=corte)
        except InterruptedError:
            return
        raise AssertionError("Não houve a interrupção esperada.")

    def recusar_releitura(codigo):
        selecionar(codigo)
        confirmar.return_value = False
        antes = fila.ver(codigo)
        for acao in ("Processar", "Um passo"):
            confirmar.reset_mock()
            clicar(acao, app.detalhe)
            confirmar.assert_called_once()
            assert confirmar.call_args.kwargs["default"] == "no"
            assert "pode reler" in confirmar.call_args.args[1] and fila.ver(codigo) == antes

    def recuperar(codigo, item, leitura, situacao, origem=None):
        antes = fila.coleta(codigo)
        r = antes["recuperavel"]
        assert (r["item"], r["leitura"], r.get("origem")) == (item, leitura, origem)
        with patch.object(LocalConnector, "call", side_effect=AssertionError) as fonte:
            tabela = abrir(codigo)
            if origem == "antes_cota":
                assert antes["pendentes"] == 1 and ACAO in texto(tela())
                assert "cota ainda está reservada" in texto(app.detalhe) and "pode reler" not in texto(app.detalhe)
                assert "Reconciliar cota" not in texto(tela())
                assert not {"Processar", "Um passo", "Reconciliar cota"}.intersection(botoes(app.detalhe))
            else:
                assert "pode reler" in texto(app.detalhe)
            assert tabela.set(tabela.selection()[0], "Referência") == item
            if len(antes["tentativas"]) > 100:
                assert "Página 2 de 2" in texto(tela())
                clicar("Anterior")
                assert "Página 1 de 2" in texto(tela()) and ACAO not in botoes()
                clicar("Limpar")
            tabela.selection_set("0")
            aguardar()
            assert ACAO not in botoes()
            clicar("Limpar")
            confirmar.return_value = False
            confirmar.reset_mock()
            clicar(ACAO)
            confirmar.assert_called_once()
            pergunta = confirmar.call_args.args[1]
            assert confirmar.call_args.kwargs["default"] == "no"
            assert item in pergunta and codigo in pergunta and "não aprova" in pergunta
            if leitura == "rate_limited":
                assert "HTTP 429" in pergunta and painel_coleta._hora(r["proximo"]) in pergunta
                assert ("falha" in pergunta) == (r["numero"] == 3)
            if origem == "antes_cota":
                assert "conclui a cota pendente" in pergunta
            if origem == "arquivo":
                assert "CSV" in pergunta and "CSV" in texto(tela())
            exibido = pergunta + texto(tela()) + str([tabela.item(i) for i in tabela.get_children()])
            for privado in (r["comprovante"], antes["pedido"], "fonte-local.csv", "ref-externa-", "563209"):
                assert privado not in exibido
            assert fila.coleta(codigo) == antes
            confirmar.return_value = True
            clicar(ACAO)
            assert "Leitura recuperada" in texto(tela()) and ACAO not in botoes()
            assert tabela.set(tabela.selection()[0], "Situação") == situacao
            clicar("Fechar")
            assert not app.atual.get("leitura_recuperavel") and "pode reler" not in texto(app.detalhe)
            depois = fila.coleta(codigo)
            assert depois["pedido"] != antes["pedido"] and not depois.get("recuperavel")
            assert depois["pendentes"] == 0
            if origem == "antes_cota":
                assert depois["tentativas"][-1]["cota"] == ("429" if leitura == "rate_limited" else "ok")
            elif origem == "arquivo":
                assert depois["tentativas"][-1]["cota"] is None
            assert (depois["reservas"], depois["leituras"]) == (antes["reservas"], antes["leituras"])
            assert app.atual["estado"] == ("espera" if leitura == "rate_limited" else "pronta")
            assert app.atual["proximo"] == r["proximo"]
            if codigo in ("zero", "csv-zero"):
                abrir(codigo)
                assert ACAO not in botoes()
                clicar("Fechar")
            fonte.assert_not_called()

    def terminar(codigo, leituras, valor, qualidade):
        reaberta = Fila(pasta, *fila.escopo, relogio=fila.relogio)
        s = reaberta.ver(codigo)
        s = reaberta.processar(codigo, s["pedido"])
        assert s["estado"] == "aprovacao" and s["leituras"] == leituras
        resultados = {r["item"]: (r["value"], r["quality"]) for r in s["resultados"]}
        assert len(resultados) == len(s["resultados"]) == 10
        assert resultados["i02"] == (0, "known") and resultados["i06"] == (None, "missing")
        assert resultados["i05"] == (valor, qualidade)
        coleta = reaberta.coleta(codigo)
        assert coleta["reservas"] == leituras
        for item in resultados:
            esperadas = leituras - 9 if item == "i05" else 1
            numeros = [t["numero"] for t in coleta["tentativas"] if t["item"] == item]
            assert numeros == list(range(1, esperadas + 1))

    def exemplos(fase, origem):
        nonlocal agora
        interromper("zero", "i02", fase)
        if not origem:
            recusar_releitura("zero")
        recuperar("zero", "i02", "known", "Confirmada", origem)
        terminar("zero", 10, 1, "known")
        interromper("ausente", "i06", fase)
        recuperar("ausente", "i06", "missing", "Confirmada", origem)
        terminar("ausente", 10, 1, "known")
        for codigo, fonte, numero, situacao in (("limite", "transitoria", 1, "Limitada"),
                                                ("falha", "permanente", 3, "Esgotada")):
            interromper(codigo, "i05", fase, fonte=fonte, numero=numero)
            fim = agora + 3
            agora += 1
            recuperar(codigo, "i05", "rate_limited", situacao, origem)
            assert app.atual["proximo"] == fim and "avancar" not in app.atual["acoes"]
            agora = fim
            if numero == 1:
                terminar(codigo, 11, 1, "known")
            else:
                terminar(codigo, 12, None, "failed")

    def arquivos():
        for codigo, fase, leitura, n, valor in (("csv-zero", "after_receipt", "known", 102, 0),
                                               ("csv-ausente", "before_commit", "missing", 2, None)):
            with TemporaryDirectory() as origem:
                arquivo = Path(origem) / "fonte-local.csv"
                linhas = "".join(f"ref-externa-{i};563209\n" for i in range(1, n))
                ultimo = "0" if valor == 0 else ""
                arquivo.write_text(f"item;valor\n{linhas}ref-externa-{n};{ultimo}\n", encoding="utf8")
                interromper(codigo, f"i{n:05}", fase, arquivo=arquivo)
            assert not arquivo.exists()
            recusar_releitura(codigo)
            recuperar(codigo, f"i{n:05}", leitura, "Confirmada", "arquivo")
            reaberta = Fila(pasta, *fila.escopo, relogio=fila.relogio)
            s = reaberta.processar(codigo, reaberta.ver(codigo)["pedido"])
            assert s["estado"] == "aprovacao" and s["leituras"] == len(s["resultados"]) == n
            assert len({r["item"] for r in s["resultados"]}) == n
            assert s["resultados"][-1] == dict(item=f"ref-externa-{n}", value=valor, quality=leitura)
            assert reaberta.coleta(codigo)["reservas"] == n
        with TemporaryDirectory() as origem:
            arquivo = Path(origem) / "fonte-local.csv"
            arquivo.write_text("item;valor\nref-externa-1;0\n", encoding="utf8")
            interromper("csv-sem-recibo", "i00001", "before_receipt", arquivo=arquivo)
        tabela = abrir("csv-sem-recibo")
        assert tabela.set("0", "Leitura") == "Conhecido" and tabela.set("0", "Cota") == "—"
        assert not app.atual.get("leitura_recuperavel") and ACAO not in botoes()
        clicar("Fechar")

    def restricoes():
        nonlocal agora
        # Sem a decisão, a retomada ordinária continua disponível após o aviso.
        interromper("reler", "i02")
        agora += 10
        selecionar("reler")
        confirmar.return_value = True
        clicar("Processar", app.detalhe)
        assert app.atual["leituras"] == 11 and app.atual["estado"] == "aprovacao"
        assert [t["item"] for t in fila.coleta("reler")["tentativas"] if t["numero"] > 1] == ["i02"]

        interromper("depois", "i02", fase="after_commit")
        interromper("vencida", "i02", duracao=1)
        interromper("pendente", "i02", fase="before_call")
        for codigo in ("depois", "vencida", "pendente"):
            abrir(codigo)
            assert not app.atual.get("leitura_recuperavel") and ACAO not in botoes()
            if codigo == "pendente":
                assert "Reconciliar cota" in texto(tela())
            clicar("Fechar")
        fila.agir("pendente", "reconciliar_cota", fila.ver("pendente")["pedido"])
        interromper("sem-recibo", "i02", fase="before_receipt")
        tabela = abrir("sem-recibo")
        assert tabela.set("1", "Leitura") == "Conhecido" and tabela.set("1", "Cota") == "Pendente"
        assert not app.atual.get("leitura_recuperavel") and ACAO not in botoes()
        assert "Reconciliar cota" in texto(tela())
        clicar("Fechar")

    try:
        with (patch("tkinter.Toplevel", Oculta),
              patch("tkinter.messagebox.showerror", side_effect=AssertionError),
              patch("tkinter.messagebox.askyesno") as confirmar):
            if grupo == "cota":
                return exemplos("before_commit", None)
            if grupo == "recibo":
                return exemplos("after_receipt", "antes_cota")
            if grupo == "arquivos":
                return arquivos()
            if grupo == "restricoes":
                return restricoes()

            interromper("concorrente", "i02")
            interromper("sessao", "i02", fase="after_receipt")

            contas = {p: token_urlsafe(24) for p in ("gestor", "auditor", "operador", "supervisor")}
            fila.proteger("gestor", contas["gestor"])
            for nome in ("auditor", "operador", "supervisor"):
                fila.operador("criar", nome, nome, contas[nome])
            for nome in ("auditor", "operador", "gestor"):
                fila.entrar(nome, contas[nome])
                abrir("sessao")
                assert app.atual.get("leitura_recuperavel") and ACAO not in botoes()
                clicar("Fechar")

            fila.entrar("supervisor", contas["supervisor"])
            confirmar.return_value = True
            tabela = abrir("concorrente")
            outra = Fila(pasta, *fila.escopo, relogio=fila.relogio)
            outra.entrar("supervisor", contas["supervisor"])
            s = outra.coleta("concorrente")
            resultado = outra.recuperar_leitura("concorrente", s["pedido"], s["recuperavel"]["comprovante"])
            clicar(ACAO)
            assert not tabela.get_children() and "Atualize a coleta" in texto(tela())
            clicar("Atualizar coleta")
            assert ACAO not in botoes() and fila.ver("concorrente") == resultado
            clicar("Fechar")

            abrir("sessao")
            s = outra.coleta("sessao")

            def expirar(*args, **kwargs):
                nonlocal agora
                agora = app.identidade["validade"]
                return True

            confirmar.side_effect = expirar
            clicar(ACAO)
            assert not app.permite("ler") and not app.lista.get_children() and not app.atual
            assert not list(controles(root, Oculta))
            outra.entrar("supervisor", contas["supervisor"])
            assert outra.coleta("sessao")["recuperavel"] == s["recuperavel"]
            confirmar.side_effect = None
            fila.entrar("supervisor", contas["supervisor"])
            recuperar("sessao", "i02", "known", "Confirmada", "antes_cota")
            assert outra.ver("sessao")["trilha"][-1]["usuario"] == "supervisor"
    finally:
        if app.ocupada:
            app.pool.shutdown(wait=True)
            app.ocupada = False
        app.fechar()


def verificar():
    if not __debug__:
        raise RuntimeError("Execute com verificações ativas.")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import aplicativo

    with TemporaryDirectory(prefix="wolf-recuperar-") as temp:
        pasta = Path(temp)
        programa = aplicativo()
        (pasta / "WOLF.pyzw").write_bytes(programa)
        (pasta / "verificar_recuperacao.py").write_bytes(Path(__file__).read_bytes())
        env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR") if k in os.environ}
        env.update(dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR"), temp))
        for grupo in ("recibo", "arquivos", "cota", "restricoes", "acesso"):
            try:
                r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", "import runpy,sys;runpy.run_path("
                                    "'verificar_recuperacao.py')['prova_segura'](sys.argv[1])", grupo],
                                   cwd=pasta, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=300)
            except subprocess.TimeoutExpired:
                raise SystemExit(f"Prazo excedido no grupo {grupo}.") from None
            if r.returncode:
                linhas = r.stdout.strip()
                if not linhas.isdigit():
                    raise SystemExit(f"Falha ao abrir a prova de recuperação do grupo {grupo}.")
                raise SystemExit(f"Falha no grupo {grupo}, linha {int(linhas)}.")
            print("OK |", grupo, flush=True)
        print("OK | antes e depois da cota | 10, 10, 11 e 12 leituras | CSV com 102 e 2 itens")
        print("OK | consentimento, papeis, pedido e sessao | SHA-256", sha256(programa).hexdigest())


def prova_segura(grupo):
    try:
        prova(grupo)
    except Exception as erro:
        locais = [f.lineno for f in extract_tb(erro.__traceback__) if f.filename == "verificar_recuperacao.py"]
        print(locais[-1] if locais else 0)
        raise SystemExit(1) from None


if __name__ == "__main__":
    verificar()
