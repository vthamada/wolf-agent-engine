"""Perfil ACP v1 fechado. Uma sessão, um modelo local e um turno por processo."""

from hashlib import sha256
import json
import os
from pathlib import Path
import re
from secrets import token_hex
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

from extensions.local.analistas import MODELOS, analisar, validar
from packages.core import VERSAO
from packages.core.execucao import TurnoCancelado, TurnoInterrompido
from packages.providers.processo import _LIMITE, _SemResposta, _codificar, _conferir_remoto, _falha, _vigiar


_INICIO = """import sys
sys.path.insert(0, sys.argv[1])
from packages.providers.acp import _worker
sys.exit(_worker())
"""
_MODELOS = tuple(m for grupo in MODELOS.values() for m in grupo)
_CLIENTE = dict(protocolVersion=1, clientCapabilities={},
                clientInfo=dict(name="wolf-local", version=VERSAO))
_AGENTE = dict(protocolVersion=1, agentCapabilities={}, authMethods=[],
               agentInfo=dict(name="wolf-analistas", version=VERSAO))


def _objeto(pares):
    resultado = dict(pares)
    if len(resultado) != len(pares):
        raise ValueError()
    return resultado


def _ler(canal):
    linha = canal.readline(_LIMITE + 1)
    if not linha:
        raise _SemResposta()
    if len(linha) > _LIMITE or not linha.endswith(b"\n") or b"\r" in linha:
        raise ValueError()
    return json.loads(linha.decode("utf-8"), object_pairs_hook=_objeto)


def _enviar(canal, mensagem):
    linha = _codificar(mensagem) + b"\n"
    if len(linha) > _LIMITE:
        raise ValueError()
    canal.write(linha)
    canal.flush()


def _exigir(recebido, esperado):
    # A ordem dos campos JSON é livre. Booleanos e floats não valem como IDs inteiros.
    if (json.dumps(recebido, sort_keys=True, allow_nan=False) !=
            json.dumps(esperado, sort_keys=True, allow_nan=False)):
        raise ValueError()


def _id(valor):
    if type(valor) is not str or not re.fullmatch("[a-f0-9]{32}", valor):
        raise ValueError()
    return valor


def _pedido(numero, metodo, parametros):
    return dict(jsonrpc="2.0", id=numero, method=metodo, params=parametros)


def _resposta(numero, resultado):
    return dict(jsonrpc="2.0", id=numero, result=resultado)


def _opcoes(modelo):
    if modelo not in _MODELOS:
        raise ValueError()
    return [dict(id="model", name="Modelo", category="model", type="select", currentValue=modelo,
                 options=[dict(value=m, name=m) for m in _MODELOS])]


def _sessao(sid):
    return _resposta(2, dict(sessionId=sid, configOptions=_opcoes(_MODELOS[0])))


def _escolha(sid, modelo):
    return _pedido(3, "session/set_config_option", dict(sessionId=sid, configId="model", value=modelo))


def _texto(dados):
    return dict(type="text", text=_codificar(dados).decode("ascii"))


def _turno(sid, chave, etapa, modelo, linhas, *, consulta=None):
    dados = dict(versao=1, pedido=chave, etapa=etapa, modelo=modelo, linhas=linhas)
    if consulta is not None:
        dados.update(versao=2, consulta=consulta)
    return _pedido(4, "session/prompt", dict(sessionId=sid, prompt=[_texto(dados)]))


def _entrega(turno, resultado):
    resumo = sha256(_codificar(turno)).hexdigest()
    bloco = _texto(dict(resumo=resumo, resultado=resultado) if type(resultado) is dict
                   else dict(resumo=resumo, achados=resultado))
    atualizacao = dict(sessionUpdate="agent_message_chunk", content=bloco)
    return dict(jsonrpc="2.0", method="session/update",
                params=dict(sessionId=turno["params"]["sessionId"], update=atualizacao))


def _atender(entrada, saida):
    """Agente interno. A única configuração disponível é o modelo anunciado."""
    _exigir(_ler(entrada), _pedido(1, "initialize", _CLIENTE))
    _enviar(saida, _resposta(1, _AGENTE))
    _exigir(_ler(entrada), _pedido(2, "session/new", dict(cwd=os.getcwd(), mcpServers=[])))
    sid = token_hex(16)
    _enviar(saida, _sessao(sid))
    escolha = _ler(entrada)
    modelo = escolha["params"]["value"]
    _exigir(escolha, _escolha(sid, modelo))
    _enviar(saida, _resposta(3, dict(configOptions=_opcoes(modelo))))

    pedido = _ler(entrada)
    dados = json.loads(pedido["params"]["prompt"][0]["text"], object_pairs_hook=_objeto)
    etapa, linhas, consulta = dados["etapa"], dados["linhas"], dados.get("consulta")
    turno = _turno(sid, _id(dados["pedido"]), etapa, modelo, linhas, consulta=consulta)
    _exigir(pedido, turno)
    resultado = analisar(etapa, modelo, linhas, consulta=consulta)
    _enviar(saida, _entrega(turno, resultado))
    _enviar(saida, _resposta(4, dict(stopReason="end_turn")))
    # A resposta independe do fechamento de stdin. O perfil não aceita outro turno.
    if entrada.read(1):
        raise ValueError()


