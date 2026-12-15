"""Exercícios de continuidade em Windows. Não reinicia o sistema nem instala serviços."""
from argparse import ArgumentParser
from contextlib import closing
from datetime import datetime, timezone
from getpass import getpass
from hashlib import sha256
import ctypes
import json
import os
from pathlib import Path
from secrets import token_urlsafe
import sqlite3
import subprocess
import sys
import time

from . import cifra, conhecimento, copia, custodia, protecao_local
from .consumo import Consumo, Rota
from .fila import Fila
from .operacao import _simular
from .servico import Servico


_ESCOPO = ("treino", "continuidade")
_AGENTE = ("continuidade", "equipe", "lia")
_CONTEXT = b"wolf-continuidade-16"
_META = 300


def _exigir(condicao):
    if not condicao:
        raise ValueError("Condição da prova não atendida.")


def _json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def _gravar(p, dados):
    with p.open("xb") as f:
        f.write(dados)
        f.flush()
        os.fsync(f.fileno())
    return sha256(dados).hexdigest()


def _ler(p):
    copia._local(p)
    _exigir(p.is_file() and p.stat().st_nlink == 1 and p.stat().st_size <= 16384)
    return p.read_bytes()


def _maquina(sal):
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
                        winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
        valor, tipo = winreg.QueryValueEx(k, "MachineGuid")
    _exigir(tipo == winreg.REG_SZ and len(valor) >= 32)
    return sha256(_json([sal, valor.lower()])).hexdigest()


def _uptime():
    obter = ctypes.WinDLL("kernel32", winmode=0x800).GetTickCount64
    obter.restype = ctypes.c_ulonglong
    return obter() // 1000


def _relatorio(inicio, corte, **resultados):
    tempo = (time.monotonic_ns() - inicio + 999999) // 1000000
    intervalo = int(time.time()) - corte
    _exigir(intervalo >= 0)
    return dict(sintetico=True, tempo_tecnico_ms=tempo, segundos_desde_marco=intervalo,
                meta_tecnica_segundos=_META, dentro_da_meta_tecnica=tempo <= _META*1000,
                confirmacoes_perdidas=0, **resultados)


class _Fonte:
    """A confirmação da fonte sobrevive à interrupção da transação do trabalhador."""
    def __init__(self, pasta, interromper=False):
        self.arquivo = pasta / "fonte.sqlite"
        self.interromper = interromper

    def _abrir(self):
        for fim in ("", "-journal", "-shm", "-wal"):
            p = copia._local(self.arquivo.with_name(self.arquivo.name + fim))
            _exigir(not p.exists() or (p.is_file() and p.stat().st_nlink == 1))
        db = sqlite3.connect(self.arquivo.as_uri() + "?mode=rw", uri=True)
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA synchronous=FULL")
        return db

    def executar(self, referencia, etapa, agente, dados):
        valor = _simular(etapa, agente, dados)
        with closing(self._abrir()) as db, db:
            db.execute("INSERT INTO respostas VALUES(?,?)", (referencia, valor))
        if self.interromper:
            os._exit(74)  # Somente no trabalhador descartável do preparo.
        return valor

    def consultar(self, referencia):
        with closing(self._abrir()) as db:
            r = db.execute("SELECT valor FROM respostas WHERE chave=?", (referencia,)).fetchone()
        return dict(referencia=referencia, valor=r[0]) if r else None

    def recibos(self):
        with closing(self._abrir()) as db:
            return dict(db.execute("SELECT chave,valor FROM respostas"))


def preparar(pasta):
    pasta = copia._local(pasta)
    pasta.mkdir(mode=0o700)
    sal = token_urlsafe(24)
    maquina = _maquina(sal)
    s = Servico(pasta)
    agora = int(time.time())
    s.autorizar("prova", "operador", "alpha", "evento",
                datetime.fromtimestamp(agora, timezone.utc),
                datetime.fromtimestamp(agora+86400, timezone.utc), 60, 1, confirmar=True)
    for nome in ("Nina", "Atlas"):
        s._fila().perfil(nome, "local")
    _exigir(s.evento("prova", "lote"))
    fonte = _Fonte(pasta)
    with closing(sqlite3.connect(fonte.arquivo)) as db, db:
        db.execute("CREATE TABLE respostas(chave TEXT PRIMARY KEY,valor INTEGER) STRICT")
    filho = """import sys
sys.path.insert(0,sys.argv[1])
from wolf_local.recuperacao import Path, Servico, _Fonte
raiz=Path(sys.argv[2])
Servico(raiz,fonte_local=_Fonte(raiz,True)).executar(ciclos=1)
"""
    r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", filho,
                        str(Path(__file__).resolve().parents[1]), pasta],
                       cwd=pasta, stdin=subprocess.DEVNULL, capture_output=True, timeout=45)
    recibos = fonte.recibos()
    _exigir(r.returncode == 74 and len(recibos) == 1)
    corte = int(time.time())
    meta = dict(sal=sal, maquina=maquina, corte=corte, validade=agora+86400, recibos=recibos)
    _gravar(pasta / "corte.bin", protecao_local.selar(_json(meta), _CONTEXT))
    return dict(sintetico=True, estado="aguarda_reinicio", chamadas=1, verificar_apos=corte+61,
                validade=meta["validade"])


