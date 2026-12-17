"""Cliente MCP stdio restrito à ferramenta sintética da Issue 1."""

from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Timer

from .servidor import projetar


VERSAO = "2026-07-28"
CATALOGO = "1cdddf5a0a96ec54594b5ade2bc93e340b972d9226195fdbadead7a83b5ae132"
PREFIXO = "io.modelcontextprotocol/"
LIMITE = 65536


class FalhaMCP(RuntimeError):
    """Resposta ausente, inválida ou fora do contrato. Nunca repetir o envio aqui."""


def _json(dados):
    return json.dumps(dados, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _unico(pares):
    mapa = dict(pares)
    if len(mapa) != len(pares):
        raise ValueError
    return mapa


def _exigir(condicao):
    if not condicao:
        raise FalhaMCP("Resposta MCP ausente ou incompatível.")


def _validar(linha, numero, metodo):
    try:
        _exigir(0 < len(linha) <= LIMITE and linha.endswith(b"\n") and b"\r" not in linha and b"\n" not in linha[:-1])
        d = json.loads(linha.decode("utf8"), object_pairs_hook=_unico)
        _exigir(type(d) is dict and d.keys() == {"jsonrpc", "id", "result"} and d["jsonrpc"] == "2.0")
        _exigir(type(d["id"]) is int and d["id"] == numero)
        r = d["result"]
        _exigir(type(r) is dict and r.pop("resultType", None) == "complete")
        _exigir(r.pop("_meta", None) == {PREFIXO + "serverInfo": dict(name="wolf-sintetico", version="1.0.0")})
        if metodo in ("server/discover", "tools/list"):
            ttl = r.pop("ttlMs", None)
            _exigir(type(ttl) is int and ttl == 0 and r.pop("cacheScope", None) == "private")
        if metodo == "server/discover":
            _exigir(r == dict(supportedVersions=[VERSAO], capabilities=dict(tools={})))
        elif metodo == "tools/list":
            _exigir(r.keys() == {"tools"} and sha256(_json(r["tools"]).encode()).hexdigest() == CATALOGO)
        else:
            _exigir(metodo == "tools/call" and r.keys() == {"content", "structuredContent", "isError"})
            dados = r["structuredContent"]
            _exigir(type(dados) is dict and type(r["isError"]) is bool)
            _exigir(r["content"] == [dict(type="text", text=_json(dados))])
            if r["isError"]:
                _exigir(_json(dados) == _json(dict(erro="limite", http_status=429, retry_after_seconds=3)))
                return "rate_limited", None, 3
            _exigir(dados.keys() == {"quality", "value"})
            q, v = dados["quality"], dados["value"]
            _exigir((q == "known" and type(v) is int and -(2**63) <= v < 2**63)
                    or (q == "missing" and v is None))
            return q, v, None
    except (ValueError, OverflowError, RecursionError):
        raise FalhaMCP("Mensagem MCP inválida.") from None


class Conector:
    """Uma conexão serial por execução. O estado durável continua no executor."""

    def __init__(self, job, audit=None, *, transporte=None, sob_demanda=False):
        if type(sob_demanda) is not bool:
            raise ValueError("Modo de abertura inválido.")
        self._projecao = projetar(job)
        self.job = job
        self.scope = job.scope
        self._sob_demanda = sob_demanda
        self._fase = "nova"
        self._itens = frozenset(k for k, _ in job.items)
        self.audit = audit
        self._transporte = transporte
        self.mensagens = Counter()
        self.respostas = Counter()
        self._numero = 0
        self._ultimas = {}
        self._pilha = ExitStack()
        self._filho = None

    def __enter__(self):
        _exigir(self._fase == "nova")
        self._fase = "disponivel"
        if not self._sob_demanda:
            self._iniciar()
        return self

    def _iniciar(self):
        # Uma única abertura por contexto, inclusive se o processo ou a descoberta falhar.
        _exigir(self._fase == "disponivel")
        self._fase = "usada"
        try:
            pasta = self._pilha.enter_context(TemporaryDirectory(prefix="wolf-mcp-"))
            env = dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR"), pasta)
            if os.name == "nt":
                env["SystemRoot"] = os.environ["SystemRoot"]
            env["WOLF_PROJECAO"] = self._projecao
            # No arquivo pyz não existe um servidor.py solto. Importar o mesmo
            # módulo do pacote verificado, sem extrair código na pasta temporária.
            if hasattr(__loader__, "archive"):
                inicio = ("import sys; sys.path.insert(0,sys.argv[1]); "
                          "from integrations.mcp.servidor import main; main()")
                servidor = ["-c", inicio, str(Path(__loader__.archive).resolve())]
            else:
                servidor = [str(Path(__file__).resolve().with_name("servidor.py"))]
            self._filho = subprocess.Popen(
                [sys.executable, "-I", "-B", "-S", *servidor], env=env, cwd=pasta, close_fds=True,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self._pilha.callback(self._encerrar)
            self._trocar("server/discover")
            self._trocar("tools/list")
        except OSError:
            self._pilha.close()
            raise FalhaMCP("Canal MCP indisponível.") from None
        except BaseException:
            self._pilha.close()
            raise

    def _encerrar(self):
        filho, self._filho = self._filho, None
        with filho:
            try:
                filho.stdin.close()
                filho.wait(timeout=1)
            except (OSError, subprocess.TimeoutExpired):
                filho.kill()

    def __exit__(self, *exc):
        self._fase = "encerrada"
        self._pilha.close()

    def _contar(self, direcao, metodo):
        (self.mensagens if direcao == "envio" else self.respostas)[metodo] += 1
        if self._transporte is not None:
            self._transporte(direcao, metodo)

    def _receber(self):
        return self._filho.stdout.readline(LIMITE + 1)

    def _trocar(self, metodo, **parametros):
        filho = self._filho
        _exigir(filho is not None and filho.poll() is None)
        self._numero += 1
        parametros["_meta"] = {PREFIXO + "protocolVersion": VERSAO,
                               PREFIXO + "clientCapabilities": {},
                               PREFIXO + "clientInfo": dict(name="wolf-ensaio", version="1.0.0")}
        mensagem = dict(jsonrpc="2.0", method=metodo, params=parametros, id=self._numero)
        prazo = Timer(15, filho.kill)
        prazo.start()
        try:
            filho.stdin.write(_json(mensagem).encode() + b"\n")
            filho.stdin.flush()
            self._contar("envio", metodo)
            resultado = _validar(self._receber(), self._numero, metodo)
            self._contar("resposta", metodo)
            return resultado
        except OSError:
            self._pilha.close()
            raise FalhaMCP("Canal MCP indisponível.") from None
        except BaseException:
            self._pilha.close()
            raise
        finally:
            prazo.cancel()
            prazo.join()

    def _pendente(self, item, tentativa):
        if type(item) is not str or item not in self._itens or type(tentativa) is not int:
            return False
        ultima, prazo = self._ultimas.get(item, (0, 0))
        return ultima < tentativa <= self.job.limit and prazo < 2**62

    def _preparar(self):
        if self._fase == "disponivel":
            self._iniciar()
        _exigir(self._filho is not None and self._filho.poll() is None)

    def despachar(self, scope, item, number):
        """Gancho opcional do executor após a espera e antes das reservas de cota e item."""
        if (type(scope) is not tuple or len(scope) != 3 or any(type(k) is not str for k in scope)
                or scope != self.scope or not self._pendente(item, number)):
            self._registrar(item, number, None, "read_item", "denied")
            raise PermissionError("Despacho fora da autorização.")
        self._preparar()
        return self.scope[0], "read_item", item

    def call(self, project, tool, item, attempt, now):
        permitido = (type(project) is str and project == self.scope[0] and type(tool) is str and tool == "read_item"
                     and self._pendente(item, attempt) and type(now) is int
                     and self._ultimas.get(item, (0, 0))[1] <= now < 2**62)
        if not permitido:
            self._registrar(item, attempt, now, tool, "denied")
            raise PermissionError("Consulta fora da autorização.")
        self._preparar()
        argumentos = dict(project=project, item=item, attempt=attempt, now=now)
        qualidade, valor, atraso = self._trocar("tools/call", name=tool, arguments=argumentos)
        ate = now + atraso if atraso else None
        self._ultimas[item] = attempt, ate if ate else 2**62
        self._registrar(item, attempt, now, tool, qualidade)
        return qualidade, valor, ate

    def _registrar(self, item, tentativa, agora, ferramenta, desfecho):
        if self.audit is not None:
            if type(ferramenta) is not str or ferramenta not in ("read_item", "write_item", "shell"):
                ferramenta = "other"
            projeto, tarefa, versao = self.scope
            self.audit(dict(project=projeto, task=tarefa, snapshot=versao, tool=ferramenta, version=1,
                            item=item if type(item) is str and item in self._itens else None,
                            attempt=tentativa if type(tentativa) is int and 1 <= tentativa <= 3 else None,
                            time=agora if type(agora) is int and 0 <= agora < 2**62 else None, outcome=desfecho))
