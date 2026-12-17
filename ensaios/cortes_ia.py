"""Interrompe o piloto após commits e durante uma sonda simulada. Sem clientes, contas ou rede."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Timer
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PEDIDO = "ab" * 16


def atuar(fase):
    from packages.providers.ia import Homologacao
    from packages.orchestration.fila import Fila
    h = Homologacao(Fila("dados", "org", "piloto", existente=True))

    def parar(ponto):
        if ponto == fase:
            print(ponto, flush=True)
            sys.stdin.readline()
            raise AssertionError("Interrupção ausente.")

    if fase in ("antes_parecer", "entre_agentes", "dupla_concluida"):
        agente = "variacao" if fase == "dupla_concluida" else "integridade"
        ponto = "antes_parecer" if fase == "antes_parecer" else "confirmacao"
        h.cooperar("time", 1, 1, agente, corte=lambda p: parar(fase) if p == ponto else None)
    elif fase == "sonda":
        with (patch("packages.providers.assinaturas.exigir_franquia"),
              patch("packages.providers.assinaturas._provar", side_effect=lambda _: parar("sonda"))):
            h.provar_codex("time", 1, 1, "integridade", PEDIDO, politica=2)
    else:
        h.simular("time", 1, 1, "integridade", PEDIDO, corte=parar)


def caso(fase):
    from wolf_engine import WorkerBusy
    from packages.providers.ia import Homologacao, ErroIA
    from packages.orchestration.fila import Fila
    with TemporaryDirectory(prefix="wolf-saldo-") as t:
        pasta = Path(t)
        for nome in ("apps", "packages", "integrations", "extensions"):
            for src in (ROOT / nome).rglob("*.py"):
                destino = pasta / src.relative_to(ROOT)
                destino.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, destino)
        shutil.copyfile(ROOT / "wolf_engine.py", pasta / "wolf_engine.py")
        (pasta / "fixtures").mkdir()
        shutil.copyfile(ROOT / "fixtures/estudo-001.json", pasta / "fixtures/estudo-001.json")
        shutil.copyfile(__file__, pasta / "corte.py")
        equipe = {k: dict(provedor="local", modelo=m, alternativa=None, timeout=15)
                  for k, m in (("integridade", "cobertura"), ("variacao", "robusto"))}
        f = Fila(pasta / "dados", "org", "piloto")
        f.configurar_time("time", equipe, 2)
        h = Homologacao(f)
        dupla = fase in ("antes_parecer", "entre_agentes", "dupla_concluida")
        if dupla:
            h.salvar("time", 1, 0, 0, {"integridade": dict(provedor="claude-code", teto=1),
                                      "variacao": dict(provedor="antigravity", teto=1)})
            if fase == "dupla_concluida":
                h.cooperar("time", 1, 1, "integridade")
        elif fase == "sonda":
            f.configurar_time("outra", equipe, 2)
            for i, nome in enumerate(("time", "outra")):
                h.salvar(nome, 1, 0, 0, {k: dict(provedor="codex", teto=0) for k in equipe})
                h.limitar(nome, 1, i + 1, i, 1, 1, 0)
        else:
            h.salvar("time", 1, 0, 1000, {k: dict(provedor="openai", teto=1000) for k in equipe})
        env = dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR"), t)
        if os.name == "nt":
            env["SystemRoot"] = os.environ["SystemRoot"]
        with subprocess.Popen([sys.executable, "-I", "-B", "-S", "corte.py", fase], cwd=t, env=env,
                              text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
            timer = Timer(45, p.kill)
            timer.start()
            try:
                assert p.stdout.readline().strip() == fase
                # Antes do parecer o filho ainda possui a transação de escrita.
                if fase != "antes_parecer":
                    antes = h.historico("time")[0]
                def disputar():
                    if dupla:
                        h.cooperar("time", 1, 1, "variacao")
                    elif fase == "sonda":
                        h.provar_codex("outra", 1, 2, "integridade", "cd" * 16, politica=2)
                    else:
                        h.simular("time", 1, 1, "variacao", "cd" * 16)

                for op in (lambda: h.conciliar("time", PEDIDO), disputar):
                    try:
                        op()
                    except WorkerBusy:
                        continue
                    raise AssertionError("Dupla posse.")
                assert p.poll() is None
            finally:
                if p.poll() is None:
                    p.kill()
                timer.cancel()
                timer.join()
                assert p.wait(10) != 0
        nova = Homologacao(Fila(pasta / "dados", "org", "piloto", existente=True))
        if dupla:
            with patch("packages.providers.dupla_ia.integridade", side_effect=AssertionError):
                estado = nova.cooperar("time", 1, 1, "integridade")
                if fase == "antes_parecer":
                    antes, = nova.historico("time")
                    assert estado["estado"] == "bloqueada"
                    assert estado["passos"]["integridade"]["parecer"] is None
                    assert antes["estado"] == "incerta" and antes["consumo"] is None
                    nova.conciliar("time", antes["pedido"])
                    try:
                        nova.cooperar("time", 1, 1, "variacao")
                    except ErroIA:
                        pass
                    else:
                        raise AssertionError("Conciliação não é parecer.")
                    assert len(nova.historico("time")) == 1
                else:
                    if fase == "entre_agentes":
                        assert estado["proximo"] == "variacao"
                        estado = nova.cooperar("time", 1, 1, "variacao")
                    with patch("packages.providers.dupla_ia.variacao", side_effect=AssertionError):
                        assert estado == nova.cooperar("time", 1, 1, "variacao")
                    assert estado["estado"] == "concluida"
                    assert len(nova.historico("time")) == 2
                    assert all(p["recibo"]["consumo"] == 1 for p in estado["passos"].values())
            print(fase, estado["estado"], "| sem reenvio")
            return
        if fase == "sonda":
            assert antes["estado"] == "incerta" and antes["politica"] == 2
            assert nova.provar_codex("time", 1, 1, "integridade", PEDIDO, politica=2) == antes
            for reservado in (1, 0):
                projeto = nova.consumo("outra")["projeto"]
                assert (projeto["saldo"], projeto["reservado"], projeto["gasto"]) == (0, reservado, 1-reservado)
                try:
                    disputar()
                except ErroIA:
                    pass
                else:
                    raise AssertionError("Outra equipe gastou o turno.")
                if reservado:
                    nova.conciliar("time", PEDIDO)
            assert len(nova.historico("time")) == 1 and not nova.historico("outra")
            print("sonda simulada | duas equipes | um debito | sem reenvio")
            return
        assert nova.simular("time", 1, 1, "integridade", PEDIDO) == antes
        assert len(nova.historico("time")) == 1
        if fase == "reserva":
            assert antes["estado"] == "incerta" and nova.painel("time")["reservado"] == antes["reserva"]
            try:
                nova.simular("time", 1, 1, "integridade", "ef" * 16)
            except ErroIA:
                pass
            else:
                raise AssertionError("Repetição durante incerteza.")
            nova.conciliar("time", PEDIDO)
            assert nova.painel("time")["gasto"] == antes["reserva"]
        else:
            assert antes["estado"] == "confirmada" and nova.painel("time")["gasto"] == 5
        print(fase, antes["estado"], nova.painel("time")["gasto"], "microUSD simulados | sem duplicacao")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Execute sem -O.")
    if len(sys.argv) == 2 and Path(__file__).name == "corte.py":
        sys.path.insert(0, str(Path.cwd()))
        atuar(sys.argv[1])
    else:
        sys.path.insert(0, str(ROOT))
        with (patch("packages.providers.assinaturas.exigir_franquia", side_effect=AssertionError),
              patch("packages.providers.assinaturas._provar", side_effect=AssertionError)):
            for ponto in ("reserva", "confirmacao", "sonda", "antes_parecer", "entre_agentes", "dupla_concluida"):
                caso(ponto)