def retomar(pasta):
    inicio = time.monotonic_ns()
    pasta = copia._local(pasta)
    meta = json.loads(protecao_local.abrir(_ler(pasta / "corte.bin"), _CONTEXT))
    agora = int(time.time())
    _exigir(meta["maquina"] == _maquina(meta["sal"]))
    if agora >= meta["validade"] or agora-meta["corte"] < 61 or _uptime()+2 >= agora-meta["corte"]:
        raise ValueError("Aguarde a janela de retomada e confirme o reinício da estação.")
    fonte = _Fonte(pasta)
    antes = fonte.recibos()
    _exigir(meta["recibos"].items() <= antes.items())
    s = Servico(pasta, fonte_local=fonte, relogio=time.time)
    _exigir(not s.evento("prova", "lote"))

    def ler():
        m, = s._fila().executar(dict(acao="estado"))["missoes"]
        return m

    m = ler()
    if m["estado"] == "incerta":
        _exigir(len(antes) == 1 and s.recuperar(m["id"], m["versao"]))
        m = ler()
    if m["estado"] == "pronta":
        _exigir(1 <= m["tentativas"] < 9)
        s.executar(ciclos=9-m["tentativas"])
    m = ler()
    depois = fonte.recibos()
    _exigir(antes.items() <= depois.items())
    _exigir((m["estado"], m["tentativas"], m["entregas"], m["resultado"], len(depois)) ==
            ("aprovacao", 9, 8, 14, 9))
    _exigir(any(x["estado"] == "aprovacao" for x in s.painel()["alertas"]))
    return _relatorio(inicio, meta["corte"], reinicio_detectado=True, chamadas=len(depois),
                      entregas=m["entregas"], resultado=m["resultado"], estado=m["estado"],
                      releitura=len(antes) == 9)


def _nota(fila, **dados):
    identidade = conhecimento.Identidade(*_ESCOPO, "equipe", "lia", True, "canal")
    return conhecimento.executar(fila.pasta, dados, identidade=identidade)["itens"]


def _somar(livro, chave):
    return livro.somar(_AGENTE, "missao", chave, dispositivo="treino", fonte="v1", valores=[4,-4])


def exportar(pasta, senha):
    raiz = copia._local(pasta)
    raiz.mkdir(mode=0o700)
    troca = raiz / "transferencia"
    troca.mkdir(mode=0o700)
    sal = token_urlsafe(24)
    maquina = _maquina(sal)
    dados = raiz / "origem"
    gestor = Fila(dados, *_ESCOPO)
    gestor.proteger("gestor", token_urlsafe(24))
    antiga = sha256(_json(["treino", sal, senha])).hexdigest()
    gestor.operador("criar", "lia", "operador", antiga)
    op = Fila(dados, *_ESCOPO, existente=True)
    op.entrar("lia", antiga)
    op.nova("amostra", fonte="nenhuma")
    custodia.Cofre(gestor).rotacionar("lia", "fonte", 0, token_urlsafe(24), 1)
    _nota(gestor, acao="registrar", tipo="conversa", classe="conversa",
          texto=sal, fonte="Treino", dias=2)
    livro = Consumo(dados, "treino")
    livro.limitar("dia", 2)
    livro.autorizar(_AGENTE, Rota("wolf","soma","local","local",1,100,"internos",0),
                    validade=int(time.time())+86400)
    _exigir(_somar(livro, "zero") == 0)
    recibo = livro.consultar(_AGENTE, "missao", "zero")
    info = custodia.exportar(gestor, troca / "amostra.wolf15", senha, dias=1)
    gestor.operador("suspender", "lia")
    try:
        op.nova("negada", fonte="nenhuma")
    except PermissionError:
        pass
    else:
        raise ValueError("Revogação não comprovada.")
    op.sair()
    gestor.sair()
    prova = protecao_local.selar(sal.encode(), _CONTEXT)
    _exigir(protecao_local.abrir(prova, _CONTEXT) == sal.encode())
    # A conta fictícia é descartada. O manifesto cifrado transporta só o necessário à prova.
    meta = dict(sal=sal, maquina=maquina, desafio=prova.hex(), recibo=recibo,
                soma=info["sha256"], marco=int(time.time()), validade=info["validade"])
    digest = _gravar(troca / "prova.bin", cifra.cifrar(_json(meta), senha))
    return dict(sintetico=True, estado="aguarda_destino", sha256=digest, validade=info["validade"])


