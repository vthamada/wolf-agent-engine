"""Compara o ponto de reserva de uma equipe publicada com teto de dois pareceres."""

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


ANTERIOR = "9d3bcd64432d9ea63d10e104b9fb894489e678ef70259d926b44e57d4ab80a73"


def prova(nova, caso):
    from contextlib import closing
    from hashlib import sha256
    import json
    from pathlib import Path
    from secrets import token_urlsafe
    import sqlite3
    import subprocess
    import sys
    from time import perf_counter_ns
    from unittest.mock import patch

    pacote = Path("WOLF.pyzw").resolve()
    sys.path.insert(0, str(pacote))
    from extensions.local.analistas import analisar
    from wolf_engine import LocalConnector
    from packages.core import VERSAO, execucao
    from packages.agents import analise
    from packages.memory.copia import restaurar, salvar
    from packages.orchestration.fila import Fila

    assert VERSAO == ("0.22.0" if nova else "0.20.0")
    assert Path(analise.__file__).is_relative_to(pacote)
    escopo, par = ("local", "alpha"), ("exemplo", "revisao")
    raiz, copia = Path("dados"), Path("copia")
    equipe = dict(equipe="dupla", versao=1, base="base")
    perfis = dict(integridade=dict(provedor="local", alternativa=None, modelo="cobertura",
                                   timeout=15, triagem="bayes:padrao"),
                  variacao=dict(provedor="hermes", alternativa="local", modelo="robusto",
                                timeout=15, triagem="vizinhos:k3"))
    atividade, tempos = [], {}

    def assinatura(*dados):
        return sha256(json.dumps(dados, sort_keys=True).encode()).hexdigest()

    def reservas():
        # Leitura independente do que já ficou durável, inclusive durante o transporte.
        with closing(sqlite3.connect(op.indice.as_uri() + "?mode=ro", uri=True, timeout=0)) as db:
            dados, = db.execute("SELECT dados FROM analises WHERE anterior=? AND atual=? AND rodada=1", par).fetchone()
            return [e["provedor"] for e in json.loads(dados)["eventos"] if e["acao"] == "reservar"]

    def transportar(etapa, modelo, linhas, fim, *, consulta=None, antes_de_enviar=None):
        assert (etapa, modelo) == ("variacao", "robusto") and "SKU" not in repr(linhas)
        assert consulta == [["r00006", "known", 8, "known", 2]]
        assert callable(antes_de_enviar) == nova
        atividade.append("preparo")
        assert reservas() == (["local"] if nova else ["local", "hermes"])
        if caso in ("rota", "repetir") and atividade.count("preparo") == 1:
            raise ConnectionRefusedError()
        if nova:
            antes_de_enviar()
            atividade.append("autorizacao")
        assert reservas() == ["local", "hermes"]
        if caso == "janela":
            raise execucao.TurnoInterrompido()
        atividade.append("envio")
        if caso == "resposta":
            raise execucao.TurnoInterrompido()
        return analisar(etapa, modelo, linhas, consulta=consulta)

    canal = execucao.CanalPreparavel(transportar) if nova else transportar

    def abrir():
        return Fila(raiz, *escopo, relogio=lambda: 100, hermes=canal)

    def agir(f, s, acao, **kwargs):
        inicio = perf_counter_ns()
        try:
            return f.analise(*par, acao, pedido=s["pedido"], **kwargs)
        finally:
            tempos[acao] = round((perf_counter_ns() - inicio) / 1e6, 3)

    def recusar(f, s, acao, **kwargs):
        try:
            f.analise(*par, acao, pedido=s["pedido"], **kwargs)
        except PermissionError:
            return
        raise AssertionError("Ação indevida aceita")

    def parcial(s):
        assert s["perfis"] == perfis and s["pareceres"] == s["saldo"] == 1 and s["teto"] == 2
        assert s["proximo_provedor"] == "hermes" and s["alternativa_disponivel"]["para"] == "local"
        t, = s["tentativas"]
        assert t["estado"] == t["estado_triagem"] == "confirmada" and t["classificados"] == 2
        assert s["consultas"][0]["estado"] == "pendente"
        return assinatura(s)

    with patch.object(subprocess, "Popen", side_effect=AssertionError("Processo externo")):
        if caso == "origem":
            f = abrir()
            for nome in ("base", *par):
                s = f.nova(nome, arquivo=Path(nome + ".csv"))
                s = f.agir(nome, "autorizar", s["pedido"])
                s = f.processar(nome, s["pedido"])
                s = f.agir(nome, "aprovar", s["pedido"])
                assert s["estado"] == "concluida" and s["leituras"] == 10
            f.configurar_time("dupla", perfis, 2)
            s = f.analise(*par, "criar", **equipe)
            s = agir(f, s, "passo")
            assert not atividade and salvar(f, copia)["missoes"] == 3
            return parcial(s)

        with (patch.object(LocalConnector, "call", side_effect=AssertionError("Releitura")),
              patch.object(analise, "despachar", wraps=analise.despachar) as local):
            assert restaurar(copia, raiz, *escopo)["missoes"] == 3
            gestor = abrir()
            gestor.proteger("gestor", token_urlsafe(24))
            contas = {}
            for papel in ("operador", "supervisor"):
                senha = token_urlsafe(24)
                gestor.operador("criar", papel, papel, senha)
                conta = abrir()
                conta.entrar(papel, senha)
                contas[papel] = conta
            op, sup = contas["operador"], contas["supervisor"]
            inicial = op.analise(*par)
            origem = parcial(inicial)
            primeiro = inicial["tentativas"][0]
            falha_previa = caso in ("rota", "repetir")
            if falha_previa and nova:
                try:
                    agir(op, inicial, "passo")
                except execucao.PreparoIndisponivel:
                    pass
                else:
                    raise AssertionError("Falha de preparo não sinalizada")
                s = sup.analise(*par)
                assert s == inicial and reservas() == ["local"]
            else:
                s = agir(op, inicial, "passo")
                assert s["saldo"] == 0 and reservas() == ["local", "hermes"]
                assert s["alternativa_disponivel"] is None
                if caso == "sucesso":
                    assert s["pareceres"] == 2 and s["estado"] == "pronta"
                else:
                    assert (s["estado"], s["impedimento"]) == ("bloqueada", "interrompida")
            falha_ms = tempos.pop("passo")
            assert s["tentativas"][0] == primeiro and sup.analise(*par) == s
            assert not local.called
            if caso != "sucesso":
                assert s["pareceres"] == 1 and s["consultas"] == inicial["consultas"]
            assert atividade.count("preparo") == 1
            assert atividade.count("envio") == int(caso in ("resposta", "sucesso"))
            assert atividade.count("autorizacao") == int(nova and not falha_previa)
            apos = dict(reservas=len(s["tentativas"]), saldo=s["saldo"], estado=s["estado"],
                        alternativa=bool(s["alternativa_disponivel"]), pareceres=s["pareceres"])
            if s["estado"] == "bloqueada":
                recusar(op, s, "processar")
                recusar(sup, s, "redirecionar", rodada=1, item="variacao")
                assert op.analise(*par) == s and atividade.count("preparo") == 1
            if caso == "rota":
                if not nova:
                    cancelada = agir(sup, s, "cancelar")
                    s = agir(op, cancelada, "reiniciar", **equipe)
                    s = agir(op, s, "passo")
                    assert s["rodada"] == 2 and s["tentativas"][0] != primeiro
                    parcial(s)
                antes = s
                rota = dict(rodada=s["rodada"], item="variacao")
                recusar(op, s, "redirecionar", **rota)
                s = agir(sup, s, "redirecionar", **rota)
                assert s["redirecionamentos"][0]["usuario"] == "supervisor"
                assert s["proximo_provedor"] == "local" and s["alternativa_disponivel"] is None
                for campo in ("tentativas", "consultas", "achados", "perfis", "saldo", "versao", "rodada"):
                    assert s[campo] == antes[campo]
                recusar(op, antes, "processar")
                recusar(sup, s, "redirecionar", **rota)
            if s["estado"] == "pronta":
                s = agir(op, s, "processar")
                assert s["estado"] == "revisao" and s["pareceres"] == 2 and s["saldo"] == 0
                assert len(s["achados"]) == 5 and sum(r["prioridade"] == "alta" for r in s["achados"]) == 4
                assert s["consultas"] == [dict(inicial["consultas"][0], estado="respondida", motivo="queda")]
                assert (s["tentativas"][0] == primeiro) == (s["rodada"] == 1)
                s = sup.analise(*par, "aprovar", pedido=s["pedido"])
                assert s["estado"] == "concluida"
            recusar(op, inicial, "processar")
            assert sup.analise(*par) == s and sup.analise(*par, rodada=1)["tentativas"][0] == primeiro
            assert atividade.count("preparo") == 1 + int(nova and caso == "repetir")
            assert atividade.count("envio") == int(caso in ("resposta", "sucesso") or nova and caso == "repetir")
            assert local.call_count == (1 if nova else 2) * int(caso == "rota")
            rodadas = sup.revisoes()
            tentativas = [t for r in rodadas for t in r["tentativas"]]
            assert len(tentativas) == 2 * len(rodadas)
            assert all(r["saldo"] == 0 and r["teto"] == 2 for r in rodadas)
            confirmadas = sum(t["estado"] == "confirmada" for t in tentativas)
            assinatura_final = assinatura(s["achados"], s["consultas"]) if s["estado"] == "concluida" else None
            return dict(inicio=origem, desfecho=assinatura_final, apos=apos, fim=s["estado"],
                        aberturas=atividade.count("preparo"), envios=atividade.count("envio"),
                        locais=local.call_count, rodadas=len(rodadas), reservas=len(tentativas),
                        confirmadas=confirmadas, ms_passo=falha_ms, ms_continuacao=round(sum(tempos.values()), 3),
                        python=sys.version.split()[0], sqlite=sqlite3.sqlite_version)


