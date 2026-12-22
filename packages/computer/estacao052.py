"""Estação pessoal com disco Docker por instalação/agente. Não é uma VM.

Um contêiner sem rede por operação. O programa é fixo e o texto da nota
circula cifrado pelo stdin. O acesso administrativo ao daemon é privilegiado.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import secrets
from subprocess import SubprocessError
from tempfile import TemporaryDirectory
from threading import Event, Lock
from time import monotonic
from uuid import UUID

from packages.computer.ambientes051 import _cliente, _chamar, _descartar, _IMAGEM, _LIMITES
from packages.core.caminhos import caminho_local
from packages.security.protecao_local import abrir, selar


# SQLite decide a versão e o recibo na mesma transação, inclusive entre processos.
# O volume em /tmp herda o modo 1777 do diretório da imagem. A raiz segue somente leitura.
_PROGRAMA = """
import os, signal, sqlite3, sys
signal.alarm(10)
os.umask(0o077)
if os.getuid()!=65534 or os.getgid()!=65534 or not os.path.ismount('/tmp'):
    sys.exit(1)
entrada = sys.stdin.buffer.read(2049)
if not 1 <= len(entrada) <= 2048:
    sys.exit(1)
if not os.path.exists('/tmp/estacao'):
    os.mkdir('/tmp/estacao', 0o700)
os.chdir('/tmp/estacao')
db = sqlite3.connect('nota.sqlite', timeout=2)
db.execute('PRAGMA trusted_schema=OFF')
db.execute('PRAGMA synchronous=FULL')
db.execute('PRAGMA secure_delete=ON')
db.execute('BEGIN IMMEDIATE')
db.execute('CREATE TABLE IF NOT EXISTS nota (n INTEGER PRIMARY KEY CHECK(n=1), rev INTEGER, id TEXT, dados BLOB)')
db.execute('CREATE TABLE IF NOT EXISTS recibos (id TEXT PRIMARY KEY)')
rev, chave, bloco = db.execute('SELECT rev,id,dados FROM nota WHERE n=1').fetchone() or (0, '', b'')
if entrada != b'ler':
    base, pedido, novo = entrada.split(b' ', 2)
    if rev == int(base):
        chave = pedido.decode('ascii')
        db.execute('INSERT INTO recibos VALUES(?)', (chave,))
        rev += 1
        bloco = novo
        db.execute('INSERT OR REPLACE INTO nota VALUES(1,?,?,?)', (rev,chave,bloco))