def _validar_destino(meta):
    _exigir(meta["maquina"] != _maquina(meta["sal"]))
    try:
        protecao_local.abrir(bytes.fromhex(meta["desafio"]), _CONTEXT)
    except ValueError:
        # Uma segunda operação deve funcionar com a proteção local do destino.
        selado = protecao_local.selar(b"destino", _CONTEXT)
        _exigir(protecao_local.abrir(selado, _CONTEXT) == b"destino")
        return
    raise ValueError("O destino ainda consegue abrir o desafio da origem.")


def restaurar(troca, destino, senha, digest):
    inicio = time.monotonic_ns()
    troca, destino = copia._local(troca), copia._local(destino)
    dados = _ler(troca / "prova.bin")
    _exigir(sha256(dados).hexdigest() == digest.lower())
    meta = json.loads(cifra.decifrar(dados, senha))
    _exigir(meta["marco"] <= int(time.time()) < meta["validade"])
    _validar_destino(meta)
    nova = token_urlsafe(24)
    custodia.restaurar(troca / "amostra.wolf15", destino, *_ESCOPO, senha,
                       digest=meta["soma"], gestor="novo", nova_senha=nova)
    f = Fila(destino, *_ESCOPO, existente=True)
    try:
        f.entrar("lia", sha256(_json(["treino", meta["sal"], senha])).hexdigest())
    except PermissionError:
        pass
    else:
        raise ValueError("Conta antiga ativa.")
    f.entrar("novo", nova)
    _exigir(len(f.listar()) == 1 and not custodia.Cofre(f).estado("lia", "fonte")["ativa"])
    nota, = _nota(f, acao="estado")
    _exigir(nota["texto"] == meta["sal"])
    f.sair()
    livro = Consumo(destino, "treino")
    _exigir(livro.consultar(_AGENTE, "missao", "zero") == meta["recibo"])
    try:
        _somar(livro, "novo")
    except ValueError:
        pass
    else:
        raise ValueError("Autorização antiga ativa.")
    return _relatorio(inicio, meta["marco"], instalacao_distinta=True, protecao_distinta=True,
                      historico=1, tarefas=1, recibos=1, credencial_antiga_recusada=True,
                      segredo_ausente=True, nova_chamada_negada=True)


def main(argv=None):
    cli = ArgumentParser(description=__doc__)
    fases = cli.add_subparsers(dest="fase", required=True)
    for acao in ("preparar","retomar","exportar","restaurar"):
        p = fases.add_parser(acao)
        p.add_argument("pasta", type=Path)
        if acao == "restaurar":
            p.add_argument("destino", type=Path)
            p.add_argument("--sha256", required=True)
    a = cli.parse_args(argv)
    try:
        if a.fase in ("preparar","retomar"):
            r = (preparar if a.fase == "preparar" else retomar)(a.pasta)
        else:
            _exigir(sys.stdin.isatty())
            senha = getpass("Senha temporária da prova, de 15 a 256 caracteres: ")
            _exigir(15 <= len(senha) <= 256)
            if a.fase == "exportar":
                _exigir(senha == getpass("Confirme: "))
                r = exportar(a.pasta, senha)
            else:
                r = restaurar(a.pasta, a.destino, senha, a.sha256)
        print(json.dumps(r, sort_keys=True))
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, EOFError, sqlite3.Error,
            subprocess.SubprocessError):
        cli.exit(1, "Prova inconclusiva. Confira a fase, pasta local, instalação, perfil, prazo e integridade.\n")
