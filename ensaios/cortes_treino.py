"""Quatro projetos, um volume e quatro SIGKILL por projeto no aplicativo empacotado."""

from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
from secrets import token_urlsafe
import signal
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4


ORIGEM = ("entrada", "saida")
TESTE = ("novo", "atual")
LOTES = {
    "entrada": ("A", "8;8;10;20;10;50;7"), "saida": ("A", ";8;1;80;0;51"),
    "novo": ("B", "10;1;12;0;11;2;5"), "atual": ("B", ";1;1;12;0;2"),
}
PERFIS = dict(integridade=dict(provedor="local", modelo="cobertura", alternativa=None, timeout=15),
              variacao=dict(provedor="local", modelo="limiar", alternativa=None, timeout=15))
MODELOS = dict(integridade="bayes:padrao", variacao="vizinhos:k3")
CORTES = ("antes_treino", "apos_treino", "antes_recibo", "apos_recibo")


def preparar(gestor, op, sup, equipe):
    for nome, (prefixo, serie) in LOTES.items():
        arquivo = Path("/tmp") / (nome + ".csv")
        linhas = [f"{prefixo}{i};{v}\n" for i, v in enumerate(serie.split(";"), 1)]
        arquivo.write_text("item;valor\n" + "".join(linhas), encoding="utf8")
        s = op.nova(nome, arquivo=arquivo)
        s = sup.agir(nome, "autorizar", s["pedido"])
        s = op.processar(nome, s["pedido"])
        assert s["leituras"] == len(linhas)
        sup.agir(nome, "aprovar", s["pedido"])
        arquivo.unlink()
    if equipe:
        gestor.configurar_time("origem", PERFIS, 3)
        opcoes = dict(equipe="origem", versao=1)
    else:
        opcoes = dict(perfis={e: dict(provedor=p["provedor"], modelo=p["modelo"]) for e, p in PERFIS.items()})
    s = op.analise(*ORIGEM, "criar", **opcoes)
    s = op.analise(*ORIGEM, "processar", pedido=s["pedido"])
    s = sup.analise(*ORIGEM, "marcar-alta", itens=["A1", "A4"], pedido=s["pedido"])
    s = sup.analise(*ORIGEM, "marcar-normal", itens=["A3", "A5", "A7"], pedido=s["pedido"])
    sup.analise(*ORIGEM, "aprovar", pedido=s["pedido"])


