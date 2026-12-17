"""Gera uma fila sintética portátil e compara três formas de retomá-la no programa do ZIP."""

from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path, PureWindowsPath
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, time
from unittest.mock import patch
from zipfile import ZipFile


ATALHO = "Abrir lote.cmd"
INICIAR = r"""@echo off
setlocal DisableDelayedExpansion
python -I -B -S "%~dp0WOLF.pyzw" --janela --pasta "%~dp0dados" --organizacao local --projeto alpha
if errorlevel 1 pause
"""

GUIA = """WOLF · Retomada de uma seleção de missões

Extraia o ZIP inteiro em uma pasta nova e abra Abrir lote.cmd no Windows
com Python 3.12 e Tk. O projeto local / alpha usa dados fictícios e
guarda o progresso em claro nessa pasta. Dispensa contas e conexão.

1. Em Coleta, confira batch-01 com quatro resultados e catalogo com dois.
   O roteiro já autorizou essas duas leituras e simulou uma pausa em cada
   missão. A missão pendente está sem autorização.
2. Abra Processar seleção e escolha batch-01 e catalogo com Ctrl + clique.
   Em Espera total em segundos, digite 15. Clique em Iniciar seleção,
   confira o projeto e as missões e confirme. Mantenha a janela aberta.
3. O item i05 de batch-01 recebe HTTP 429. A missão catalogo pode seguir
   porque lê uma cópia local dos mesmos dados, independente dessa cota.
4. Os dois relatórios devem aguardar sua aprovação. Clique em Fechar.
   Em Coleta, confira 11 leituras em batch-01 e dez em catalogo. São dez
   resultados, dois zeros e uma ausência. Só i05 de batch-01 foi repetido.
   A missão pendente continua sem leitura.

Para comparar, extraia outra cópia do ZIP. Use a mesma seleção, desta vez
com espera zero. Se batch-01 ficar em espera, clique em Atualizar lista
quando o prazo vencer e execute só batch-01. Se o processamento do
catálogo ocupar todo o intervalo, a fila poderá retomar sem outro comando.

O prazo das missões é de 365 dias desde a geração. Se a aprovação vencer,
use Renovar e confira o relatório antes de decidir. Para repetir o exercício,
extraia o ZIP original em outra pasta.
"""


def _preparar():
    from packages.missions.cenarios import carregar
    from packages.orchestration.fila import Fila

    instante = int(time()) - 30
    fila = Fila("dados", "local", "alpha", relogio=lambda: instante)
    duracao = 365 * 86400
    with TemporaryDirectory() as tmp:
        arquivo = Path(tmp) / "catalogo.csv"
        linhas = [f"{i};{v if v is not None else ''}" for i, v in carregar("alpha", "nenhuma").items]
        arquivo.write_text("item;valor\n" + "\n".join(linhas) + "\n", encoding="utf8")
        for codigo, prioridade, alvo, fonte in (("batch-01", 1, 4, None), ("catalogo", 2, 2, arquivo)):
            s = fila.nova(codigo, prioridade=prioridade, duracao=duracao, arquivo=fonte)
            s = fila.agir(codigo, "autorizar", s["pedido"])
            progresso = []
            s = fila.processar(codigo, s["pedido"], pausa=lambda: len(progresso) == alvo,
                               progresso=lambda n, total: progresso.append(n))
            assert s["estado"] == "pausada" and s["leituras"] == alvo
            assert fila.agir(codigo, "retomar", s["pedido"])["estado"] == "pronta"
    assert fila.nova("pendente", prioridade=3, duracao=duracao)["estado"] == "autorizacao"


