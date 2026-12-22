"""Regressão de interface com perfil e chave descartáveis, sem rede de provedores."""
import os
from pathlib import Path
import subprocess
import sys
import time
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from estudio import Estudio, navegador, preparar
from packages.orchestration.rotinas import Rotinas


class PerfilTemporario(TemporaryDirectory):
    def cleanup(self):
        # Subprocessos do Edge podem liberar o perfil após o processo principal.
        prazo = time.monotonic() + 10
        while True:
            try:
                return super().cleanup()
            except PermissionError as erro:
                if getattr(erro, "winerror", None) != 32 or time.monotonic() >= prazo:
                    raise
                time.sleep(0.2)


def preparar_desktop(pasta):
    base = Path(pasta) / "WOLF" / "Desktop"
    base.mkdir(parents=True)
    return preparar(base / "dados-estudio-18", desktop=True)


def main():
    if sys.argv[1:] not in ([], ["--rotinas"], ["--computador"], ["--vm"]):
        raise SystemExit("Use --rotinas para verificar o painel de rotinas.")
    modo = "--desktop-rotinas" if sys.argv[1:] else "--desktop-limites"
    if sys.argv[1:] == ["--computador"]:
        modo = "--desktop-computador"
    if sys.argv[1:] == ["--vm"]:
        modo = "--desktop-vm"
    with PerfilTemporario(dir=ROOT / ".private") as pasta, patch.dict(os.environ, LOCALAPPDATA=pasta), \
            patch("packages.providers.modelos_http._trocar", side_effect=AssertionError) as rede, \
            patch("packages.orchestration.turno._enviar", side_effect=AssertionError) as envio, \
            Estudio(preparar_desktop(pasta), desktop=True) as servidor:
        if modo == "--desktop-computador":
            servidor.computador.app._oculto = True
            servidor.computador.leitor._oculto = True
        t = Thread(target=servidor.atender)
        t.start()
        try:
            subprocess.run(["node", str(ROOT / "ensaios/estudio.cjs"), navegador(), str(Path(pasta)/"perfil"),
                            pasta, modo], cwd=pasta, timeout=260 if modo == "--desktop-vm" else 110, check=True,
                           input=(servidor.origem + "/#" + servidor.chave).encode())
            rede.assert_not_called()
            envio.assert_not_called()
        finally:
            servidor.fim = True
            t.join()
            if modo == "--desktop-vm":
                from packages.computer import maquina053 as m
                maquinas = servidor.computador.maquinas
                maquinas.fechar()
                cli, op = m._cliente(pasta)
                for agente in maquinas.sessoes:
                    marca, _ = m._perfil(agente)
                    nome = "wolf-vm053-" + marca
                    rotulo = "label=" + m._ROTULO + "=" + marca
                    if m._chamar(cli, op, ["volume", "ls", "-q", "--filter", rotulo], time.monotonic()+10) == nome.encode():
                        m._chamar(cli, op, ["volume", "rm", nome], time.monotonic()+10)
            if modo == "--desktop-rotinas":
                servico = Rotinas()
                servico.executar({"acao": "parar"})
                for _ in range(100):
                    estado = servico.executar({"acao": "painel"})
                    if not estado["executor"] and not estado["supervisor"]:
                        break
                    time.sleep(.1)
                else:
                    raise RuntimeError("O supervisor de teste não parou no prazo.")


if __name__ == "__main__":
    main()
