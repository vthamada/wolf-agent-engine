"""Compara o avanço normal e a recuperação explícita após um corte antes do commit."""

from argparse import ArgumentParser
from hashlib import sha256
from inspect import getsource
import json
import os
from pathlib import Path, PureWindowsPath
import re
from shutil import copytree
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory


ANTERIOR = "11b41c63410c3f326984c6d3e97a568995a0c63dc1d72964a4d95b70818af42d"
CASOS = {
    "zero": ("nenhuma", "i02", 1),
    "ausente": ("nenhuma", "i06", 1),
    "normal": ("nenhuma", "i05", 1),
    "transitoria": ("transitoria", "i05", 1),
    "permanente": ("permanente", "i05", 3),
}


def cenario(fase, fonte, alvo, numero):
    """Cada processo importa um só pacote e não recebe o gabarito."""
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
    from packages.memory.copia import restaurar, salvar
    from packages.orchestration.fila import Fila

    novo = fase == "recuperar"
    assert VERSAO == ("0.22.0" if novo else "0.18.0")
    assert Path(wolf_engine.__file__).is_relative_to(pacote)
    codigo, escopo = "batch-01", ("local", "alpha")
    raiz, copia = Path("dados"), Path("copia")
    corte = (numero - 1) * 3
    agora = 0 if fase == "cortar" else corte + 1
    leituras, tempos = [], {}
    original = wolf_engine.LocalConnector.call

    def medir(nome, fn, *args):
        inicio = perf_counter_ns()
        r = fn(*args)
        tempos[nome] = round((perf_counter_ns() - inicio) / 1e6, 3)
        return r

    def negar(fn, *args):
        try:
            fn(*args)
        except (PermissionError, ValueError):
            return
        raise AssertionError("Operação indevida aceita")

    def assinatura(*dados):
        return sha256(json.dumps(dados, sort_keys=True).encode()).hexdigest()

    def observar(conector, projeto, ferramenta, item, tentativa, instante):
        assert conector.scope == ("alpha", codigo, "v1")
        assert (projeto, ferramenta, instante) == ("alpha", "read_item", agora)
        leituras.append((item, tentativa, instante))
        return original(conector, projeto, ferramenta, item, tentativa, instante)

    def interromper(ponto, item, n, leitura, prazo):
        if (ponto, item, n) == ("before_commit", alvo, numero):
            assert agora == corte and leituras[-1] == (item, n, agora)
            print(json.dumps(leituras), flush=True)
            os._exit(81)  # Somente o filho descartável. Não executar finalizadores do SQLite.

    def abrir():
        return Fila(raiz, *escopo, relogio=lambda: agora)

    with (patch.object(wolf_engine.LocalConnector, "call", observar),
          patch.object(subprocess, "Popen", side_effect=AssertionError("Subprocesso não previsto"))):
        if fase == "cortar":
            fila = abrir()
            s = fila.nova(codigo, fonte=fonte)
            s = fila.agir(codigo, "autorizar", s["pedido"])
            for agora in range(0, corte + 1, 3):
                s = fila.agir(codigo, "avancar", s["pedido"], corte=interromper)
                assert s["estado"] == "espera" and s["proximo"] == agora + 3
            raise AssertionError("Corte não alcançado")

        fila = abrir()
        s = fila.ver(codigo)
        c = fila.coleta(codigo)
        cota = fila.cota()
        ult = c["tentativas"][-1]
        assert (ult["item"], ult["numero"], ult["inicio"], ult["situacao"]) == (alvo, numero, corte, "incerta")
        assert ult["resultado"] is ult["proximo"] is None and c["incertas"] == 1
        assert c["confirmados"] == len(s["resultados"]) == int(alvo[1:]) - 1
        assert c["leituras"] == c["reservas"] == cota["gasto"] == c["confirmados"] + numero
        assert c["pendentes"] == cota["pendentes"] == 0 and c["pedido"] == s["pedido"]
        assert not leituras
        inicio = assinatura(c["tentativas"], cota, s["resultados"], s["trilha"], s["pedido"])
        # Há versões do SQLite que conservam um journal sem páginas gravadas.
        # O ensaio nunca apaga, renomeia ou altera esses arquivos por conta própria.
        journals = sum(1 for _ in fila.pasta.rglob("*-journal"))
        try:
            info = salvar(fila, copia)
        except ValueError:
            assert not novo and journals and not copia.exists()
            copiada = False
        else:
            outra = Path("restauro")
            assert info["missoes"] == 1 and restaurar(copia, outra, *escopo) == info
            restaurada = Fila(outra, *escopo, relogio=lambda: agora)
            assert restaurada.ver(codigo) == s and restaurada.coleta(codigo) == c and restaurada.cota() == cota
            copiada = True
        assert not leituras

        prazo = corte + 3 if fonte != "nenhuma" else None
        assert cota["bloqueio"] == prazo
        assert ult["cota"] == ("429" if prazo else "ok")
        anteriores = s["resultados"]
        pedido = c["pedido"]
        if novo:
            op = c.get("recuperavel")
            assert op and s.get("leitura_recuperavel")
            recibo = op["comprovante"]
            assert re.fullmatch("[0-9a-f]{64}", recibo)
            assert op == dict(item=alvo, numero=numero, leitura=ult["leitura"], proximo=prazo, comprovante=recibo)
            negar(fila.recuperar_leitura, codigo, pedido, "0" * 64)
            negar(fila.recuperar_leitura, codigo, "0" * 64, recibo)
            assert fila.coleta(codigo) == c
            s = medir("decisao", fila.recuperar_leitura, codigo, pedido, recibo)
            assert s["pedido"] != pedido and s["leituras"] == c["leituras"]
            assert not leituras and fila.cota() == cota
            e = s["trilha"][-1]
            assert (e["acao"], e["autor"], e["time"]) == ("recuperar_leitura", "supervisor", agora)
            assert (e["item"], e["attempt"], e["outcome"], e["retry_at"]) == (alvo, numero, ult["leitura"], prazo)
            assert s["resultados"][:len(anteriores)] == anteriores
            negar(fila.recuperar_leitura, codigo, pedido, recibo)
            negar(fila.recuperar_leitura, codigo, s["pedido"], recibo)
            fila = abrir()
            assert fila.ver(codigo) == s
            depois = fila.coleta(codigo)
            assert not depois.get("recuperavel") and depois["reservas"] == c["reservas"]
            assert depois["incertas"] == 0 and depois["tentativas"][:-1] == c["tentativas"][:-1]
            fim = depois["tentativas"][-1]
            assert fim["proximo"] == prazo and fim["leitura"] == ult["leitura"]
            if fonte == "transitoria":
                assert fim["situacao"] == "limitada" and s["resultados"] == anteriores
            else:
                assert fim["resultado"] == ("failed" if prazo else ult["leitura"])
                assert len(s["resultados"]) == len(anteriores) + 1
            assert not leituras
        else:
            assert not hasattr(fila, "recuperar_leitura")

        if "avancar" in s["acoes"]:
            s = medir("avancar", fila.processar, codigo, s["pedido"])
        if prazo:
            esperado = prazo + int(not novo and fonte == "transitoria")
            assert s["estado"] == "espera" and s["proximo"] == esperado
            assert not leituras
            agora = esperado - 1
            negar(fila.processar, codigo, s["pedido"])
            assert not leituras
            agora = esperado
            s = medir("retomar", fila.processar, codigo, s["pedido"])
        assert s["estado"] == "aprovacao" and s["consolidacoes"] == 1 and s["chamadas"] == 0
        assert s["resultados"][:len(anteriores)] == anteriores and len(s["resultados"]) == 10
        assert s["leituras"] == c["leituras"] + len(leituras) == fila.cota()["gasto"]
        assert s["coleta"] == ("partial" if fonte == "permanente" else "complete")
        total = len(leituras)
        s = fila.agir(codigo, "aprovar", s["pedido"])
        assert s["estado"] == "concluida" and abrir().nova(codigo, fonte=fonte) == s
        final = fila.coleta(codigo)
        assert final["confirmados"] == 10 and final["reservas"] == s["leituras"]
        assert not final.get("recuperavel") and len(leituras) == total
        trilha = [[e["item"], e["attempt"], e["time"]] for e in s["trilha"] if "tool" in e]
        assert trilha == [[t["item"], t["numero"], t["inicio"]] for t in final["tentativas"]]
        return dict(inicio=inicio, trilha=trilha, novas=leituras, resultado=assinatura(s["resultados"]),
                    espera=agora - corte - 1, ms=tempos, python=sys.version.split()[0], sqlite=sqlite3.sqlite_version,
                    journals=journals, copiada=copiada)


