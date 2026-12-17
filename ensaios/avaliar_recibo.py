"""Interrompe cada versão durante a coleta de um CSV sintético já importado."""

from argparse import ArgumentParser
from hashlib import sha256
from inspect import getsource
import json
import os
from pathlib import Path, PureWindowsPath
import re
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory


ANTERIOR = "8b91182e838f633299364db1530cb01c66dc90ca5eb76576d397a71d680e2553"


def trabalhador(nova, posicao, csv, ponto):
    """Só o processo de importação vê o arquivo. Nenhum dos filhos recebe o gabarito."""
    from contextlib import closing
    from hashlib import sha256
    import json
    import os
    from pathlib import Path
    import re
    import sqlite3
    import subprocess
    import sys
    from time import perf_counter_ns
    from unittest.mock import patch

    pacote = Path("WOLF.pyzw").resolve()
    sys.path.insert(0, str(pacote))
    import wolf_engine
    from packages.core import VERSAO
    from packages.orchestration import fila

    assert VERSAO == ("0.22.0" if nova else "0.19.0")
    assert Path(fila.__file__).is_relative_to(pacote) and Path(wolf_engine.__file__).is_relative_to(pacote)
    recuperar = nova and ponto == "before_commit"
    alvo = f"i{posicao:05}"
    agora = 0 if csv else 1
    chamadas = {"alpha": [], "controle": []}
    gravados = []
    original = wolf_engine.LocalConnector.call

    def abrir(projeto="alpha"):
        return fila.Fila(Path("dados"), "local", projeto, relogio=lambda: agora)

    def observar(conector, projeto, ferramenta, item, numero, instante):
        assert conector.scope == (projeto, "a", "v1") and ferramenta == "read_item" and instante == agora
        chamadas[projeto].append([item, numero, instante])
        return original(conector, projeto, ferramenta, item, numero, instante)

    def recusar(f, pedido, comprovante):
        try:
            f.recuperar_leitura("a", pedido, comprovante)
        except PermissionError:
            return
        raise AssertionError("Decisão indevida aceita")

    def duracao(inicio):
        return round((perf_counter_ns() - inicio) / 1e6, 3)

    def resumo(resultados):
        return sha256(json.dumps(resultados, sort_keys=True).encode()).hexdigest()

    def tamanho(f):
        banco, = f.pasta.rglob("missao.sqlite")
        with closing(sqlite3.connect(banco.as_uri() + "?mode=ro", uri=True)) as db:
            db.execute("PRAGMA query_only=ON")
            return db.execute("""SELECT length(cast(dados AS blob)),
                                 length(json_extract(dados, '$._recibo_leitura')) FROM fluxo WHERE id=1""").fetchone()

    class CorteControle(Exception):
        pass

    def cortar(fase, item, numero, desfecho, prazo):
        if fase == "after_receipt" and projeto == "alpha":
            gravados.append([item, numero, agora])
        if (fase, item) != (ponto, alvo):
            return
        tempo = duracao(inicio)
        assert numero == 1 and prazo is None and desfecho in ("known", "missing")
        if projeto == "controle":
            raise CorteControle()
        assert chamadas["controle"] == chamadas["alpha"]
        assert gravados == (chamadas["alpha"] if recuperar else chamadas["alpha"][:-1] if nova else [])
        print(json.dumps(dict(antes=chamadas["alpha"], ms=tempo)), flush=True)
        os._exit(81)  # Limite da transação SQLite, sem finalizadores do processo.

    with (patch.object(wolf_engine.LocalConnector, "call", observar),
          patch.object(subprocess, "Popen", side_effect=AssertionError("Subprocesso inesperado"))):
        if csv:
            for projeto in ("controle", "alpha"):
                f = abrir(projeto)
                s = f.nova("a", arquivo=Path(csv))
                s = f.agir("a", "autorizar", s["pedido"])
                inicio = perf_counter_ns()
                try:
                    f.agir("a", "avancar", s["pedido"], corte=cortar)
                except CorteControle:
                    assert projeto == "controle"
                    continue
                raise AssertionError("Corte não atingido")

        assert not any(Path.cwd().rglob("*.csv"))
        f, outro = abrir(), abrir("controle")
        s, c, controle = f.ver("a"), f.coleta("a"), outro.coleta("a")
        pedido = c["pedido"]
        assert pedido == s["pedido"] and pedido != controle["pedido"] and s["fonte"] == "arquivo"
        assert c["reservas"] == c["leituras"] == posicao and c["incertas"] == 1
        assert c["confirmados"] == len(s["resultados"]) == posicao - 1
        assert bool(s.get("leitura_recuperavel")) == recuperar
        t = c["tentativas"][-1]
        assert (t["item"], t["numero"], t["situacao"], t["resultado"]) == (alvo, 1, "incerta", None)
        assert all(r["cota"] is None for r in c["tentativas"])
        prefixo = s["resultados"]
        fluxo, tamanho_recibo = tamanho(f)
        assert tamanho_recibo == (64 if recuperar else None)
        assert not any(chamadas.values())
        decisao = 0
        if recuperar:
            op, op2 = c["recuperavel"], controle["recuperavel"]
            recibo, externo = op["comprovante"], op2["comprovante"]
            assert re.fullmatch("[0-9a-f]{64}", recibo) and recibo != externo
            assert op["origem"] == op2["origem"] == "arquivo"
            assert (op["item"], op["numero"], op["leitura"], op["proximo"]) == (alvo, 1, t["leitura"], None)
            recusar(f, pedido, externo)
            recusar(outro, controle["pedido"], recibo)
            recusar(f, controle["pedido"], recibo)
            assert f.coleta("a") == c and outro.coleta("a") == controle
            inicio = perf_counter_ns()
            s = f.recuperar_leitura("a", pedido, recibo)
            decisao = duracao(inicio)
            assert s["pedido"] != pedido and len(s["resultados"]) == posicao
            assert s["leituras"] == posicao and s["resultados"][:-1] == prefixo
            e = s["trilha"][-1]
            assert (e["acao"], e["autor"], e["item"]) == ("recuperar_leitura", "supervisor", alvo)
            assert (e["attempt"], e["outcome"], e["retry_at"]) == (1, t["leitura"], None)
            recusar(f, pedido, recibo)
            recusar(f, s["pedido"], recibo)
            f = abrir()
            assert f.ver("a") == s and tamanho(f)[1] is None
            d = f.coleta("a")
            assert d["reservas"] == d["confirmados"] == posicao and not d.get("recuperavel")
            assert d["tentativas"][:-1] == c["tentativas"][:-1]
            assert d["tentativas"][-1]["resultado"] == t["leitura"]
        else:
            assert not c.get("recuperavel") and not controle.get("recuperavel")
            recusar(f, pedido, "0" * 64)
            assert f.coleta("a") == c
        assert not any(chamadas.values())
        parcial = resumo(s["resultados"])
        inicio = perf_counter_ns()
        s = f.processar("a", s["pedido"])
        processar = duracao(inicio)
        assert s["estado"] == "aprovacao" and s["consolidacoes"] == 1 and s["chamadas"] == 0
        assert s["resultados"][:len(prefixo)] == prefixo and len(s["resultados"]) == 10
        assert s["leituras"] == posicao + len(chamadas["alpha"])
        s = f.agir("a", "aprovar", s["pedido"])
        assert s["estado"] == "concluida" and abrir().ver("a") == s
        d = f.coleta("a")
        assert d["confirmados"] == 10 and not d.get("recuperavel") and tamanho(f)[1] is None
        assert outro.coleta("a") == controle and not chamadas["controle"]
        trilha = [[e["item"], e["attempt"], e["time"]] for e in s["trilha"] if "tool" in e]
        assert trilha == [[r["item"], r["numero"], r["inicio"]] for r in d["tentativas"]]
        texto = json.dumps(s["trilha"], sort_keys=True, separators=(",", ":"))
        assert not re.search(r'"(?:value|valor|i[0-9]{2})"|\.csv', texto + json.dumps(c))
        if recuperar:
            assert recibo not in texto and externo not in texto
        return dict(prefixo=resumo(prefixo), parcial=parcial, resultado=resumo(s["resultados"]),
                    trilha=trilha, bytes_trilha=len(texto.encode()), bytes_fluxo=fluxo, novas=chamadas["alpha"],
                    decisao=decisao, processar=processar, python=sys.version.split()[0], sqlite=sqlite3.sqlite_version)


