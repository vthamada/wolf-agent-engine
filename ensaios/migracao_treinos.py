"""Windows. Migra as revisões treinadas da demonstração 0.12.0 para o aplicativo 0.22.0."""

from argparse import ArgumentParser
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
from runpy import run_path
from secrets import token_urlsafe
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from migracao_consultas import _indice
from migracao_times import _antes_das_rotas, _negar, _resumo


ANTERIOR = "6494ddbc74030f949a04935229eb6545b484f6937fb16ebc5f4ba9c412796945"
B = ("prova-b-anterior", "prova-b-atual")
CORTES = {"antes_commit": 73, "apos_commit": 74}


def _abrir(senhas=None, papel="operador", raiz="dados"):
    if "wolf_local" in sys.modules:
        from wolf_local.fila import Fila
    else:
        from packages.orchestration.fila import Fila

    fila = Fila(raiz, "local", "treino")
    if senhas:
        fila.entrar(papel, senhas[papel])
        assert fila.identidade()["papel"] == papel
    return fila


def _evidencias(fila, totais, coleta):
    """Confronta relatórios inteiros, rodadas aprovadas, equipe, treino e o primeiro parecer de B."""
    origens = {}
    for nome, total in totais.items():
        lote = fila.ver(nome)
        lote.pop("relogio")
        assert lote["estado"] == "concluida" and lote["leituras"] == len(lote["resultados"]) == total
        assert len({r["item"] for r in lote["resultados"]}) == total
        origens[nome] = _resumo(lote)
        if coleta:
            prova = fila.coleta(nome)
            assert prova["codigo"] == nome and prova["pedido"] == lote["pedido"]
            assert prova["total"] == prova["reservas"] == prova["leituras"] == prova["confirmados"] == total
            assert prova["pendentes"] == prova["incertas"] == 0 and len(prova["tentativas"]) == total
            assert all(t["situacao"] == "confirmada" and t["leitura"] == t["resultado"]
                       and t["numero"] == 1 for t in prova["tentativas"])
    assert len(fila.revisoes()) == 3
    aprovadas = [fila.analise(par + "-anterior", par + "-atual") for par in ("origem", "prova-a")]
    assert all(s["estado"] == "concluida" and s["conferencia"]["conferidos"] == 42 for s in aprovadas)
    treino, = fila.treinos()
    primeiro = fila.analise(*B)["tentativas"][0]
    assert primeiro["revisao_executor"] == "0.12.0" and primeiro["estado"] == "confirmada"
    assert primeiro["treino"] == treino["treino"] == 1 and primeiro["resumo_treino"] == treino["resumo"]
    assert primeiro["etapa"] == "integridade" and primeiro["triagem"] == "bayes:padrao"
    recibo = fila.conferir_tentativa(*B, 1, primeiro["recibo"])
    assert recibo["desfecho"] == recibo["estado_triagem"] == "confirmada"
    return _resumo([origens, [_antes_das_rotas(s) for s in aprovadas], treino, fila.times(), primeiro])


def _preparar(senhas):
    with redirect_stdout(StringIO()):
        run_path("preparar_treino.py")["preparar"](Path.cwd())
    totais = {}
    for grupo in ("origem", "prova-a", "prova-b"):
        for fase in ("base", "anterior", "atual"):
            caminho = Path(f"{grupo}-{fase}.csv")
            totais[caminho.stem] = len(caminho.read_text("ascii").splitlines()) - 1
            caminho.unlink()  # Só a entrada sintética gerada neste processo.
    assert sum(totais.values()) == 255
    gestor = _abrir()
    _indice(gestor, 21)
    if senhas:
        gestor.proteger("gestor", senhas["gestor"])
        for papel in ("operador", "supervisor"):
            gestor.operador("criar", papel, papel, senhas[papel])
    fila = _abrir(senhas)
    _indice(fila, 21 + bool(senhas))
    s = fila.analise(*B)
    assert s["estado"] == "pronta" and s["pareceres"] == 1 and s["saldo"] == 2
    return dict(totais=totais, inicial=_resumo(s), evidencias=_evidencias(fila, totais, False))


def _copiar(senhas, destino):
    from packages.memory.copia import restaurar, salvar
    from packages.security.cofre import restaurar_cifrada, salvar_cifrada

    gestor = _abrir(senhas, "gestor")
    if senhas:
        _negar(salvar, gestor, Path("aberta"))
        arquivo = destino.with_suffix(".wolf")
        info = salvar_cifrada(gestor, arquivo, senhas["copia"])
        assert restaurar_cifrada(arquivo, destino, *gestor.escopo, senhas["copia"]) == info
        _negar(_abrir(raiz=destino).analise, *B)
    else:
        arquivo = destino.with_suffix(".copia")
        info = salvar(gestor, arquivo)
        assert restaurar(arquivo, destino, *gestor.escopo) == info
    assert info["missoes"] == 9