db.commit()
db.close()
sys.stdout.buffer.write(str(rev).encode() + b' ' + chave.encode('ascii') + b' ' + bloco + b'.')
"""
_ROTULO = "wolf.estacao052"


def _validar(ok):
    if not ok:
        raise ValueError("Confira a estação e reabra antes de repetir.")


def _perfil(agente):
    raiz = caminho_local(Path(os.environ["LOCALAPPDATA"]) / "WOLF" / "Desktop" / "estacoes052")
    raiz.mkdir(mode=0o700, parents=True, exist_ok=True)
    identidade = caminho_local(raiz / "instalacao")
    if not identidade.exists():
        tmp = raiz / secrets.token_hex(24)
        with tmp.open("xb") as f:
            f.write(secrets.token_bytes(32))
            f.flush()
            os.fsync(f.fileno())
        try:
            os.link(tmp, identidade)
        except FileExistsError:
            pass
        finally:
            tmp.unlink()
    _validar(identidade.stat().st_size == 32)
    marca = sha256(identidade.read_bytes() + agente.encode("ascii")).hexdigest()
    return marca, caminho_local(raiz / marca)


def _volume(chamar, marca, registro, criar):
    nome = "wolf-estacao-" + marca
    filtro = ["volume", "ls", "-q", "--filter", "name=^" + nome + "$"]
    atual = chamar(filtro)
    if not atual:
        # Um disco desaparecido exige conferência em vez de substituir a cópia por uma vazia.
        _validar(criar and not registro.exists())
        atual = chamar(["volume", "create", "--driver", "local", "--label", _ROTULO + "=" + marca, nome])
    _validar(atual == nome.encode("ascii"))
    info = chamar(["volume", "inspect", nome, "--format",
                   "{{.Name}} {{.Driver}} {{.Scope}} {{json .Options}} {{json .Labels}}"])
    prefixo = (nome + " local local null ").encode("ascii")
    _validar(info.startswith(prefixo) and json.loads(info[len(prefixo):]) == {_ROTULO: marca})
    if not registro.exists():
        _validar(criar)
        registro.touch(mode=0o600)
    return nome


def _entrada(marca, pedido):
    if pedido["acao"] == "abrir":
        return b"ler"
    revisao, chave = pedido["versao"], pedido["id"]
    contexto = f"estacao052:{marca}:{revisao+1}:{chave}".encode()
    bloco = selar(pedido["texto"].encode(), contexto)
    valor = f"{revisao} {chave} ".encode() + bloco
    _validar(len(valor) <= 2048)
    return valor


def _saida(marca, pedido, retorno):
    _validar(retorno.endswith(b"."))
    revisao, recibo, bloco = retorno[:-1].split(b" ", 2)
    chave = None
    n = int(revisao)
    _validar(0 <= n <= 2**31)
    if n:
        chave = recibo.decode("ascii")
        _validar(str(UUID(chave, version=4)) == chave)
        contexto = f"estacao052:{marca}:{n}:{chave}".encode()
        texto = abrir(bloco, contexto).decode()
        _validar(len(texto.encode()) <= 1000 and "\0" not in texto)
    else:
        _validar(not recibo and not bloco)
        texto = ""
    if pedido["acao"] == "salvar":
        _validar(n == pedido["versao"] + 1 and chave == pedido["id"] and texto == pedido["texto"])
    return dict(estado="aberta", versao=n, texto=texto)


def _operar(pedido, agente, parar):
    marca, registro = _perfil(agente)
    fim = monotonic() + 40
    with TemporaryDirectory(prefix="wolf-estacao-", ignore_cleanup_errors=True) as pasta:
        cli, opcoes = _cliente(pasta)

        def chamar(args, **kw):
            return _chamar(cli, opcoes, args, fim, parar=parar, **kw)

        _validar(chamar(["image", "inspect", _IMAGEM, "--format",
                         "{{.Os}} {{.Architecture}} {{json .Config.Volumes}}"]) == b"linux amd64 null")
        nome = _volume(chamar, marca, registro, pedido["acao"] == "abrir")
        entrada = _entrada(marca, pedido)
        marca_execucao = "wolf.execucao052=" + secrets.token_hex(24)
        identificador = b""
        try:
            novo = chamar(["create", *_LIMITES, "--label", marca_execucao,
                           "--mount", "type=volume,source=" + nome + ",target=/tmp",
                           _IMAGEM, "-I", "-B", "-S", "-c", _PROGRAMA])
            _validar(re.fullmatch(rb"[a-f0-9]{64}", novo))
            identificador = novo
            saida = chamar(["start", "-ai", novo.decode("ascii")], codigo=entrada)
            return _saida(marca, pedido, saida)
        finally:
            if not _descartar(cli, opcoes, marca_execucao, identificador):
                raise _Incerto()


class _Incerto(Exception):
    pass


def _painel(estado):
    return dict(estado=estado, versao=0, texto="")


class Estacoes:
    """O chamador identifica o perfil no catálogo. O pedido não escolhe o disco."""

    def __init__(self):
        self._trava = Lock()
        self._fechado = False
        self._ativas = {}
        self._estado = {}

    def _parar(self, agente):
        evento = self._ativas.get(agente)
        if evento:
            evento.set()
        self._estado.pop(agente, None)

    def parar(self):
        with self._trava:
            for evento in self._ativas.values():
                evento.set()
            self._estado.clear()

    def fechar(self):
        with self._trava:
            self._fechado = True
        self.parar()

    def executar(self, pedido, agente):
        if type(agente) is not str or not re.fullmatch("[0-9a-f]{32}", agente):
            raise PermissionError("Agente inválido.")
        _validar(type(pedido) is dict)
        acao = pedido.get("acao")
        with self._trava:
            _validar(not self._fechado)
            if acao in ("estado", "parar"):
                _validar(pedido.keys() == {"acao"})
                if acao == "parar":
                    self._parar(agente)
                if agente in self._ativas:
                    return _painel("ocupada")
                return dict(self._estado.get(agente, _painel("fechada")))
            _validar(pedido.get("confirmar") is True)
            if acao == "abrir":
                _validar(pedido.keys() == {"acao", "confirmar"})
            else:
                _validar(acao == "salvar" and pedido.keys() == {"acao", "confirmar", "id", "versao", "texto"})
                _validar(type(pedido["id"]) is str and str(UUID(pedido["id"], version=4)) == pedido["id"])
                _validar(type(pedido["versao"]) is int and 0 <= pedido["versao"] < 2**31)
                _validar(type(pedido["texto"]) is str and len(pedido["texto"].encode()) <= 1000
                         and "\0" not in pedido["texto"])
            if agente in self._ativas:
                return _painel("ocupada")
            _validar(len(self._ativas) < 2)
            if acao == "salvar":
                _validar(self._estado.get(agente, {}).get("estado") == "aberta")
            self._ativas[agente] = evento = Event()
        resposta = _painel("incerto")
        try:
            resposta = _operar(pedido.copy(), agente, evento)
        except _Incerto:
            pass
        except (OSError, RuntimeError, ValueError, SubprocessError, KeyError):
            if acao == "abrir":
                resposta = _painel("indisponivel")
        finally:
            with self._trava:
                self._ativas.pop(agente)
                if evento.is_set():
                    resposta = _painel("incerto" if acao == "salvar" or resposta["estado"] == "incerto" else "fechada")
                if not self._fechado:
                    self._estado[agente] = resposta
        return dict(resposta)