def _comparar(modo):
    from wolf_engine import LocalConnector
    from packages.orchestration.fila import Fila

    # Nos três controles, congelar o relógio durante o trabalho da fila.
    # A quarta execução usa o relógio do aplicativo sem nenhuma intervenção.
    instante = int(time())
    inicio = None

    def relogio():
        return instante if inicio is None else instante + int(monotonic() - inicio)

    def abrir():
        if modo == "tempo-real":
            return Fila("dados", "local", "alpha")
        return Fila("dados", "local", "alpha", relogio=relogio)

    fila = abrir()
    originais = {m["codigo"]: fila.ver(m["codigo"]) for m in fila.planejar_lote()}
    assert list(originais) == ["batch-01", "catalogo", "pendente"]
    assert [s["leituras"] for s in originais.values()] == [4, 2, 0]
    pedidos = {m["codigo"]: m["pedido"] for m in fila.planejar_lote() if m["elegivel"]}
    assert list(pedidos) == ["batch-01", "catalogo"]
    comandos = []
    chamadas = []
    consultar = LocalConnector.call

    def registrar(conector, projeto, ferramenta, item, tentativa, agora):
        assert projeto == "alpha" and ferramenta == "read_item"
        chamadas.append((conector.scope[1], item, tentativa, agora))
        return consultar(conector, projeto, ferramenta, item, tentativa, agora)

    def observar(e):
        nonlocal inicio
        if e["fase"] == "espera" and inicio is None and modo == "com-espera":
            inicio = monotonic()

    def individual(codigo, pedido):
        comandos.append(codigo)
        return abrir().processar(codigo, pedido)

    def selecao(entradas, espera=0):
        comandos.append("selecao")
        return abrir().executar_lote(entradas, espera=espera, informar=observar)

    with patch.object(LocalConnector, "call", registrar):
        # Prova negativa independente da comparação de comandos válidos.
        try:
            fila.executar_lote({**pedidos, "pendente": originais["pendente"]["pedido"]})
        except PermissionError:
            pass
        else:
            raise AssertionError("O processamento misto deveria ter sido recusado.")
        assert not chamadas
        assert all(m["pedido"] == originais[m["codigo"]]["pedido"] for m in fila.planejar_lote())
        espera_ms = 0
        if modo == "individual":
            individual("batch-01", pedidos["batch-01"])
            individual("catalogo", pedidos["catalogo"])
        elif modo == "sem-espera":
            fim = selecao(pedidos)
            assert fim["motivo"] == "limite" and fim["espera_ms"] == 0
        else:
            fim = selecao(pedidos, 15)
            espera_ms = fim["espera_ms"]
            assert fim["motivo"] == "concluida"
            if modo == "com-espera":
                assert inicio is not None and espera_ms > 0

        if modo in ("individual", "sem-espera"):
            s = abrir().ver("batch-01")
            assert s["estado"] == "espera" and s["proximo"] == instante + 3 and s["leituras"] == 5
            assert abrir().ver("catalogo")["estado"] == "aprovacao"
            instante = s["proximo"]
            if modo == "individual":
                individual("batch-01", s["pedido"])
            else:
                assert selecao({"batch-01": s["pedido"]})["motivo"] == "concluida"

        fila = abrir()
        assert not any(m["elegivel"] for m in fila.planejar_lote())
        livre = fila.ver("pendente")
        assert livre == dict(originais["pendente"], relogio=livre["relogio"])
        a, b = (fila.ver(k) for k in pedidos)
        for s in (a, b):
            anterior = originais[s["codigo"]]
            assert s["estado"] == "aprovacao" and s["consolidacoes"] == 1 and s["chamadas"] == 0
            assert s["trilha"][:len(anterior["trilha"])] == anterior["trilha"]
            assert all(e.get("acao", "avancar") == "avancar" for e in s["trilha"][len(anterior["trilha"]):])
            assert s["resultados"][:anterior["leituras"]] == anterior["resultados"]
        assert (a["leituras"], b["leituras"]) == (11, 10)
        assert a["resultados"] == b["resultados"] and len(a["resultados"]) == 10
        assert len({r["item"] for r in a["resultados"]}) == 10
        assert sum(r["quality"] == "known" for r in a["resultados"]) == 9
        assert sum(r["quality"] == "known" and r["value"] == 0 for r in a["resultados"]) == 2
        assert [r["item"] for r in a["resultados"] if r["quality"] == "missing"] == ["i06"]
        tentativas = fila.coleta("batch-01")["tentativas"]
        assert [(t["numero"], t["leitura"]) for t in tentativas if t["item"] == "i05"] == [
            (1, "rate_limited"), (2, "known")]
        assert len(chamadas) == 15
        assert [r[:3] for r in chamadas] == [
            ("batch-01", "i05", 1),
            *(("catalogo", f"i{k:05}", 1) for k in range(3, 11)),
            ("batch-01", "i05", 2),
            *(("batch-01", f"i{k:02}", 1) for k in range(6, 11))]
        if modo != "tempo-real":
            assert all(r[3] == chamadas[0][3] for r in chamadas[1:9])
        assert chamadas[9][3] >= chamadas[0][3] + 3

    return dict(modo=modo, comandos=len(comandos), leituras_novas=len(chamadas),
                leituras_totais=a["leituras"] + b["leituras"], espera_ms=espera_ms,
                intervalo_i05_s=chamadas[9][3] - chamadas[0][3],
                preservados=sum(len(s["resultados"]) for s in originais.values()),
                aguardando_aprovacao=sum(s["estado"] == "aprovacao" for s in (a, b)),
                leituras_pendente=livre["leituras"])


