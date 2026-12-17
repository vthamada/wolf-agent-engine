"""Interrompe apenas os processos filhos deste ensaio e reabre o mesmo catálogo."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event, Lock
from unittest.mock import patch

_INCERTOS = ("em_curso", "incerta")
_CORTES = ("reserva", "plano", "lote", "parcial", "pareceres", "revisao", "correcao", "final", *_INCERTOS)
_FASES = ["plano", "parecer", "parecer", "revisao", "correcao", "final"]


def filho(aplicativo, corte, modo):
    sys.path.insert(0, aplicativo)
    from estudio import preparar
    from packages.memory import memoria_livre
    from packages.orchestration import turno
    from apps.studio.mesa_ui import ErroMesa

    mesa = preparar(Path.cwd() / "dados")
    controle = mesa.livre
    trava = Lock()
    assincrona = corte.startswith("async_")
    corte = corte.removeprefix("async_")
    extra = int(assincrona)
    fases = _FASES.copy()
    if assincrona:
        fases.insert(3, "preparacao")
    revisao = fases.index("revisao") + 1
    total = len(fases)

    def responder(prompt, modelo, cancelar):
        d = json.loads(prompt.rsplit("\n", 1)[-1])
        fase = d["etapa"]
        if fase == "preparacao":
            assert set(d["material"]) == {"plano"}
        if fase == "revisao":
            assert d["material"].get("preparacao") == ("CriteriosX" if assincrona else None)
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
        texto = dict(plano="1|EntradaX\n2|SaidaX", parecer="ParecerX", preparacao="CriteriosX", revisao="AjustarX",
                     correcao="AjustadoX", final="FinalX")[fase]
        return texto, int(fase == "revisao"), 17, 5

    patch("packages.providers.assinaturas._cliente", side_effect=AssertionError).start()
    patch.object(turno, "_enviar", turno.processar).start()
    modelos = ["sonnet", "gpt-teste", "gemini-4-hydrogen-low"]
    for nome, modelo in zip(("claude", "assinaturas", "antigravity"), modelos):
        sufixo = "_chatgpt" if nome == "assinaturas" else ""
        patch(f"packages.providers.{nome}.modelos{sufixo}", return_value=[modelo]).start()
        patch(f"packages.providers.{nome}.responder{sufixo}", side_effect=responder).start()

    if modo == "cortar":
        c = mesa.executar(dict(acao="equipe_mista", versao=0))
        quadros = {a["id"]: dict(provedor=a["provedor"], modelo=m, teto=t, confirmado=True)
                   for a, m, t in zip(c["agentes"], modelos, (2, 2, 3 + extra))}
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
            with trava:
                entregas += 1
                if corte == "parcial" and entregas == 2 + extra:
                    os._exit(77)
                if corte == "pareceres" and entregas == revisao - 1:
                    os._exit(77)
                if corte in ("plano", "revisao", "correcao", "final") and fases[seq-1] == corte:
                    os._exit(77)

        def antes_commit(db, seq, *args):
            confirmado(db, seq, *args)
            if corte == "incerta" and seq == revisao:
                os._exit(77)

        controle._reservar_lote = apos_reserva
        controle._fechar = apos_commit
        memoria_livre.confirmar = antes_commit
        if corte == "parcial":
            # A reserva de Caio fica intacta enquanto os demais confirmam seus recibos.
            original = turno._enviar
            def suspender(ctrl, seq, pacote):
                if seq == 3:
                    Event().wait(45)
                    raise AssertionError
                original(ctrl, seq, pacote)
            turno._enviar = suspender
        controle.executar(dict(acao="coordenar", canal="grupo", id=g["id"], destino=g["membros"][2],
                               versao=c["versao"], perfis=quadros, autorizo=True, texto="PedidoX", teto=total, maximo=total,
                               **({"assincrona": True} if assincrona else {})))
        raise AssertionError("O corte esperado não ocorreu.")

    c = mesa.executar(dict(acao="catalogo"))
    canal = dict(canal="grupo", id=c["grupos"][0]["id"])
    h = controle.executar(dict(acao="historico_livre", **canal))
    registro, = h["trocas"]
    assert registro["assincrona"] == assincrona
    esperadas = dict(reserva=0, plano=1, lote=1, parcial=2 + extra, pareceres=revisao-1,
                     revisao=revisao, correcao=total-1, final=total, incerta=revisao-1, em_curso=revisao-1)
    assert len(registro["respostas"]) == esperadas[corte]
    if corte == "parcial":
        assert [r["recibo"] for r in registro["respostas"]] == ([1, 2, 4] if assincrona else [1, 2])
    d = dict(acao="retomar_livre", **canal, rodada=registro["rodada"], versao=h["versao"], autorizo=True)
    if corte in _INCERTOS:
        def verificar_bloqueio(estado, pendente):
            atual = controle.executar(dict(acao="historico_livre", **canal))
            troca, = atual["trocas"]
            assert troca["estado"] == estado and troca["restantes"] == 0
            assert troca["respostas"] == registro["respostas"]
            uso = mesa.executar(dict(acao="catalogo"))["uso"]
            assert (uso["pendente"], uso["tentativas"], uso["sem_medicao"]) == (pendente, revisao, 1)
            assert (uso["entrada"], uso["saida"]) == (17*(revisao-1), 5*(revisao-1))
            with patch("packages.agents.livre._modelos", side_effect=AssertionError) as modelos:
                try:
                    controle.executar(dict(d, versao=atual["versao"]))
                except ErroMesa as erro:
                    assert str(erro) == "Esta rodada não admite novo despacho."
                else:
                    raise AssertionError("Uma tentativa incerta foi repetida.")
                modelos.assert_not_called()
            assert mesa.executar(dict(acao="catalogo"))["uso"] == uso

        if modo == "retomar":
            verificar_bloqueio("incerta", revisao)
            controle.executar(dict(acao="baixar_livre", pendente=revisao))
        verificar_bloqueio("bloqueada", 0)
        return
    r = controle.executar(d)
    assert not r["aviso"] and [a["etapa"] for a in r["respostas"]] == fases
    u = mesa.executar(dict(acao="catalogo"))["uso"]
    assert (u["tentativas"], u["pendente"], u["entrada"], u["saida"]) == (total, 0, 17*total, 5*total)
    # Uma nova abertura após o último commit precisa ser só uma leitura.
    with patch("packages.agents.livre._modelos", side_effect=AssertionError):
        repetido = preparar(Path.cwd() / "dados").livre.executar(d)
        respostas = repetido["respostas"]
        assert [x["recibo"] for x in respostas] == list(range(1, total+1))
        assert [x["etapa"] for x in respostas] == fases
        assert respostas[-1]["texto"] == "FinalX"
        assert all(x in respostas for x in registro["respostas"])
    for arquivo in Path("dados").rglob("*"):
        if arquivo.is_file():
            assert all(p not in arquivo.read_bytes() for p in (b"PedidoX", b"FinalX", b"ParecerX", b"AjustadoX", b"CriteriosX"))


def validar():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.empacotar_estudio import montar
    with TemporaryDirectory() as raiz:
        app = Path(raiz) / "estudio.pyz"
        app.write_bytes(montar())
        print("SHA256", sha256(app.read_bytes()).hexdigest(), flush=True)
        for corte in (*_CORTES, *("async_" + k for k in _CORTES)):
            base = corte.removeprefix("async_")
            pasta = Path(raiz) / corte
            pasta.mkdir()
            env = dict.fromkeys(("HOME", "TEMP", "TMP", "TMPDIR", "USERPROFILE", "APPDATA", "LOCALAPPDATA"), str(pasta))
            env["SystemRoot"] = os.environ["SystemRoot"]
            processos = [("cortar", 77), ("retomar", 0)]
            if base in _INCERTOS:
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
            if corte != base:
                esperado.insert(3, "preparacao gemini-4-hydrogen-low")
            if base in _INCERTOS:
                esperado = esperado[:-2]
            chamadas = (pasta / "chamadas").read_text("ascii").splitlines()
            assert Counter(chamadas) == Counter(esperado), corte
            print("OK", corte, len(chamadas), "chamadas, nenhuma repetida", flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        validar()
    else:
        filho(*sys.argv[1:])