def _worker():
    try:
        _atender(sys.stdin.buffer, sys.stdout.buffer)
        return 0
    except Exception:
        return 2


def _cliente(filho, pasta, etapa, modelo, linhas, *, consulta=None):
    entrada, saida = filho.stdout, filho.stdin
    _enviar(saida, _pedido(1, "initialize", _CLIENTE))
    _exigir(_ler(entrada), _resposta(1, _AGENTE))
    _enviar(saida, _pedido(2, "session/new", dict(cwd=pasta, mcpServers=[])))
    nova = _ler(entrada)
    sid = _id(nova["result"]["sessionId"])
    _exigir(nova, _sessao(sid))
    _enviar(saida, _escolha(sid, modelo))
    _exigir(_ler(entrada), _resposta(3, dict(configOptions=_opcoes(modelo))))

    turno = _turno(sid, token_hex(16), etapa, modelo, linhas, consulta=consulta)
    _enviar(saida, turno)
    evento = _ler(entrada)
    try:
        return _encerrar(filho, turno, evento, etapa, modelo, linhas, consulta)
    except (_SemResposta, OSError):
        # Já houve entrega ou sinal de cancelamento. Um corte a partir daqui
        # impede a confirmação e não autoriza outro provedor.
        raise TurnoInterrompido() from None


def _encerrar(filho, turno, evento, etapa, modelo, linhas, consulta):
    if "result" in evento:
        # Só o cancelamento pode encerrar o turno sem entregar texto.
        terminal = evento
        cancelado = True
    else:
        bloco = evento["params"]["update"]["content"]["text"]
        conteudo = json.loads(bloco, object_pairs_hook=_objeto)
        resultado = conteudo.get("achados" if consulta is None else "resultado")
        _exigir(evento, _entrega(turno, resultado))
        terminal = _ler(filho.stdout)
        cancelado = terminal.get("result", {}).get("stopReason") == "cancelled"
    _exigir(terminal, _resposta(4, dict(stopReason="cancelled" if cancelado else "end_turn")))
    filho.stdin.close()
    if filho.stdout.read(1):
        raise ValueError()
    if filho.wait() != 0:
        raise TurnoInterrompido()
    if cancelado:
        raise TurnoCancelado()
    _conferir_remoto(etapa, modelo, linhas, resultado, consulta=consulta)
    return resultado


def _executar(etapa, modelo, linhas, fim, *, consulta=None):
    python = Path(sys.executable)
    if python.name.lower() == "pythonw.exe":
        python = python.with_name("python.exe")
    if not python.is_absolute() or not python.is_file():
        raise RuntimeError()
    raiz = Path(__file__).parents[2].resolve()
    comando = [str(python), "-I", "-B", "-S", "-c", _INICIO, str(raiz)]
    with TemporaryDirectory(prefix="wolf-acp-") as tmp:
        pasta = str(Path(tmp).resolve())
        ambiente = {k: pasta for k in ("HOME", "USERPROFILE", "TEMP", "TMP", "TMPDIR")}
        if os.name == "nt":
            ambiente["SystemRoot"] = os.environ["SystemRoot"]
        with subprocess.Popen(comando, cwd=pasta, env=ambiente, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as filho:
            with _vigiar(filho, fim):
                return _cliente(filho, pasta, etapa, modelo, linhas, consulta=consulta)


def despachar(etapa, modelo, linhas, *, timeout=15, consulta=None, transporte=None):
    """Uma análise ACP local. Nunca tenta outro provedor após uma falha."""
    if type(timeout) not in (int, float) or not 0 < timeout <= 300:
        raise ValueError("Prazo inválido.")
    if transporte is not None and (not callable(transporte) or consulta is None):
        raise ValueError("Canal ACP externo ou consulta histórica inválida.")
    fim = monotonic() + timeout
    try:
        validar(etapa, modelo, linhas, consulta=consulta)
        # Fixar a entrada antes de qualquer negociação em outro processo.
        lote, consulta = json.loads(_codificar([linhas, consulta]))
        validar(etapa, modelo, lote, consulta=consulta)
    except Exception:
        raise ValueError("Entrada de análise inválida.") from None
    if monotonic() >= fim:
        raise TimeoutError("Prazo da análise ACP esgotado.")
    try:
        enviar = _executar if transporte is None else transporte
        resultado = enviar(etapa, modelo, lote, fim, consulta=consulta)
    except Exception as erro:
        falha = _falha(erro, fim, "O agente ACP local não entregou uma resposta válida.")
    else:
        if monotonic() < fim:
            return resultado
        if transporte is not None:
            raise TurnoInterrompido()
        falha = TimeoutError("Prazo da análise ACP esgotado.")
    raise falha
