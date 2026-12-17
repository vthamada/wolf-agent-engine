"""Homologação voluntária do Desktop com três assinaturas e um Ollama real."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic_ns

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
CLIENTES = ("codex", "ollama", "claude-code", "antigravity")
NOMES = ("Coordenação", "Privacidade local", "Custos", "Recuperação")
PEDIDO = (
    "Redija orientações curtas e práticas para quem vai usar modelos locais e assinaturas "
    "no mesmo grupo de agentes. No plano, atribua à posição 2 privacidade com Ollama, à 3 "
    "custos de assinatura versus API e à 4 recuperação de chamadas incertas. Durante a revisão, "
    "solicite uma correção obrigatória à posição 2 (proximo 2) para explicar o risco de o "
    "coordenador remoto receber o parecer local. Consolide com as palavras Ollama, API e "
    "histórico. Seja breve, sem exemplos fictícios e sem inventar garantias de cobrança."
)
GUIA = (
    "Escreva um guia de diagnóstico para conversas interrompidas do WOLF. No plano distribua à "
    "posição 2 a checagem do servidor Ollama, à posição 3 o cuidado com cobrança por API e à "
    "posição 4 a leitura de histórico e recibos. Na revisão solicite obrigatoriamente ao "
    "especialista local (proximo 2) uma correção: diferenciar falha local e limite de assinatura. "
    "Na resposta final inclua as palavras Ollama, API e histórico. Cada especialista deve escrever "
    "no máximo três frases. Não use exemplos fictícios nem afirme ter executado comandos."
)
ETAPAS = (("plano", "codex"), ("parecer", "ollama"), ("parecer", "claude-code"),
          ("parecer", "antigravity"), ("preparacao", "codex"), ("revisao", "codex"),
          ("correcao", "ollama"), ("final", "codex"))


def exigir(ok):
    if not ok:
        raise ValueError("Evidência insuficiente.")


def emitir(**d):
    print(json.dumps(d, ensure_ascii=True), flush=True)


def observar(fase):
    from packages.agents import livre
    original = livre._cliente

    def cliente(provedor):
        modelos, responder = original(provedor)

        def medir(prompt, modelo, cancelar, **opcoes):
            etapa = json.loads(prompt.rsplit("\n", 1)[-1])["etapa"]
            exigir((etapa, provedor) in (ETAPAS[:5] if fase == "cortar" else ETAPAS[5:]))
            arquivo = Path(f"{etapa}-{provedor}.tempo")
            with arquivo.open("x", encoding="ascii") as f:
                f.write(str(monotonic_ns()))
                f.flush()
                os.fsync(f.fileno())
            resultado = responder(prompt, modelo, cancelar, **opcoes)
            with arquivo.open("a", encoding="ascii") as f:
                f.write(" " + str(monotonic_ns()))
            return resultado
        return modelos, medir
    livre._cliente = cliente


def auditar(mesa, n):
    uso = mesa.executar({"acao": "catalogo"})["uso"]
    exigir(uso["tentativas"] == n and not uso["pendente"])
    with mesa.livre.catalogo._abrir(False) as db:
        exigir(db.execute("PRAGMA quick_check").fetchall() == [("ok",)])
        exigir(not db.execute("PRAGMA foreign_key_check").fetchall())
        linhas = db.execute("""SELECT t.seq,p.provedor,t.estado,m.iniciado,m.resultado,t.entrada,t.saida
            FROM turnos_livres t JOIN provedores_livres p USING(seq)
            JOIN passos_memoria m USING(seq) ORDER BY t.seq""").fetchall()
    exigir(len(linhas) == n == len(list(Path.cwd().glob("*.tempo"))))
    tempos, registros = [], []
    for i, (seq, p, estado, inicio, blob, entrada, saida) in enumerate(linhas):
        etapa, provedor = ETAPAS[i]
        exigir(seq == i+1 and p == provedor and estado == "confirmada" and inicio == 1 and blob)
        a, b = map(int, Path(f"{etapa}-{provedor}.tempo").read_text("ascii").split())
        if 1 <= i <= 4:
            tempos.append((a, b))
        registros.append([seq, p, sha256(blob).hexdigest(), entrada, saida, a, b])
    if n > 5:
        exigir(registros[:5] == json.loads(Path("corte").read_text("ascii")))
    emitir(confirmadas=n, uso=uso["provedores"],
           segundos_por_etapa=[round((r[-1]-r[-2])/1e9, 2) for r in registros],
           simultaneas=max(a for a,b in tempos) < min(b for a,b in tempos))
    return registros


def executar(fase, modelos, guia=False):
    pedido_publico = GUIA if guia else PEDIDO
    from estudio import preparar
    from packages.agents import livre, coordenacao
    from packages.orchestration import turno
    if fase == "conferir":
        def proibido(*args, **kwargs):
            raise AssertionError("Consulta inesperada.")
        livre._modelos = turno._enviar = proibido
    else:
        exigir(turno._INICIO.endswith("principal()"))
        turno._INICIO = turno._INICIO.removesuffix("principal()") + (
            f"from ensaios.homologar_misto import observar; observar({fase!r}); principal()")
    mesa = preparar("dados", desktop=True)
    controle = mesa.livre
    if fase == "cortar":
        c = mesa.executar(dict(acao="catalogo"))
        exigir(c["versao"] == 0)
        conexao = controle.executar(dict(acao="conexoes"))["conexoes"]["ollama"]
        exigir(conexao["url"] == "http://127.0.0.1:11434")
        contas = controle.executar(dict(acao="consultar_provedores",
                                       provedores=[p for p in CLIENTES if p != "ollama"]))["contas"]
        exigir(len(contas) == 3)
        perfis = {}
        for p, nome, modelo in zip(CLIENTES, NOMES, modelos, strict=True):
            perfil = dict(id="", nome=nome, icone="shield", cor="teal", modelo="cobertura",
                          instrucoes="Atue em " + nome + ". Responda de forma concisa em português.",
                          ferramentas=[], permissoes=["enviar","receber"], provedor=p, modelo_real=modelo, teto=4)
            if p in contas:
                perfil["conta"] = contas[p]
            c = mesa.executar(dict(acao="agente", versao=c["versao"], dados=perfil))
            k = c["agentes"][-1]["id"]
            perfis[k] = dict(provedor=p, modelo=modelo, confirmado=True, teto=4 if p == "codex" else 2)
            if p in contas:
                perfis[k]["conta"] = contas[p]
            if p == "ollama":
                perfis[k]["revisao"] = conexao["revisao"]
        grupo = dict(id="", nome="Orientações de uso", membros=list(perfis))
        c = mesa.executar(dict(acao="grupo", versao=c["versao"], dados=grupo))
        original = coordenacao._Rodada._etapa

        def cortar(obj, etapa, *args):
            if etapa == "revisao":
                registros = auditar(mesa, 5)
                Path("corte").write_text(json.dumps(registros), encoding="ascii")
                os._exit(77)
            return original(obj, etapa, *args)

        coordenacao._Rodada._etapa = cortar
        controle.executar(dict(acao="coordenar", assincrona=True, canal="grupo", id=c["grupos"][0]["id"],
                                destino=next(iter(perfis)), versao=c["versao"], perfis=perfis,
                                autorizo=True, texto=pedido_publico, teto=8, maximo=8))
        raise ValueError
    c = mesa.executar(dict(acao="catalogo"))
    canal = dict(canal="grupo", id=c["grupos"][0]["id"])
    h = controle.executar(dict(acao="historico_livre", **canal))
    item, = h["trocas"]
    exigir(item["estado"] == ("pausada" if fase == "retomar" else "concluida") and item["pergunta"] == pedido_publico)
    if fase == "retomar":
        exigir(auditar(mesa, 5) == json.loads(Path("corte").read_text("ascii")))
    controle.executar(dict(acao="retomar_livre", **canal, rodada=item["rodada"], versao=h["versao"], autorizo=True))
    final, = controle.executar(dict(acao="historico_livre", **canal))["trocas"]
    exigir(final["estado"] == "concluida" and final["respostas"][:len(item["respostas"])] == item["respostas"])
    registros = auditar(mesa, 8)
    exigir(tuple((r["etapa"], r["provedor"]) for r in final["respostas"]) == ETAPAS)
    if fase == "retomar":
        Path("fim").write_text(json.dumps(registros), encoding="ascii")
    else:
        exigir(registros == json.loads(Path("fim").read_text("ascii")))
    texto = final["respostas"][-1]["texto"].casefold()
    emitir(fase=fase, novas=3 if fase == "retomar" else 0, duplicadas=0,
           termos_presentes=all(t in texto for t in ("ollama", "api", "histórico")))


def main():
    from packages.providers.assinaturas import _ambiente
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("pasta", type=Path)
    cli.add_argument("--confirmo-assinaturas", action="store_true", required=True)
    cli.add_argument("--modelos", nargs=4, required=True)
    cli.add_argument("--guia", action="store_true")
    args = cli.parse_args()
    pasta = args.pasta.resolve()
    pasta.mkdir(exist_ok=False)
    for fase in ("cortar", "retomar", "conferir"):
        emitir(inicio=fase)
        cmd = [sys.executable, "-I", "-B", "-S", "-c",
               "import sys;sys.path.insert(0,sys.argv[1]);from ensaios.homologar_misto import executar;"
               "executar(sys.argv[2],sys.argv[3:7],sys.argv[7]=='1')", str(ROOT), fase, *args.modelos,
               str(int(args.guia))]
        r = subprocess.run(cmd, env=_ambiente(), cwd=pasta, stdin=subprocess.DEVNULL)
        if r.returncode != (77 if fase == "cortar" else 0):
            emitir(incompleta=fase, tentativas=len(list(pasta.glob("*.tempo"))))
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
