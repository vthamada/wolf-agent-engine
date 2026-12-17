"""Dois pontos de observação do turno ACP em uma cópia do WOLF.pyzw, sem Docker."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
import time
from traceback import extract_tb
from unittest.mock import patch


PAR = "exemplo", "revisao"
PERFIS = {etapa: dict(provedor="hermes", alternativa="local", timeout=60, modelo=modelo)
          for etapa, modelo in (("integridade", "cobertura"), ("variacao", "robusto"))}
PRIVADO = "mensagem-sintetica-do-transporte"


def preparar(fila):
    for codigo in ("base", *PAR):
        s = fila.nova(codigo, arquivo=Path(f"catalogo-{codigo}.csv"))
        s = fila.agir(codigo, "autorizar", s["pedido"])
        s = fila.processar(codigo, s["pedido"])
        assert fila.agir(codigo, "aprovar", s["pedido"])["estado"] == "concluida"
    fila.configurar_time("dupla", PERFIS, 2)
    return fila.analise(*PAR, "criar", equipe="dupla", versao=1, base="base")


def prova():
    import tkinter as tk
    from tkinter import ttk

    programa = Path("WOLF.pyzw").resolve()
    sys.path.insert(0, str(programa))
    from extensions.local.analistas import analisar
    from wolf_engine import LocalConnector
    from packages.core import VERSAO, execucao
    from apps.desktop import mesa
    from packages.orchestration.fila import Fila
    from apps.desktop.janela import Janela

    assert VERSAO == "0.22.0" and Path(mesa.__file__).is_relative_to(programa)

    class Oculta(tk.Toplevel):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.withdraw()

    preparando, reservar, enviando, responder = (Event() for _ in range(4))
    preparos, envios = [], []
    modo = "inicio"

    def transportar(etapa, modelo, linhas, fim, *, consulta=None, antes_de_enviar=None):
        preparos.append(etapa)
        assert callable(antes_de_enviar)
        if modo == "inicio":
            antes_de_enviar.fase = "inicio"
            raise RuntimeError(PRIVADO)
        antes_de_enviar.fase = "sessao"
        if modo == "segunda" and etapa == "variacao":
            raise TimeoutError(PRIVADO)
        if modo == "observar":
            preparando.set()
            assert reservar.wait(45)
        antes_de_enviar()
        envios.append(etapa)
        if modo == "observar":
            enviando.set()
            assert responder.wait(45)
        if modo == "apos-reserva":
            raise ConnectionError(PRIVADO)
        return analisar(etapa, modelo, linhas, consulta=consulta)

    canal = execucao.CanalPreparavel(transportar)
    pasta = Path("dados")
    falhas = []
    root = tk.Tk()
    root.withdraw()
    root.report_callback_exception = lambda tipo, erro, trace: falhas.append(tipo.__name__)
    app = Janela(root, pasta, hermes=canal)
    fila = app.fila
    instante = int(time.time()) + 10
    fila.relogio = lambda: instante

    def controles(pai, tipo):
        for w in pai.winfo_children():
            if type(w) is tipo:
                yield w
            yield from controles(w, tipo)

    def aguardar():
        fim = time.monotonic() + 90
        root.update()
        while app.ocupada and not falhas and time.monotonic() < fim:
            time.sleep(0.01)
            root.update()
        root.update()
        assert not falhas and not app.ocupada

    def tela():
        atual, = controles(root, Oculta)
        return atual

    def botoes():
        return {b["text"]: b for b in controles(tela(), tk.Button) if b.winfo_manager()}

    def texto():
        visivel = "\n".join(w["text"] for w in controles(tela(), tk.Label))
        assert PRIVADO not in visivel
        return visivel

    def clicar(nome):
        botao = botoes()[nome]
        assert botao["state"] == "normal"
        botao.invoke()
        aguardar()

    def listar():
        app.rodadas.invoke()
        aguardar()
        tabela, = controles(tela(), ttk.Treeview)
        return tabela.set(tabela.focus(), "Estado")

    def resultados():
        tabela, = (t for t in controles(tela(), ttk.Treeview) if "Resultado" in t["columns"])
        return [tabela.set(i, "Resultado") for i in tabela.get_children()]

    def conferir_aviso(fase):
        aviso, = (w for w in controles(tela(), tk.Label) if "Nenhuma tentativa" in w["text"])
        assert all(t in aviso["text"] for t in (fase, "nesta etapa", "tente novamente", "alternativa publicada"))
        assert aviso.winfo_manager() and aviso.winfo_reqwidth() <= tela().minsize()[0] - 44
        assert "Usar alternativa" in botoes() and "Processar" in botoes()
        assert PRIVADO not in texto()

    try:
        inicial = preparar(fila)
        fontes = fila.listar()
        app.atualizar()
        with (patch("tkinter.Toplevel", Oculta),
              patch("tkinter.messagebox.showerror", side_effect=AssertionError),
              patch("tkinter.messagebox.askyesno", return_value=False) as confirmar,
              patch.object(LocalConnector, "call", side_effect=AssertionError) as conector):
            assert listar() == "Pronta"
            clicar("Abrir rodada")
            clicar("Um passo")
            conferir_aviso("iniciar o Hermes")
            assert "0/2 tentativas" in texto() and fila.analise(*PAR) == inicial
            assert preparos == ["integridade"] and not envios
            with patch.object(fila, "analise", side_effect=RuntimeError(PRIVADO)):
                clicar("Atualizar")
                assert "não foi confirmada" in texto() and "Nenhuma tentativa" not in texto()
            clicar("Atualizar")

            # A ação inteira falha durante o preparo da segunda etapa. A primeira já tem recibo.
            modo = "segunda"
            clicar("Processar")
            conferir_aviso("abrir a sessão do Hermes")
            parcial = fila.analise(*PAR)
            assert parcial["saldo"] == 1 and parcial["etapas"]["variacao"] == "pronta"
            assert "1/2 tentativas" in texto() and "Variação · Pronta" in texto()
            assert resultados() == ["Confirmada"] and envios == ["integridade"]
            assert preparos == ["integridade", "integridade", "variacao"]
            clicar("Usar alternativa")
            assert confirmar.call_args.kwargs["default"] == "no" and "Variação" in confirmar.call_args.args[1]
            assert fila.analise(*PAR) == parcial
            confirmar.return_value = True
            clicar("Usar alternativa")
            assert fila.analise(*PAR)["saldo"] == 1 and "Usar alternativa" not in botoes()
            clicar("Processar")
            primeira = fila.analise(*PAR)
            assert primeira["estado"] == "revisao" and len(primeira["achados"]) == 5
            assert primeira["tentativas"][0] == parcial["tentativas"][0]
            assert [t["executor"] for t in primeira["tentativas"]] == ["hermes-acp", "wolf-local"]
            assert resultados() == ["Confirmada", "Confirmada"] and envios == ["integridade"]
            clicar("Cancelar revisão")
            clicar("Fechar")
            encerrada = fila.analise(*PAR)
            segunda = fila.analise(*PAR, "reiniciar", equipe="dupla", versao=1, base="base",
                                   pedido=encerrada["pedido"])

            # Outro controlador detém o par. A janela observa as duas fases sem enviá-lo de novo.
            modo = "observar"
            outra = Fila(pasta, *fila.escopo, relogio=fila.relogio, hermes=canal)
            with ThreadPoolExecutor(max_workers=1) as pool:
                futuro = pool.submit(outra.analise, *PAR, "passo", pedido=segunda["pedido"])
                try:
                    assert preparando.wait(25)
                    assert listar() == "Preparando" and "ainda não foi reservada" in texto()
                    clicar("Abrir rodada")
                    assert "Integridade · Preparando" in texto() and "0/2 tentativas" in texto()
                    assert "Use Atualizar" in texto() and set(botoes()) == {"Atualizar", "Fechar"}
                    assert envios == ["integridade"] and fila.analise(*PAR)["saldo"] == 2
                    clicar("Atualizar")
                    assert "ainda não foi reservada" in texto() and set(botoes()) == {"Atualizar", "Fechar"}
                    reservar.set()
                    assert enviando.wait(25)
                    clicar("Atualizar")
                    assert "Integridade · Em execução" in texto() and "1/2 tentativas" in texto()
                    assert "Preparando" not in texto() and set(botoes()) == {"Atualizar", "Fechar"}
                    assert resultados() == ["Em execução"] and fila.analise(*PAR)["saldo"] == 1
                finally:
                    reservar.set()
                    responder.set()
                assert futuro.result(timeout=45)["tentativas"][0]["estado"] == "confirmada"
            clicar("Atualizar")
            assert resultados() == ["Confirmada"] and "Usar alternativa" in botoes()
            modo = "apos-reserva"
            clicar("Processar")
            assert "Nenhuma tentativa" not in texto() and "Usar alternativa" not in botoes()
            assert resultados() == ["Confirmada", "Fluxo interrompido"]
            final = fila.analise(*PAR)
            assert final["saldo"] == 0 and final["estado"] == "bloqueada"
            assert envios == ["integridade", "integridade", "variacao"]
            assert fila.listar() == fontes
            conector.assert_not_called()
            clicar("Fechar")
    finally:
        if app.ocupada:
            app.pool.shutdown(wait=True)
            app.ocupada = False
        app.fechar()


def prova_segura():
    try:
        prova()
    except Exception as erro:
        locais = [f.lineno for f in extract_tb(erro.__traceback__) if f.filename == "verificar_preparo.py"]
        print(locais[-1] if locais else 0)
        raise SystemExit(1) from None


def verificar():
    if not __debug__:
        raise RuntimeError("Execute com verificações ativas.")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import aplicativo

    with TemporaryDirectory(prefix="wolf-preparo-") as temp:
        pasta = Path(temp)
        programa = aplicativo()
        (pasta / "WOLF.pyzw").write_bytes(programa)
        (pasta / "verificar_preparo.py").write_bytes(Path(__file__).read_bytes())
        for codigo in ("base", *PAR):
            arquivo = Path(__file__).resolve().parents[1] / "fixtures" / f"catalogo-{codigo}.csv"
            (pasta / arquivo.name).write_bytes(arquivo.read_bytes())
        env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR") if k in os.environ}
        env.update(dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR"), temp))
        try:
            r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", "import runpy;runpy.run_path("
                                "'verificar_preparo.py')['prova_segura']()"], cwd=pasta, env=env,
                               stdin=subprocess.DEVNULL, capture_output=True, timeout=240)
        except subprocess.TimeoutExpired:
            raise SystemExit("Prazo excedido na prova de preparo.") from None
        if r.returncode:
            linhas = r.stdout.strip()
            if not linhas.isdigit():
                raise SystemExit("Falha ao abrir a prova de preparo.")
            raise SystemExit(f"Falha na prova de preparo, linha {int(linhas)}.")
        print("OK | preparo, reserva e retorno | falhas antes e depois da reserva | alternativa local")
        print("OK | 2 rodadas | 3 envios simulados | 0 releituras | SHA-256", sha256(programa).hexdigest())


if __name__ == "__main__":
    verificar()
