"""Arquivo de recuperação local. Só materializa nomes conhecidos após autenticar o conjunto."""

from io import BytesIO
import os
from pathlib import Path
from struct import Struct
from tempfile import TemporaryDirectory

from packages.security import cifra
from packages.memory.copia import _arquivos, _BANCO, _exigir, _salvar, restaurar
from packages.core.caminhos import caminho_local


# Cada entrada tem dois tamanhos em bytes, nome ASCII e conteúdo sem compressão.
_ENTRADA = Struct(">HI")
_MANIFESTO = "manifesto.json"


def _empacotar(pasta):
    dados = pasta / "dados"
    arquivo = BytesIO()
    for nome in [_MANIFESTO, *sorted(_arquivos(dados))]:
        origem = (pasta if nome == _MANIFESTO else dados) / nome
        tamanho = origem.stat().st_size
        _exigir(0 < tamanho <= cifra.MAX_CLARO - arquivo.tell() - _ENTRADA.size - len(nome))
        arquivo.write(_ENTRADA.pack(len(nome), tamanho))
        arquivo.write(nome.encode("ascii"))
        with origem.open("rb") as f:
            parte = f.read(tamanho + 1)
        _exigir(len(parte) == tamanho)
        arquivo.write(parte)
    return arquivo.getvalue()


def _abrir(conteudo, pasta):
    arquivo = BytesIO(conteudo)
    anterior = None
    while arquivo.tell() < len(conteudo):
        cabecalho = arquivo.read(_ENTRADA.size)
        _exigir(len(cabecalho) == _ENTRADA.size)
        n, tamanho = _ENTRADA.unpack(cabecalho)
        _exigir(0 < n <= 160 and tamanho > 0 and arquivo.tell() + n + tamanho <= len(conteudo))
        nome = arquivo.read(n).decode("ascii")
        if anterior is None:
            _exigir(nome == _MANIFESTO)
            destino = pasta / _MANIFESTO
            anterior = ""
        else:
            _exigir(_BANCO.fullmatch(nome) and nome > anterior and tamanho >= 512)
            anterior = nome
            destino = pasta / "dados" / nome
            destino.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with destino.open("xb") as f:
            f.write(arquivo.read(tamanho))
    _exigir(anterior)


def salvar_cifrada(fila, destino, senha):
    with fila._conexao("copiar", "copiar_cifrada") as db:
        destino = caminho_local(destino)
        _exigir(destino.suffix.lower() == ".wolf" and not destino.exists()
                and not destino.is_relative_to(caminho_local(fila.pasta)))
        if not cifra.disponivel():
            raise RuntimeError("Cifra local indisponível.")
        with TemporaryDirectory(prefix="wolf-recuperacao-") as tmp:
            pasta = Path(tmp) / "copia"
            info = _salvar(fila, db, pasta)
            conteudo = cifra.cifrar(_empacotar(pasta), senha)
        # Publicar somente o arquivo integral. O destino nunca recebe SQLite em claro.
        with TemporaryDirectory(dir=destino.parent) as tmp:
            pronto = Path(tmp) / "copia.wolf"
            with pronto.open("xb") as arquivo:
                arquivo.write(conteudo)
                arquivo.flush()
                os.fsync(arquivo.fileno())
            pronto.rename(destino)  # Em Windows, rename recusa destino existente.
        return info


def restaurar_cifrada(origem, raiz, organizacao, projeto, senha):
    origem = caminho_local(origem)
    _exigir(origem.suffix.lower() == ".wolf" and origem.is_file()
            and 0 < origem.stat().st_size <= cifra.MAX_CIFRADO)
    with origem.open("rb") as arquivo:
        conteudo = cifra.decifrar(arquivo.read(cifra.MAX_CIFRADO + 1), senha)
    with TemporaryDirectory(prefix="wolf-recuperacao-") as tmp:
        _abrir(conteudo, Path(tmp))
        return restaurar(Path(tmp), raiz, organizacao, projeto)