def executar(pasta, nova, posicao, ponto, csv=None):
    env = dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TMP", "TEMP", "TMPDIR"), str(pasta))
    if os.name == "nt":
        env["SystemRoot"] = os.environ["SystemRoot"]
    args = nova, posicao, csv, ponto
    fonte = getsource(trabalhador) + f"\nimport json\nprint(json.dumps(trabalhador{args!r}))\n"
    r = subprocess.run([sys.executable, "-I", "-B", "-S", "-"], cwd=pasta, env=env, input=fonte.encode(),
                       capture_output=True, timeout=120)
    if r.returncode != (81 if csv else 0):
        linhas = re.findall(rb'File "<stdin>", line (\d+)', r.stderr)
        linha = int(linhas[-1]) + trabalhador.__code__.co_firstlineno - 1 if linhas else 0
        raise SystemExit(f"Prova incompleta para item {posicao}, linha {linha}.")
    return json.loads(r.stdout)


def entradas():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import conteudo
    nome = "fixtures/estudo-001.json"
    dados = json.loads(conteudo(nome, (Path(__file__).resolve().parents[1] / nome).read_bytes()))
    itens = dados["project_a"]["items"]
    linhas = ["item;valor"]
    esperados = []
    for r in itens:
        item, valor = r["id"], r["value"]
        linhas.append(f"{item};{'' if valor is None else valor}")
        esperados.append(dict(item=item, value=valor, quality="missing" if valor is None else "known"))
    return ("\n".join(linhas) + "\n").encode(), esperados


