"""Interrompe apenas os processos filhos deste ensaio e reabre o mesmo catálogo."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Lock
from unittest.mock import patch

_INCERTOS = ("em_curso", "incerta")
_CORTES = ("reserva", "plano", "lote", "parcial", "pareceres", "revisao", "correcao", "final", *_INCERTOS)
_FASES = ["plano", "parecer", "parecer", "revisao", "correcao", "final"]


def filho(aplicativo, corte, modo):
    sys.path.insert(0, aplicativo)
    from estudio import preparar
    from wolf_local import memoria_livre, turno
    from wolf_local.mesa_ui import ErroMesa

    mesa = preparar(Path.cwd() / "dados")
    controle = mesa.livre
    trava = Lock()

    def responder(prompt, modelo, cancelar):
        d = json.loads(prompt.rsplit("\n", 1)[-1])
        fase = d["etapa"]
        if fase == "revisao":
            assert len(d["material"]["pareceres"]) == 2
        if fase == "final":
            assert d["material"]["correcao"]["parecer"] == "AjustadoX"
        with trava, Path("chamadas").open("a", encoding="ascii") as f:
            f.write(fase + " " + modelo + "\n")
            f.flush()
            os.fsync(f.fileno())
        if modo == "cortar" and corte == "em_curso" and fase == "revisao":
            # O cliente recebeu a solicitação, mas ainda não retornou ao WOLF.
            os._exit(77)
        texto = dict(plano="1|EntradaX\n2|SaidaX", parecer="ParecerX", revisao="AjustarX",
                     correcao="AjustadoX", final="FinalX")[fase]
        return texto, int(fase == "revisao"), 17, 5

    patch("wolf_local.assinaturas._cliente", side_effect=AssertionError).start()
    patch.object(turno, "_enviar", turno.processar).start()
    modelos = ["sonnet", "gpt-teste", "gemini-4-hydrogen-low"]
    for nome, modelo in zip(("claude", "assinaturas", "antigravity"), modelos):
        sufixo = "_chatgpt" if nome == "assinaturas" else ""
        patch(f"wolf_local.{nome}.modelos{sufixo}", return_value=[modelo]).start()
        patch(f"wolf_local.{nome}.responder{sufixo}", side_effect=responder).start()

    if modo == "cortar":
        c = mesa.executar(dict(acao="equipe_mista", versao=0))
        quadros = {a["id"]: dict(provedor=a["provedor"], modelo=m, teto=t, confirmado=True)
                   for a, m, t in zip(c["agentes"], modelos, (2, 2, 3))}
        g = c["grupos"][0]
        reservar, fechar = controle._reservar_lote, controle._fechar
        confirmado = memoria_livre.confirmar

        def apos_reserva(*args):
            reservas = reservar(*args)
            if (corte == "reserva" and args[3] == "plano") or (corte == "lote" and args[3] == "parecer"):
                os._exit(77)
            return reservas

        entregas = 0

        def apos_commit(seq, *args, **kwargs):
            nonlocal entregas
            fechar(seq, *args, **kwargs)
            # Os dois autores podem terminar em qualquer ordem.
            entregas += 1
            if corte == ("plano", "parcial", "pareceres", "revisao", "correcao", "final")[entregas-1]:
                os._exit(77)

        def antes_commit(db, seq, *args):
            confirmado(db, seq, *args)
            if corte == "incerta" and seq == 4:
                os._exit(77)

        controle._reservar_lote = apos_reserva
        controle._fechar = apos_commit
        memoria_livre.confirmar = antes_commit
        if corte == "parcial":
            # Suspender Caio antes do despacho para forçar a confirmação de Lia primeiro.
            original = turno._enviar
            def suspender(ctrl, seq, pacote):
                if seq == 3:
                    from threading import Event
                    Event().wait(45)
                    raise AssertionError
                original(ctrl, seq, pacote)
            turno._enviar = suspender
        controle.executar(dict(acao="coordenar", canal="grupo", id=g["id"], destino=g["membros"][2],
                               versao=c["versao"], perfis=quadros, autorizo=True, texto="PedidoX", teto=6, maximo=6))
        raise AssertionError("O corte esperado não ocorreu.")

    c = mesa.executar(dict(acao="catalogo"))
    canal = dict(canal="grupo", id=c["grupos"][0]["id"])
    h = controle.executar(dict(acao="historico_livre", **canal))
    registro, = h["trocas"]
    assert len(registro["respostas"]) == dict(reserva=0, plano=1, lote=1, parcial=2, pareceres=3,
                                               revisao=4, correcao=5, final=6, incerta=3, em_curso=3)[corte]
    d = dict(acao="retomar_livre", **canal, rodada=registro["rodada"], versao=h["versao"], autorizo=True)
    if corte in _INCERTOS:
        def verificar_bloqueio(estado, pendente):
            atual = controle.executar(dict(acao="historico_livre", **canal))
            troca, = atual["trocas"]
            assert troca["estado"] == estado and troca["restantes"] == 0
            assert troca["respostas"] == registro["respostas"]
            uso = mesa.executar(dict(acao="catalogo"))["uso"]
            assert (uso["pendente"], uso["tentativas"], uso["sem_medicao"]) == (pendente, 4, 1)
            assert (uso["entrada"], uso["saida"]) == (51, 15)
            with patch("wolf_local.livre._modelos", side_effect=AssertionError) as modelos:
                try:
                    controle.executar(dict(d, versao=atual["versao"]))
                except ErroMesa as erro:
                    assert str(erro) == "Esta rodada não admite novo despacho."
                else:
                    raise AssertionError("Uma tentativa incerta foi repetida.")
                modelos.assert_not_called()
            assert mesa.executar(dict(acao="catalogo"))["uso"] == uso

        if modo == "retomar":
            verificar_bloqueio("incerta", 4)
            controle.executar(dict(acao="baixar_livre", pendente=4))
        verificar_bloqueio("bloqueada", 0)
        return
    r = controle.executar(d)
    assert not r["aviso"] and [a["etapa"] for a in r["respostas"]] == _FASES
    u = mesa.executar(dict(acao="catalogo"))["uso"]
    assert (u["tentativas"], u["pendente"], u["entrada"], u["saida"]) == (6, 0, 102, 30)
    # Uma nova abertura após o último commit precisa ser só uma leitura.
    with patch("wolf_local.livre._modelos", side_effect=AssertionError):
        repetido = preparar(Path.cwd() / "dados").livre.executar(d)
        assert repetido["respostas"][-1]["texto"] == "FinalX"
    for arquivo in Path("dados").rglob("*"):
        if arquivo.is_file():
            assert all(p not in arquivo.read_bytes() for p in (b"PedidoX", b"FinalX", b"ParecerX", b"AjustadoX"))


def validar():
    montar = runpy.run_path(str(Path(__file__).with_name("empacotar_estudio.py")))["montar"]
    with TemporaryDirectory() as raiz:
        app = Path(raiz) / "estudio.pyz"
        app.write_bytes(montar())
        print("SHA256", sha256(app.read_bytes()).hexdigest(), flush=True)
        for corte in _CORTES:
            pasta = Path(raiz) / corte
            pasta.mkdir()
            env = dict.fromkeys(("HOME", "TEMP", "TMP", "TMPDIR", "USERPROFILE", "APPDATA", "LOCALAPPDATA"), str(pasta))
            env["SystemRoot"] = os.environ["SystemRoot"]
            processos = [("cortar", 77), ("retomar", 0)]
            if corte in _INCERTOS:
                processos.append(("reabrir", 0))
            for modo, codigo in processos:
                r = subprocess.run([sys.executable, "-I", "-B", "-S", str(Path(__file__).resolve()),
                                    str(app), corte, modo], cwd=pasta, env=env, capture_output=True, timeout=145)
                if r.returncode != codigo:
                    linhas = [l.strip() for l in r.stderr.decode(errors="ignore").splitlines() if "line " in l]
                    numeros = [l.split("line ")[-1].split(",")[0] for l in linhas]
                    raise AssertionError((corte, modo, r.returncode, [n for n in numeros if n.isdigit()]))
            esperado = ["plano gemini-4-hydrogen-low", "parecer sonnet", "parecer gpt-teste",
                        "revisao gemini-4-hydrogen-low", "correcao sonnet", "final gemini-4-hydrogen-low"]
            if corte in _INCERTOS:
                esperado = esperado[:4]
            chamadas = (pasta / "chamadas").read_text("ascii").splitlines()
            assert Counter(chamadas) == Counter(esperado), corte
            print("OK", corte, len(chamadas), "chamadas, nenhuma repetida", flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        validar()
    else:
        filho(*sys.argv[1:])
