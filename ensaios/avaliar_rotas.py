"""Recuperação de uma rodada mista restaurada sem o canal Hermes. Somente CSV sintético."""

from argparse import ArgumentParser
from hashlib import sha256
from inspect import getsource
import json
import os
from pathlib import Path, PureWindowsPath
from shutil import copytree
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory


ANTERIOR = "34621f2d86ea29f8727fdf5824de8291a87781e57f42501b5584b95c5f15828b"
CSV = {
    "base": "d8877f4b093dc2ffed248413535cab22c6c1cb961a9c3eb2c180d06bcf8eb8a2",
    "exemplo": "239d6cef917cf2e3180a817160372498d5d237dc650665ae763a267243ad4350",
    "revisao": "3170c196e25a80b43b4f5cd7673439150ca74361a2d90d732887803cfeb39894",
}


def cenario(fase):
    """Executado com um único pacote por processo. O canal simulado nunca deve ser acionado."""
    from contextlib import closing, ExitStack
    from copy import deepcopy
    from hashlib import sha256
    import json
    from pathlib import Path
    import sqlite3
    import subprocess
    import sys
    from time import perf_counter_ns
    from unittest.mock import Mock, patch

    app = Path("WOLF.pyzw").resolve()
    sys.path.insert(0, str(app))
    from extensions.local import triagem
    from wolf_engine import LocalConnector
    from packages.core import VERSAO
    from packages.providers import acp
    from packages.agents import analise
    from packages.memory.copia import restaurar, salvar
    from packages.orchestration.fila import Fila

    assert Path(analise.__file__).is_relative_to(app)
    atual = fase == "desvio"
    assert VERSAO == ("0.22.0" if atual else "0.17.0")
    par = ("exemplo", "revisao")
    escopo = ("local", "alpha")
    pasta, copia = Path("dados"), Path("copia")
    perfis = dict(integridade=dict(provedor="local", alternativa=None, modelo="cobertura",
                                   timeout=15, triagem="bayes:padrao"),
                  variacao=dict(provedor="hermes", alternativa="local", modelo="robusto",
                                timeout=15, triagem="vizinhos:k3"))
    tempos = {}

    def medir(nome, fn, *args, **kwargs):
        inicio = perf_counter_ns()
        resultado = fn(*args, **kwargs)
        tempos[nome] = round((perf_counter_ns() - inicio) / 1e6, 3)
        return resultado

    def negar(erro, fn, *args, **kwargs):
        try:
            fn(*args, **kwargs)
        except erro:
            return
        raise AssertionError("Operação indevida aceita")

    def abrir(raiz=pasta, **kwargs):
        return Fila(raiz, *escopo, relogio=lambda: 100, **kwargs)

    def versao(fila):
        with closing(sqlite3.connect(fila.indice.as_uri() + "?mode=ro", uri=True)) as db:
            return db.execute("SELECT versao FROM projeto").fetchone()[0]

    def assinatura(*campos):
        return sha256(json.dumps(campos, sort_keys=True).encode()).hexdigest()

    def parcial(s):
        assert s["estado"] == "pronta" and s["proximo_provedor"] == "hermes"
        assert (s["rodada"], s["equipe"], s["versao"]) == (1, "dupla", 1)
        assert s["saldo"] == 2 and s["pareceres"] == 1 and s["perfis"] == perfis and s["base"] == "base"
        t, = s["tentativas"]
        assert t["estado"] == t["estado_triagem"] == "confirmada" and t["classificados"] == 2
        pedido, = s["consultas"]
        assert (pedido["origem"], pedido["qualidade_base"]) == ("missing", "known")
        assert (pedido["item"], pedido["estado"], pedido["valor_base"], pedido["depois"]) == ("SKU-006", "pendente", 8, 2)
        return assinatura(s["pedido"], t, s["achados"], pedido)

    with ExitStack() as pilha:
        def vigiar(alvo, nome):
            return pilha.enter_context(patch.object(alvo, nome, wraps=getattr(alvo, nome)))

        def bloquear(alvo, nome):
            pilha.enter_context(patch.object(alvo, nome, side_effect=AssertionError(nome)))

        despachos = vigiar(analise, "despachar")
        triagens = vigiar(triagem, "classificar")
        bloquear(acp, "despachar")
        bloquear(subprocess, "Popen")
        if fase == "preparo":
            canal = Mock(side_effect=AssertionError("O Hermes não deveria ser chamado"))
            fila = abrir(hermes=canal)
            for codigo in ("base", *par):
                s = fila.nova(codigo, arquivo=Path(codigo + ".csv"))
                s = fila.agir(codigo, "autorizar", s["pedido"])
                s = fila.processar(codigo, s["pedido"])
                s = fila.agir(codigo, "aprovar", s["pedido"])
                assert s["estado"] == "concluida" and s["leituras"] == 10
            bloquear(LocalConnector, "call")
            fila.configurar_time("dupla", perfis, 3)
            s = fila.analise(*par, "criar", equipe="dupla", versao=1, base="base")
            s = fila.analise(*par, "passo", pedido=s["pedido"])
            assert salvar(fila, copia)["missoes"] == 3
            canal.assert_not_called()
            assert despachos.call_count == triagens.call_count == 1
            return dict(inicio=parcial(s), formato=versao(fila))

        bloquear(LocalConnector, "call")
        if fase == "legado":
            indice, = pasta.glob("projeto-*/indice.sqlite")
            antes = indice.read_bytes()
            negar(ValueError, abrir, existente=True)
            negar(ValueError, restaurar, copia, Path("incompativel"), *escopo)
            assert antes == indice.read_bytes() and not Path("incompativel").exists()
            assert not despachos.called and not triagens.called
            return dict(abertura_recusada=True, restauro_recusado=True)

        assert restaurar(copia, pasta, *escopo)["missoes"] == 3
        fila = abrir()
        fontes = fila.listar()
        assert not fila.hermes_disponivel and sum(f["leituras"] for f in fontes) == 30
        s = fila.analise(*par)
        inicio = parcial(s)
        primeiro = s["tentativas"][0]
        original = versao(fila)
        assert original == 25
        for acao in ("processar", "passo"):
            negar(PermissionError, fila.analise, *par, acao, pedido=s["pedido"])
        assert fila.analise(*par) == s and not despachos.called and not triagens.called
        if atual:
            assert s["alternativa_disponivel"] == dict(etapa="variacao", de="hermes", para="local",
                                                       modelo="robusto", timeout=15)
            negar(PermissionError, fila.analise, *par, "redirecionar", rodada=1,
                  pedido=s["pedido"], item="integridade")
            r = medir("redirecionar", fila.analise, *par, "redirecionar", rodada=1,
                      pedido=s["pedido"], item="variacao")
            assert r["proximo_provedor"] == "local" and r["pedido"] != s["pedido"]
            for k in ("tentativas", "perfis", "achados", "consultas", "pareceres", "saldo", "base", "versao", "rodada"):
                assert r[k] == s[k]
            assert r["redirecionamentos"] == [dict(etapa="variacao", de="hermes", para="local", instante=100, usuario=None)]
            assert versao(fila) == 29
            negar(PermissionError, fila.analise, *par, "processar", pedido=s["pedido"])
            negar(PermissionError, fila.analise, *par, "redirecionar", rodada=1,
                  pedido=r["pedido"], item="variacao")
            # Preservar cópias descartáveis deste instante para a leitura independente pelo pacote antigo.
            salvar(fila, Path("apos"))
            restaurar(Path("apos"), Path("no-ponto"), *escopo)
            assert abrir(Path("no-ponto")).analise(*par) == r
        else:
            negar(ValueError, fila.analise, *par, "redirecionar", rodada=1, pedido=s["pedido"], item="variacao")
            cancelada = medir("cancelar", fila.analise, *par, "cancelar", pedido=s["pedido"])
            assert cancelada["estado"] == "cancelada" and cancelada["consultas"][0]["estado"] == "cancelada"
            substituta = deepcopy(perfis)
            substituta["variacao"].update(provedor="local", alternativa=None)
            medir("publicar", fila.configurar_time, "dupla", substituta, 3, versao=1)
            r = medir("reiniciar", fila.analise, *par, "reiniciar", pedido=cancelada["pedido"],
                      equipe="dupla", versao=2, base="base")
            assert r["rodada"] == 2 and r["saldo"] == 3 and not r["tentativas"]

        fila = abrir()
        assert fila.analise(*par) == r and not despachos.called and not triagens.called
        final = medir("processar", fila.analise, *par, "processar", pedido=r["pedido"])
        assert final["estado"] == "revisao" and final["pareceres"] == 2 and final["saldo"] == 1
        assert final["leituras"] == final["chamadas_externas"] == 0
        assert len(final["achados"]) == 5 and all(l["prioridade"] in ("alta", "normal") for l in final["achados"])
        assert final["consultas"] == [dict(s["consultas"][0], estado="respondida", motivo="queda")]
        chamadas = 1 if atual else 2
        assert despachos.call_count == triagens.call_count == chamadas
        assert despachos.call_args.args[:3] == ("local", "variacao", "robusto")
        assert despachos.call_args.kwargs["consulta"] == [["r00006", "known", 8, "known", 2]]
        assert [t["provedor"] for t in final["tentativas"]] == ["local", "local"]
        assert (final["tentativas"][0] == primeiro) == atual
        fim = fila.analise(*par, "aprovar", pedido=final["pedido"])
        fila = abrir()
        assert fila.analise(*par) == fim and fim["estado"] == "concluida" and fila.listar() == fontes
        assert fila.analise(*par, rodada=1)["tentativas"][0] == primeiro
        rodadas = fila.revisoes()
        assert len(rodadas) == (1 if atual else 2)
        tentativas = [(s["rodada"], t) for s in rodadas for t in s["tentativas"]]
        assert len(tentativas) == chamadas + 1
        for rodada, tentativa in tentativas:
            evidencia = fila.conferir_tentativa(*par, rodada, tentativa["recibo"])
            assert evidencia["desfecho"] == evidencia["estado_triagem"] == "confirmada"
            assert evidencia["triagem"] == perfis[tentativa["etapa"]]["triagem"]
        if atual:
            # Ensaio separado e fora dos tempos. Devolver o canal não autoriza usá-lo na rodada desviada.
            restaurar(Path("apos"), Path("estouro"), *escopo)
            canal = Mock(side_effect=AssertionError("Retorno ao principal"))
            teste = abrir(Path("estouro"), hermes=canal)
            with patch.object(analise, "despachar", side_effect=TimeoutError) as demora:
                falha = teste.analise(*par, "processar", pedido=r["pedido"])
                assert demora.call_count == 1 and demora.call_args.args[:2] == ("local", "variacao")
            assert (falha["estado"], falha["impedimento"], falha["saldo"]) == ("bloqueada", "sem_alternativa", 1)
            assert falha["tentativas"][0] == primeiro and falha["tentativas"][-1]["estado"] == "tempo"
            negar(PermissionError, teste.analise, *par, "processar", pedido=falha["pedido"])
            assert teste.analise(*par) == falha
            canal.assert_not_called()
        assert despachos.call_count == triagens.call_count == chamadas
        return dict(inicio=inicio, formato=original, final=versao(fila), ms=tempos,
                    desfecho=assinatura(fim["achados"], fim["consultas"]), rodadas=len(rodadas),
                    tentativas=len(tentativas), classificacoes=sum(t["classificados"] for _, t in tentativas),
                    altas=sum(r["prioridade"] == "alta" for r in fim["achados"]),
                    despachos_apos=despachos.call_count, triagens_apos=triagens.call_count,
                    python=sys.version.split()[0], sqlite=sqlite3.sqlite_version)