def medir(pacote, nova, posicao, csv, esperados, *, ponto="before_commit"):
    recuperar = nova and ponto == "before_commit"
    with TemporaryDirectory(prefix="wolf-csv-") as raiz:
        pasta = Path(raiz).resolve()
        (pasta / "WOLF.pyzw").write_bytes(pacote)
        with TemporaryDirectory(dir=pasta) as origem:
            arquivo = Path(origem) / "amostra.csv"
            arquivo.write_bytes(csv)
            corte = executar(pasta, nova, posicao, ponto, str(arquivo.relative_to(pasta)))
            assert arquivo.read_bytes() == csv
        fim = executar(pasta, nova, posicao, ponto)
    chamadas = [[f"i{i:05}", 1, int(i > posicao)] for i in range(1, 11)]
    if not recuperar:
        chamadas.insert(posicao, [f"i{posicao:05}", 2, 1])
    assert corte["antes"] + fim["novas"] == fim["trilha"] == chamadas
    assert len(corte["antes"]) == posicao
    for chave, n in (("prefixo", posicao - 1), ("parcial", posicao - 1 + int(recuperar)), ("resultado", 10)):
        assert fim[chave] == sha256(json.dumps(esperados[:n], sort_keys=True).encode()).hexdigest()
    return dict(antes=corte["ms"], decisao=fim["decisao"], processar=fim["processar"],
                retomada=round(fim["decisao"] + fim["processar"], 3), novas=len(fim["novas"]),
                leituras=len(chamadas), bytes_trilha=fim["bytes_trilha"], bytes_fluxo=fim["bytes_fluxo"],
                python=fim["python"], sqlite=fim["sqlite"])


def avaliar(arquivo, esperado):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import aplicativo
    if (PureWindowsPath(arquivo).drive.startswith("\\\\") or arquivo.is_symlink()
            or not arquivo.is_file() or arquivo.stat().st_size > 1024 * 1024):
        raise ValueError("Pacote anterior inválido.")
    anterior, atual = arquivo.read_bytes(), aplicativo()
    soma = sha256(atual).hexdigest()
    if sha256(anterior).hexdigest() != ANTERIOR or esperado and esperado.lower() != soma:
        raise ValueError("Hash de pacote divergente.")
    csv, esperados = entradas()
    series = {}
    for i in range(3):
        for j, posicao in enumerate((2, 6)):
            for nova in ((False, True) if (i + j) % 2 == 0 else (True, False)):
                dados = medir(atual if nova else anterior, nova, posicao, csv, esperados)
                tempos = {k: dados.pop(k) for k in ("antes", "decisao", "processar", "retomada")}
                chave = f"i{posicao:05}-{'0.22' if nova else '0.19'}"
                serie = series.setdefault(chave, dict(dados=dados, ms=[]))
                assert serie["dados"] == dados
                serie["ms"].append(tempos)
                serie["mediana"] = median(t["retomada"] for t in serie["ms"])
            print(f"Par {i + 1} do item {posicao} conferido.", file=sys.stderr, flush=True)
    # Controle negativo avulso. Uma observação sem validação não basta para recuperar.
    controle = medir(atual, True, 2, csv, esperados, ponto="before_receipt")
    print(json.dumps(dict(anterior=ANTERIOR, atual=soma, csv=sha256(csv).hexdigest(), series=series,
                          antes_do_recibo=controle["leituras"])))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ative as verificações do Python.")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("anterior", type=Path, help="Pacote conferido da 0.19.0.")
    parser.add_argument("--sha256", help="SHA-256 esperado para a 0.22.0.")
    args = parser.parse_args()
    try:
        avaliar(args.anterior, args.sha256)
    except (AssertionError, OSError, ValueError, subprocess.SubprocessError):
        raise SystemExit("Avaliação incompleta. Confira o ambiente, os dados e as versões.") from None
