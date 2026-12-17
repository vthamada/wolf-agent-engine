"""Ferramentas de missão. Fontes, autorização e identidade são injetadas pelo controlador."""
from base64 import b64decode, b64encode
from contextlib import closing
from dataclasses import asdict, dataclass
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
from http.client import HTTPSConnection, HTTPConnection
from io import BytesIO
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.parse import urlsplit
from zipfile import ZipFile, ZIP_DEFLATED

_OPERACOES = {"pagina", "api", "arquivo", "banco", "documento", "planilha", "calculo"}
_SAIDAS = {"documento": ".html", "planilha": ".xlsx"}
_ERRO = "Operação recusada, indisponível ou fora dos limites."


@dataclass(frozen=True)
class Fonte:
    operacao: str
    destino: str = ""
    campos: tuple = ()
    tabela: str = ""
    limite_bytes: int = 65536
    linhas: int = 100
    prazo_ms: int = 5000


def _exigir(ok):
    if not ok:
        raise ValueError(_ERRO)


def _nome(s):
    return type(s) is str and re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,62}", s)


def _json(d):
    return json.dumps(d, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")


def _validar(f):
    _exigir(type(f) is Fonte and f.operacao in _OPERACOES and type(f.destino) is str
            and type(f.campos) is tuple and len(f.campos) <= 26 and all(_nome(x) for x in f.campos)
            and len({x.casefold() for x in f.campos}) == len(f.campos))
    for n, teto in ((f.limite_bytes, 1048576), (f.linhas, 1000), (f.prazo_ms, 30000)):
        _exigir(type(n) is int and 1 <= n <= teto)
    _exigir(bool(f.campos) == (f.operacao in {"api", "banco", "documento", "planilha"}))
    _exigir(_nome(f.tabela) and not f.tabela.lower().startswith("sqlite_") if f.operacao == "banco" else f.tabela == "")
    if f.operacao in ("api", "pagina"):
        u = urlsplit(f.destino)
        _exigir(len(f.destino) <= 2048 and f.destino.isascii() and not re.search(r"[\s\\]", f.destino)
                and u.hostname and not u.fragment and not u.query and u.username is None and u.password is None
                and (u.scheme == "https" or (u.scheme == "http" and u.hostname in ("127.0.0.1", "::1"))))
    elif f.operacao == "calculo":
        _exigir(not f.destino)
    else:
        ext = {**_SAIDAS, "arquivo": (".txt", ".csv", ".md"), "banco": ".sqlite"}[f.operacao]
        _exigir(re.fullmatch(r"[A-Za-z0-9_-]{1,80}\.[a-z]+", f.destino)
                and not Path(f.destino).is_reserved() and f.destino.endswith(ext))


def _livre(p):
    _exigir(not p.is_symlink() and not p.is_junction())
    if p.exists():
        s = p.stat()
        _exigir(not getattr(s, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
        _exigir(p.is_dir() or (p.is_file() and s.st_nlink == 1))


def _caminho(pasta, f):
    _livre(pasta)
    caminho = pasta / f.destino
    _livre(caminho)
    if f.operacao in _SAIDAS:
        _exigir(not caminho.exists())
    else:
        _exigir(caminho.is_file() and caminho.stat().st_size <= f.limite_bytes)
    return caminho


class _Pagina(HTMLParser):
    def __init__(self):
        super().__init__()
        self.partes = []
        self.ignorar = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "template", "noscript"):
            self.ignorar += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "template", "noscript"):
            self.ignorar = max(0, self.ignorar - 1)

    def handle_data(self, texto):
        if not self.ignorar:
            self.partes.append(texto.strip())


def _celula(v):
    _exigir(v is None or type(v) is int and abs(v) < 10**15 or type(v) is str and len(v) <= 4096
            and not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", v))
    return v


def _linhas(dados, f):
    _exigir(type(dados) is list and len(dados) <= f.linhas)
    linhas = []
    for item in dados:
        _exigir(type(item) is dict and set(f.campos) <= item.keys())
        linhas.append({k: _celula(item[k]) for k in f.campos})
    return linhas


def _sem_repeticao(pares):
    d = dict(pares)
    _exigir(len(d) == len(pares))
    return d


def _web(f):
    u = urlsplit(f.destino)
    classe = HTTPSConnection if u.scheme == "https" else HTTPConnection
    tipo = "application/json" if f.operacao == "api" else "text/html"
    with closing(classe(u.hostname, u.port, timeout=f.prazo_ms / 1000)) as c:
        c.request("GET", u.path or "/", headers={"Accept": tipo, "Accept-Encoding": "identity"})
        with c.getresponse() as r:
            _exigir(r.status == 200 and r.headers.get_content_type() == tipo
                    and r.getheader("Content-Encoding", "identity") == "identity"
                    and (r.length is None or r.length <= f.limite_bytes))
            raw = r.read(f.limite_bytes + 1)
            _exigir(len(raw) <= f.limite_bytes and not r.length)
    if f.operacao == "api":
        return _linhas(json.loads(raw.decode("utf8"), object_pairs_hook=_sem_repeticao), f)
    pagina = _Pagina()
    pagina.feed(raw.decode("utf8"))
    pagina.close()
    return " ".join(s for s in pagina.partes if s)


def _banco(p, f):
    # Somente cópias offline estáticas. Nenhuma instrução SQL é fornecida pelo agente.
    for ext in ("-wal", "-shm", "-journal"):
        _exigir(not p.with_name(p.name + ext).exists())
    with closing(sqlite3.connect(p.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA temp_store=MEMORY")
        db.execute("PRAGMA query_only=ON")
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, f.limite_bytes)
        _exigir(db.execute("SELECT type FROM pragma_table_list WHERE schema='main' AND name=?",
                            (f.tabela,)).fetchone() == ("table",))
        _exigir(set(f.campos) <= {r[1] for r in db.execute("SELECT * FROM pragma_table_info(?)", (f.tabela,))})
        colunas = ",".join(f'"{k}"' for k in f.campos)
        dados, tamanho = [], 0
        for linha in db.execute(f'SELECT {colunas} FROM "{f.tabela}" LIMIT ?', (f.linhas+1,)):
            tamanho += len(_json(linha))
            _exigir(tamanho <= f.limite_bytes and len(dados) < f.linhas)
            dados.append(dict(zip(f.campos, linha)))
        return _linhas(dados, f)


def _planilha(linhas):
    tipo = "application/vnd.openxmlformats-officedocument"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    xml = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"

    def relacao(nome, destino):
        return ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                f'<Relationship Id="rId1" Type="{rel}/{nome}" Target="{destino}"/></Relationships>')

    rows = []
    for i, valores in enumerate(linhas, 1):
        cells = []
        for j, v in enumerate(valores):
            if v is None:
                continue
            ref = f"{chr(65+j)}{i}"
            if type(v) is int:
                cells.append(f'<c r="{ref}"><v>{v}</v></c>')
            else:
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{escape(v)}</t></is></c>')
        rows.append(f'<row r="{i}">{"".join(cells)}</row>')
    arq = BytesIO()
    with ZipFile(arq, "w", ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   f'<Override PartName="/xl/workbook.xml" ContentType="{tipo}.spreadsheetml.sheet.main+xml"/>'
                   f'<Override PartName="/xl/worksheets/sheet1.xml" ContentType="{tipo}.spreadsheetml.worksheet+xml"/></Types>')
        z.writestr("_rels/.rels", relacao("officeDocument", "xl/workbook.xml"))
        z.writestr("xl/_rels/workbook.xml.rels", relacao("worksheet", "worksheets/sheet1.xml"))
        z.writestr("xl/workbook.xml", f'<workbook xmlns="{xml}" xmlns:r="{rel}"><sheets>'
                   '<sheet name="Dados" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{xml}"><sheetData>{"".join(rows)}</sheetData></worksheet>')
    return arq.getvalue()


def _exportar(f, argumentos):
    itens = _linhas(argumentos["linhas"], f)
    linhas = [f.campos, *(list(r.values()) for r in itens)]
    if f.operacao == "planilha":
        dados = _planilha(linhas)
    else:
        partes = ['<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>Relatório</title><table>']
        for i, linha in enumerate(linhas):
            tag = "td" if i else "th"
            partes.append("<tr>" + "".join(f"<{tag}>{escape(str(v)) if v is not None else '—'}</{tag}>"
                                           for v in linha) + "</tr>")
        dados = ("".join(partes) + "</table></html>").encode()
    _exigir(len(dados) <= f.limite_bytes)
    return b64encode(dados).decode("ascii")


def _limitar():
    """Aplica cotas do processo antes de avaliar a expressão. Falha fechada."""
    memoria = 128 * 1024 * 1024
    if os.name == "nt":
        import ctypes as c
        from ctypes import wintypes as w

        class Limites(c.Structure):
            _fields_ = [("cpu", c.c_int64), ("total", c.c_int64), ("flags", w.DWORD),
                        ("minimo", c.c_size_t), ("maximo", c.c_size_t), ("ativos", w.DWORD),
                        ("afinidade", c.c_size_t), ("prioridade", w.DWORD), ("agenda", w.DWORD),
                        ("io", c.c_uint64 * 6), ("memoria", c.c_size_t), ("resto", c.c_size_t * 3)]

        dll = c.WinDLL("kernel32")
        dll.CreateJobObjectW.restype = w.HANDLE
        job = w.HANDLE(dll.CreateJobObjectW(None, None))
        limites = Limites(cpu=10_000_000, flags=0x2 | 0x8 | 0x100, ativos=1, memoria=memoria)
        _exigir(job.value and dll.SetInformationJobObject(job, 9, c.byref(limites), c.sizeof(limites))
                and dll.AssignProcessToJobObject(job, w.HANDLE(-1)))
    else:
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (1,1))
        resource.setrlimit(resource.RLIMIT_AS, (memoria,memoria))

    def barrar(evento, args):
        if evento == "open" or evento.startswith(("socket.", "subprocess.", "os.", "ctypes.")):
            raise PermissionError
    sys.addaudithook(barrar)


def _calcular(no, profundidade=0):
    _exigir(profundidade <= 8)
    if type(no) is int:
        return _celula(no)
    _exigir(type(no) is list and len(no) == 3 and no[0] in ("+", "-", "*", "//"))
    a, b = (_calcular(x, profundidade+1) for x in no[1:])
    if no[0] == "+":
        return _celula(a + b)
    if no[0] == "-":
        return _celula(a - b)
    if no[0] == "*":
        return _celula(a * b)
    return _celula(a // b)


def _filho():
    cfg, pasta, args = json.load(sys.stdin)
    cfg["campos"] = tuple(cfg["campos"])
    f = Fonte(**cfg)
    _validar(f)
    if f.operacao == "calculo":
        _limitar()
        resultado = _calcular(args["expressao"])
    elif f.operacao in _SAIDAS:
        resultado = _exportar(f, args)
    elif f.operacao in ("pagina", "api"):
        resultado = _web(f)
    else:
        caminho = _caminho(Path(pasta), f)
        if f.operacao == "banco":
            resultado = _banco(caminho, f)
        else:
            with caminho.open("rb") as arq:
                resultado = arq.read(f.limite_bytes + 1).decode("utf8")
    saida = _json(resultado)
    _exigir(len(saida) <= (2*f.limite_bytes + 4 if f.operacao in _SAIDAS else f.limite_bytes))
    sys.stdout.buffer.write(saida)


_ENTRADA = """import sys
sys.path.insert(0,sys.argv[1])
from packages.agents.ferramentas import _filho
_filho()
"""


class Ferramentas:
    """O chamador confiável cria uma instância por escopo com fontes cadastradas."""

    def __init__(self, pasta, *, escopo, fontes, permitir=None):
        _exigir(type(escopo) is tuple and len(escopo) == 2 and all(_nome(x) for x in escopo))
        self.escopo = escopo
        self.raiz = Path(pasta).absolute()
        _livre(self.raiz)
        self.pasta = self.raiz / ("fontes-" + sha256(_json(escopo)).hexdigest())
        _livre(self.pasta)
        self.pasta.mkdir(parents=True, exist_ok=True)
        self.fontes = dict(fontes)
        _exigir(all(_nome(k) for k in self.fontes))
        for f in self.fontes.values():
            _validar(f)
        self.permitir = permitir

    def executar(self, agente, nome, argumentos):
        inicio = time.monotonic()
        try:
            _exigir(_nome(nome) and _nome(agente) and nome in self.fontes and type(argumentos) is dict)
            f = self.fontes[nome]
            op = f.operacao
            campos = {"linhas"} if op in _SAIDAS else {"expressao"} if op == "calculo" else set()
            _exigir(argumentos.keys() == campos and len(_json(argumentos)) <= f.limite_bytes)
            if op in _SAIDAS:
                _exigir(type(argumentos["linhas"]) is list and all(
                    type(item) is dict and set(item) == set(f.campos) for item in argumentos["linhas"]))

            def verificar():
                _exigir(self.permitir and self.permitir(self.escopo, agente, nome, op) is True)
                _livre(self.raiz)
                _livre(self.pasta)
                restante = f.prazo_ms / 1000 - (time.monotonic() - inicio)
                _exigir(restante > 0)
                return restante

            verificar()
            if op in _SAIDAS or op in ("arquivo", "banco"):
                _caminho(self.pasta, f)
            dados = _json([asdict(f), str(self.pasta) if op in ("arquivo","banco") else "", argumentos])
            with TemporaryDirectory() as tmp:
                env = {"SystemRoot": os.environ["SystemRoot"]} if os.name == "nt" else {}
                r = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", _ENTRADA,
                                    str(Path(__file__).resolve().parents[2])],
                                   cwd=tmp, env=env, input=dados, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                   check=True, timeout=verificar(), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            resultado = json.loads(r.stdout)
            conteudo = b64decode(resultado, validate=True) if op in _SAIDAS else r.stdout
            _exigir(len(conteudo) <= f.limite_bytes)
            verificar()
            if op in _SAIDAS:
                caminho = _caminho(self.pasta, f)
                with caminho.open("xb") as arq:
                    arq.write(conteudo)
                    arq.flush()
                    os.fsync(arq.fileno())
                resultado = f.destino
            return dict(dados=resultado, recibo=dict(versao=1, ferramenta=nome, operacao=op,
                        bytes=len(conteudo), resumo=sha256(conteudo).hexdigest(),
                        ms=round((time.monotonic() - inicio)*1000)))
        except (TypeError, KeyError, ValueError, RecursionError, OSError, subprocess.SubprocessError):
            raise ValueError(_ERRO) from None
