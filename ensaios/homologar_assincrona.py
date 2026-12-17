"""Homologação descartável de uma rodada assíncrona. Nunca usa o catálogo pessoal."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, monotonic_ns, sleep

_RAIZ = Path(__file__).resolve().parents[1]
_CLIENTES = ("claude-code", "codex", "antigravity")
_ANTES = (("plano", "antigravity"), ("parecer", "claude-code"), ("parecer", "codex"),
          ("preparacao", "antigravity"))
_DEPOIS = (("revisao", "antigravity"), ("correcao", "claude-code"), ("final", "antigravity"))
_PEDIDO = (
    "Estoque fictício de livros. Saldo inicial de 12, entrada de 7 e venda de 3. "
    "No plano, atribua à Lia (posição 1) o saldo provisório e ao Caio (posição 2) o movimento "
    "líquido das entradas e vendas. Deixe a devolução para a correção. Na revisão, solicite "
    "obrigatoriamente à Lia (proximo 1) que desconte dois livros devolvidos ao fornecedor. "
    "Na consolidação, termine com a linha Saldo final: N livros, substituindo N pelo número correto. "
    "Seja breve em todas as etapas."
)


def _exigir(ok):
    if not ok:
        raise ValueError


def _emitir(**dados):
    print(json.dumps(dados, sort_keys=True), flush=True)


def _diagnostico():
    from packages.agents import livre
    ok = True
    for cliente in _CLIENTES:
        try:
            modelos = livre._modelos(cliente)
            _exigir(modelos and all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}", m) for m in modelos))
            _emitir(cliente=cliente, modelos=modelos)
        except Exception:
            _emitir(cliente=cliente, acesso="indisponivel")
            ok = False
    return 0 if ok else 1


def _simular(fase):
    if fase in ("parecer", "preparacao"):
        prazo = monotonic() + 60
        marcas = [Path(f"envio-{f}-{p}") for f, p in _ANTES]
        while not all(m.exists() and m.stat().st_size for m in marcas):
            _exigir(monotonic() < prazo)
            sleep(.02)
        sleep(.05)
    respostas = {"plano": "1|Calcule o saldo provisório.\n2|Calcule o movimento líquido.",
                 "parecer": "Cálculo efetuado.", "preparacao": "Verificar entradas e saídas.",
                 "revisao": "Corrigir devolução.", "correcao": "21 livros." if Path("pronto-codex").exists() else "14 livros.",
                 "final": "Saldo final: 21 livros" if Path("pronto-codex").exists() else "Saldo final: 14 livros"}
    return respostas[fase], int(fase == "revisao"), 17, 5


def _auxiliar(real, antes, sincronizar):
    # No auxiliar efetivo do Estúdio. A abertura exclusiva impede despachar a mesma fase duas vezes.
    from packages.agents import livre
    from packages.providers import assinaturas
    original, executar = livre._cliente, assinaturas._executar

    def cliente(nome):
        def responder(prompt, modelo, parar):
            fase = json.loads(prompt.rsplit("\n", 1)[1])["etapa"]
            _exigir((fase, nome) in (_ANTES if antes else _DEPOIS))
            marca = Path(f"envio-{fase}-{nome}")

            def registrar(*args, **kwargs):
                if sincronizar and fase in ("parecer", "preparacao"):
                    # Barreira exclusiva do ensaio, após os diagnósticos e antes de medir a inferência.
                    Path(f"pronto-{nome}").touch(exist_ok=False)
                    prazo = monotonic() + 60
                    while not all(Path(f"pronto-{p}").exists() for p in _CLIENTES):
                        _exigir(not parar.is_set() and monotonic() < prazo)
                        sleep(.025)
                with marca.open("x", encoding="ascii") as f:
                    f.write(str(monotonic_ns()))
                    f.flush()
                    os.fsync(f.fileno())
                return executar(*args, **kwargs) if real else _simular(fase)

            if real:
                assinaturas._executar = registrar
                resultado = original(nome)[1](prompt, modelo, parar)
            else:
                resultado = registrar()
            with marca.open("a", encoding="ascii") as f:
                f.write(" " + str(monotonic_ns()))
            return resultado
        return None, responder

    livre._cliente = cliente


def _conferir(mesa, fases, anterior=None):
    c = mesa.executar(dict(acao="catalogo"))
    uso = c["uso"]
    _exigir(uso["tentativas"] == len(fases) and not uso["pendente"])
    with mesa.livre.catalogo._abrir(False) as db:
        _exigir(db.execute("PRAGMA quick_check").fetchall() == [("ok",)])
        _exigir(not db.execute("PRAGMA foreign_key_check").fetchall())
        linhas = db.execute("""SELECT t.seq, p.provedor, m.resultado, t.entrada, t.saida
            FROM turnos_livres t JOIN provedores_livres p USING(seq) JOIN passos_memoria m USING(seq)
            WHERE t.estado='confirmada' ORDER BY t.seq""").fetchall()
    _exigir(len(linhas) == len(fases))
    resumo = []
    intervalos = []
    for indice, ((etapa, cliente), (seq, nome, blob, entrada, saida)) in enumerate(zip(fases, linhas), 1):
        _exigir(seq == indice and nome == cliente and blob)
        inicio, fim = map(int, Path(f"envio-{etapa}-{cliente}").read_text("ascii").split())
        if etapa in ("parecer", "preparacao"):
            intervalos.append((inicio, fim))
        resumo.append([seq, cliente, sha256(blob).hexdigest(), entrada, saida])
    _exigir(len(list(Path.cwd().glob("envio-*"))) == len(fases))
    if anterior:
        _exigir(json.loads(Path(anterior).read_text("ascii")) == resumo[:4 if anterior == "corte" else len(fases)])
    return resumo, max(x[0] for x in intervalos) < min(x[1] for x in intervalos)


def _provar_entrega(respostas):
    """Importa só a rodada sintética conferida, em um projeto novo e descartável."""
    from secrets import token_urlsafe
    from packages.enterprise.empresa import Empresa

    with TemporaryDirectory() as tmp:
        senha = token_urlsafe(24)
        gestor = Empresa(tmp, "ensaio", "livros", criar=True)
        gestor.fila.proteger("gestor", senha)
        contas = {"gestor": gestor}
        for nome, papel in (("nina", "operador"), ("lia", "operador"), ("caio", "operador"),
                            ("auditor", "auditor"), ("supervisor", "supervisor")):
            gestor.fila.operador("criar", nome, papel, senha)
            conta = Empresa(tmp, "ensaio", "livros")
            conta.fila.entrar(nome, senha)
            contas[nome] = conta
        versao = 0

        def agir(nome, acao, evento, **campos):
            nonlocal versao
            if acao in ("iniciar", "iniciar_consulta", "consolidar", "auditar", "decidir"):
                campos.setdefault("versao", versao)
            pedido = dict(acao=acao, missao="livros", evento=evento, **campos)
            r = contas[nome].executar("equipe", pedido)
            versao = r["versao"]
            return r

        def ler():
            conversa, = contas["nina"].executar("conversas", dict(acao="listar"))["conversas"]
            return conversa["mensagens"]

        agir("gestor", "criar", "plano", aprovador="supervisor", coordenador="nina", auditor="auditor",
             especialistas=["lia", "caio"], objetivo="Conferir o lote sintético", prazo=600, teto=3, rodadas=1,
             canais=[["nina", "lia"], ["lia", "nina"], ["nina", "caio"], ["caio", "nina"]],
             etapas=[dict(id="saldo", responsavel="lia", criterio="Corrigir a devolução", deps=[], risco=False)])
        for i, nome in enumerate(("lia", "caio"), 1):
            agir("nina", "consultar", nome, destino=nome, texto="Conferir o movimento sintético")
            agir(nome, "iniciar_consulta", "inicio-" + nome, consulta=nome)
            entrega = dict(consulta=nome, tentativa=i, texto=respostas[i]["texto"], desfecho="entregue")
            agir(nome, "responder_consulta", "fim-" + nome, **entrega)
            _exigir(agir(nome, "responder_consulta", "fim-" + nome, **entrega)["repetido"])
        agir("lia", "iniciar", "inicio-saldo", etapa="saldo")
        agir("lia", "responder", "corrigir", etapa="saldo", tentativa=3, desfecho="entregue",
             texto=respostas[5]["texto"], divergencia="")
        agir("nina", "consolidar", "final", texto=respostas[6]["texto"])
        agir("auditor", "auditar", "auditoria", favoravel=True, texto="Conferência simulada")
        _exigir(len(ler()) == 2)
        decisao = dict(aprovar=True, texto="Aceite sintético", versao=versao)
        agir("supervisor", "decidir", "aprovacao", **decisao)
        _exigir(agir("supervisor", "decidir", "aprovacao", **decisao)["repetido"])
        entregas = ler()
        _exigir([x["texto"] for x in entregas] == [respostas[i]["texto"] for i in (1, 2, 6)])
        _exigir(len({x["id"] for x in entregas}) == 3)
        contas["nina"].fila.sair()
        contas["nina"] = Empresa(tmp, "ensaio", "livros")
        contas["nina"].fila.entrar("nina", senha)
        _exigir(ler() == entregas)
        for conta in contas.values():
            conta.fila.sair()
        _emitir(fase="entrega_local", pareceres=2, resultados=1, repeticoes=0)


def _processo(modo, real, modelos, sincronizar):
    from estudio import preparar
    from packages.agents import coordenacao, livre
    from packages.orchestration import turno
    if modo == "reabrir":
        def proibido(*args):
            raise AssertionError
        livre._modelos = turno._enviar = proibido
    else:
        if not real:
            livre._modelos = lambda p: [modelos[p]]
        _exigir(turno._INICIO.endswith("principal()"))
        turno._INICIO = (turno._INICIO.removesuffix("principal()")
                         + "from ensaios.homologar_assincrona import _auxiliar; "
                         + f"_auxiliar({real!r}, {modo == 'cortar'!r}, {sincronizar!r}); principal()")
    texto = _PEDIDO.replace("de 12,", "de 19,") if sincronizar else _PEDIDO
    mesa = preparar("dados")
    controle = mesa.livre
    if modo == "cortar":
        c = mesa.executar(dict(acao="equipe_mista", versao=0))
        g, = c["grupos"]
        perfis = {}
        for agente in c["agentes"]:
            provedor = agente["provedor"]
            perfis[agente["id"]] = dict(provedor=provedor, modelo=modelos[provedor],
                                        teto=4 if provedor == "antigravity" else 2, confirmado=True)
        _exigir(tuple(perfis[k]["provedor"] for k in g["membros"]) == _CLIENTES)
        original = coordenacao._Rodada._etapa

        def cortar(rodada, fase, *args):
            if fase == "revisao":
                recibos, simultaneo = _conferir(mesa, _ANTES)
                Path("corte").write_text(json.dumps(recibos), encoding="ascii")
                _emitir(fase="corte", confirmadas=len(recibos), sobreposicao=simultaneo)
                os._exit(77)
            return original(rodada, fase, *args)

        coordenacao._Rodada._etapa = cortar
        controle.executar(dict(acao="coordenar", assincrona=True, canal="grupo", id=g["id"],
                               destino=g["membros"][2], versao=c["versao"], perfis=perfis,
                               autorizo=True, texto=texto,
                               teto=7, maximo=7))
        raise AssertionError

    def historico():
        g, = mesa.executar(dict(acao="catalogo"))["grupos"]
        canal = dict(canal="grupo", id=g["id"])
        h = controle.executar(dict(acao="historico_livre", **canal))
        item, = h["trocas"]
        _exigir(item["assincrona"] and item["pergunta"] == texto)
        return item, dict(acao="retomar_livre", **canal, rodada=item["rodada"], versao=h["versao"], autorizo=True)

    item, pedido = historico()
    if modo == "retomar":
        _exigir(item["estado"] == "pausada" and item["restantes"] == 3)
        _conferir(mesa, _ANTES, "corte")
    else:
        _exigir(item["estado"] == "concluida")
    resposta = controle.executar(pedido)
    _exigir(not resposta["aviso"])
    atual, _ = historico()
    textos = atual["respostas"]
    _exigir(atual["estado"] == "concluida" and textos[:len(item["respostas"])] == item["respostas"])
    fases = _ANTES + (_DEPOIS if len(textos) == 7 else (_DEPOIS[0], _DEPOIS[-1]))
    _exigir(tuple((x["etapa"], x["provedor"]) for x in textos) == fases)
    _exigir([x["recibo"] for x in textos] == list(range(1, len(fases) + 1)))
    recibos, simultaneo = _conferir(mesa, fases, "corte" if modo == "retomar" else "fim")
    if modo == "retomar":
        Path("fim").write_text(json.dumps(recibos), encoding="ascii")
    uso = mesa.executar(dict(acao="catalogo"))["uso"]
    meta = 21 if sincronizar else 14
    saldo = bool(re.search(rf"saldo final\W*{meta}\W+livros\b", textos[-1]["texto"], re.I))
    _emitir(fase=modo, recibos=len(recibos), novos=len(recibos)-4 if modo == "retomar" else 0,
            provedores=uso["provedores"], saldo_correto=saldo, correcao=len(recibos) == 7,
            sobreposicao=simultaneo)
    if modo == "reabrir" and saldo and len(recibos) == 7:
        from unittest.mock import patch
        with patch("subprocess.Popen", side_effect=AssertionError):
            _provar_entrega(textos)
    return saldo and simultaneo and len(recibos) == 7


def _executar(pasta, real, modelos, sincronizar=False):
    from packages.providers import assinaturas
    pasta.mkdir(exist_ok=False, parents=True)
    inicio = ("import sys; sys.path.insert(0, sys.argv[1]); "
              "from ensaios.homologar_assincrona import _processo; "
              f"sys.exit(0 if _processo(sys.argv[2], {real!r}, dict(zip({_CLIENTES!r}, sys.argv[3:])), {sincronizar!r}) else 3)")
    completo = True
    for modo in ("cortar", "retomar", "reabrir"):
        processo = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", inicio, str(_RAIZ),
                                   modo, *modelos], cwd=pasta, env=assinaturas._ambiente(), timeout=1200,
                                  stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if processo.returncode not in ((77,) if modo == "cortar" else (0, 3)):
            _emitir(fase=modo, falha=True, envios=len(list(pasta.glob("envio-*"))))
            return 1
        completo = completo and processo.returncode != 3
    return 0 if completo else 3


def main():
    cli = ArgumentParser(description=__doc__)
    modo = cli.add_mutually_exclusive_group(required=True)
    for nome in ("diagnostico", "simulado", "real", "conferir"):
        modo.add_argument("--" + nome, action="store_true")
    cli.add_argument("--sincronizar", action="store_true", help="Segundo caso sintético, com barreira de início.")
    cli.add_argument("--confirmo-assinaturas", action="store_true",
                     help="Apenas planos individuais, sem cobrança por API ou créditos adicionais.")
    cli.add_argument("--pasta", type=Path, help="Pasta nova, privada e de uso exclusivo.")
    for nome in ("claude", "codex", "antigravity"):
        cli.add_argument("--" + nome)
    args = cli.parse_args()
    sys.path.insert(0, str(_RAIZ))
    if args.conferir:
        _exigir(args.pasta and (args.pasta / "fim").is_file() and (args.pasta / "corte").is_file())
        os.chdir(args.pasta)
        ok = _processo("reabrir", False, {}, args.sincronizar)
        return 0 if ok else 3
    if args.diagnostico:
        return _diagnostico()
    if args.simulado:
        with TemporaryDirectory() as tmp:
            return _executar(Path(tmp) / "ensaio", False, ("sonnet", "gpt-teste", "gemini-4-hydrogen-low"), args.sincronizar)
    modelos = (args.claude, args.codex, args.antigravity)
    if not args.confirmo_assinaturas or not all(modelos) or not args.pasta:
        cli.error("Confirme as condições das assinaturas, a pasta e os três modelos.")
    _exigir(all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}", m) for m in modelos))
    return _executar(args.pasta.resolve(), True, modelos, args.sincronizar)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except FileExistsError:
        sys.exit("Pasta já existente. Confira a rodada original antes de qualquer nova tentativa.")
    except Exception:
        sys.exit("Prova interrompida. Verifique os recibos antes de qualquer novo envio.")