def executar(pasta, fase, caso):
    env = dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TMP", "TEMP", "TMPDIR"), str(pasta))
    if os.name == "nt":
        env["SystemRoot"] = os.environ["SystemRoot"]
    fonte = getsource(cenario) + f"\nimport json\nprint(json.dumps(cenario{(fase, *caso)!r}))\n"
    r = subprocess.run([sys.executable, "-I", "-B", "-S", "-"], cwd=pasta, env=env, input=fonte.encode(),
                       capture_output=True, timeout=120)
    if r.returncode != (81 if fase == "cortar" else 0):
        linhas = re.findall(rb'File "<stdin>", line (\d+)', r.stderr)
        linha = int(linhas[-1]) + cenario.__code__.co_firstlineno - 1 if linhas else 0
        raise SystemExit(f"Falha em {fase}, alvo {caso[1]}, linha {linha}.")
    return json.loads(r.stdout)


def conferir(dados, caso, novo, antes, r):
    fonte, alvo, numero = caso
    itens = dados["project_a"]["items"]
    retorno = {"nenhuma": 1, "transitoria": 3 if novo else 4, "permanente": 9}[fonte]
    esperados, chamadas = [], []
    for linha in itens:
        item, valor = linha["id"], linha["value"]
        falhou = item == alvo and fonte == "permanente"
        esperados.append(dict(item=item, quality="failed" if falhou else "missing" if valor is None else "known",
                              value=None if falhou else valor))
        if item <= alvo:
            chamadas.append([item, 1, 0])
        if item == alvo and falhou:
            chamadas.extend([[item, 2, 3], [item, 3, 6]])
        if item == alvo and not falhou and (not novo or fonte == "transitoria"):
            chamadas.append([item, 2, retorno])
        if item > alvo:
            chamadas.append([item, 1, retorno])
    corte = int(alvo[1:]) + numero - 1
    assert r["trilha"] == chamadas == antes + r["novas"]
    assert len(antes) == corte and r["espera"] == chamadas[-1][2] - antes[-1][2] - 1
    assert r["resultado"] == sha256(json.dumps([esperados], sort_keys=True).encode()).hexdigest()
    return dict(leituras=len(chamadas), novas=len(chamadas) - corte, espera=r["espera"],
                alvo=[t for item, _, t in chamadas if item == alvo], python=r["python"], sqlite=r["sqlite"])


