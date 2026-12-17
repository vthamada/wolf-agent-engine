"""Retoma na central atual uma queda depois do segundo parecer na 0.21 ou na versão atual."""

from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
from secrets import token_urlsafe
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace


ANTERIOR = "7b9854770e679b8e9231c773cd6d62b7a9163faf97df0765759562c3ce9b463d"


def interromper(senhas):
    from disputa_preparo import PAR, Transporte, abrir, preparar

    canal = Transporte()
    gestor = abrir(canal)
    s = preparar(gestor)
    gestor.proteger("gestor", senhas[0])
    gestor.operador("criar", "operador", "operador", senhas[1])
    op = abrir(canal)
    op.entrar("operador", senhas[1])

    def corte(ponto, etapa):
        if ponto == "apos_commit" and canal.envios == 1 and etapa == "variacao":
            os._exit(77)

    op.analise(*PAR, "passo", pedido=s["pedido"], corte=corte)
    raise AssertionError("A interrupção não ocorreu.")


def tela(gestor, legado):
    import tkinter as tk
    from tkinter import ttk
    from apps.desktop import operadores

    raiz = tk.Tk()
    raiz.withdraw()

    def filhos(pai):
        for filho in pai.winfo_children():
            yield filho
            yield from filhos(filho)

    def clicar(texto):
        next(w for w in filhos(raiz) if isinstance(w, tk.Button) and w.cget("text") == texto).invoke()
        raiz.update()

    try:
        operadores.abrir(SimpleNamespace(ocupada=False, fila=gestor, _dialogo=lambda _: raiz))
        clicar("Trilha do projeto")
        clicar("Atualizar")
        tabela = next(w for w in filhos(raiz) if isinstance(w, ttk.Treeview))
        linhas = {i: tabela.item(i, "values") for i in tabela.get_children()}
        assert [v[-1] for v in linhas.values() if v[2] == "Um passo"] == (
            ["Iniciado"] if legado else ["Finalizado", "Iniciado"])
        assert [v[-1] for v in linhas.values() if v[2] == "Processar"] == ["Finalizado", "Iniciado"]
        tabela.selection_set(next(i for i, v in linhas.items() if v[2] == "Consolidação"))
        raiz.update()
        assert any(isinstance(w, tk.Label) and "R1" in w.cget("text") and "Registrada" in w.cget("text")
                   for w in filhos(raiz))
        clicar("Voltar")
    finally:
        raiz.destroy()


def retomar(senhas, legado, janela):
    from disputa_preparo import PAR, Transporte, abrir, vigiar

    canal = Transporte()
    with vigiar() as local:
        gestor, op = abrir(None), abrir(canal)
        assert op.identidade()["nome"] is None
        gestor.entrar("gestor", senhas[0])
        op.entrar("operador", senhas[1])
        s = op.analise(*PAR)
        assert (s["estado"], s["pareceres"], s["saldo"]) == ("pronta", 2, 1)
        assert all(t["recibo"] for t in s["tentativas"])
        trilha = gestor.auditoria()
        passo = [e for e in reversed(trilha) if e["acao"] == "analise_passo"]
        assert [e["resultado"] for e in passo] == (["iniciada"] if legado else ["iniciada", "concluida"])
        assert ("@" in passo[0]["alvo"]) != legado
        final = op.analise(*PAR, "processar", pedido=s["pedido"])
        assert final["estado"] == "revisao" and final["tentativas"] == s["tentativas"]
        assert canal.preparos == canal.envios == local.call_count == 0
        atual = gestor.auditoria()
        assert atual[3:] == trilha
        assert [(e["acao"], e["resultado"]) for e in atual[:3]] == [
            ("analise_processar", "concluida"), ("consolidacao", "concluida"), ("analise_processar", "iniciada")]
        if janela:
            tela(gestor, legado)


def main():
    if not __debug__:
        raise SystemExit("Execute sem -O.")
    if len(sys.argv) == 5 and sys.argv[1] in ("corte", "retomar"):
        _, fase, arquivo, origem, janela = sys.argv
        sys.path[:0] = [str(Path(arquivo).resolve()), str(Path.cwd())]
        if fase == "corte" and origem == "0.21.0":
            from wolf_local import VERSAO
        else:
            from packages.core import VERSAO
        assert VERSAO == (origem if fase == "corte" else "0.22.0")
        senhas = json.load(sys.stdin)
        if fase == "corte":
            interromper(senhas)
        else:
            retomar(senhas, origem == "0.21.0", janela == "sim")
        return

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("anterior", type=Path)
    parser.add_argument("--janela", action="store_true", help="testa também os controles Tk em janela oculta")
    args = parser.parse_args()
    antigo = args.anterior.read_bytes()
    assert sha256(antigo).hexdigest() == ANTERIOR
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import ROOT, aplicativo
    from ensaios.disputa_preparo import FONTES
    atual = aplicativo()
    for versao, programa in (("0.21.0", antigo), ("0.22.0", atual)):
        with TemporaryDirectory(prefix="wolf-migracao-") as nome:
            pasta = Path(nome)
            ambiente = dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR"), nome)
            if os.name == "nt":
                ambiente["SystemRoot"] = os.environ["SystemRoot"]
            for arq in (Path(__file__), Path(__file__).with_name("disputa_preparo.py")):
                shutil.copyfile(arq, pasta / arq.name)
            for codigo in FONTES:
                shutil.copyfile(ROOT / "fixtures" / f"catalogo-{codigo}.csv", pasta / f"{codigo}.csv")
            (pasta / "origem.pyzw").write_bytes(programa)
            (pasta / "atual.pyzw").write_bytes(atual)
            senhas = json.dumps([token_urlsafe(24), token_urlsafe(24)]).encode()
            for fase, arquivo, esperado in (("corte", "origem.pyzw", 77), ("retomar", "atual.pyzw", 0)):
                r = subprocess.run([sys.executable, "-I", "-B", "-S", Path(__file__).name, fase, arquivo,
                                    versao, "sim" if args.janela else "nao"], env=ambiente, cwd=pasta,
                                   input=senhas, timeout=120)
                assert r.returncode == esperado, (fase, r.returncode)
            print(versao, "-> 0.22.0 | 2 recibos | historico preservado | 0 reenvios | Tk", args.janela)


if __name__ == "__main__":
    main()
