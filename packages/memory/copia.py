"""Cópia local v1 da fila sintética. O manifesto nunca escolhe caminhos."""

from contextlib import closing
from hashlib import file_digest
import json
from pathlib import Path
import os
from shutil import copyfile
import sqlite3
from tempfile import TemporaryDirectory

from packages.core.caminhos import caminho_local, verificar_entrada
from packages.core.identidade import chave_registro, validar_identificador
from packages.memory import inventario
from packages.orchestration.fila import Fila
from packages.security import acesso, cofre


def _exigir(condicao):
    if not condicao:
        raise ValueError("Cópia incompleta, incompatível ou alterada.")


def _manifesto(pasta, arquivos, escopo):
    resumos = {}
    for nome in sorted(arquivos):
        with (pasta / nome).open("rb") as f:
            resumos[nome] = file_digest(f, "sha256").hexdigest()
    return json.dumps(dict(versao=1, escopo=escopo, sha256=resumos), sort_keys=True).encode("utf-8")


def salvar(fila: Fila, destino: Path) -> dict:
    with fila._conexao("copiar", "copiar") as db:
        if acesso.protegido(db):
            raise PermissionError("Use uma cópia cifrada para projetos protegidos.")
        return _salvar(fila, db, destino)


def _salvar(fila, db, destino):
    destino = caminho_local(destino)
    _exigir(not destino.exists() and not destino.is_relative_to(caminho_local(fila.pasta)))
    arquivos = inventario.listar_bancos(fila.pasta, ativo=True)
    inventario.conferir_catalogo(db, fila.escopo, arquivos)
    with TemporaryDirectory(dir=destino.parent) as tmp:
        raiz = Path(tmp)
        pasta = raiz / fila.pasta.name
        pasta.mkdir(mode=0o700)
        for nome in arquivos:
            alvo = pasta / nome
            alvo.parent.mkdir(parents=True, exist_ok=True)
            uri = (fila.pasta / nome).as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True)) as fonte, closing(sqlite3.connect(alvo)) as copia:
                fonte.backup(copia)
        info = inventario.validar_projeto(raiz, fila.escopo, arquivos)
        saida = raiz / "copia"
        saida.mkdir(mode=0o700)
        dados = saida / "dados"
        for nome in arquivos:
            (dados / nome).parent.mkdir(parents=True, exist_ok=True)
            (pasta / nome).rename(dados / nome)
        (saida / "manifesto.json").write_bytes(_manifesto(dados, arquivos, fila.escopo))
        _exigir(not destino.exists())
        saida.rename(destino)
        return info


def restaurar(origem: Path, raiz: Path, organizacao: str, projeto: str) -> dict:
    escopo = (validar_identificador(organizacao), validar_identificador(projeto))
    origem, raiz = caminho_local(origem), caminho_local(raiz)
    _exigir(not raiz.is_relative_to(origem) and (not raiz.exists() or not any(raiz.iterdir())))
    _exigir({p.name for p in origem.iterdir()} == {"manifesto.json", "dados"})
    dados, manifesto = origem / "dados", origem / "manifesto.json"
    verificar_entrada(dados)
    verificar_entrada(manifesto)
    arquivos = inventario.listar_bancos(dados)
    with TemporaryDirectory(dir=raiz.parent) as tmp:
        pasta = Path(tmp) / ("projeto-" + chave_registro(escopo))
        pasta.mkdir(mode=0o700)
        for nome in arquivos:
            (pasta / nome).parent.mkdir(parents=True, exist_ok=True)
            copyfile(dados / nome, pasta / nome)
        esperado = _manifesto(pasta, arquivos, escopo)
        _exigir(manifesto.stat().st_size == len(esperado) and manifesto.read_bytes() == esperado)
        info = inventario.validar_projeto(Path(tmp), escopo, arquivos)
        raiz.mkdir(mode=0o700, exist_ok=True)
        _exigir(not any(raiz.iterdir()))
        pasta.rename(raiz / pasta.name)
        return info


def salvar_cifrada(fila, destino, senha):
    with fila._conexao("copiar", "copiar_cifrada") as db:
        destino = caminho_local(destino)
        _exigir(destino.suffix.lower() == ".wolf" and not destino.exists()
                and not destino.is_relative_to(caminho_local(fila.pasta)))
        if not cofre.disponivel():
            raise RuntimeError("Cifra local indisponível.")
        with TemporaryDirectory(prefix="wolf-recuperacao-") as tmp:
            pasta = Path(tmp) / "copia"
            info = _salvar(fila, db, pasta)
            conteudo = cofre.cifrar_pasta(pasta, senha)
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
    with cofre.abrir_temporaria(origem, senha) as pasta:
        return restaurar(pasta, raiz, organizacao, projeto)
