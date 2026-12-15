"""Cliente de demonstração. No ZIP, só abre o exercício local / alpha / batch-01."""

from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory


VERSAO = "2026-07-28"
PREFIXO = "io.modelcontextprotocol/"
ESTADOS = {"pausada": "Pausada", "espera": "Em espera", "pronta": "Pronta para continuar",
           "aprovacao": "Aguarda aprovação", "concluida": "Concluída", "revisao": "Em revisão",
           "coletada": "Coleta terminada", "conferida": "Conferida"}
ITENS = {f"i{n:02}": v for n, v in enumerate((4, 0, 5, 2, 1, None, 7, 0, 6, 9), 1)}


def mensagem(numero, nome, **argumentos):
    meta = {PREFIXO + "protocolVersion": VERSAO, PREFIXO + "clientCapabilities": {}}
    pedido = dict(jsonrpc="2.0", id=numero, method="tools/call",
                  params=dict(_meta=meta, name=nome, arguments=argumentos))
    return json.dumps(pedido, allow_nan=False).encode("ascii") + b"\n"


def conferir(linha, numero):
    obj = json.loads(linha)
    resultado = obj["result"]
    if (obj["jsonrpc"] != "2.0" or obj["id"] != numero or resultado["resultType"] != "complete"
            or resultado["_meta"][PREFIXO + "serverInfo"]["name"] != "wolf"
            or type(resultado["isError"]) is not bool):
        raise ValueError
    return resultado["isError"], resultado["structuredContent"]


def consultar(programa, pasta, ambiente):
    comando = [sys.executable, "-I", "-B", "-S", str(programa), "--pasta", str(pasta),
               "--organizacao", "local", "--projeto", "alpha"]

    def enviar(*args, dados=b""):
        return subprocess.run([*comando, *args], input=dados, env=ambiente, cwd=ambiente["TEMP"],
                              capture_output=True, timeout=45, check=True).stdout

    pedido = json.loads(enviar("ver", "batch-01"))["pedido"]
    if not re.fullmatch("[0-9a-f]{64}", pedido):
        raise ValueError
    pedidos = mensagem(1, "wolf_mission_status")
    for n, item in enumerate(ITENS, 2):
        pedidos += mensagem(n, "wolf_confirmed_item", item=item)
    linhas = enviar("mcp", "batch-01", "--pedido", pedido, dados=pedidos).splitlines()
    if len(linhas) != 11:
        raise ValueError
    erro, s = conferir(linhas[0], 1)
    if erro or s["total"] != 10 or s["estado"] not in ESTADOS:
        raise ValueError
    contagens = {"known": 0, "missing": 0, "failed": 0}
    exibicao = []
    for n, (item, valor) in enumerate(ITENS.items(), 2):
        falha, d = conferir(linhas[n - 1], n)
        if falha:
            if d != {"erro": "indisponivel"}:
                raise ValueError
            continue
        qualidade = d["quality"]
        if d["item"] != item:
            raise ValueError
        if qualidade == "failed" and d["value"] is None:
            texto = "falha de consulta"
        elif qualidade == "missing" and valor is None and d["value"] is None:
            texto = "sem dado"
        elif qualidade == "known" and type(d["value"]) is int and d["value"] == valor:
            texto = str(valor)
        else:
            raise ValueError
        contagens[qualidade] += 1
        exibicao.append(f"  {item}    {texto}")
    if (len(exibicao) != s["confirmados"] or any(s[k] != v for k, v in contagens.items())
            or type(s["leituras"]) is not int or not 0 <= s["leituras"] <= 30):
        raise ValueError
    print("WOLF    /    Consulta por MCP    /    local    /    alpha    /    batch-01")
    print(f"\n{ESTADOS[s['estado']]}    |    {len(exibicao)} de 10 confirmados    |    {s['leituras']} leituras da fonte")
    print("\nResultados confirmados\n")
    print("\n".join(exibicao))
    if len(exibicao) < 10:
        print("\nOs itens restantes ainda não têm resultado disponível.")
    print("\nPara continuar a missão ou decidir sobre o relatório, use Abrir lote.cmd.")


def main():
    programa = Path(__file__).resolve().with_name("WOLF.pyzw")
    raiz = programa.parent.parent
    pasta = raiz / "lote" / "dados"
    if (not pasta.is_dir() or pasta.resolve() != pasta or programa.is_symlink()
            or sha256(programa.read_bytes()).hexdigest() != "SHA_DO_APLICATIVO"):
        raise ValueError
    with TemporaryDirectory(prefix="wolf-exemplo-") as tmp:
        env = dict.fromkeys(("HOME", "TEMP", "TMP", "TMPDIR", "APPDATA", "USERPROFILE", "LOCALAPPDATA"), tmp)
        if os.name == "nt":
            env["SystemRoot"] = os.environ["SystemRoot"]
        consultar(programa, pasta, env)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, TypeError, KeyError, OSError, subprocess.SubprocessError):
        sys.exit("Consulta indisponível. Confira a pasta, o prazo e a revisão atual do lote.")