def verificar(arquivo, esperado):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import aplicativo, conteudo

    if (PureWindowsPath(arquivo).drive.startswith("\\\\") or arquivo.is_symlink()
            or not arquivo.is_file() or arquivo.stat().st_size > 1024 * 1024):
        raise ValueError("Pacote anterior inválido.")
    anterior, atual = arquivo.read_bytes(), aplicativo()
    soma = sha256(atual).hexdigest()
    if sha256(anterior).hexdigest() != ANTERIOR or esperado and soma != esperado.lower():
        raise ValueError("Pacote divergente.")
    nome = "fixtures/estudo-001.json"
    dados = json.loads(conteudo(nome, (Path(__file__).resolve().parents[1] / nome).read_bytes()))
    saida = {}
    for i in range(3):
        for j, (nome, caso) in enumerate(CASOS.items()):
            with TemporaryDirectory(prefix="wolf-rc-") as tmp:
                raiz = Path(tmp).resolve()
                origem = raiz / "c"
                origem.mkdir()
                (origem / "WOLF.pyzw").write_bytes(anterior)
                antes = executar(origem, "cortar", caso)
                # Processo já encerrado. Cada versão reabre uma réplica física integral do mesmo projeto.
                inicios = set()
                for novo in ((False, True) if (i + j) % 2 == 0 else (True, False)):
                    fase = "recuperar" if novo else "avancar"
                    pasta = raiz / fase[0]
                    pasta.mkdir()
                    (pasta / "WOLF.pyzw").write_bytes(atual if novo else anterior)
                    copytree(origem / "dados", pasta / "dados")
                    r = executar(pasta, fase, caso)
                    inicios.add(r["inicio"])
                    resumo = conferir(dados, caso, novo, antes, r)
                    serie = saida.setdefault(nome, {}).setdefault(fase, dict(resumo=resumo, ms=[], journals=[], copias=0))
                    assert serie["resumo"] == resumo
                    serie["journals"].append(r["journals"])
                    serie["copias"] += int(r["copiada"])
                    serie["ms"].append(round(sum(r["ms"].values()), 3))
                    serie["mediana"] = median(serie["ms"])
                assert len(inicios) == 1
            print(f"Repetição {i + 1}, {nome} conferido.", file=sys.stderr, flush=True)
    print(json.dumps(dict(anterior=ANTERIOR, atual=soma, casos=saida)))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ative as verificações do Python.")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("anterior", type=Path, help="Cópia local conferida de WOLF-0.18.0.pyzw.")
    parser.add_argument("--sha256", help="Exige o SHA-256 da candidata.")
    args = parser.parse_args()
    try:
        verificar(args.anterior, args.sha256)
    except (AssertionError, OSError, ValueError, subprocess.SubprocessError):
        raise SystemExit("Prova incompleta. Confira as versões e o ambiente local.") from None