def _retomar(dados, raiz, incerta):
    senhas = dados["senhas"]
    op = _abrir(senhas, raiz=raiz)
    destino = 27 + bool(senhas)
    _indice(op, destino if incerta else destino - 6)
    s = op.analise(*B)
    if incerta:
        assert s["estado"] == "incerta" and s["saldo"] == 1
        t = s["tentativas"][-1]
        assert t["etapa"] == "variacao" and t["recibo"] is None and t["estado"] == "reservada"
        _negar(op.analise, *B, "processar", pedido=s["pedido"])
        if senhas:
            _negar(op.analise, *B, "resolver", pedido=s["pedido"])
        s = _abrir(senhas, "supervisor", raiz).analise(*B, "resolver", pedido=s["pedido"])
        assert s["saldo"] == 1 and s["tentativas"][-1]["reserva"] == t["reserva"]
    else:
        assert _resumo(_antes_das_rotas(s)) == dados["inicial"]
    final = op.analise(*B, "processar", pedido=s["pedido"])
    _indice(op, destino)
    assert final["estado"] == "revisao" and final["pareceres"] == 2 and final["saldo"] == 1 - incerta
    assert len(final["achados"]) == 42 and all(a["prioridade"] in ("alta", "normal") for a in final["achados"])
    assert all("prioridade_humana" not in a for a in final["achados"]) and final["leituras"] == 0
    primeiro, *novas = final["tentativas"]
    assert [t["estado"] for t in novas] == ["incerta"] * incerta + ["confirmada"]
    assert all(t["revisao_executor"] == "0.13.0" and t["treino"] == 1
               and t["resumo_treino"] == primeiro["resumo_treino"] for t in novas)
    recibo = op.conferir_tentativa(*B, 1, novas[-1]["recibo"])
    assert recibo["desfecho"] == recibo["estado_triagem"] == "confirmada"
    return final


def _fase(fase, dados):
    senhas = dados["senhas"]
    if fase == "recusar":
        try:
            _abrir()
        except ValueError as erro:
            assert str(erro) == "Projeto ou versão incompatível."
            return True
        raise AssertionError("A versão antiga abriu o formato migrado.")
    op = _abrir(senhas)
    if fase == "retomar":
        assert _evidencias(op, dados["totais"], True) == dados["evidencias"]
        final = _retomar(dados, "dados", True)
        controle = _retomar(dados, "controle", False)
        assert final["achados"] == controle["achados"] and final["consultas"] == controle["consultas"]
        assert _evidencias(_abrir(senhas, raiz="controle"), dados["totais"], True) == dados["evidencias"]
        _copiar(senhas, Path("restaurada"))
        volta = _abrir(senhas, raiz="restaurada")
        _indice(volta, 27 + bool(senhas))
        assert volta.analise(*B) == final
        assert _evidencias(volta, dados["totais"], True) == dados["evidencias"]
        return True
    _indice(op, 21 + bool(senhas))
    s = op.analise(*B)
    assert _resumo(_antes_das_rotas(s)) == dados["inicial"]
    if fase in CORTES:
        def interromper(ponto, etapa):
            if ponto == fase:
                assert etapa == "variacao"
                os._exit(CORTES[fase])

        op.analise(*B, "passo", pedido=s["pedido"], corte=interromper)
        raise AssertionError("O processo não foi interrompido.")
    assert fase in ("consultar", "conferir")
    assert _evidencias(op, dados["totais"], fase == "consultar") == dados["evidencias"]
    if fase == "consultar":
        _copiar(senhas, Path("controle"))
    _indice(op, 21 + bool(senhas))
    return True


