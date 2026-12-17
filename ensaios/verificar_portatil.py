"""Testa recuperação de leitura, MCP, comparação, cobertura, rotas e reabertura do portátil."""

from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch
from zipfile import ZipFile


PACOTE = "c8cb4be422c4f36f37f67a30d55e665e7461922bcdb23e6af122a8390aa5ff45"
APP = "programa/WOLF.pyzw"
DADOS = "rodadas/dados/"
PROVEDORES = "provedores/dados/"
RECUPERACAO = "recuperacao/dados/"
RECIBOS = "recibos/dados/"


def preparar(caminho, destino, digest):
    roteiros = Path(__file__).resolve().parent
    sys.path.insert(0, str(roteiros))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import aplicativo

    conteudo = caminho.read_bytes()
    if sha256(conteudo).hexdigest() != digest:
        raise ValueError("ZIP diferente da edição portátil esperada.")
    with ZipFile(BytesIO(conteudo)) as pacote:
        linhas = pacote.read("SHA256SUMS.txt").decode().splitlines()
        hashes = {nome: soma for soma, nome in (l.split("  ", 1) for l in linhas)}
        assert len(linhas) == len(hashes) == len(pacote.namelist()) - 1
        assert hashes.keys() == set(pacote.namelist()) - {"SHA256SUMS.txt"}
        assert all(sha256(pacote.read(n)).hexdigest() == soma for n, soma in hashes.items())
        assert pacote.read(APP) == aplicativo(), "Aplicativo diferente do checkout"
        guia = (roteiros.parent / "docs/guia-local.md").read_bytes()
        if digest != PACOTE:
            for nome in ("LICENSE", "NOTICE", "MARCA.md", "TERCEIROS.md"):
                guia += b"\n\n" + (roteiros.parent / nome).read_bytes()
        assert pacote.read("central/LEIA-ME.txt") == guia, (
            "Guia da central diferente do checkout")
        selecionados = [n for n in hashes if n.startswith(DADOS)]
        assert len(selecionados) == 10
        rotas = [n for n in hashes if n.startswith(PROVEDORES)]
        assert len(rotas) == 13 and "provedores/LEIA-ME.txt" in hashes and "Abrir provedores.cmd" in hashes
        leituras = [n for n in hashes if n.startswith(RECUPERACAO)]
        assert len(leituras) == 13 and "recuperacao/LEIA-ME.txt" in hashes and "Abrir recuperacao.cmd" in hashes
        recibos = [n for n in hashes if n.startswith(RECIBOS)]
        assert len(recibos) == 10 and "recibos/LEIA-ME.txt" in hashes and "Abrir recibos.cmd" in hashes
        for nome in [APP, "programa/consulta.py", "Consultar lote por MCP.cmd", *selecionados, *rotas, *leituras, *recibos,
                     *(n for n in hashes if n.startswith("lote/dados/"))]:
            alvo = (destino / nome).resolve()
            assert alvo.is_relative_to(destino)
            alvo.parent.mkdir(parents=True, exist_ok=True)
            alvo.write_bytes(pacote.read(nome))
    (destino / "prova").mkdir()
    for nome in ("verificar_portatil.py", "verificar_rodadas.py"):
        (destino / "prova" / nome).write_bytes((roteiros / nome).read_bytes())