def _rodar(modo):
    eventos = []

    def observar(evento, _):
        if evento.startswith(("socket.", "subprocess.")) or evento == "os.system":
            eventos.append(evento)
            raise PermissionError("A amostra só admite processamento local.")

    sys.addaudithook(observar)
    if modo == "inicio":
        _preparar()
    else:
        resultado = _comparar(modo)
        print(json.dumps(dict(resultado, eventos_externos=len(eventos))))
    assert not eventos


def gerar(destino):
    if not __debug__:
        raise RuntimeError("Ative as verificações do Python.")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import ROOT, aplicativo
    from preparar_coleta import _pacote

    if (destino.suffix.lower() != ".zip" or PureWindowsPath(destino).drive.startswith("\\\\")
            or any(p.is_symlink() or p.is_junction() for p in (destino, *destino.absolute().parents))
            or destino.resolve().is_relative_to(ROOT) or destino.exists()):
        raise ValueError("Escolha um novo arquivo ZIP local fora do repositório.")
    destino = destino.resolve()
    with TemporaryDirectory(prefix="wolf-lote-") as tmp:
        pasta = Path(tmp)
        base = pasta / "amostra"
        base.mkdir(mode=0o700)
        programa = aplicativo()
        with ZipFile(BytesIO(programa)) as app:
            entrada = json.loads(app.read("fixtures/estudo-001.json"))
            assert entrada["synthetic"] and entrada["allowed_tools"] == ["read_item"]
            assert "expected" not in entrada and "expected" not in entrada["permanent_fault_case"]
        (base / "WOLF.pyzw").write_bytes(programa)
        (base / ATALHO).write_text(INICIAR, encoding="ascii", newline="\r\n")
        (base / "LEIA-ME.txt").write_text(GUIA, encoding="utf8")
        shutil.copyfile(__file__, pasta / "controle.py")
        env = dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TMP", "TEMP", "TMPDIR"), tmp)
        if os.name == "nt":
            env["SystemRoot"] = os.environ["SystemRoot"]

        def executar(raiz, modo):
            comando = ("import pathlib,runpy,sys;sys.path.insert(0,str(pathlib.Path('WOLF.pyzw').resolve()));"
                       "runpy.run_path('../controle.py')['_rodar'](sys.argv[1])")
            r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", comando, modo], cwd=raiz,
                               env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=240)
            if r.returncode:
                raise RuntimeError(f"Falha na verificação em {modo}.")
            return r.stdout.decode("ascii").strip()

        executar(base, "inicio")
        dados = _pacote(base, atalho=ATALHO)
        with ZipFile(BytesIO(dados)) as zipado:
            if zipado.testzip() is not None:
                raise ValueError("ZIP inválido.")
            for modo in ("individual", "sem-espera", "com-espera", "tempo-real"):
                copia = pasta / modo
                zipado.extractall(copia)
                print(executar(copia, modo))
    with destino.open("xb") as f:
        f.write(dados)
    print("WOLF.pyzw", sha256(programa).hexdigest())
    print("ZIP", sha256(dados).hexdigest())


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("destino", type=Path)
    try:
        gerar(parser.parse_args().destino)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as erro:
        parser.error(str(erro) if isinstance(erro, (RuntimeError, ValueError)) else "Falha ao criar a amostra.")
