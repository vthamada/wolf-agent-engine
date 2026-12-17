"""Exercita duas escolhas explícitas de rota no Tk do WOLF.pyzw em cópia temporária."""

from hashlib import sha256
import os
from pathlib import Path
from secrets import token_urlsafe
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from traceback import extract_tb
from unittest.mock import Mock, patch


PAR = "antes", "agora"


def preparar(fila):
    for nome, valores in (("base", (7, 1)), ("antes", ("", 2)), ("agora", (5, 0))):
        arquivo = Path(nome + ".csv")
        arquivo.write_text(f"item;valor\nA;{valores[0]}\nB;{valores[1]}\n", encoding="utf8")
        s = fila.nova(nome, arquivo=arquivo)
        s = fila.agir(nome, "autorizar", s["pedido"])
        s = fila.processar(nome, s["pedido"])
        assert fila.agir(nome, "aprovar", s["pedido"])["estado"] == "concluida"
    perfis = {"integridade": dict(provedor="hermes", alternativa="local", modelo="cadastro", timeout=20),
              "variacao": dict(provedor="acp", alternativa="local", modelo="limiar", timeout=15)}
    fila.configurar_time("dupla", perfis, 2)
    return fila.analise(*PAR, "criar", equipe="dupla", versao=1, base="base")


