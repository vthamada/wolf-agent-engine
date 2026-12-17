"""Navegação assistida no Edge real com páginas em memória, sem rede de sites."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from estudio import Estudio, navegador
from ensaios.desktop.verificar_limites import preparar_desktop


def main():
    paginas = {
        "https://leitura.example/": """<p>Texto público &lt;img src='x'&gt;</p>
            <a href="/guia">Guia</a><a href="/ajuda">Ajuda</a>
            <a href="https://outra.example">Fora</a><script>throw Error()</script>""",
        "https://leitura.example/guia": "<p>Parte dois</p>",
    }

    def ler(url, conferir):
        conferir()
        return "text/html", paginas[url]

    with TemporaryDirectory(dir=ROOT / ".private") as pasta, patch.dict(os.environ, LOCALAPPDATA=pasta), \
            patch("packages.browser.navegador049._baixar", side_effect=ler) as leitor, \
            patch("packages.providers.modelos_http._trocar", side_effect=AssertionError) as rede, \
            patch("packages.orchestration.turno._enviar", side_effect=AssertionError) as envio, \
            Estudio(preparar_desktop(pasta), desktop=True) as servidor:
        t = Thread(target=servidor.atender)
        t.start()
        try:
            subprocess.run(["node", str(ROOT / "ensaios/estudio.cjs"), navegador(), str(Path(pasta)/"perfil"),
                            pasta, "--desktop-navegacao"], cwd=pasta, timeout=110, check=True,
                           input=(servidor.origem + "/#" + servidor.chave).encode())
            rede.assert_not_called()
            envio.assert_not_called()
            if [c.args[0] for c in leitor.call_args_list] != list(paginas):
                raise RuntimeError("Houve consulta ausente, fora de escopo ou repetida.")
            print("OK duas leituras sem duplicação")
        finally:
            servidor.fim = True
            t.join()


if __name__ == "__main__":
    main()
