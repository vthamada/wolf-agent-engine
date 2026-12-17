"""Instalação lateral, migração em cópia e restauração offline do WOLF Estúdio."""
from argparse import ArgumentParser
from contextlib import contextmanager, closing, nullcontext
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sqlite3
import sys
from zipfile import ZipFile

VERSAO = 18
_V17 = "ae4783e0692ece8e5e8b9dc0a37896723a17d2d53e30d1465d038519ce9d3064"
_V16 = "d21327dbd0d4616224eaefac58454ca0401f4ec870d3ba3c4bee0cc7fb383c7b"
_DADOS = f"dados-estudio-{VERSAO}"
_V15 = "7758f71c3f93a6fd5417df2f13a5facbaec57a6ff45c629dc7b63e4ff825bffd"
_V14 = "233a81cebb8ecf39aee6e2db5d55d536d0872f3b6cad7dea119617f23d7363a3"
_MARCA = "WOLF-FORMATO"
_APP = "WOLF-Estudio.pyz"
_ANTIGO = "e55278b73fcf9a896db728c93971c930fb59f4fe49ae29ab3a10812def4e4958"
_ARQUIVOS = (_APP, "Abrir WOLF.cmd", "LEIA-ME.txt")


def _exigir(ok):
    if not ok:
        raise ValueError("Pacote, cópia ou versão indisponível. Preserve a instalação anterior.")


def _local(alvo):
    p = Path(alvo).absolute()
    _exigir(".." not in p.parts and not any(x.is_symlink() or x.is_junction() for x in (p, *p.parents)))
    _exigir(not p.exists() or p.is_dir() or (p.is_file() and p.stat().st_nlink == 1))
    return p


def _hash(b):
    return sha256(b).hexdigest()


def _ler(p, teto=32*1024*1024):
    _exigir(_local(p).is_file() and p.stat().st_size <= teto)
    return p.read_bytes()


def _escrever(p, dados):
    with p.open("xb") as f:
        f.write(dados)


def _marca(p, versao=VERSAO):
    app = _local(p / _APP)
    return f"{versao} {_hash(_ler(app)) if app.exists() else 'fontes'}".encode()


def _versao(soma):
    return {_ANTIGO: 13, _V14: 14, _V15: 15, _V16: 16, _V17: 17}.get(soma, VERSAO)


def _dados(versao):
    return "dados-estudio" if versao == 13 else f"dados-estudio-{versao}"


@contextmanager
def sessao(pasta, *, versao=VERSAO):
    """Mantém exclusividade entre janelas que respeitam o formato atual."""
    dados = _local(pasta)
    raiz = dados.parent
    _exigir(14 <= versao <= VERSAO and dados.name == _dados(versao))
    _exigir(not any((raiz / _dados(v)).exists() for v in range(13, VERSAO + 1) if v != versao))
    trava = _local(raiz / "WOLF-sessao.sqlite")
    with closing(sqlite3.connect(trava, timeout=0)) as db:
        db.execute("BEGIN EXCLUSIVE")
        registro = _local(raiz / _MARCA)
        if not registro.exists():
            _exigir(versao == VERSAO and not dados.exists())
            _escrever(registro, _marca(raiz))
        _exigir(_ler(registro, 128) == _marca(raiz, versao))
        yield


def _pacote(arquivo, digest):
    dados = _ler(Path(arquivo))
    _exigir(_hash(dados) == digest.lower())
    with ZipFile(BytesIO(dados)) as z:
        _exigir(sorted(z.namelist()) == sorted((*_ARQUIVOS, "SHA256SUMS.txt")))
        _exigir(all(0 < i.file_size <= 32*1024*1024 for i in z.infolist()))
        itens = {nome: z.read(nome) for nome in _ARQUIVOS}
        _exigir(z.read("SHA256SUMS.txt") == "".join(f"{_hash(b)}  {n}\n" for n, b in itens.items()).encode())
        itens["SHA256SUMS.txt"] = z.read("SHA256SUMS.txt")
    with ZipFile(BytesIO(itens[_APP])) as app:
        caminhos = ("apps/desktop/atualizacao.py", "wolf_local/atualizacao.py")
        encontrados = [n for n in app.namelist() if n in caminhos]
        _exigir(len(encontrados) == 1)
        nome = encontrados[0]
        _exigir(app.namelist().count(nome) == 1 and app.getinfo(nome).file_size <= 100000)
        _exigir(f"\nVERSAO = {VERSAO}\n".encode() in app.read(nome).replace(b"\r\n", b"\n"))
    return itens


def _inventario(raiz):
    """Somente diretório de dados offline, sem arquivos de transações incompletas."""
    _exigir(_local(raiz).is_dir())
    arquivos = {}
    for p in raiz.rglob("*"):
        _local(p)
        if p.is_file():
            _exigir(not p.name.endswith(("-wal", "-shm", "-journal")))
            arquivos[p.relative_to(raiz)] = _hash(_ler(p, 256*1024*1024))
    _exigir(arquivos)
    return arquivos