def prova():
    import tkinter as tk
    from tkinter import ttk

    programa = Path("WOLF.pyzw").resolve()
    sys.path.insert(0, str(programa))
    from packages.core import VERSAO
    from apps.desktop import mesa
    from packages.orchestration.fila import Fila
    from apps.desktop.janela import Janela

    assert VERSAO == "0.22.0" and Path(mesa.__file__).is_relative_to(programa)

    class Oculta(tk.Toplevel):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.withdraw()

    def controles(pai, tipo):
        for w in pai.winfo_children():
            if type(w) is tipo:
                yield w
            yield from controles(w, tipo)

    # O canal só permite publicar o perfil sintético inicial. A janela não o recebe.
    canal = Mock(side_effect=AssertionError)
    pasta = Path("dados")
    origem = Fila(pasta, "local", "alpha", hermes=canal)
    inicial = preparar(origem)
    fontes = origem.listar()
    contas = {p: token_urlsafe(20) for p in ("auditor", "operador", "supervisor")}
    origem.proteger("gestor", token_urlsafe(20))
    for nome, senha in contas.items():
        origem.operador("criar", nome, nome, senha)
    origem.sair()

    agora = int(time.time()) + 5
    falhas = []
    root = tk.Tk()
    root.withdraw()
    root.report_callback_exception = lambda tipo, erro, trace: falhas.append(tipo.__name__)
    app = Janela(root, pasta)
    fila = app.fila
    fila.relogio = lambda: agora

    def aguardar():
        fim = time.monotonic() + 90
        root.update()
        while app.ocupada and not falhas and time.monotonic() < fim:
            time.sleep(0.01)
            root.update()
        root.update()
        assert not falhas and not app.ocupada

    def tela():
        t, = controles(root, Oculta)
        return t

    def botoes():
        return {b["text"]: b for b in controles(tela(), tk.Button)}

    def texto(trecho):
        return any(trecho in l["text"] for l in controles(tela(), tk.Label))

    def clicar(nome):
        b = botoes()[nome]
        assert b["state"] == "normal" and b.winfo_manager()
        b.invoke()
        aguardar()

    def abrir(papel):
        fila.entrar(papel, contas[papel])
        app.atualizar()
        app.rodadas.invoke()
        aguardar()
        clicar("Abrir rodada")

    def expirar(*args, **kwargs):
        nonlocal agora
        agora = app.identidade["validade"]
        return True

    try:
        with patch("tkinter.Toplevel", Oculta), patch("tkinter.messagebox.showerror", side_effect=AssertionError), \
                patch("tkinter.messagebox.askyesno", return_value=False) as confirmar:
            for papel in ("auditor", "operador"):
                abrir(papel)
                assert "Usar alternativa" not in botoes()
                if papel == "operador":
                    assert botoes()["Processar"]["state"] == botoes()["Um passo"]["state"] == "disabled"
                clicar("Fechar")
            abrir("supervisor")
            assert texto("Hermes ACP → No aplicativo")
            trocar = botoes()["Usar alternativa"]
            assert trocar.master.winfo_reqwidth() <= tela().minsize()[0] - 44
            clicar("Usar alternativa")
            confirmar.assert_called_once()
            assert confirmar.call_args.kwargs["default"] == "no"
            assert all(t in confirmar.call_args.args[1] for t in ("Rodada 1", "Base base", "dupla v1", "0.18",
                                                                  "irreversível", "Cadastro", "WOLF local"))
            assert fila.analise(*PAR) == inicial
            confirmar.side_effect = expirar
            clicar("Usar alternativa")
            assert not app.identidade and not list(controles(root, Oculta)) and not app.lista.get_children()
            abrir("supervisor")
            assert fila.analise(*PAR) == inicial
            confirmar.side_effect = None
            confirmar.return_value = True
            clicar("Usar alternativa")
            primeira = fila.analise(*PAR)
            assert primeira["proximo_provedor"] == "local" and not primeira["tentativas"] and primeira["saldo"] == 2
            assert primeira["pedido"] != inicial["pedido"] and primeira["estado"] == "pronta"
            assert texto("Executor previsto · WOLF local") and texto("Supervisão · Hermes ACP → No aplicativo")
            assert "Usar alternativa" not in botoes()
            clicar("Fechar")

            abrir("operador")
            assert texto("Um passo") and "Usar alternativa" not in botoes()
            clicar("Um passo")
            parcial = fila.analise(*PAR)
            assert parcial["saldo"] == 1 and parcial["proximo_provedor"] == "acp"
            assert parcial["tentativas"][0]["provedor"] == "local"
            assert "Usar alternativa" not in botoes()
            clicar("Fechar")
            abrir("supervisor")
            assert texto("Variação") and texto("ACP simulado → No aplicativo")
            clicar("Usar alternativa")
            assert "Limiar" in confirmar.call_args.args[1] and "15 s" in confirmar.call_args.args[1]
            segunda = fila.analise(*PAR)
            assert segunda["tentativas"] == parcial["tentativas"] and segunda["saldo"] == 1
            assert segunda["pedido"] != parcial["pedido"] and segunda["estado"] == "pronta"
            assert "Usar alternativa" not in botoes()
            assert [r["etapa"] for r in segunda["redirecionamentos"]] == ["integridade", "variacao"]
            assert all(r["usuario"] == "supervisor" for r in segunda["redirecionamentos"])
            assert segunda["perfis"] == inicial["perfis"] and confirmar.call_count == 4
            clicar("Fechar")

            reaberta = Fila(pasta, *fila.escopo, relogio=fila.relogio)
            reaberta.entrar("auditor", contas["auditor"])
            assert reaberta.analise(*PAR) == segunda
            abrir("operador")
            clicar("Processar")
            final = reaberta.analise(*PAR)
            assert final["estado"] == "revisao" and final["saldo"] == 0
            assert final["perfis"] == inicial["perfis"] and final["redirecionamentos"] == segunda["redirecionamentos"]
            assert [t["modelo"] for t in final["tentativas"]] == ["cadastro", "limiar"]
            assert all(t["executor"] == "wolf-local" and t["recibo"] for t in final["tentativas"])
            assert reaberta.listar() == fontes and not final["leituras"] and not final["chamadas_externas"]
            assert "Usar alternativa" not in botoes()
            h, = (t for t in controles(tela(), ttk.Treeview) if "Ação" in t["columns"])
            rotas = [(h.set(i, "Conta"), h.set(i, "Etapa")) for i in h.get_children()
                     if h.set(i, "Ação").startswith("Supervisão · ")]
            assert rotas == [("supervisor", "Integridade"), ("supervisor", "Variação")]
            canal.assert_not_called()
            clicar("Fechar")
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

    with TemporaryDirectory(prefix="wolf-rotas-") as temp:
        pasta = Path(temp)
        programa = aplicativo()
        (pasta / "WOLF.pyzw").write_bytes(programa)
        (pasta / "verificar_rotas.py").write_bytes(Path(__file__).read_bytes())
        env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR") if k in os.environ}
        env.update(dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR"), temp))
        r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", "import runpy;runpy.run_path('verificar_rotas.py')"
                            "['prova_segura']()"], cwd=pasta, env=env, stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=180)
        if r.returncode:
            linhas = r.stdout.strip()
            if not linhas.isdigit():
                raise SystemExit("Falha ao abrir a prova de rotas.")
            raise SystemExit(f"Falha na prova de rotas, linha {int(linhas)}.")
        print("OK | 2 rotas | 2 recibos locais | confirmacao, sessao e reabertura | SHA-256", sha256(programa).hexdigest())


def prova_segura():
    try:
        prova()
    except Exception as erro:
        locais = [f.lineno for f in extract_tb(erro.__traceback__) if f.filename == "verificar_rotas.py"]
        print(locais[-1] if locais else 0)
        raise SystemExit(1) from None


if __name__ == "__main__":
    verificar()