def _filho():
    fase, dados = json.load(sys.stdin)
    legado = fase in ("preparar", "conferir", "recusar")
    sys.path.insert(0, str(Path("WOLF.pyzw" if legado else "novo.pyzw").resolve()))
    if legado:
        from wolf_local import VERSAO, analise
        from ensaios.extensoes import triagem
    else:
        from packages.core import VERSAO
        from packages.agents import analise
        from extensions.local import triagem

    assert VERSAO == ("0.12.0" if legado else "0.22.0")
    if fase == "preparar":
        return _preparar(dados["senhas"])
    # SystemExit impede que o tratamento de falha da triagem esconda um reenvio.
    with patch("wolf_engine.LocalConnector.call", side_effect=SystemExit(69)), \
            patch("wolf_local.fila.importar" if legado else "packages.orchestration.fila.importar", side_effect=SystemExit(70)):
        if fase == "retomar":
            # As únicas duas classificações permitidas são as de Variação, uma por cópia.
            with patch.object(analise, "despachar", wraps=analise.despachar) as despachos, \
                    patch.object(triagem, "classificar", wraps=triagem.classificar) as classificacoes:
                resultado = _fase(fase, dados)
                assert despachos.call_count == classificacoes.call_count == 2
                assert all(c.args[:3] == ("local", "variacao", "limiar") for c in despachos.call_args_list)
                assert all(c.args[:2] == ("vizinhos:k3", "variacao") and c.kwargs["treino"]
                           for c in classificacoes.call_args_list)
                return resultado
        with patch.object(analise, "despachar", side_effect=SystemExit(71)), \
                patch.object(triagem, "classificar", side_effect=SystemExit(72)):
            return _fase(fase, dados)


def verificar(antigo):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import aplicativo

    anterior = antigo.read_bytes()
    if sha256(anterior).hexdigest() != ANTERIOR:
        raise ValueError("Escolha o aplicativo verificado da versão 0.12.0.")
    novo = aplicativo()
    print("WOLF.pyzw", sha256(novo).hexdigest(), flush=True)
    for protegido in (False, True):
        with TemporaryDirectory(prefix="wolf-tm-") as tmp:
            pasta = Path(tmp)
            (pasta / "WOLF.pyzw").write_bytes(anterior)
            (pasta / "novo.pyzw").write_bytes(novo)
            for nome in ("migracao_treinos.py", "migracao_times.py", "migracao_consultas.py",
                         "preparar_treino.py", "avaliar_treino.py"):
                (pasta / nome).write_bytes(Path(__file__).with_name(nome).read_bytes())
            env = dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TMP", "TEMP", "TMPDIR"), tmp)
            env["SystemRoot"] = os.environ["SystemRoot"]
            senhas = {p: token_urlsafe(24) for p in ("gestor", "operador", "supervisor", "copia")} if protegido else {}
            dados = dict(senhas=senhas)

            def executar(fase):
                r = subprocess.run([sys.executable, "-I", "-B", "-S", "migracao_treinos.py", "--filho"],
                                   cwd=pasta, env=env, input=json.dumps([fase, dados]).encode(),
                                   capture_output=True, timeout=300)
                if r.returncode != CORTES.get(fase, 0):
                    detalhe = json.loads(r.stdout) if r.returncode == 1 and r.stdout else {}
                    raise RuntimeError(f"Falha na migração em {fase}, código {r.returncode}, {detalhe}.")
                if fase not in CORTES:
                    return json.loads(r.stdout)

            dados.update(executar("preparar"))
            assert executar("consultar")
            executar("antes_commit")
            assert executar("conferir")
            executar("apos_commit")
            indice, = (pasta / "dados").glob("*/indice.sqlite")
            antes = indice.read_bytes()
            assert executar("recusar") and indice.read_bytes() == antes
            assert executar("retomar")
            for arquivo in pasta.rglob("*.sqlite"):
                conteudo = arquivo.read_bytes()
                assert all(senha.encode() not in conteudo for senha in senhas.values())
            print(f"0.12.0 -> 0.22.0 | indice {21 + protegido} -> {27 + protegido} | 2 cortes | "
                  f"{sum(dados['totais'].values())} confirmados | 1 treino | 42 achados | 0 releituras | "
                  "2 copias restauradas | 0 reclassificacoes de Integridade | SQLite OK", flush=True)
    print("Python", sys.version.split()[0], "SQLite", sqlite3.sqlite_version)


if __name__ == "__main__":
    if os.name != "nt" or not __debug__:
        raise SystemExit("Este ensaio exige Windows CNG e verificações habilitadas.")
    if sys.argv[1:] == ["--filho"]:
        try:
            print(json.dumps(_filho()))
        except Exception as erro:
            linha = erro.__traceback__
            while linha.tb_next and linha.tb_next.tb_frame.f_code.co_filename == __file__:
                linha = linha.tb_next
            print(json.dumps(dict(erro=type(erro).__name__, linha=linha.tb_lineno)))
            raise SystemExit(1) from None
    else:
        parser = ArgumentParser(description=__doc__)
        parser.add_argument("antigo", type=Path)
        try:
            verificar(parser.parse_args().antigo)
        except (OSError, subprocess.SubprocessError):
            raise SystemExit("Falha de acesso ou prazo na migração sintética.") from None
        except (RuntimeError, ValueError) as erro:
            raise SystemExit(str(erro)) from None