def _copiar(origem, destino, inventario):
    destino.mkdir()
    for nome, digest in inventario.items():
        dados = _ler(origem / nome, 256*1024*1024)
        _exigir(_hash(dados) == digest)
        (destino / nome).parent.mkdir(parents=True, exist_ok=True)
        _escrever(destino / nome, dados)
    _exigir(_inventario(destino) == inventario == _inventario(origem))


def _total(itens):
    h = sha256()
    for nome in sorted(itens):
        h.update(nome.as_posix().encode() + b"\0" + itens[nome].encode())
    return h.hexdigest()


def _verificar(pasta):
    for banco in pasta.rglob("*.sqlite"):
        with closing(sqlite3.connect(banco.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            _exigir(db.execute("PRAGMA quick_check").fetchall() == [("ok",)])
            if db.execute("SELECT 1 FROM sqlite_schema WHERE name='trabalhador'").fetchone():
                _exigir(not db.execute("SELECT 1 FROM trabalhador WHERE dono IS NOT NULL").fetchone())
    from estudio import preparar
    from packages.orchestration.servico import Servico
    mesa = preparar(pasta)
    catalogo = mesa.executar(dict(acao="catalogo"))
    _exigir(not catalogo["uso"]["pendente"])
    servico = Servico(mesa.livre.catalogo.arquivo.parent)
    if servico.painel()["saude"] != "desativado":
        servico.parar()
    return catalogo["uso"]["tentativas"]


def _independentes(*pastas):
    for i, p in enumerate(pastas):
        _exigir(p.parent.is_dir())
        for outra in pastas[:i]:
            _exigir(not p.is_relative_to(outra) and not outra.is_relative_to(p))


def _instalar(destino, itens, dados=None, validar=None):
    destino.mkdir()
    marca = destino / _MARCA
    _escrever(marca, b"incompleta")
    for nome, b in itens.items():
        _escrever(destino / nome, b)
    if dados is not None:
        _copiar(dados, destino / _DADOS, _inventario(dados))
        _verificar(destino / _DADOS)
    if validar:
        validar()
    pronta = destino / "formato.novo"
    _escrever(pronta, _marca(destino))
    pronta.replace(marca)


def instalar(pacote, digest, destino):
    _instalar(_local(destino), _pacote(pacote, digest))


def atualizar(pacote, digest, origem, destino, backup):
    """Retorna a soma da cópia prévia. Não seleciona instalação nem inicia processos."""
    origem, destino, backup = map(_local, (origem, destino, backup))
    _independentes(origem, destino, backup)
    _exigir(not destino.exists() and not backup.exists())
    itens = _pacote(pacote, digest)
    soma = _hash(_ler(origem / _APP))
    versao = _versao(soma)
    dados = origem / _dados(versao)
    with nullcontext() if versao == 13 else sessao(dados, versao=versao):
        inventario = _inventario(dados)
        backup.mkdir()
        for nome in (*_ARQUIVOS, "SHA256SUMS.txt"):
            _escrever(backup / nome, _ler(origem / nome))
        if versao != 13:
            _escrever(backup / _MARCA, _ler(origem / _MARCA, 128))
        _copiar(dados, backup / dados.name, inventario)
        copia = _inventario(backup)
        def verificar_origem():
            _exigir(copia == _inventario(backup) and inventario == _inventario(dados))
        _instalar(destino, itens, backup / dados.name, verificar_origem)
        return _total(copia)


def restaurar(backup, digest, destino):
    backup, destino = map(_local, (backup, destino))
    _independentes(backup, destino)
    inventario = _inventario(backup)
    _exigir(_total(inventario) == digest.lower())
    soma = _hash(_ler(backup / _APP))
    versao = _versao(soma)
    if versao != 13:
        _exigir(_ler(backup / _MARCA, 128) == _marca(backup, versao))
    nome = _dados(versao)
    _exigir((backup / nome).is_dir())
    _copiar(backup, destino, inventario)


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("acao", choices=("instalar", "atualizar", "restaurar"))
    parser.add_argument("entrada", type=Path, help="ZIP de distribuição ou pasta de backup")
    parser.add_argument("destino", type=Path)
    parser.add_argument("--sha256", required=True, help="Soma previamente conferida fora do pacote")
    parser.add_argument("--origem", type=Path)
    parser.add_argument("--backup", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.acao == "atualizar":
            _exigir(args.origem and args.backup)
            recibo = atualizar(args.entrada, args.sha256, args.origem, args.destino, args.backup)
            print("SHA-256 da cópia", recibo)
        else:
            _exigir(not args.origem and not args.backup)
            (instalar if args.acao == "instalar" else restaurar)(args.entrada, args.sha256, args.destino)
        print("Pasta pronta. Confira os recibos antes de iniciar missões.")
    except Exception:
        parser.exit(1, "Não foi possível concluir. Mantenha a origem e não abra o destino incompleto.\n")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    main()
