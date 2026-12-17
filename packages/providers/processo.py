"""Dois modos de executar os mesmos analistas locais de confiança."""

from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event, Timer
from time import monotonic

from extensions.local.analistas import MOTIVOS, analisar, conferir_dialogo, validar
from packages.core.execucao import RespostaOmitida, TurnoCancelado, TurnoInterrompido


_LIMITE = 2 * 1024 * 1024
_INICIO = """import sys
sys.path.insert(0, sys.argv[1])
from packages.providers.processo import _worker
sys.exit(_worker())
"""


class _Omissao(ValueError):
    """Divergência restrita à ausência de resultados, após conferir o vínculo."""


class _Prazo(TimeoutError):
    """O vigia encerrou o filho com o prazo esgotado."""


class _SemResposta(TurnoInterrompido):
    """Fim do canal antes de receber uma resposta do turno."""


def _falha(erro, fim, mensagem):
    # A limpeza do filho e do diretório pode acabar depois do prazo. Não
    # reclassificar uma falha já identificada como autorização para nova chamada.
    if isinstance(erro, _Prazo) or (isinstance(erro, TimeoutError) and monotonic() >= fim):
        return TimeoutError("Prazo da análise esgotado.")
    if isinstance(erro, TurnoCancelado):
        return TurnoCancelado()
    if isinstance(erro, (TurnoInterrompido, EOFError, ConnectionError)):
        return TurnoInterrompido()
    if isinstance(erro, (RespostaOmitida, _Omissao)):
        return RespostaOmitida()
    return RuntimeError(mensagem)


@contextmanager
def _vigiar(filho, fim):
    """Distingue o fim do canal causado pelo vigia da perda espontânea do filho."""
    expirou = Event()

    def interromper():
        if filho.poll() is None:
            expirou.set()
            filho.kill()

    vigia = Timer(max(0, fim - monotonic()), interromper)
    vigia.start()
    try:
        yield
    except (_SemResposta, OSError):
        # Somente o corte enquanto aguardamos a resposta pode liberar a
        # alternativa. O vigia também mata filhos presos no encerramento.
        if expirou.is_set():
            raise _Prazo() from None
        raise
    finally:
        vigia.cancel()
        vigia.join()
        if filho.poll() is None:
            filho.kill()


def _codificar(dados):
    bruto = json.dumps(dados, allow_nan=False, separators=(",", ":")).encode("ascii")
    if len(bruto) > _LIMITE:
        raise ValueError("Mensagem acima do limite.")
    return bruto


def _worker():
    try:
        pedido = sys.stdin.buffer.read(_LIMITE + 1)
        if len(pedido) > _LIMITE:
            return 2
        dados = json.loads(pedido)
        if (type(dados) is not list or not dados or type(dados[0]) is not int
                or _codificar(dados) != pedido):
            return 2
        if dados[0] == 1:
            versao, etapa, modelo, linhas = dados
            consulta = None
        elif dados[0] == 2:
            versao, etapa, modelo, linhas, consulta = dados
            if consulta is None:
                return 2
        else:
            return 2
        resultado = analisar(etapa, modelo, linhas, consulta=consulta)
        resposta = _codificar([versao, sha256(pedido).hexdigest(), resultado])
        sys.stdout.buffer.write(resposta)
        sys.stdout.buffer.flush()
        return 0
    except Exception:
        return 2