def interface(fase):
    import tkinter as tk
    from tkinter import ttk

    def negar(evento, args):
        if evento.startswith("socket.") or evento in ("subprocess.Popen", "os.system", "os.startfile"):
            raise PermissionError("Operação externa ao roteiro.")

    sys.addaudithook(negar)
    programa = Path(APP).resolve()
    sys.path.insert(0, str(programa))
    auxiliares = runpy.run_path("prova/verificar_rodadas.py")
    Oculta, controles = auxiliares["Oculta"], auxiliares["controles"]
    from apps.desktop import janela, painel_rodadas

    assert all(Path(m.__file__).is_relative_to(programa) for m in (janela, painel_rodadas))
    root = tk.Tk()
    root.withdraw()
    falhas = []
    root.report_callback_exception = lambda tipo, erro, trace: falhas.append(tipo.__name__)
    dados, projeto = (PROVEDORES, "rotas") if fase == "provedores" else (DADOS, "teste")
    if fase in ("recuperar", "retomar"):
        dados, projeto = RECUPERACAO, "leituras"
    if fase in ("recibos", "lote"):
        dados, projeto = RECIBOS, "recibos"
    app = janela.Janela(root, Path(dados), "local", projeto)
    fila = app.fila
    par = ("anterior", "atual")

    def aguardar():
        fim = time.monotonic() + 60
        root.update()
        while app.ocupada and not falhas and time.monotonic() < fim:
            time.sleep(0.01)
            root.update()
        root.update()
        assert not falhas and not app.ocupada, falhas

    def buscar(tipo, condicao):
        tela, = controles(root, Oculta)
        assert tela.state() == "withdrawn"
        controle, = (c for c in controles(tela, tipo) if condicao(c))
        return controle

    def clicar(nome):
        b = buscar(tk.Button, lambda c: c["text"] == nome)
        assert b["state"] == "normal" and b.winfo_manager()
        b.invoke()
        aguardar()

    def escolher(valor):
        combo = buscar(ttk.Combobox, lambda c: valor in c["values"])
        combo.set(valor)
        combo.event_generate("<<ComboboxSelected>>")
        aguardar()

    def aba(nome):
        abas = buscar(ttk.Notebook, lambda c: True)
        alvo, = (a for a in abas.tabs() if abas.tab(a, "text").startswith(nome))
        abas.select(alvo)
        aguardar()

    def tabela(coluna):
        return buscar(ttk.Treeview, lambda c: coluna in c["columns"])

    def selecionar(coluna, valor):
        t = tabela(coluna)
        linha, = (i for i in t.get_children() if t.set(i, coluna) == valor)
        t.focus(linha)
        t.selection_set(linha)
        aguardar()
        return linha

    def abrir(numero="3"):
        app.rodadas.invoke()
        aguardar()
        selecionar("Rodada", numero)

    def itens():
        t = tabela("Item")
        return sorted(t.set(i, "Item") for i in t.get_children())

    def recuperacao():
        from wolf_engine import LocalConnector

        def detalhe(nome):
            botao, = (b for b in controles(app.detalhe, tk.Button) if b["text"] == nome)
            assert botao["state"] == "normal" and botao.winfo_manager()
            botao.invoke()
            aguardar()

        casos = (("zero", "i02", 2), ("ausente", "i06", 6), ("limite", "i05", 5))
        if fase in ("recibos", "lote"):
            casos = (("reserva", "i05", 5), ("arquivo", "i00002", 2))
        with (patch("tkinter.Toplevel", Oculta),
              patch("tkinter.messagebox.showerror", side_effect=AssertionError),
              patch("tkinter.messagebox.askyesno", return_value=False) as decidir):
            if fase in ("recibos", "lote"):
                app.lote()
                aguardar()
                t = tabela("Disponível")
                assert set(t.get_children()) == {"arquivo", "reserva"}
                t.selection_set("reserva", "arquivo")
                aguardar()
                if fase == "recibos":
                    assert all(t.set(i, "Estado") == "Conferir coleta" for i in t.get_children())
                    assert buscar(tk.Button, lambda b: b["text"] == "Iniciar seleção")["state"] == "disabled"
                    assert fila.cota()["pendentes"] == 1
                else:
                    assert all(t.set(i, "Disponível") == "Sim" for i in t.get_children())
                    assert fila.cota()["pendentes"] == 0
                    decidir.return_value = True
                    clicar("Iniciar seleção")
                    assert decidir.call_count == 1
                    for codigo, total in (("arquivo", 10), ("reserva", 11)):
                        s = fila.ver(codigo)
                        assert s["estado"] == "aprovacao" and s["leituras"] == total
                        assert len({r["item"] for r in s["resultados"]}) == len(s["resultados"]) == 10
                        assert s["resultados"][1]["value"] == 0 and s["resultados"][5]["quality"] == "missing"
                        assert sum(e.get("acao") == "recuperar_leitura" for e in s["trilha"]) == 1
                clicar("Fechar")
                if fase == "lote":
                    return fase
            for codigo, item, total in casos:
                app.selecionada = codigo
                app.atualizar()
                aguardar()
                assert app.atual["codigo"] == codigo and app.atual["leituras"] == total
                if fase in ("recuperar", "recibos"):
                    with patch.object(LocalConnector, "call", side_effect=AssertionError) as fonte:
                        pedido = app.atual["pedido"]
                        detalhe("Coleta")
                        t = tabela("Referência")
                        assert t.set(t.selection()[0], "Referência") == item
                        clicar("Recuperar leitura")
                        assert decidir.call_args.kwargs["default"] == "no"
                        assert fila.coleta(codigo)["pedido"] == pedido
                        decidir.return_value = True
                        clicar("Recuperar leitura")
                        decidir.return_value = False
                        clicar("Fechar")
                        assert app.atual["pedido"] != pedido and app.atual["leituras"] == total
                        fonte.assert_not_called()
                else:
                    assert "recuperavel" not in fila.coleta(codigo)
                    detalhe("Processar")
                    s = app.atual
                    assert s["estado"] == "aprovacao" and s["leituras"] == (11 if codigo == "limite" else 10)
                    assert len(s["resultados"]) == len({r["item"] for r in s["resultados"]}) == 10
                    assert s["resultados"][1] == dict(item="i02", quality="known", value=0)
                    assert s["resultados"][5] == dict(item="i06", quality="missing", value=None)
                    assert sum(e.get("acao") == "recuperar_leitura" for e in s["trilha"]) == 1
            assert decidir.call_count == (0 if fase == "retomar" else 2 * len(casos))
        return fase

    def provedores():
        dupla = "exemplo", "revisao"
        fontes = fila.listar()
        assert sorted(m["leituras"] for m in fontes) == [10, 10, 10]
        inicial = fila.analise(*dupla)
        assert inicial["estado"] == "pronta" and inicial["proximo_provedor"] == "acp"
        primeira, = inicial["tentativas"]
        assert primeira["etapa"] == "integridade" and primeira["recibo"] and inicial["saldo"] == 1
        with patch("tkinter.Toplevel", Oculta), patch("tkinter.messagebox.showerror", side_effect=AssertionError), \
                patch("tkinter.messagebox.askyesno", return_value=False) as confirmar:
            abrir("1")
            clicar("Abrir rodada")
            aba("Consultas")
            t = tabela("Resposta")
            linha, = t.get_children()
            assert t.set(linha, "Item") == "SKU-006" and t.set(linha, "Situação") == "Pendente"
            clicar("Usar alternativa")
            assert confirmar.call_args.kwargs["default"] == "no" and fila.analise(*dupla) == inicial
            assert all(x in confirmar.call_args.args[1] for x in ("Variação", "ACP simulado → No aplicativo",
                                                                   "Robusto", "irreversível", "0.18"))
            confirmar.return_value = True
            clicar("Usar alternativa")
            confirmar.return_value = False
            troca = fila.analise(*dupla)
            assert troca["pedido"] != inicial["pedido"] and troca["estado"] == "pronta"
            assert troca["proximo_provedor"] == "local" and troca["tentativas"] == [primeira] and troca["saldo"] == 1
            aba("Histórico")
            t = tabela("Ação")
            assert t.set(t.get_children()[-1], "Ação") == "Supervisão · ACP simulado → No aplicativo"
            clicar("Fechar")
            abrir("1")
            clicar("Abrir rodada")
            assert fila.analise(*dupla) == troca
            clicar("Processar")
            aba("Tentativas")
            t = tabela("Resultado")
            assert [(t.set(i, "Executor"), t.set(i, "Resultado")) for i in t.get_children()] == [
                ("WOLF local", "Confirmada"), ("WOLF local", "Confirmada")]
            aba("Consultas")
            t = tabela("Resposta")
            linha, = t.get_children()
            assert [t.set(linha, k) for k in ("Item", "Base", "Anterior", "Atual", "Situação", "Resposta")] == [
                "SKU-006", "8", "Ausente", "2", "Respondida", "Queda de pelo menos 50%"]
            clicar("Fechar")
            assert confirmar.call_count == 2
        final = fila.analise(*dupla)
        assert final["estado"] == "revisao" and final["saldo"] == 0 and len(final["achados"]) == 5
        assert final["perfis"] == inicial["perfis"] and final["redirecionamentos"] == troca["redirecionamentos"]
        anterior, segunda = final["tentativas"]
        assert anterior == primeira and segunda["etapa"] == "variacao" and segunda["modelo"] == "robusto"
        assert all(t["recibo"] and t["executor"] == "wolf-local" for t in final["tentativas"])
        assert fila.listar() == fontes and final["leituras"] == final["chamadas_externas"] == 0
        return "provedores"

    try:
        if fase in ("recuperar", "retomar", "recibos", "lote"):
            return recuperacao()
        if fase == "provedores":
            return provedores()
        fontes = fila.listar()
        assert sorted(m["leituras"] for m in fontes) == [17, 19]
        anteriores = [fila.analise(*par, rodada=n) for n in (1, 2)]
        assert all(s["estado"] == "concluida" for s in anteriores)
        inicial = fila.analise(*par)
        tentativas = inicial["tentativas"]
        assert inicial["rodada"] == 3 and inicial["saldo"] == 1 and len(tentativas) == 2
        assert all(t["estado"] == "confirmada" and t["recibo"] for t in tentativas)
        with patch("tkinter.Toplevel", Oculta), patch("tkinter.messagebox.showerror", side_effect=AssertionError), \
                patch("tkinter.messagebox.askyesno", return_value=False) as confirmar:
            abrir()
            if fase == "incluir":
                assert inicial["estado"] == "pronta" and inicial["validade"] is None
                clicar("Abrir rodada")
                aba("Tentativas")
                t = tabela("Resultado")
                assert [t.set(i, "Resultado") for i in t.get_children()] == ["Confirmada"] * 2
                clicar("Processar")
                clicar("Fechar")
                abrir()
            atual = fila.analise(*par)
            assert atual["estado"] == "revisao" and atual["tentativas"] == tentativas
            clicar("Comparar rodadas")
            escolher("Rodada 1")
            esperados = ["i03", "i04", "i05", "i06", "i07", "i11"]
            if fase == "reabrir":
                esperados.extend(("i08", "i09"))
            assert itens() == sorted(esperados)
            escolher("Altas ausentes")
            if fase == "incluir":
                assert itens() == ["i03", "i04"] and len(atual["achados"]) == 6
                selecionar("Item", "i03")
                confirmar.assert_not_called()
                confirmar.return_value = True
                clicar("Incluir na rodada")
                confirmar.return_value = False
                assert confirmar.call_count == 1 and "i03" in confirmar.call_args.args[1]
            assert itens() == ["i04"]
            aba("Equipes e consumo")
            t = tabela("Indicador")
            linha = selecionar("Indicador", "Tentativas")
            assert t.set(linha, "Candidata").split() == ["2", "de", "3", "·", "Saldo", "1"]
            aba("Achados")
            escolher("Todos os achados")
            assert len(itens()) == (9 if fase == "incluir" else 11)
            linha = selecionar("Item", "i03")
            t = tabela("Item")
            assert t.set(linha, "Candidata") == "Manual · Novo item"
            assert t.set(linha, "Prioridade ref.").endswith(" / Alta")
            assert t.set(linha, "Prioridade cand.") == "— / —"
            clicar("Voltar às revisões")
            assert tabela("Rodada").set(tabela("Rodada").focus(), "Achados") == ("7" if fase == "incluir" else "9")
            clicar("Cobertura")
            if fase == "incluir":
                assert itens() == ["i08", "i09", "i12"]
                t = tabela("Item")
                assert not t.selection()
                grupo = [i for i in t.get_children() if t.set(i, "Item") in ("i08", "i09")]
                t.selection_set(*grupo)
                aguardar()
                confirmar.return_value = True
                clicar("Incluir seleção")
                confirmar.return_value = False
                assert all(i in confirmar.call_args.args[1] for i in ("i08", "i09"))
            assert itens() == ["i12"]
            escolher("Manuais nesta rodada")
            assert itens() == ["i03", "i08", "i09"]
            selecionar("Item", "i08")
            aba("Histórico do item")
            t = tabela("Rodada")
            assert len(t.get_children()) == 3
            assert [t.set(i, "Achado") for i in t.get_children()[:2]] == ["Sem achado"] * 2
            assert t.set(t.get_children()[-1], "Achado").startswith("Manual")
            clicar("Voltar às revisões")
            clicar("Fechar")
            assert confirmar.call_count == 2 * int(fase == "incluir")
        s = fila.analise(*par)
        assert s["estado"] == "revisao" and s["saldo"] == 1 and s["tentativas"] == tentativas
        assert s["leituras"] == s["chamadas_externas"] == 0 and len(s["achados"]) == 9
        manuais = [a for a in s["achados"] if a["etapa"] == "supervisor"]
        assert {a["item"]: a["motivo"] for a in manuais} == {"i03": "entrou", "i08": "diminuiu", "i09": "recuperado"}
        assert all(not a.get("prioridade") and not a.get("prioridade_humana") for a in manuais)
        assert fila.listar() == fontes and anteriores == [fila.analise(*par, rodada=n) for n in (1, 2)]
        resumo = fila.comparar_rodadas(*par, 1, 3)["resumo"]
        assert resumo["altas_ausentes"] == 1 and resumo["comuns"] == 5 and resumo["divergentes"] == 8
        return sha256(json.dumps([s, anteriores, fontes, resumo], sort_keys=True).encode()).hexdigest()
    finally:
        if app.ocupada:
            app.pool.shutdown(wait=True)
            app.ocupada = False
        app.fechar()


