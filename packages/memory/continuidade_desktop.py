"""Diagnóstico optativo da continuidade de conversas do WOLF Desktop em Windows."""
from contextlib import closing
import ctypes
from datetime import datetime
from hashlib import sha256
import json
import re
import secrets
import sqlite3
import subprocess
import time
from xml.etree import ElementTree

from packages.core.caminhos import caminho_local
from packages.memory import recuperacao
from packages.agents import catalogo_grupos as grupos
from packages.security import estacao, protecao_local
from packages.core.identidade import chave_registro
from packages.enterprise.operacao import _exigir


_KERNEL = "Microsoft-Windows-Kernel-General"
_NS = "{http://schemas.microsoft.com/win/2004/08/events/event}"
_PRAZO = 7 * 86400


def _evento():
    """Somente o evento de início mais recente. O XML nunca vai para o relatório."""
    pasta = ctypes.create_unicode_buffer(32768)
    tamanho = ctypes.WinDLL("kernel32", winmode=0x800).GetSystemDirectoryW(pasta, len(pasta))
    _exigir(0 < tamanho < len(pasta))
    filtro = f"*[System[Provider[@Name='{_KERNEL}'] and EventID=12]]"
    processo = subprocess.run([pasta.value + r"\wevtutil.exe", "qe", "System", "/q:" + filtro,
                               "/rd:true", "/c:1", "/f:xml", "/uni:true"], timeout=15,
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              creationflags=subprocess.CREATE_NO_WINDOW, check=True)
    _exigir(0 < len(processo.stdout) <= 65536)
    xml = ElementTree.fromstring(processo.stdout.decode("utf-16").lstrip("\ufeff"))
    sistema = xml.find(_NS + "System")
    _exigir(sistema is not None and sistema.findtext(_NS + "EventID") == "12")
    provedor = sistema.find(_NS + "Provider")
    _exigir(provedor is not None and provedor.get("Name") == _KERNEL)
    numero = int(sistema.findtext(_NS + "EventRecordID"))
    dado = xml.find(f"{_NS}EventData/{_NS}Data[@Name='StartTime']")
    _exigir(numero > 0 and dado is not None)
    inicio = datetime.fromisoformat(dado.text)
    _exigir(inicio.utcoffset() is not None)
    return numero, int(inicio.timestamp())


def _inicializacao():
    numero, inicio = _evento()
    ligado = recuperacao._uptime()
    agora = int(time.time())
    # Um salto de relógio pode simular um reinício se só usarmos o tempo ligado.
    _exigir(abs(agora - ligado - inicio) <= 120)
    return dict(numero=numero, inicio=inicio, ligado=ligado, agora=agora)


def _comparar(anterior, atual):
    duracao = atual["agora"] - anterior["agora"]
    if duracao < 0:
        return "inconclusivo"
    if duracao >= _PRAZO:
        return "expirado"
    if atual["numero"] == anterior["numero"] and atual["inicio"] == anterior["inicio"]:
        return "mesma_inicializacao"
    if (atual["numero"] > anterior["numero"] and anterior["agora"] < atual["inicio"] <= atual["agora"]
            and atual["ligado"] + 2 < duracao):
        return "reinicio_compativel"
    return "inconclusivo"


