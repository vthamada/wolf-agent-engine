"""Laboratório descartável do WOLF com Hermes v1.0.2 e inferência sintética."""

from argparse import ArgumentParser
from contextlib import closing, contextmanager
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import sleep
from urllib.request import ProxyHandler, HTTPRedirectHandler, build_opener
from uuid import uuid4

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ensaios.hermes_001.preparar import SOURCE_SHA
from ensaios.hermes_acp import ponte, prova
from packages.agents.analise import Revisao
from packages.core.execucao import CanalPreparavel
from packages.orchestration.fila import Fila
from packages.agents.times import PROVEDORES


ORIGEM = "https://codeload.github.com/NousResearch/hermes-agent/tar.gz/refs/tags/v1.0.2"
PREPARADOR = "1098528c6a977bab16c6a71e85e4da02bc0bd76e40b037c211377ed8b595da2e"
MAXIMO = 160 * 1024 * 1024
PAR = ("exemplo", "revisao")
ESCOPO = ("sintetico", "alpha")


class _Direto(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def copiar(fonte, destino):
    """Trabalhar só com a cópia conferida, inclusive quando a origem é um arquivo local."""
    soma = sha256()
    with destino.open("xb") as saida:
        while bloco := fonte.read(1024 * 1024):
            if saida.tell() + len(bloco) > MAXIMO:
                raise ValueError("Arquivo excede o limite.")
            soma.update(bloco)
            saida.write(bloco)
    if soma.hexdigest() != SOURCE_SHA:
        raise ValueError("Arquivo diferente da revisão aprovada.")


def _cliente(comando, env, *args, prazo=60, conferir=True):
    return subprocess.run([*comando, *args], env=env, stdin=subprocess.DEVNULL, capture_output=True,
                          timeout=prazo, check=conferir, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _imagem(cliente, obter):
    def verificar():
        r = cliente("image", "inspect", prova.IMAGE, "--format", "{{.Id}}", conferir=False)
        return not r.returncode and r.stdout.strip() == prova.IMAGE.encode("ascii")

    if not verificar():
        if obter:
            print("Obtendo a imagem oficial Python por digest.", flush=True)
            cliente("pull", "python@" + prova.IMAGE, prazo=900)
        if not obter or not verificar():
            raise RuntimeError("A imagem local do laboratório está ausente.")


@contextmanager
def ambiente(pasta, arquivo):
    comando, env = ponte.docker(pasta)

    def cliente(*args, **opcoes):
        return _cliente(comando, env, *args, **opcoes)

    _imagem(cliente, arquivo is None)
    script = pasta / "preparar.py"
    dados = (prova.RAIZ / "ensaios/hermes_001/preparar.py").read_bytes().replace(b"\r\n", b"\n")
    if sha256(dados).hexdigest() != PREPARADOR:
        raise ValueError("Preparador divergente.")
    script.write_bytes(dados)
    pacote = pasta / "hermes.tar.gz"
    if arquivo is None:
        print("Obtendo a distribuição pública do Hermes v1.0.2.", flush=True)
        origem = build_opener(ProxyHandler({}), _Direto()).open(ORIGEM, timeout=120)
    else:
        if not arquivo.is_file() or arquivo.stat().st_size > MAXIMO:
            raise ValueError("Arquivo local inválido.")
        origem = arquivo.open("rb")
    with origem:
        copiar(origem, pacote)
    nome = "wolf-estudo-001-" + uuid4().hex
    volume = cliente("volume", "create", "--label", "wolf.study=001", nome)
    if volume.stdout.strip() != nome.encode("ascii"):
        raise RuntimeError("Volume inesperado.")
    try:
        for fase in ("verificar", "baixar", "instalar"):
            print("Preparação do ambiente — " + fase, flush=True)
            rede = [] if fase == "baixar" else ["--network=none"]
            cid = pasta / (fase + ".cid")
            try:
                cliente(*prova.BASE[1:], "--cidfile", str(cid), "--log-driver=none", *rede,
                        "--memory=1g", "--cpus=2", "--tmpfs", "/tmp:rw,noexec,nosuid,size=512m",
                        *prova.mount(pacote, "/source.tar.gz"), *prova.mount(script, "/prep.py"),
                        "--mount", f"type=volume,source={nome},target=/runtime", prova.IMAGE,
                        "python", "-I", "-B", "/prep.py", fase, "--acp", prazo=900)
            except (subprocess.TimeoutExpired, KeyboardInterrupt):
                ponte._parar(comando, env, cid)
                raise
        yield nome
    finally:
        for i in range(8):
            r = cliente("volume", "rm", nome, conferir=False)
            if not r.returncode:
                break
            if i == 7 or b"volume is in use" not in r.stderr.lower():
                raise RuntimeError("Não foi possível descartar o volume do ensaio.")
            sleep(0.5)


def _restrito(fila, canal):
    # Congelar as únicas duas projeções permitidas antes de abrir a interface.
    with closing(sqlite3.connect(fila.indice)) as db:
        lotes = Revisao(db, *(fila.ver(n) for n in PAR)).linhas
    consultas = {"integridade": [], "variacao": [["r00006", "known", 8, "known", 2]]}
    permitidos = {k: json.dumps([lotes[k], consultas[k]], allow_nan=False) for k in lotes}

    def transportar(etapa, modelo, linhas, fim, *, consulta, antes_de_enviar=None):
        if json.dumps([linhas, consulta], allow_nan=False) != permitidos.get(etapa):
            raise PermissionError("O canal aceita apenas os dados sintéticos do laboratório.")
        if antes_de_enviar is not None:
            return canal(etapa, modelo, linhas, fim, consulta=consulta, antes_de_enviar=antes_de_enviar)
        return canal(etapa, modelo, linhas, fim, consulta=consulta)

    return CanalPreparavel(transportar) if isinstance(canal, CanalPreparavel) else transportar


def preparar(raiz, canal, integridade, variacao):
    if raiz.exists():
        raise FileExistsError("O laboratório exige uma pasta nova.")
    fila = Fila(raiz, *ESCOPO)
    for nome, resumo in prova.CSV.items():
        arquivo = prova.RAIZ / "fixtures" / f"catalogo-{nome}.csv"
        dados = arquivo.read_bytes()
        if sha256(dados).hexdigest() != resumo:
            raise ValueError("Exemplo divergente.")
        entrada = raiz / arquivo.name
        entrada.write_bytes(dados)
        s = fila.nova(nome, arquivo=entrada)
        s = fila.agir(nome, "autorizar", s["pedido"])
        s = fila.processar(nome, s["pedido"])
        if (s["estado"], s["leituras"]) != ("aprovacao", 10):
            raise ValueError("Cenário inicial divergente.")
        fila.agir(nome, "aprovar", s["pedido"])
    restrito = _restrito(fila, canal)
    fila = Fila(raiz, *ESCOPO, hermes=restrito)
    perfis = {
        "integridade": dict(provedor=integridade, modelo="cobertura", alternativa=None, timeout=60,
                            triagem="bayes:padrao"),
        "variacao": dict(provedor=variacao, modelo="robusto", alternativa=None, timeout=60,
                         triagem="vizinhos:k3"),
    }
    for perfil in perfis.values():
        if perfil["provedor"] == "hermes":
            perfil["alternativa"] = "local"
    fila.configurar_time("dupla", perfis, 3)
    fila.analise(*PAR, "criar", equipe="dupla", versao=1, base="base")
    return restrito


def demonstrar(raiz, canal):
    for _ in range(3):
        fila = Fila(raiz, *ESCOPO, hermes=canal)
        s = fila.analise(*PAR)
        s = fila.analise(*PAR, "passo", pedido=s["pedido"])
        if s["estado"] not in ("pronta", "revisao"):
            raise RuntimeError("A rodada não foi concluída.")
    fila = Fila(raiz, *ESCOPO)
    if (s["estado"] != "revisao" or len(s["achados"]) != 5 or s["leituras"] or len(s["consultas"]) != 1
            or len(s["tentativas"]) != 2 or any(t["estado"] != "confirmada" for t in s["tentativas"])):
        raise ValueError("O cenário de verificação divergiu.")
    for acao, itens in (("marcar-alta", ["SKU-003", "SKU-005", "SKU-009"]),
                        ("marcar-normal", ["SKU-006", "SKU-007"])):
        s = fila.analise(*PAR, acao, pedido=s["pedido"], itens=itens)
    s = fila.analise(*PAR, "aprovar", pedido=s["pedido"])
    avaliacao = fila.avaliar_triagem(*PAR, 1, pedido=s["pedido"], limite=3)
    if (s["estado"] != "concluida" or s != fila.analise(*PAR) or len(avaliacao["combinacoes"]) != 36
            or any(c["falhas"] for c in avaliacao["combinacoes"])):
        raise ValueError("Falha na conferência sintética.")
    return dict(estado=s["estado"], executores=[t["executor"] for t in s["tentativas"]],
                modelos=[t["modelo_ia"] for t in s["tentativas"]], saldo=s["saldo"], releituras=s["leituras"],
                achados=len(s["achados"]), consultas=len(s["consultas"]), comparacoes=len(avaliacao["combinacoes"]))


def main(argv=None):
    p = ArgumentParser(description=__doc__, allow_abbrev=False)
    fonte = p.add_mutually_exclusive_group(required=True)
    fonte.add_argument("--archive", "--arquivo", type=Path, help="Arquivo oficial local. As wheels serão baixadas.")
    fonte.add_argument("--obter", action="store_true", help="Baixar Hermes e wheels, e a imagem se necessário.")
    p.add_argument("--janela", action="store_true", help="Abrir a interface sem aprovar a revisão.")
    p.add_argument("--integridade", choices=PROVEDORES, default="local")
    p.add_argument("--variacao", choices=PROVEDORES, default="hermes")
    args = p.parse_args(argv)
    try:
        with TemporaryDirectory(prefix="wolf-lab-") as tmp, ambiente(Path(tmp), args.archive) as runtime:
            raiz = Path(tmp) / "dados"
            canal = preparar(raiz, ponte.criar(runtime), args.integridade, args.variacao)
            if args.janela:
                from apps.desktop.janela import iniciar
                print("Sessão descartável. Feche a janela do WOLF antes de sair do terminal.", flush=True)
                return iniciar(raiz, *ESCOPO, hermes=canal)
            resultado = demonstrar(raiz, canal)
        print(json.dumps(resultado, ensure_ascii=True))
        return 0
    except (Exception, KeyboardInterrupt):
        print("Laboratório interrompido. Confira Docker Linux, imagem, arquivo, conexão e descarte do volume. "
              "Veja o guia do laboratório.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