def _executar(pedido, fim):
    # Em um zipapp a raiz do módulo é o próprio .pyzw. Nenhuma opção da
    # missão entra no comando, no caminho de importação ou no ambiente.
    raiz = Path(__file__).parents[2].resolve()
    python = Path(sys.executable)
    if python.name.lower() == "pythonw.exe":
        python = python.with_name("python.exe")
    if not python.is_absolute() or not python.is_file():
        raise RuntimeError("Interpretador local indisponível.")
    comando = [str(python), "-I", "-B", "-S", "-c", _INICIO, str(raiz)]
    with TemporaryDirectory(prefix="wolf-analista-") as pasta:
        ambiente = {k: pasta for k in ("HOME", "USERPROFILE", "TEMP", "TMP", "TMPDIR")}
        if os.name == "nt":
            ambiente["SystemRoot"] = os.environ["SystemRoot"]
        with subprocess.Popen(comando, cwd=pasta, env=ambiente, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as filho:
            with _vigiar(filho, fim):
                with filho.stdin:
                    filho.stdin.write(pedido)
                saida = filho.stdout.read(_LIMITE + 1)
                if len(saida) > _LIMITE:
                    raise ValueError()
                if not saida:
                    raise _SemResposta()
                if filho.wait() != 0:
                    raise TurnoInterrompido()
    return saida


def _subsequencia(recebida, esperada):
    # Consumir a sequência uma só vez evita aceitar trocas de ordem ou repetição.
    restantes = iter(esperada)
    return type(recebida) is list and all(item in restantes for item in recebida)


def _conferir_remoto(etapa, modelo, linhas, resposta, *, consulta=None):
    """Só classifica omissão se todo o conteúdo presente for exatamente o esperado."""
    from extensions.local import analistas
    esperado = analistas.analisar(etapa, modelo, linhas, consulta=consulta)
    if resposta == esperado:
        return
    if consulta is None:
        omitida = _subsequencia(resposta, esperado)
    else:
        omitida = (type(resposta) is dict and resposta.keys() == esperado.keys()
                   and all(_subsequencia(resposta[k], esperado[k]) for k in esperado))
    if omitida:
        raise _Omissao()
    raise ValueError()


def _conferir(etapa, modelo, linhas, resposta, *, consulta=None):
    if consulta is not None:
        conferir_dialogo(etapa, modelo, linhas, consulta, resposta)
        return
    motivos = set(MOTIVOS[etapa])
    if modelo == "cobertura":
        motivos.discard("entrou")
    if modelo == "limiar":
        motivos.difference_update(("acima_padrao", "abaixo_padrao"))
    if type(resposta) is not list or len(resposta) > len(linhas):
        raise ValueError()
    refs = {linha[0] for linha in linhas}
    anterior = ""
    for achado in resposta:
        if (type(achado) is not dict or achado.keys() != {"ref", "motivo"}
                or type(achado["ref"]) is not str or achado["ref"] not in refs
                or achado["ref"] <= anterior or type(achado["motivo"]) is not str
                or achado["motivo"] not in motivos):
            raise ValueError()
        anterior = achado["ref"]


def despachar(provedor, etapa, modelo, linhas, *, timeout=15, consulta=None):
    """Executa uma única vez, sem troca automática e sem devolver saída bruta."""
    if (type(provedor) is not str or provedor not in ("local", "processo")
            or type(timeout) not in (int, float) or not 0 < timeout <= 300):
        raise ValueError("Provedor ou prazo inválido.")
    try:
        validar(etapa, modelo, linhas, consulta=consulta)
        if consulta is None:
            versao = 1
            pedido = _codificar([versao, etapa, modelo, linhas])
            if provedor == "processo":
                # A conferência precisa usar exatamente o lote enviado ao filho.
                _, _, _, linhas = json.loads(pedido)
        else:
            versao = 2
            pedido = _codificar([versao, etapa, modelo, linhas, consulta])
            _, _, _, linhas, consulta = json.loads(pedido)
    except Exception:
        raise ValueError("Entrada de análise inválida.") from None
    fim = monotonic() + timeout
    try:
        if provedor == "local":
            resultado = analisar(etapa, modelo, linhas, consulta=consulta)
            _conferir(etapa, modelo, linhas, resultado, consulta=consulta)
        else:
            saida = _executar(pedido, fim)
            resultado = json.loads(saida)[2]
            # Rejeita versões, chaves duplicadas, respostas de outro pedido
            # ou texto adicional, ainda que o JSON tenha sido aceito pelo parser.
            if saida != _codificar([versao, sha256(pedido).hexdigest(), resultado]):
                raise ValueError()
            _conferir_remoto(etapa, modelo, linhas, resultado, consulta=consulta)
    except Exception as erro:
        falha = _falha(erro, fim, "O analista local não entregou uma resposta válida.")
    else:
        if monotonic() < fim:
            return resultado
        falha = TimeoutError("Prazo da análise esgotado.")
    raise falha
