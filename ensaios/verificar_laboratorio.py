"""Verifica a janela do ZIP em pasta nova. Requer Docker Linux e baixa as wheels públicas."""

from argparse import ArgumentParser
from contextlib import nullcontext
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch
from zipfile import ZipFile


class Oculta(tk.Toplevel):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.withdraw()


def controles(pai):
    for filho in pai.winfo_children():
        yield filho
        yield from controles(filho)


def observar(kit, raiz, estado="executando"):
    """Outro processo, sem canal de inferência, antes e depois da reserva."""
    programa = """
import sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from packages.orchestration.fila import Fila
from packages.memory.copia import salvar
from wolf_engine import WorkerBusy
par = ('exemplo', 'revisao')
raiz = Path(sys.argv[1])
fila = Fila(raiz, 'sintetico', 'alpha')
s = fila.analise(*par)
assert s['estado'] == s['etapas']['variacao'] == fila.revisoes()[0]['estado'] == sys.argv[2]
assert s['tentativas'][0]['estado'] == 'confirmada'
if sys.argv[2] == 'preparando':
    assert s['saldo'] == 2 and len(s['tentativas']) == 1
else:
    anterior, atual = s['tentativas']
    assert s['estado'] == 'executando' and s['saldo'] == 1 and atual['estado'] == 'reservada'
    assert fila.conferir_tentativa(*par, 1, atual['reserva'])['estado_rodada'] == 'executando'
destino = raiz.parent / 'copia'
for acao in ('passo', 'processar', 'resolver', 'cancelar', 'copiar'):
    try:
        if acao == 'copiar':
            salvar(fila, destino)
        else:
            fila.analise(*par, acao, pedido=s['pedido'])
    except WorkerBusy:
        continue
    raise AssertionError(acao)
assert not destino.exists() and fila.analise(*par) == s
"""
    env = {k: str(raiz.parent) for k in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR")}
    if os.name == "nt":
        env["SystemRoot"] = os.environ["SystemRoot"]
    subprocess.run([sys.executable, "-I", "-B", "-S", "-c", programa, str(raiz), estado], check=True,
                   cwd=kit, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=20)


def cruzar(central, raiz, canal, primeira):
    """Muda os executores de ambos os papéis, preservando as regras e as três fontes."""
    from wolf_engine import LocalConnector
    from packages.agents import analise
    from packages.core.execucao import CanalPreparavel
    from packages.memory.copia import restaurar, salvar
    from packages.orchestration.fila import Fila

    par, escopo = central.PAR, central.ESCOPO
    envios = []

    def registrar(etapa, *args, **kw):
        inicio = monotonic()
        try:
            resultado = canal(etapa, *args, **kw)
        except Exception as erro:
            fase = kw["antes_de_enviar"].fase
            assert fase in ("ambiente", "inicio", "sessao", "reserva")
            print("Falha ACP", fase, type(erro).__name__, round(monotonic() - inicio, 2), "s", flush=True)
            raise
        envios.append(etapa)
        print("Parecer ACP recebido", len(envios), round(monotonic() - inicio, 2), "s", flush=True)
        return resultado

    assert isinstance(canal, CanalPreparavel)
    rastreado = CanalPreparavel(registrar)
    fila = Fila(raiz, *escopo, hermes=rastreado)
    perfis = {"integridade": dict(primeira["perfis"]["integridade"], provedor="hermes"),
              "variacao": dict(primeira["perfis"]["variacao"], provedor="acp")}
    fontes = fila.listar()
    with patch.object(LocalConnector, "call", side_effect=AssertionError) as fonte:
        fila.configurar_time("dupla", perfis, 3, versao=1)
        s = fila.analise(*par, "reiniciar", pedido=primeira["pedido"], equipe="dupla", versao=2, base="base")
        s = fila.analise(*par, "passo", pedido=s["pedido"])
        assert envios == ["integridade"] and s["estado"] == "pronta" and s["saldo"] == 2
        assert len(s["consultas"]) == 1 and s["consultas"][0]["estado"] == "pendente"
        # A resposta cabe ao processo ACP local. Retomar sem canal Hermes.
        fila = Fila(raiz, *escopo)
        s = fila.analise(*par, "processar", pedido=s["pedido"])
        assert s["estado"] == "revisao" and s["saldo"] == 1
        assert s["consultas"] == primeira["consultas"] and s["consultas"][0]["estado"] == "respondida"
        assert [t["executor"] for t in s["tentativas"]] == ["hermes-acp", "wolf-acp"]
        recibos = {t["recibo"] for r in (primeira, s) for t in r["tentativas"]}
        assert len(recibos) == 4 and None not in recibos
        with patch.object(analise.Revisao, "_parecer", side_effect=AssertionError) as inferir:
            r = fila.comparar_rodadas(*par, 1, 2, pedido_referencia=primeira["pedido"], pedido_candidata=s["pedido"])
            assert r["mesma_base"] and r["resumo"]["divergentes"] == 0 and r["resumo"]["comuns"] == 5
            assert r["referencia"]["provedores"] == {"integridade": "local", "variacao": "hermes"}
            assert r["candidata"]["provedores"] == {"integridade": "hermes", "variacao": "acp"}
            assert all(l["candidata"]["prioridade_humana"] is None for l in r["linhas"])
            cobertura = fila.cobertura(*par, 2, pedido=s["pedido"])
            assert cobertura["rodadas"] == [1, 2]
            assert cobertura["resumo"]["automaticas"] == 5
            assert cobertura["resumo"]["manuais"] == cobertura["resumo"]["anteriores"] == 0
            for linha in cobertura["linhas"]:
                historico = linha["historico"]
                if linha["situacao"] == "automatica":
                    assert [e["versao"] for e in historico] == [1, 2]
                    assert historico[1]["prioridade_humana"] is None
                    assert not linha["incluivel"]
                else:
                    assert not historico and linha["incluivel"]
            copia, nova = raiz.parent / "salva", raiz.parent / "reaberta"
            salvar(fila, copia)
            restaurar(copia, nova, *escopo)
            outra = Fila(nova, *escopo)
            assert not outra.hermes_disponivel and outra.comparar_rodadas(*par, 1, 2) == r
            assert outra.cobertura(*par, 2, pedido=s["pedido"]) == cobertura
            assert outra.analise(*par, rodada=1) == primeira and outra.analise(*par) == s
            assert outra.listar() == fontes
            inferir.assert_not_called()
        fonte.assert_not_called()
    print("OK. Hermes nos dois papeis em rodadas distintas, consulta retomada em ACP local, "
          "4 recibos, 5 achados comuns e copia restaurada sem canal.", cobertura["resumo"], flush=True)

    # Terceira revisão. O primeiro parecer vem do servidor do Hermes. Depois
    # a cópia é restaurada sem canal, com uma resposta entre agentes pendente.
    with patch.object(LocalConnector, "call", side_effect=AssertionError) as fonte:
        fila = Fila(raiz, *escopo, hermes=rastreado)
        s = fila.analise(*par)
        if s["expirou"]:
            s = fila.analise(*par, "renovar", pedido=s["pedido"])
        fim = fila.analise(*par, "aprovar", pedido=s["pedido"])
        perfis["variacao"].update(provedor="hermes", alternativa="local")
        fila.configurar_time("dupla", perfis, 2, versao=2)
        s = fila.analise(*par, "reiniciar", pedido=fim["pedido"], equipe="dupla", versao=3, base="base")
        parcial = fila.analise(*par, "passo", pedido=s["pedido"])
        assert envios == ["integridade", "integridade"]
        assert parcial["tentativas"][0]["executor"] == "hermes-acp" and parcial["saldo"] == 1
        assert parcial["consultas"][0]["estado"] == "pendente"
        copia, nova = raiz.parent / "parcial", raiz.parent / "offline"
        salvar(fila, copia)
        restaurar(copia, nova, *escopo)
        outra = Fila(nova, *escopo)
        try:
            outra.analise(*par, "processar", pedido=parcial["pedido"])
        except PermissionError:
            pass
        else:
            raise AssertionError("Despacho sem o canal autorizado.")
        assert outra.analise(*par) == parcial
        troca = outra.analise(*par, "redirecionar", pedido=parcial["pedido"], rodada=3, item="variacao")
        assert troca["saldo"] == 1 and troca["tentativas"] == parcial["tentativas"]
        assert troca["proximo_provedor"] == "local" and troca["consultas"] == parcial["consultas"]
        outra = Fila(nova, *escopo)
        final = outra.analise(*par, "processar", pedido=troca["pedido"])
        assert final["estado"] == "revisao" and final["saldo"] == 0
        assert final["tentativas"][0] == parcial["tentativas"][0]
        assert [t["executor"] for t in final["tentativas"]] == ["hermes-acp", "wolf-local"]
        assert final["consultas"] == primeira["consultas"] and outra.listar() == fontes
        assert outra.comparar_rodadas(*par, 1, 3)["resumo"]["divergentes"] == 0
        assert envios == ["integridade", "integridade"]
        fonte.assert_not_called()
    print("OK. Recibo do Hermes preservado, 1 consulta respondida em rota local, 2 de 2 reservas, "
          "zero releituras e 5 achados comuns.", flush=True)


def verificar(pasta, pacote, arquivo, *, preparado=None):
    if not __debug__:
        raise RuntimeError("Ative as verificações do Python.")
    # Gerar uma referência local e conferir o ZIP byte a byte antes de abrir o conteúdo.
    referencia = pasta / "referencia.zip"
    subprocess.run([sys.executable, "-I", "-B", "-S", Path(__file__).with_name("empacotar_laboratorio.py"),
                    referencia], check=True, capture_output=True, timeout=60)
    if pacote.read_bytes() != referencia.read_bytes():
        raise ValueError("O kit não corresponde aos fontes.")
    print("SHA-256", sha256(referencia.read_bytes()).hexdigest(), flush=True)
    kit = pasta / "kit"
    with ZipFile(referencia) as z:
        z.extractall(kit)
    sys.path.insert(0, str(kit))
    from ensaios.hermes_acp import central
    from apps.desktop.janela import Janela
    from packages.core.execucao import PreparoIndisponivel
    from packages.orchestration.fila import Fila

    for modulo in (central, sys.modules[Janela.__module__], sys.modules[Fila.__module__]):
        assert Path(modulo.__file__).resolve().is_relative_to(kit)
    raiz = pasta / "dados"
    ambiente = nullcontext(preparado) if preparado else central.ambiente(pasta, arquivo)
    with ambiente as runtime, patch("tkinter.Toplevel", Oculta), patch(
            "tkinter.messagebox.askyesno", return_value=True), patch(
            "tkinter.messagebox.showerror", side_effect=AssertionError):
        canal = central.preparar(raiz, central.ponte.criar(runtime), "local", "hermes")
        root = tk.Tk()
        root.withdraw()
        falhas = []
        root.report_callback_exception = lambda tipo, erro, trace: falhas.append(tipo.__name__)
        app = Janela(root, raiz, *central.ESCOPO, hermes=canal)

        def aguardar():
            fim = monotonic() + 100
            root.update()
            while app.ocupada and not falhas and monotonic() < fim:
                root.update()
                sleep(0.02)
            root.update()
            assert not falhas and not app.ocupada, falhas

        def janela():
            tela, = [x for x in root.winfo_children() if isinstance(x, tk.Toplevel)]
            return tela

        def clicar(rotulo, tela=None):
            tela = tela or janela()
            botao, = [x for x in controles(tela) if isinstance(x, tk.Button) and x["text"] == rotulo]
            assert botao["state"] == "normal", rotulo
            botao.invoke()
            aguardar()

        try:
            app.revisoes()
            aguardar()
            clicar("Abrir rodada")
            clicar("Um passo")
            parcial = app.fila.analise(*central.PAR)
            local, = parcial["tentativas"]
            assert local["executor"] == "wolf-local"
            assert parcial["saldo"] == 2 and parcial["alternativa_disponivel"]["para"] == "local"
            classe = central.ponte._Canal
            enviar = classe.flush
            observacoes = []

            # Já recebemos a sessão real do Hermes, mas nenhum item foi transmitido.
            # Interromper o transporte neste ponto força o descarte do contêiner.
            escrever = classe.write
            metodos = []

            def interromper(transporte, linha):
                metodo = json.loads(linha)["method"]
                if metodo == "session/prompt":
                    assert not transporte.enviado and transporte.antes_de_enviar.fase == "sessao"
                    observar(kit, raiz, "preparando")
                    observacoes.append("preparando")
                    raise ConnectionError("Corte local antes da autorização.")
                metodos.append(metodo)
                return escrever(transporte, linha)

            with patch.object(classe, "write", interromper):
                clicar("Processar")
            assert metodos == ["initialize", "session/new"] and observacoes == ["preparando"]
            assert app.fila.analise(*central.PAR) == parcial
            print("OK. Abertura ACP interrompida antes do pedido, zero envios de parecer, "
                  "saldo 2, rota e recibo preservados, cinco recusas.", flush=True)

            def apos_envio(transporte):
                enviar(transporte)
                if transporte.enviado and observacoes == ["preparando"]:
                    observar(kit, raiz)
                    observacoes.append("executando")

            with patch.object(classe, "flush", apos_envio):
                clicar("Processar")
            assert observacoes == ["preparando", "executando"]
            print("OK. Segundo processo após envio ACP, turno ativo e cinco recusas.", flush=True)
            s = app.fila.analise(*central.PAR)
            print("Primeira rodada", s["estado"], "saldo", s["saldo"], "achados", len(s["achados"]),
                  "tentativas", [t["estado"] for t in s["tentativas"]], flush=True)
            assert (s["estado"], s["saldo"], s["leituras"], len(s["achados"])) == ("revisao", 1, 0, 5)
            primeiro, segundo = s["tentativas"]
            assert primeiro == local and segundo["executor"] == "hermes-acp"
            assert segundo["modelo_ia"] == "custom:synthetic" and segundo["triagem"] == "vizinhos:k3"
            assert all(t["estado"] == "confirmada" for t in s["tentativas"])
            recibos = s["tentativas"]
            for rotulo, itens in (("Alta", {"SKU-003", "SKU-005", "SKU-009"}), ("Normal", {"SKU-006", "SKU-007"})):
                abas, = [w for w in controles(janela()) if isinstance(w, ttk.Notebook)]
                aba, = [a for a in abas.tabs() if abas.tab(a, "text") == "Conferência"]
                abas.select(aba)
                tabela, = [w for w in controles(root.nametowidget(aba)) if isinstance(w, ttk.Treeview)]
                ids = [n for n in tabela.get_children() if tabela.set(n, "Item") in itens]
                assert len(ids) == len(itens)
                tabela.focus(ids[0])
                tabela.selection_set(ids)
                root.update()
                clicar(rotulo)
            clicar("Aprovar revisão")
            s = app.fila.analise(*central.PAR)
            assert s["estado"] == "concluida" and s["conferencia"]["divergencias"] == 1
            assert s["tentativas"] == recibos
            clicar("Fechar")
            app.revisoes()
            aguardar()
            origem = janela()
            clicar("Avaliar métodos")
            avaliacao, = [w for w in controles(root) if isinstance(w, tk.Toplevel) and w is not origem]
            campo, = [w for w in controles(avaliacao) if isinstance(w, ttk.Spinbox)]
            assert campo.get() == "2"
            campo.set("3")
            clicar("Recalcular", avaliacao)
            tabela, = [w for w in controles(avaliacao) if isinstance(w, ttk.Treeview)]
            pares = [tabela.item(i, "values")[1:3] for i in tabela.get_children()]
            assert len(pares) == 38 and len(set(pares[2:])) == 36
            clicar("Voltar", avaliacao)
            clicar("Fechar")
        finally:
            app.fechar()
        sem_canal = Fila(raiz, *central.ESCOPO)
        assert not sem_canal.hermes_disponivel and s == sem_canal.analise(*central.PAR)
        print("OK. Janela do ZIP, dois recibos, cinco achados, 36 combinações e reabertura sem canal.")
        try:
            cruzar(central, raiz, canal, s)
        except PreparoIndisponivel as erro:
            atual = sem_canal.analise(*central.PAR)
            assert atual["estado"] == "pronta" and atual["proximo_provedor"] == "hermes"
            assert atual["saldo"] == atual["teto"] and not atual["tentativas"]
            print("Preparo indisponivel", erro.fase, "rodada", atual["rodada"], "saldo", atual["saldo"],
                  "sem reserva", flush=True)
            raise


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("kit", type=Path)
    origem = p.add_mutually_exclusive_group(required=True)
    origem.add_argument("--arquivo", type=Path)
    origem.add_argument("--obter", action="store_true", help="Obter o Hermes e a imagem verificados no laboratório.")
    args = p.parse_args()
    try:
        with TemporaryDirectory(prefix="wolf-laboratorio-") as tmp:
            verificar(Path(tmp), args.kit, args.arquivo)
    except (Exception, KeyboardInterrupt):
        raise SystemExit("Falha no ensaio da janela. Confira o kit, o Docker e os requisitos do laboratório.") from None
