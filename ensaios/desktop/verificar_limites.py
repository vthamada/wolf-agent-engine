"""Regressão de interface com perfil e chave descartáveis, sem rede de provedores."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from estudio import Estudio, navegador, preparar


def main():
    if sys.argv[1:] not in ([], ["--rotinas"]):
        raise SystemExit("Use --rotinas para verificar o painel de rotinas.")
    modo = "--desktop-rotinas" if sys.argv[1:] else "--desktop-limites"
    with TemporaryDirectory(dir=ROOT / ".private") as pasta, patch.dict(os.environ, LOCALAPPDATA=pasta), \
            patch("wolf_local.modelos_http._trocar", side_effect=AssertionError) as rede, \
            patch("wolf_local.turno._enviar", side_effect=AssertionError) as envio, \
            Estudio(preparar(Path(pasta) / "dados", desktop=True), desktop=True) as servidor:
        t = Thread(target=servidor.atender)
        t.start()
        try:
            subprocess.run(["node", str(ROOT / "ensaios/estudio.cjs"), navegador(), str(Path(pasta)/"perfil"),
                            pasta, modo], cwd=pasta, timeout=110, check=True,
                           input=(servidor.origem + "/#" + servidor.chave).encode())
            rede.assert_not_called()
            envio.assert_not_called()
        finally:
            servidor.fim = True
            t.join()


if __name__ == "__main__":
    main()
