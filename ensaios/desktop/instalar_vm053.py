"""Provisionamento local opcional, sem rede. Nunca sobrescreve uma instalação."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from packages.core.caminhos import caminho_local
from packages.computer.maquina053 import _arquivos, conferir


def instalar():
    destino = caminho_local(Path(os.environ["LOCALAPPDATA"]) / "WOLF" / "Desktop" / "vm053")
    destino.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    with TemporaryDirectory(dir=destino.parent) as p:
        pasta = Path(p) / "vm053"
        pasta.mkdir(mode=0o700)
        (pasta / "linux053").mkdir(mode=0o700)
        instalado = destino.exists()
        for origem, soma in _arquivos():
            nome = origem.relative_to(ROOT / ".private")
            arquivo = caminho_local(destino / nome if instalado else origem)
            if not arquivo.is_file() or not 0 < arquivo.stat().st_size <= 240000000:
                raise ValueError("Arquivo local inválido.")
            dados = conferir(arquivo.read_bytes(), soma)
            if not instalado:
                (pasta / nome).write_bytes(dados)
        if not instalado:
            pasta.rename(destino)
        return not instalado


if __name__ == "__main__":
    if sys.argv[1:] != ["--instalar"]:
        raise SystemExit("Use --instalar para habilitar a imagem local neste perfil.")
    if sys.platform == "linux":
        from packages.platforms.linux051 import preparar
        preparar()
    elif sys.platform != "win32":
        raise SystemExit("Sistema sem suporte.")
    try:
        print("Imagem instalada." if instalar() else "Imagem já instalada e conferida.")
    except Exception:
        raise SystemExit("Confira os arquivos, as somas da revisão e o perfil local.") from None
