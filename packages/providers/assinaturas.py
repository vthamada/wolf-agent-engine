"""Cliente individual do Codex. Sem importação de credenciais pelo WOLF."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from threading import Event, Thread, Timer
from time import monotonic


_ERRO = "Franquia ou método de acesso não confirmado. Não foi autorizado o uso de API."
_SEM_CONFIRMACAO = "Sem confirmação do turno."
_PRAZO = 120
_MODELO = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,95}")
_ESQUEMA = {
    "type": "object", "additionalProperties": False, "required": ["texto", "proximo"],
    "properties": {"texto": {"type": "string"}, "proximo": {"type": "integer", "enum": list(range(9))}},
}
_SONDAS = {
    "integridade": ("Sem ferramentas. Na lista [0, null, 3], quantos valores estão ausentes? "
                    "Zero é conhecido. Responda somente com o algarismo.", "1"),
    "variacao": ("Sem ferramentas. Um saldo fictício passou de 8 para 2. Qual foi a redução absoluta? "
                 "Responda somente com o algarismo.", "6"),
}


def _exigir(ok):
    if not ok:
        raise ValueError(_ERRO)


def _cliente(nome):
    # Não pesquisar no diretório atual nem aceitar parâmetros de um perfil de agente.
    for pasta in os.get_exec_path():
        if not Path(pasta).is_absolute() or Path(pasta).resolve() == Path.cwd().resolve():
            continue
        candidato = Path(pasta) / (nome + ".exe" if os.name == "nt" else nome)
        if candidato.is_file() and os.access(candidato, os.X_OK):
            return str(candidato)
        if os.name == "nt" and nome == "claude" and (Path(pasta) / "claude.ps1").is_file():
            instalado = Path(pasta) / "node_modules/@anthropic-ai/claude-code/bin/claude.exe"
            if instalado.is_file():
                return str(instalado)
    raise ValueError("Cliente indisponível.")


def _codex():
    return _cliente("codex")


def _ambiente():
    chaves = {"XDG_DATA_HOME", "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "SYSTEMROOT", "PATH", "HOMEDRIVE",
              "HOMEPATH", "TEMP", "TMP", "TMPDIR", "PROGRAMDATA", "SYSTEMDRIVE", "WINDIR",
              "PROGRAMFILES", "PROGRAMFILES(X86)"}
    return {k: v for k, v in os.environ.items() if k.upper() in chaves}


@contextmanager
def _canal():
    with TemporaryDirectory(prefix="wolf-cota-") as local:
        with subprocess.Popen([_codex(), "app-server", "--stdio"], cwd=local, env=_ambiente(),
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as cli:
            limite = Timer(40, cli.kill)
            limite.start()
            try:
                def enviar(numero, metodo, parametros):
                    req = dict(method=metodo, params=parametros)
                    if numero:
                        req["id"] = numero
                    cli.stdin.write((json.dumps(req) + "\n").encode())
                    cli.stdin.flush()
                    if numero:
                        for _ in range(64):
                            dado = json.loads(cli.stdout.readline(262144))
                            if dado.get("id") == numero:
                                _exigir("result" in dado and "error" not in dado)
                                return dado["result"]
                        raise ValueError(_ERRO)

                enviar(1, "initialize", {"clientInfo": {"name": "wolf_piloto", "version": "1.0"}})
                enviar(None, "initialized", {})
                yield enviar
            finally:
                limite.cancel()
                if cli.poll() is None:
                    cli.terminate()
                limite.join()


def _validar(conta, limites):
    _exigir(conta.get("type") == "chatgpt" and conta.get("planType") in ("plus", "pro", "prolite", "go"))
    cota = limites.get("rateLimitsByLimitId") or {}
    uso = cota.get("codex") or limites["rateLimits"]
    _exigir(uso.get("limitId") == "codex" and uso.get("rateLimitReachedType") is None
            and uso.get("spendControlReached") in (False, None))
    creditos = uso.get("credits") or {}
    _exigir(creditos.get("hasCredits") is False and creditos.get("unlimited") is False)
    janelas = [uso["primary"]]
    if uso.get("secondary") is not None:
        janelas.append(uso["secondary"])
    for j in janelas:
        _exigir(type(j["usedPercent"]) is int and 0 <= j["usedPercent"] < 90)
    return dict(acesso="chatgpt", franquia="disponivel", janelas=len(janelas), api=False)


def _franquia(enviar):
    conta = enviar(2, "account/read", {"refreshToken": False})["account"]
    return _validar(conta, enviar(3, "account/rateLimits/read", {}))


def exigir_franquia():
    """Lê apenas pelo protocolo oficial e descarta identificadores, saldos e mensagens."""
    try:
        with _canal() as enviar:
            return _franquia(enviar)
    except (KeyError, AttributeError, TypeError, ValueError, OSError, subprocess.SubprocessError):
        raise ValueError(_ERRO) from None


def modelos_chatgpt(*, identificar=False, medir=False):
    """Confere a franquia e lista os modelos de texto visíveis no provedor oficial."""
    try:
        with _canal() as enviar:
            if identificar or medir:
                conta = enviar(2, "account/read", {"refreshToken": False})["account"]
                limites = enviar(3, "account/rateLimits/read", {})
                _validar(conta, limites)
                if medir:
                    janela = (limites.get("rateLimitsByLimitId") or {}).get("codex") or limites["rateLimits"]
                    saldos = [100 - janela[k]["usedPercent"] for k in ("primary", "secondary")
                              if janela.get(k) is not None]
            else:
                _franquia(enviar)
            vistos, modelos = set(), []
            parametros = dict(modelProvider="openai", includeHidden=False, limit=100)
            for numero in range(4, 14):
                pagina = enviar(numero, "model/list", parametros.copy())
                _exigir(type(pagina["data"]) is list)
                for item in pagina["data"]:
                    nome = item.get("model")
                    if (item.get("hidden", False) is False and type(nome) is str and _MODELO.fullmatch(nome)
                            and "text" in item.get("inputModalities", ["text"]) and nome not in modelos):
                        if item.get("isDefault") is True:
                            modelos.insert(0, nome)
                        else:
                            modelos.append(nome)
                cursor = pagina.get("nextCursor")
                if cursor is None:
                    _exigir(modelos)
                    if medir:
                        return conta.get("email"), modelos, saldos
                    return (conta.get("email"), modelos) if identificar else modelos
                _exigir(type(cursor) is str and 0 < len(cursor) <= 4096 and cursor not in vistos)
                vistos.add(cursor)
                parametros["cursor"] = cursor
            raise ValueError(_ERRO)
    except (KeyError, AttributeError, TypeError, ValueError, OSError, RecursionError, subprocess.SubprocessError):
        raise ValueError(_ERRO) from None


def diagnosticar():
    """Só informações de disponibilidade. Não fornece acesso ao conteúdo de nenhuma conta."""
    resultado = {}
    try:
        resultado["codex"] = exigir_franquia()
    except ValueError:
        resultado["codex"] = dict(franquia="nao_confirmada", api=False)
    with TemporaryDirectory(prefix="wolf-verificacao-") as local:
        for nome, provedor, args in (("claude", "claude-code", ["auth", "status", "--json"]),
                                     ("agy", "antigravity", ["usage", "--json"])):
            estado = "nao_confirmado"
            try:
                r = subprocess.run([_cliente(nome), *args], cwd=local, env=_ambiente(), timeout=30,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                _exigir(r.returncode == 0 and len(r.stdout) < 262144)
                info = json.loads(r.stdout)
                _exigir(type(info) is dict and info.get("error") is None)
                if nome == "claude" and info.get("loggedIn") is True and info.get("authMethod") == "claude.ai":
                    if info.get("subscriptionType") in ("max", "pro", "team", "enterprise", "ultra"):
                        estado = "assinatura_identificada"
                elif (nome == "agy" and info.get("status") == "SUCCESS"
                      and type(info.get("response")) is str and info["response"].strip()):
                    estado = "consulta_de_uso_disponivel"
            except (AttributeError, ValueError, OSError, subprocess.SubprocessError):
                pass
            resultado[provedor] = dict(acesso=estado, sonda="bloqueada", api=False,
                                      excedentes="nao_verificados")
    return resultado


def _resultado(linhas):
    respostas = []
    uso = None
    thread = turno = False
    for linha in linhas.splitlines():
        evento = json.loads(linha)
        tipo = evento["type"]
        _exigir(uso is None)
        if tipo == "thread.started":
            _exigir(not thread)
            thread = True
            continue
        _exigir(thread)
        if tipo == "turn.started":
            _exigir(not turno)
            turno = True
            continue
        if tipo == "warning" and not turno:
            continue
        if tipo == "turn.completed":
            _exigir(turno)
            uso = evento["usage"]
        else:
            _exigir(tipo in ("item.started", "item.completed"))
            item = evento["item"]
            # A CLI pode anunciar avisos de inicialização como itens de erro não fatais.
            # Nunca tratar turn.failed, erro de transporte ou ferramentas como aviso.
            if not turno and tipo == "item.completed" and item["type"] == "error":
                _exigir(item.get("severity") in (None, "warning"))
                continue
            _exigir(turno)
            _exigir(item["type"] in ("agent_message", "reasoning"))
            if tipo == "item.completed" and item["type"] == "agent_message":
                respostas.append(item["text"].strip())
    _exigir(uso is not None and len(respostas) == 1)
    entrada, saida = uso["input_tokens"], uso["output_tokens"]
    _exigir(all(type(x) is int and 0 < x < 10**8 for x in (entrada, saida)))
    return entrada, saida, respostas[0]


def _interpretar(linhas, esperado):
    entrada, saida, texto = _resultado(linhas)
    return entrada, saida, texto == esperado


def _comando():
    cmd = [_codex(), "exec", "--ignore-user-config", "--skip-git-repo-check", "--ephemeral",
           "--sandbox", "read-only", "--json", "-c", 'forced_login_method="chatgpt"',
           "-c", 'model_provider="openai"', "-c", 'web_search="disabled"', "-c", "project_doc_max_bytes=0",
           "-c", 'approval_policy="never"', "-c", 'history.persistence="none"', "-c", "features.view_image=false",
           "-c", "features.remote_plugin=false", "-c", "features.shell_snapshot=false"]
    for recurso in ("shell_tool", "apps", "hooks", "memories", "plugins", "multi_agent", "multi_agent_v2"):
        cmd.extend(("--disable", recurso))
    cmd.extend(("--enable", "skip_host_skill_discovery"))
    return cmd


def _provar(agente):
    """Sonda fechada, sem parâmetro de mensagem, rede de ferramentas ou chave alternativa."""
    _exigir(agente in _SONDAS)
    pergunta, esperado = _SONDAS[agente]
    cmd = [*_comando(), "-c", 'model_reasoning_effort="low"', "-"]
    try:
        with TemporaryDirectory(prefix="wolf-prova-") as local:
            r = subprocess.run(cmd, input=pergunta.encode(), cwd=local, env=_ambiente(), timeout=120,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        _exigir(r.returncode == 0 and len(r.stdout) <= 524288)
        return _interpretar(r.stdout, esperado)
    except (KeyError, AttributeError, TypeError, ValueError, OSError, subprocess.SubprocessError):
        raise ValueError(_SEM_CONFIRMACAO) from None


def _executar(cmd, local, pergunta, cancelar, *, ambiente=None):
    # O fiscal também cobre o envio pela entrada padrão caso o cliente pare de ler.
    terminou, interrompido = Event(), Event()
    limite = monotonic() + _PRAZO
    with subprocess.Popen(cmd, cwd=local, env=ambiente if ambiente is not None else _ambiente(), stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as cli:
        def vigiar():
            while not terminou.wait(0.1):
                if cancelar.is_set() or monotonic() >= limite:
                    interrompido.set()
                    cli.kill()
                    return

        fiscal = Thread(target=vigiar, daemon=True)
        fiscal.start()
        try:
            _exigir(not cancelar.is_set())
            linhas, _ = cli.communicate(input=pergunta)
            _exigir(not interrompido.is_set() and not cancelar.is_set() and cli.returncode == 0
                    and len(linhas) <= 524288)
            return linhas
        finally:
            terminou.set()
            fiscal.join()
            if cli.poll() is None:
                cli.kill()


def _unicos(pares):
    dados = dict(pares)
    _exigir(len(dados) == len(pares))
    return dados


def responder_chatgpt(prompt: str, modelo: str, cancelar: Event, *, conferir=None) -> tuple[str, int, int, int]:
    """Um turno após validação do catálogo e reserva no chamador. Sem repetição pelo WOLF."""
    try:
        _exigir(type(modelo) is str and _MODELO.fullmatch(modelo))
        _exigir(type(prompt) is str and prompt.strip() and not cancelar.is_set())
        pergunta = prompt.encode()
        with TemporaryDirectory(prefix="wolf-turno-") as local:
            esquema = Path(local) / "resposta.json"
            esquema.write_text(json.dumps(_ESQUEMA), encoding="ascii")
            cmd = [*_comando(), "--model", modelo, "--output-schema", str(esquema), "-"]
            if conferir is not None:
                email, modelos = modelos_chatgpt(identificar=True)
                _exigir(modelo in modelos)
                conferir(email)
            linhas = _executar(cmd, local, pergunta, cancelar)
        entrada, saida, resposta = _resultado(linhas)
        dados = json.loads(resposta, object_pairs_hook=_unicos)
        _exigir(type(dados) is dict and dados.keys() == {"texto", "proximo"})
        texto, proximo = dados["texto"], dados["proximo"]
        _exigir(type(texto) is str and 0 < len(texto) <= 12000 and texto.strip() and texto.encode())
        _exigir(type(proximo) is int and 0 <= proximo <= 8)
        return texto.strip(), proximo, entrada, saida
    except (KeyError, AttributeError, TypeError, ValueError, OSError, RecursionError, subprocess.SubprocessError):
        raise ValueError(_SEM_CONFIRMACAO) from None