def executar(pasta, programa, fase):
    with (pasta / "WOLF.pyzw").open("xb") as arquivo:
        arquivo.write(programa)
    env = dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TMP", "TEMP", "TMPDIR"), str(pasta))
    if os.name == "nt":
        env["SystemRoot"] = os.environ["SystemRoot"]
    fonte = getsource(cenario) + f"\nimport json\nprint(json.dumps(cenario({fase!r})))\n"
    r = subprocess.run([sys.executable, "-I", "-B", "-S", "-"], cwd=pasta, env=env, input=fonte.encode(),
                       capture_output=True, timeout=90, check=True)
    return json.loads(r.stdout)


def preparar(tmp, anterior):
    pasta = tmp / "origem"
    pasta.mkdir()
    for codigo, esperado in CSV.items():
        fonte = Path(__file__).resolve().parents[1] / "fixtures" / f"catalogo-{codigo}.csv"
        dados = fonte.read_bytes().replace(b"\r\n", b"\n")
        if sha256(dados).hexdigest() != esperado:
            raise ValueError("Entrada de comparação divergente.")
        with (pasta / f"{codigo}.csv").open("xb") as arquivo:
            arquivo.write(dados)
    return executar(pasta, anterior, "preparo")


def verificar(arquivo, esperado):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import aplicativo

    if (PureWindowsPath(arquivo).drive.startswith("\\\\") or arquivo.is_symlink()
            or not arquivo.is_file() or arquivo.stat().st_size > 1024 * 1024):
        raise ValueError("Pacote de comparação inválido.")
    anterior = arquivo.read_bytes()
    if sha256(anterior).hexdigest() != ANTERIOR:
        raise ValueError("Apenas o pacote anterior conferido é aceito.")
    programa = aplicativo()
    soma = sha256(programa).hexdigest()
    if esperado and soma != esperado.lower():
        raise ValueError("Programa candidato divergente.")
    tempos = {"controle": {}, "desvio": {}}
    resumo = {}
    for i in range(3):
        with TemporaryDirectory(prefix="wolf-rotas-") as t:
            tmp = Path(t)
            inicial = preparar(tmp, anterior)
            finais = set()
            for fase in (("controle", "desvio") if i % 2 == 0 else ("desvio", "controle")):
                pasta = tmp / fase
                pasta.mkdir()
                copytree(tmp / "origem" / "copia", pasta / "copia")
                r = executar(pasta, anterior if fase == "controle" else programa, fase)
                assert r.pop("inicio") == inicial["inicio"] and r["formato"] == inicial["formato"]
                finais.add(r.pop("desfecho"))
                ms = r.pop("ms")
                ms["soma"] = round(sum(ms.values()), 3)
                for op, medida in ms.items():
                    tempos[fase].setdefault(op, []).append(medida)
                assert resumo.setdefault(fase, r) == r
            assert len(finais) == 1
            legado = tmp / "legado"
            legado.mkdir()
            copytree(tmp / "desvio" / "apos", legado / "copia")
            copytree(tmp / "desvio" / "no-ponto", legado / "dados")
            assert executar(legado, anterior, "legado") == dict(abertura_recusada=True, restauro_recusado=True)
    print(json.dumps(dict(anterior=ANTERIOR, atual=soma, resumo=resumo, ms=tempos,
                          medianas={k: median(v["soma"]) for k, v in tempos.items()})))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Habilite as verificações do Python.")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("anterior", type=Path, help="Cópia local de WOLF-0.17.0.pyzw.")
    parser.add_argument("--sha256", help="Exige o SHA-256 da versão candidata.")
    args = parser.parse_args()
    try:
        verificar(args.anterior, args.sha256)
    except (AssertionError, OSError, ValueError, subprocess.SubprocessError):
        raise SystemExit("Avaliação incompleta. Verifique as duas versões, entradas e ambiente.") from None