def verificar_consulta(pasta, env):
    """O cliente enxerga só os confirmados e preserva decisões e histórico."""
    def executar(*argumentos):
        return subprocess.run([sys.executable, "-I", "-B", "-S", *argumentos], env=env, cwd=pasta,
                              capture_output=True, stdin=subprocess.DEVNULL, timeout=100, check=True).stdout

    def acao(*argumentos):
        return json.loads(executar(APP, "--pasta", "lote/dados", "--projeto", "alpha", *argumentos))

    def conferir(total, leituras):
        antes = acao("ver", "batch-01")
        saida = executar("programa/consulta.py")
        assert f"{total} de 10 confirmados".encode() in saida and b"i02    0" in saida
        assert (b"i05    1" in saida) == (total == 10)
        assert (b"i06    sem dado" in saida) == (total == 10)
        assert antes["pedido"].encode() not in saida and str(pasta).encode() not in saida
        depois = acao("ver", "batch-01")
        assert antes["leituras"] == leituras and len(antes["resultados"]) == total
        assert all(antes[k] == depois[k] for k in ("pedido", "trilha", "resultados", "leituras", "estado"))
        return antes

    inicial = conferir(4, 4)
    r = acao("executar-lote", "--missao", "batch-01", inicial["pedido"], "--espera", "15")
    assert r["motivo"] == "concluida" and conferir(10, 11)["estado"] == "aprovacao"
    assert acao("ver", "catalogo")["leituras"] == 2 and acao("ver", "pendente")["leituras"] == 0
    print("OK | MCP | 4 e 10 confirmados | 4 e 11 leituras | demais missoes preservadas")


