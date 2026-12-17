"""Cliente de ensaio MCP stdio. Só o empacotador é importado do repositório."""

from argparse import ArgumentParser
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Timer
import time
from traceback import extract_tb


PROTOCOLO = "2026-07-28"
PREFIXO = "io.modelcontextprotocol/"
SERVIDOR = dict(name="wolf", version="0.22.0")
STATUS, ITEM = "wolf_mission_status", "wolf_confirmed_item"
CODIGO = "batch-01"
LIMITE = 16 * 1024
MARCADOR = "texto-sintetico-omitido"


def linha(mensagem):
    return (json.dumps(mensagem, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()


def pedido(numero, metodo, *, versao=PROTOCOLO, **params):
    meta = {PREFIXO + "protocolVersion": versao, PREFIXO + "clientCapabilities": {}}
    return dict(jsonrpc="2.0", id=numero, method=metodo, params=dict(_meta=meta, **params))


def chamar(numero, nome=STATUS, **argumentos):
    return pedido(numero, "tools/call", name=nome, arguments=argumentos)


def resposta(bruto, numero, *, erro=None):
    assert 0 < len(bruto) <= LIMITE and bruto.endswith(b"\n") and bruto.count(b"\n") == 1
    assert MARCADOR.encode() not in bruto and b"Traceback" not in bruto
    r = json.loads(bruto.decode("utf-8"))
    assert r["jsonrpc"] == "2.0" and type(r["id"]) is type(numero) and r["id"] == numero
    if erro is not None:
        assert r.keys() == {"id", "jsonrpc", "error"} and r["error"]["code"] == erro
        assert isinstance(r["error"]["message"], str) and r["error"]["message"]
        return r["error"]
    assert r.keys() == {"id", "jsonrpc", "result"}
    resultado = r["result"]
    assert resultado["resultType"] == "complete"
    assert resultado["_meta"][PREFIXO + "serverInfo"] == SERVIDOR
    return resultado


def conteudo(r, esperado, *, indisponivel=False):
    assert r.get("isError", False) is indisponivel
    assert r["structuredContent"] == esperado
    bloco, = r["content"]
    assert bloco["type"] == "text" and json.loads(bloco["text"]) == esperado


def negado(r):
    conteudo(r, {"erro": "indisponivel"}, indisponivel=True)


def item(r, codigo, qualidade, valor):
    conteudo(r, dict(item=codigo, quality=qualidade, value=valor))
    assert type(r["structuredContent"]["value"]) is type(valor)


def status(r, estado, leituras, conhecidos, ausentes=0, falhas=0, *, total=10, proximo=None):
    esperado = dict(estado=estado, total=total, confirmados=conhecidos+ausentes+falhas, known=conhecidos,
                    missing=ausentes, failed=falhas, reservas=leituras, leituras=leituras,
                    pendentes=0, incertas=0, proximo=proximo, limite=3)
    conteudo(r, esperado)
    assert all(type(r["structuredContent"][k]) is type(v) for k, v in esperado.items())


class Aplicativo:
    """Toda operação com o projeto passa pelo mesmo executável externo, inclusive preparar o caso."""

    def __init__(self, pasta, programa):
        self.pasta = pasta
        (pasta / "WOLF.pyzw").write_bytes(programa)
        env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR") if k in os.environ}
        env.update(dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR"),
                                 str(pasta)))
        self.opcoes = dict(env=env, cwd=pasta, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def comando(self, projeto, *args):
        return [sys.executable, "-I", "-B", "-S", "WOLF.pyzw", "--pasta", "dados", "--projeto", projeto, *args]

    def executar(self, projeto, *args, dados=b""):
        return subprocess.run(self.comando(projeto, *args), input=dados, timeout=30, **self.opcoes)

    def bancos(self):
        raiz = self.pasta / "dados"
        return {p.relative_to(raiz): sha256(p.read_bytes()).digest() for p in raiz.rglob("*.sqlite")}

    def cli(self, projeto, *args):
        r = self.executar(projeto, *args)
        assert r.returncode == 0 and not r.stderr
        return json.loads(r.stdout)

    def criar(self, projeto, fonte, codigo=CODIGO):
        s = self.cli(projeto, "nova", codigo, "--fonte", fonte)
        s = self.cli(projeto, "agir", codigo, "autorizar", "--pedido", s["pedido"])
        return self.processar(projeto, s)

    def processar(self, projeto, s):
        if s["estado"] == "espera":
            espera = s["proximo"] - time.time()
            assert espera <= 4
            time.sleep(max(0, espera + 0.05))
        self.cli(projeto, "processar", s["codigo"], "--pedido", s["pedido"])
        return self.cli(projeto, "ver", s["codigo"])

    @contextmanager
    def servidor(self, projeto, s):
        cmd = self.comando(projeto, "mcp", s["codigo"], "--pedido", s["pedido"])
        with subprocess.Popen(cmd, stdin=subprocess.PIPE, **self.opcoes) as p:
            relogio = Timer(45, p.kill)
            relogio.start()

            def consultar(requisicao, *, erro=None):
                dados = linha(requisicao)
                assert len(dados) <= LIMITE
                p.stdin.write(dados)
                p.stdin.flush()
                bruto = p.stdout.readline(LIMITE + 1)
                assert s["pedido"].encode() not in bruto and str(self.pasta).encode() not in bruto
                return resposta(bruto, requisicao["id"], erro=erro)

            try:
                yield consultar
                p.stdin.close()
                assert p.wait(timeout=8) == 0 and not p.stdout.read() and not p.stderr.read()
            finally:
                relogio.cancel()
                if p.poll() is None:
                    p.kill()
                relogio.join()

    def recusar(self, projeto, *args):
        r = self.executar(projeto, *args, dados=linha(chamar(1)))
        assert r.returncode != 0 and not r.stdout
        assert b"Traceback" not in r.stderr and MARCADOR.encode() not in r.stderr


def protocolo(consultar):
    inicio = pedido("versão-α", "server/discover")
    inicio["params"]["_meta"][PREFIXO + "clientInfo"] = dict(name="cliente-local", version="1")
    desc = consultar(inicio)
    assert desc["supportedVersions"] == [PROTOCOLO] and desc["capabilities"].keys() == {"tools"}
    ferramentas = consultar(pedido(2, "tools/list"))
    for r in (desc, ferramentas):
        assert r["cacheScope"] == "private" and r["ttlMs"] == 0
    assert not ferramentas.get("nextCursor")
    assert ferramentas == consultar(pedido(3, "tools/list"))
    assert len(ferramentas["tools"]) == 2
    for t in ferramentas["tools"]:
        assert t["annotations"]["readOnlyHint"] is True and t["annotations"]["openWorldHint"] is False
        assert t["annotations"]["destructiveHint"] is False
    esquemas = {t["name"]: t["inputSchema"] for t in ferramentas["tools"]}
    assert esquemas.keys() == {STATUS, ITEM}
    for nome, esquema in esquemas.items():
        assert esquema["type"] == "object" and esquema["additionalProperties"] is False
        assert set(esquema.get("required", [])) == set(esquema.get("properties", {})) == (
            {"item"} if nome == ITEM else set())
    assert esquemas[ITEM]["properties"]["item"]["type"] == "string"
    e = consultar(pedido(4, "tools/list", versao="2025-11-25"), erro=-32022)
    assert e["data"] == dict(supported=[PROTOCOLO], requested="2025-11-25")
    sem_meta = pedido(5, "tools/list")
    sem_meta["params"].clear()
    consultar(sem_meta, erro=-32602)
    for campo in ("clientCapabilities", "protocolVersion"):
        incompleto = pedido(campo, "tools/list")
        del incompleto["params"]["_meta"][PREFIXO + campo]
        consultar(incompleto, erro=-32602)
    consultar(pedido(6, "resources/list"), erro=-32601)
    consultar(chamar(7, "wolf_write_item", item=MARCADOR), erro=-32602)
    conteudo(consultar(chamar(8, projeto="beta")), {"erro": "argumentos"}, indisponivel=True)
    conteudo(consultar(chamar(9, ITEM, item="i01", projeto="beta")), {"erro": "argumentos"}, indisponivel=True)
    conteudo(consultar(chamar(10, ITEM, item="i01", pedido=MARCADOR)), {"erro": "argumentos"}, indisponivel=True)
    conteudo(consultar(chamar("vazio", ITEM)), {"erro": "argumentos"}, indisponivel=True)
    consultar(pedido(11, "tools/call", name=ITEM, arguments=[]), erro=-32602)
    consultar(pedido(12, "tools/list", cursor=MARCADOR), erro=-32602)
    conteudo(consultar(chamar(13, ITEM, item="i01", codigo=MARCADOR)), {"erro": "argumentos"}, indisponivel=True)
    for i, invalido in enumerate(("i00", "i11", "i01\n", True, None, MARCADOR)):
        r = consultar(chamar(f"fora-{i}", ITEM, item=invalido))
        conteudo(r, {"erro": "argumentos"}, indisponivel=True)


def cenarios(app):
    a = app.criar("alpha", "transitoria")
    assert a["estado"] == "espera" and a["leituras"] == 5 and len(a["resultados"]) == 4
    antes = app.bancos()
    with app.servidor("alpha", a) as rpc:
        protocolo(rpc)
        status(rpc(chamar(14)), "espera", 5, 4, proximo=a["proximo"])
        item(rpc(chamar(15, ITEM, item="i02")), "i02", "known", 0)
        negado(rpc(chamar(16, ITEM, item="i05")))
        negado(rpc(chamar(17, ITEM, item="i06")))
        assert antes and app.bancos() == antes
        final = app.processar("alpha", a)
        assert final["pedido"] != a["pedido"]
        depois = app.bancos()
        negado(rpc(chamar(18)))
        negado(rpc(chamar(19, ITEM, item="i01")))
    assert app.bancos() == depois
    print("OK | negociacao por pedido | 429 | quatro confirmados | mudanca de pedido", flush=True)

    b = app.criar("beta", "nenhuma")
    antes = app.bancos()
    assert b["pedido"] != final["pedido"]
    with app.servidor("beta", b) as rpc:
        item(rpc(chamar(1, ITEM, item="i01")), "i01", "known", 81)
        status(rpc(pedido(2, "tools/call", name=STATUS)), "aprovacao", 1, 1, total=1)
        negado(rpc(chamar(3, ITEM, item="i02")))
    with app.servidor("alpha", final) as rpc:
        status(rpc(chamar(1)), "aprovacao", 11, 9, 1)
        for n, valor in enumerate((4, 0, 5, 2, 1, None, 7, 0, 6, 9), 1):
            codigo = f"i{n:02}"
            item(rpc(chamar(n+1, ITEM, item=codigo)), codigo, "missing" if valor is None else "known", valor)
    app.recusar("beta", "mcp", CODIGO, "--pedido", final["pedido"])
    app.recusar("alpha", "mcp", CODIGO, "--pedido", a["pedido"])
    app.recusar("alpha", "--usuario", MARCADOR, "mcp", CODIGO, "--pedido", final["pedido"])
    app.recusar("alpha", "mcp", CODIGO)
    app.recusar("alpha", "mcp", CODIGO, "--pedido", final["pedido"], "--pedido", final["pedido"])
    projetos = sorted((app.pasta / "dados").iterdir())
    app.recusar("inexistente", "mcp", CODIGO, "--pedido", final["pedido"])
    assert sorted((app.pasta / "dados").iterdir()) == projetos
    assert app.bancos() == antes
    (app.pasta / "sintetico.csv").write_text("item;valor\ni01;42\n", encoding="utf8")
    csv = app.cli("alpha", "importar", "arquivo", "sintetico.csv")
    csv = app.cli("alpha", "agir", "arquivo", "autorizar", "--pedido", csv["pedido"])
    csv = app.processar("alpha", csv)
    assert csv["resultados"] == [dict(item="i01", quality="known", value=42)]
    antes = app.bancos()
    app.recusar("alpha", "mcp", "arquivo", "--pedido", csv["pedido"])
    assert app.bancos() == antes
    print("OK | alpha e beta | 11 e 1 leituras | zero e ausencia | escopo e CSV", flush=True)

    falha = app.criar("alpha", "permanente", "parcial")
    app.recusar("alpha", "mcp", "parcial", "--pedido", final["pedido"])
    for n in (5, 6, 7):
        assert falha["estado"] == "espera" and falha["leituras"] == n
        if n == 7:
            # O terceiro 429 encerra i05, mas a cota da fonte ainda impede i06.
            with app.servidor("alpha", falha) as rpc:
                status(rpc(chamar(1)), "espera", 7, 4, falhas=1, proximo=falha["proximo"])
                item(rpc(chamar(2, ITEM, item="i05")), "i05", "failed", None)
                negado(rpc(chamar(3, ITEM, item="i06")))
        falha = app.processar("alpha", falha)
    antes = app.bancos()
    with app.servidor("alpha", falha) as rpc:
        status(rpc(chamar(1)), "aprovacao", 12, 8, 1, 1)
        item(rpc(chamar(2, ITEM, item="i05")), "i05", "failed", None)
        item(rpc(chamar(3, ITEM, item="i06")), "i06", "missing", None)
    print("OK | falha persistente | 12 leituras | 8 known, 1 missing, 1 failed", flush=True)
    limites(app, final)
    assert app.bancos() == antes
    for projeto, s in (("alpha", final), ("beta", b), ("alpha", falha)):
        fim = app.cli(projeto, "ver", s["codigo"])
        for campo in ("pedido", "resultados", "leituras", "trilha", "estado"):
            assert fim[campo] == s[campo]


def limites(app, s):
    def trocar(dados):
        return app.executar("alpha", "mcp", s["codigo"], "--pedido", s["pedido"], dados=dados)

    # Um ID com acento distingue limites em bytes de limites em caracteres.
    req = linha(pedido("açúcar", "server/discover"))
    exata = b" " * (LIMITE - len(req)) + req
    assert len(exata) == LIMITE and len(exata.decode()) < LIMITE
    aviso = linha(dict(jsonrpc="2.0", method="notifications/teste", params={}))
    r = trocar(aviso + exata)
    assert r.returncode == 0 and not r.stderr
    resposta(r.stdout, "açúcar")

    for ruim in (b" " + exata, req[:-1]):
        r = trocar(ruim)
        assert not r.returncode and not r.stderr
        resposta(r.stdout, None, erro=-32700)
    # JSON ilegível em uma linha delimitada não deve contaminar a seguinte.
    r = trocar(b"\xff\n" + linha(pedido(None, "tools/list")) + req)
    invalida, sem_id, ok = r.stdout.splitlines(keepends=True)
    resposta(invalida, None, erro=-32700)
    resposta(sem_id, None, erro=-32600)
    resposta(ok, "açúcar")
    assert not r.returncode and not r.stderr
    requisicoes = b"".join(linha(pedido(i, "server/discover")) for i in range(1, 130))
    r = trocar(requisicoes)
    linhas = r.stdout.splitlines(keepends=True)
    assert len(linhas) == 128 and not r.returncode and not r.stderr
    for i, bruto in enumerate(linhas, start=1):
        resposta(bruto, i)
    print("OK | notificacao sem resposta | 16 KiB | limite de 128 mensagens", flush=True)


def verificar(esperado):
    if not __debug__ or sys.version_info[:2] != (3, 12):
        raise RuntimeError("Use Python 3.12 sem otimizações.")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import aplicativo

    programa = aplicativo()
    soma = sha256(programa).hexdigest()
    if esperado and esperado != soma:
        raise ValueError("O pacote diverge do aplicativo esperado.")
    with TemporaryDirectory(prefix="wolf-mcp-") as destino:
        cenarios(Aplicativo(Path(destino), programa))
    print(f"OK | MCP {PROTOCOLO} | WOLF.pyzw SHA-256 {soma}")


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--sha256", help="Exigir este SHA-256 do aplicativo construído.")
    try:
        verificar(p.parse_args().sha256)
    except Exception as erro:
        linhas = [str(f.lineno) for f in extract_tb(erro.__traceback__) if Path(f.filename).name == Path(__file__).name]
        p.exit(1, f"Falha na prova MCP ({type(erro).__name__}, linhas {', '.join(linhas)}).\n")