def conferir_banco(fila, versao, treinado):
    with closing(sqlite3.connect(fila.indice.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert db.execute("SELECT versao FROM projeto").fetchone() == (versao,)
        existe = db.execute("SELECT 1 FROM sqlite_schema WHERE name='treinos'").fetchone()
        assert bool(existe) == treinado
        if treinado:
            assert db.execute("SELECT numero,json_extract(dados,'$.instante') FROM treinos").fetchall() == [(1, 1)]


def executar(caso, fase):
    assert os.geteuid() == 65534 and set(os.listdir("/sys/class/net")) == {"lo"}
    sys.path.insert(0, "/app/WOLF.pyzw")
    from extensions.local import triagem
    from wolf_engine import LocalConnector
    from packages.agents import analise
    from packages.orchestration.fila import Fila

    dados = json.load(sys.stdin)
    equipe, protegido = caso < 2, caso % 2

    def abrir():
        return Fila("/tmp/dados", "sintetico", "caso-" + str(caso), relogio=lambda: fase)

    gestor = op = sup = abrir()
    if protegido:
        senhas = dados["contas"]
        if not fase:
            gestor.proteger("gestor", senhas["gestor"])
            for papel in ("operador", "supervisor"):
                gestor.operador("criar", papel, papel, senhas[papel])
        else:
            gestor.entrar("gestor", senhas["gestor"])
        op, sup = abrir(), abrir()
        op.entrar("operador", senhas["operador"])
        sup.entrar("supervisor", senhas["supervisor"])
    if not fase:
        preparar(gestor, op, sup, equipe)

    with patch.object(LocalConnector, "call", side_effect=AssertionError("Releitura")), \
            patch("packages.orchestration.fila.importar", side_effect=AssertionError("Reabertura do CSV")), \
            patch.object(analise, "despachar", wraps=analise.despachar) as parecer, \
            patch.object(triagem, "classificar", wraps=triagem.classificar) as prever, \
            patch.object(triagem, "exemplos", wraps=triagem.exemplos) as extrair:
        origem = gestor.analise(*ORIGEM, rodada=1)
        assert origem["estado"] == "concluida" and origem["conferencia"]["pendentes"] == 0
        assert origem["pedido"] == dados.get("pedido", origem["pedido"])
        inicial = (25 if equipe else 13) + protegido
        formato = (27 if equipe or fase > 2 else 23) + protegido
        conferir_banco(gestor, inicial if fase < 2 else formato, fase >= 2)

        def matar(**controle):
            print(json.dumps(dict(corte=CORTES[fase], pedido=origem["pedido"], **controle)), flush=True)
            os.kill(os.getpid(), signal.SIGKILL)

        if fase < 2:
            assert not gestor.treinos()

            def corte_treino(ponto):
                if ponto == ("antes_commit", "apos_commit")[fase]:
                    assert extrair.call_count == 2 and parecer.call_count == prever.call_count == 0
                    matar()

            gestor.treinar(*ORIGEM, 1, pedido=origem["pedido"], corte=corte_treino)
            raise AssertionError("Treino sem corte")

        info, = gestor.treinos()
        assert info["treino"] == 1 and info["resumo"] == dados.get("resumo", info["resumo"])
        assert info["etapas"] == dict(integridade=dict(altas=1, normais=1), variacao=dict(altas=1, normais=2))
        assert gestor.treinar(*ORIGEM, 1, pedido=origem["pedido"]) == info
        assert gestor.treinos() == [info]
        extrair.assert_not_called()
        if fase == 2:
            perfis = {e: dict(p, triagem=MODELOS[e], treino=1) for e, p in PERFIS.items()}
            gestor.configurar_time("treinada", perfis, 3)
            conferir_banco(gestor, (27 if equipe else 21) + protegido, True)
            s = op.analise(*TESTE, "criar", equipe="treinada", versao=1)
        else:
            s = op.analise(*TESTE)
            assert s["saldo"] == 5 - fase
            assert s["pareceres"] == fase - 3
            assert s["estado"] == ("incerta" if fase == 3 else "pronta")
            assert s["tentativas"][0]["recibo"] is None
            if fase == 3:
                try:
                    op.analise(*TESTE, "processar", pedido=s["pedido"])
                except PermissionError:
                    pass
                else:
                    raise AssertionError("Reenvio sem resolução")
                s = sup.analise(*TESTE, "resolver", pedido=s["pedido"])
            assert s["tentativas"][0]["estado"] == "incerta"
        parecer.assert_not_called()
        prever.assert_not_called()

        def verificar_execucao(etapa):
            assert [c.args[1] for c in parecer.call_args_list] == [etapa]
            assert [c.args[:2] for c in prever.call_args_list] == [(MODELOS[etapa], etapa)]
            assert prever.call_args.kwargs["treino"]
            extrair.assert_not_called()

        if fase < 4:
            retornou = False

            def corte_recibo(ponto, etapa):
                nonlocal retornou
                assert etapa == "integridade"
                if ponto == "apos_retorno":
                    retornou = True
                if retornou and ponto == ("antes_commit", "apos_commit")[fase - 2]:
                    verificar_execucao(etapa)
                    matar(resumo=info["resumo"])

            op.analise(*TESTE, "passo", pedido=s["pedido"], corte=corte_recibo)
            raise AssertionError("Recibo sem corte")

        anteriores = s["tentativas"]
        s = op.analise(*TESTE, "processar", pedido=s["pedido"])
        assert s["estado"] == "revisao" and s["tentativas"][:2] == anteriores
        assert [t["estado"] for t in s["tentativas"]] == ["incerta", "confirmada", "confirmada"]
        assert s["saldo"] == 0 and s["pareceres"] == 2 and s["leituras"] == 0
        for t in s["tentativas"]:
            for chave in ("reserva", "recibo"):
                if t[chave]:
                    r = sup.conferir_tentativa(*TESTE, 1, t[chave])
                    assert (r["treino"], r["resumo_treino"], r["desfecho"]) == (1, info["resumo"], t["estado"])
                    assert r["estado_triagem"] == ("confirmada" if t["recibo"] else None)
        s = sup.analise(*TESTE, "aprovar", pedido=s["pedido"])
        assert s == op.analise(*TESTE) and s["estado"] == "concluida"
        assert len(s["achados"]) == 5 and all(a["prioridade"] in ("alta", "normal") for a in s["achados"])
        assert origem == gestor.analise(*ORIGEM)
        assert [op.ver(c)["leituras"] for c in LOTES] == [7, 6, 7, 6]
        verificar_execucao("variacao")
        conferir_banco(gestor, 27 + protegido, True)
        print(json.dumps(dict(inicial=inicial, treino=(27 if equipe else 23) + protegido, final=27 + protegido,
                              preservados=26, releituras=0, treinos=1, confirmados=2, saldo=s["saldo"],
                              python=sys.version.split()[0], sqlite=sqlite3.sqlite_version)))


def testar():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar import aplicativo
    from ensaios.hermes_acp.ponte import docker
    from ensaios.validar import IMAGE

    with TemporaryDirectory(prefix="wolf-treino-") as tmp:
        pasta = Path(tmp) / "app"
        pasta.mkdir()
        app = aplicativo()
        print("WOLF.pyzw", sha256(app).hexdigest(), flush=True)
        (pasta / "WOLF.pyzw").write_bytes(app)
        (pasta / "cortar.py").write_bytes(Path(__file__).read_bytes())
        comando, env = docker(tmp)

        def cliente(*args, dados=None):
            return subprocess.run([*comando, *args], input=dados, capture_output=True, text=True,
                                  env=env, timeout=120)

        volume = "wolf-treino-" + uuid4().hex
        r = cliente("volume", "create", "--label", "wolf.study=local", volume)
        assert r.returncode == 0 and r.stdout.strip() == volume
        try:
            base = ["run", "--rm", "-i", "--pull=never", "--init", "--read-only", "--network=none",
                    "--log-driver=none", "--cap-drop=ALL", "--security-opt=no-new-privileges", "--cpus=1",
                    "--memory=128m", "--pids-limit=32", "--user=65534:65534", "-e", "HOME=/tmp",
                    "--mount", f"type=bind,source={pasta},target=/app,readonly",
                    "--mount", f"type=volume,source={volume},target=/tmp",
                    IMAGE, "python", "-I", "-B", "-S", "/app/cortar.py"]
            for caso in range(4):
                dados = dict(contas={p: token_urlsafe(24) for p in ("gestor", "operador", "supervisor")})
                for fase in range(5):
                    r = cliente(*base, str(caso), str(fase), dados=json.dumps(dados))
                    if r.returncode != (137 if fase < 4 else 0):
                        raise RuntimeError((caso, fase, r.returncode, "Falha na prova de retomada"))
                    saida = json.loads(r.stdout)
                    if fase < 4:
                        assert saida.pop("corte") == CORTES[fase]
                        dados.update(saida)
                        print(caso, CORTES[fase], r.returncode, flush=True)
                    else:
                        print(caso, saida, flush=True)
        finally:
            if cliente("volume", "rm", volume).returncode != 0:
                raise RuntimeError("Falha ao descartar o volume temporário.")
            r = cliente("volume", "ls", "--filter", "name=" + volume, "--format", "{{.Name}}")
            assert r.returncode == 0 and volume not in r.stdout.splitlines()
        print("OK. Volume descartado.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Ative as verificações do Python.")
    if len(sys.argv) == 1:
        testar()
    elif len(sys.argv) == 3 and sys.argv[1] in ("0", "1", "2", "3") and sys.argv[2] in ("0", "1", "2", "3", "4"):
        executar(int(sys.argv[1]), int(sys.argv[2]))
    else:
        raise SystemExit("Use cortes_treino.py sem argumentos.")