def _instantaneo(pasta):
    """Lê uma única transação. Não abre a fila, recupera tarefas ou dispara chamadas."""
    banco = pasta / ("projeto-" + chave_registro(grupos._ESCOPO) + ".grupos.sqlite")
    for sufixo in ("", "-wal", "-shm", "-journal", ".v1"):
        caminho_local(banco.with_name(banco.name + sufixo))
    _exigir(banco.is_file() and banco.with_suffix(".sqlite.v1").is_file())
    with closing(sqlite3.connect(banco.as_uri() + "?mode=ro", uri=True, timeout=5)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        versao = db.execute("PRAGMA user_version").fetchone()[0]
        _exigir(versao in (6, 7))
        esperadas = (grupos._SQL + grupos._SQL_CANAIS + grupos._SQL_LIVRE[:1] + grupos._SQL_PARALELO
                     + (grupos._SQL_MULTIPLOS if versao == 7 else grupos._SQL_PROVEDORES) + grupos._SQL_MEMORIA)
        _exigir(sorted(esperadas) == sorted(r[0] for r in db.execute(
            "SELECT sql FROM sqlite_schema WHERE sql IS NOT NULL")))
        _exigir(db.execute("SELECT org,projeto FROM origem").fetchall() == [grupos._ESCOPO])
        _exigir(db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
                and not db.execute("PRAGMA foreign_key_check").fetchone())
        (identidade,), = db.execute("SELECT id FROM identidade_local").fetchall()
        total = db.execute("SELECT count(*) FROM turnos_livres").fetchone()[0]
        _exigir(1 <= total <= 1000)
        fixos, confirmados, reservados, incertos = {}, {}, 0, 0
        for linha in db.execute("""
            SELECT t.seq,t.agente,t.canal,t.alvo,t.instante,t.modelo,t.limite,t.individual,p.provedor,
                   m.rodada,m.etapa,m.agente,m.iniciado,t.estado,t.entrada,t.saida,m.resultado
            FROM turnos_livres t JOIN provedores_livres p USING(seq)
            LEFT JOIN passos_memoria m USING(seq) ORDER BY t.seq"""):
            seq, estado, iniciado, resultado = linha[0], linha[13], linha[12], linha[-1]
            _exigir(estado in ("confirmada", "conciliada", "pendente"))
            # Um histórico apagado pode deixar recibos sem o passo associado.
            fixos[seq] = chave_registro(linha[:9])
            if estado == "pendente":
                _exigir(iniciado in (0, 1) and resultado is None)
                reservados += 1 - iniciado
                incertos += iniciado
            elif estado == "confirmada":
                _exigir(iniciado is None or (iniciado == 1 and resultado and linha[1] == linha[11]))
                confirmados[seq] = chave_registro([*linha[:-1], sha256(resultado).hexdigest() if resultado else None])
        _exigir(len(fixos) == total)
        return dict(identidade=identidade, fixos=fixos, confirmados=confirmados,
                    reservados=reservados, sem_confirmacao=incertos)


def _resumo(dados, chaves):
    return chave_registro([(k, dados.get(k)) for k in chaves])


def _diagnosticar(pasta, marco):
    pasta = caminho_local(pasta)
    _exigir(pasta.is_dir())
    codigo = marco if marco is not None else secrets.token_hex(16)
    _exigir(re.fullmatch("[a-f0-9]{32}", codigo))
    caminho = caminho_local(pasta / ("continuidade-" + codigo + ".bin"))
    contexto = b"wolf-desktop-continuidade-v1/" + codigo.encode()
    inicio = time.monotonic_ns()
    dados = _instantaneo(pasta)
    boot = _inicializacao()
    maquina = estacao.identidade(codigo)
    fixos, confirmados = dados["fixos"], dados["confirmados"]
    comum = dict(marco=codigo, tentativas=len(fixos), confirmados=len(confirmados),
                 reservados=dados["reservados"], sem_confirmacao=dados["sem_confirmacao"])
    if marco is None:
        _exigir(confirmados)
        base = dict(boot=boot, maquina=maquina, identidade=dados["identidade"],
                    seq=list(fixos), entregas=list(confirmados),
                    tentativas=_resumo(fixos, fixos), recibos=_resumo(confirmados, confirmados))
        blob = protecao_local.selar(recuperacao._json(base), contexto)
        _exigir(len(blob) <= 16384)
        recuperacao._gravar(caminho, blob)
        return dict(comum, estado="marcado", validade=boot["agora"] + _PRAZO)
    base = json.loads(protecao_local.abrir(recuperacao._ler(caminho), contexto))
    _exigir(base["maquina"] == maquina and base["identidade"] == dados["identidade"])
    preservados = (_resumo(fixos, base["seq"]) == base["tentativas"]
                   and _resumo(confirmados, base["entregas"]) == base["recibos"])
    return dict(comum, estado=_comparar(base["boot"], boot), preservados=preservados,
                confirmados_antes=len(base["entregas"]), tentativas_antes=len(base["seq"]),
                novas_tentativas=len(fixos.keys() - set(base["seq"])),
                intervalo_segundos=boot["agora"] - base["boot"]["agora"],
                tempo_diagnostico_ms=(time.monotonic_ns() - inicio + 999999) // 1000000)


def diagnosticar(pasta, marco=None):
    try:
        return _diagnosticar(pasta, marco)
    except (OSError, ValueError, TypeError, RuntimeError, OverflowError, KeyError, sqlite3.Error,
            subprocess.SubprocessError, ElementTree.ParseError):
        raise ValueError("Diagnóstico inconclusivo. Confira o perfil, o relógio, o evento 12 e o catálogo.") from None