def executar(pasta, pacote, nova, caso):
    (pasta / "WOLF.pyzw").write_bytes(pacote)
    env = dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TMP", "TEMP", "TMPDIR"), str(pasta))
    if os.name == "nt":
        env["SystemRoot"] = os.environ["SystemRoot"]
    fonte = getsource(prova) + f"\nimport json\nprint(json.dumps(prova({nova!r}, {caso!r})))\n"
    r = subprocess.run([sys.executable, "-I", "-B", "-S", "-"], cwd=pasta, env=env, input=fonte.encode(),
                       capture_output=True, timeout=150)
    if r.returncode:
        linhas = re.findall(rb'File "<stdin>", line (\d+)', r.stderr)
        linha = int(linhas[-1]) + prova.__code__.co_firstlineno - 1 if linhas else 0
        raise SystemExit(f"Prova incompleta no caso {caso}, linha {linha}.")
    return json.loads(r.stdout)


def preparar(pasta, pacote):
    from avaliar_rotas import CSV
    pasta.mkdir()
    for codigo, esperado in CSV.items():
        origem = Path(__file__).resolve().parents[1] / "fixtures" / f"catalogo-{codigo}.csv"
        dados = origem.read_bytes().replace(b"\r\n", b"\n")
        if sha256(dados).hexdigest() != esperado:
            raise ValueError("Entrada sintética divergente.")
        (pasta / f"{codigo}.csv").write_bytes(dados)
    return executar(pasta, pacote, False, "origem")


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
    series, finais = {}, set()
    with TemporaryDirectory(prefix="wolf-prep-") as tmp:
        raiz = Path(tmp).resolve()
        origem = preparar(raiz / "origem", anterior)
        for i, caso in enumerate(("rota", "rota", "rota", "repetir", "janela", "resposta", "sucesso")):
            for nova in ((False, True) if i % 2 == 0 else (True, False)):
                pasta = raiz / f"{i}-{int(nova)}"
                pasta.mkdir()
                copytree(raiz / "origem" / "copia", pasta / "copia")
                r = executar(pasta, atual if nova else anterior, nova, caso)
                assert r.pop("inicio") == origem
                resultado = r.pop("desfecho")
                if resultado:
                    finais.add(resultado)
                ms = round(r.pop("ms_passo") + r.pop("ms_continuacao"), 3)
                chave = caso + ("-0.22" if nova else "-0.20")
                serie = series.setdefault(chave, dict(resumo=r))
                assert serie["resumo"] == r
                if caso == "rota":
                    serie.setdefault("ms", []).append(ms)
                    serie["mediana"] = median(serie["ms"])
            print(f"Par {i + 1} conferido.", file=sys.stderr, flush=True)
    assert len(finais) == 1
    print(json.dumps(dict(anterior=ANTERIOR, atual=soma, series=series)))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ative as verificações do Python.")
    args = ArgumentParser(description=__doc__)
    args.add_argument("anterior", type=Path, help="Pacote local conferido da 0.20.0.")
    args.add_argument("--sha256", help="SHA-256 esperado para a candidata.")
    opcoes = args.parse_args()
    try:
        avaliar(opcoes.anterior, opcoes.sha256)
    except (AssertionError, OSError, ValueError, subprocess.SubprocessError):
        raise SystemExit("Confirme as versões, entradas e o ambiente da prova.") from None