def verificar(caminho, digest=PACOTE):
    if not __debug__:
        raise RuntimeError("Execute com as verificações ativas.")
    with TemporaryDirectory(prefix="wolf-") as temp:
        pasta = Path(temp).resolve()
        preparar(caminho, pasta, digest)
        env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR") if k in os.environ}
        env.update(dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR"), temp))
        comando = "import runpy,sys; print(runpy.run_path('prova/verificar_portatil.py')['interface'](sys.argv[1]))"
        verificar_consulta(pasta, env)
        resultados = []
        for fase in ("recibos", "lote", "recuperar", "retomar", "incluir", "reabrir", "provedores"):
            teste = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", comando, fase],
                                   env=env, cwd=pasta, timeout=150, stdin=subprocess.DEVNULL, capture_output=True)
            if teste.returncode:
                linhas = re.findall(rb'verificar_portatil\.py", line ([0-9]+)', teste.stderr)
                local = linhas[-1].decode() if linhas else "indefinida"
                raise SystemExit(f"Falha na interface ao {fase} (código {teste.returncode}, linha {local}).")
            resultados.append(teste.stdout.strip())
        assert resultados[:4] == [b"recibos", b"lote", b"recuperar", b"retomar"]
        assert len(resultados[4]) == 64 and resultados[4] == resultados[5] and resultados[6] == b"provedores"
    print("OK | recibos | selecao bloqueada | 2 recuperacoes | lote retomado | 10 e 11 leituras")
    print("OK | recuperacao | 3 decisoes | outro processo | 10, 10 e 11 leituras | zero e ausencia preservados")
    print("OK | ZIP 0.22.0 | rodadas | 9 achados | 3 manuais sem marca | i12 sem alerta | 2/3 tentativas")
    print("OK | provedores | troca confirmada | 2 recibos locais | SKU-006 respondido | 5 achados")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path)
    parser.add_argument("--sha256", default=PACOTE, help="Hash conferido de outra geração local do mesmo exercício.")
    args = parser.parse_args()
    try:
        verificar(args.zip, args.sha256)
    except Exception as erro:
        parser.exit(1, f"Falha ao verificar o ZIP ou a persistência ({type(erro).__name__}).\n")
