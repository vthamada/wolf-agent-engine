"""Claude Code pessoal em modo restrito. O cliente oficial é o único leitor da sessão."""

import json
import subprocess
from tempfile import TemporaryDirectory
from threading import Event

from packages.providers import assinaturas


_ALIASES = ("sonnet", "haiku", "opus")
_ACESSO = "Confira a assinatura individual e o login no Claude Code oficial."
_FALHA = "O Claude Code não confirmou uma resposta válida."
_ERROS = (AttributeError, KeyError, OSError, RecursionError, TypeError, ValueError, subprocess.SubprocessError)


def _ambiente():
    env = assinaturas._ambiente()
    env["CLAUDE_CODE_SKIP_PROMPT_HISTORY"] = "1"
    for recurso in ("AUTO_MEMORY", "CLAUDE_MDS", "NONESSENTIAL_TRAFFIC", "OFFICIAL_MARKETPLACE_AUTOINSTALL",
                    "ADVISOR_TOOL", "BACKGROUND_TASKS", "TERMINAL_TITLE", "BUNDLED_SKILLS",
                    "NONSTREAMING_FALLBACK", "REFUSAL_FALLBACK"):
        env["CLAUDE_CODE_DISABLE_" + recurso] = "1"
    return env


def _cliente():
    # --bare desativa a autenticação por assinatura. --safe-mode preserva o login do titular.
    # Políticas gerenciadas prevalecem sobre os parâmetros. Uso apenas em instalação individual.
    return [assinaturas._cliente("claude"), "--safe-mode", "--restricted", "--strict-mcp-config",
            "--settings", '{"disableAllHooks":true,"forceLoginMethod":"claudeai"}']


def _conta(cmd, pasta, env):
    r = subprocess.run([*cmd, "auth", "status", "--json"], stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd=pasta, env=env, timeout=30)
    if r.returncode or len(r.stdout) > 262144:
        raise ValueError(_ACESSO)
    conta = json.loads(r.stdout, object_pairs_hook=assinaturas._unicos)
    if (conta.get("loggedIn") is not True or conta.get("authMethod") != "claude.ai"
            or conta.get("subscriptionType") not in ("pro", "max", "ultra")
            or conta.get("apiProvider") != "firstParty" or conta.get("apiKeySource") not in (None, "none")
            or conta.get("error") is not None):
        raise ValueError(_ACESSO)

    return conta.get("email")

def modelos() -> list[str]:
    """Aliases do CLI. A modalidade de login não atesta cotas ou créditos extras."""
    try:
        with TemporaryDirectory(prefix="wolf-claude-") as local:
            _conta(_cliente(), local, _ambiente())
        return list(_ALIASES)
    except _ERROS:
        raise ValueError(_ACESSO) from None


def _resultado(raw, modelo):
    r = json.loads(raw, object_pairs_hook=assinaturas._unicos)
    if (r["type"] != "result" or r["subtype"] != "success" or r["is_error"] is not False
            or r.get("permission_denials") or r.get("errors") or r.get("error")
            or type(r["num_turns"]) is not int or not 1 <= r["num_turns"] <= 2):
        raise ValueError(_FALHA)
    usos = r["modelUsage"]
    if type(usos) is not dict or not usos or any(modelo not in nome.split("-") for nome in usos):
        raise ValueError(_FALHA)
    uso = r["usage"]
    if any(uso.get("server_tool_use", {}).values()):
        raise ValueError(_FALHA)
    # A leitura e a criação de cache também compõem a entrada em Claude Code.
    insumos = [uso["input_tokens"], uso.get("cache_creation_input_tokens", 0),
               uso.get("cache_read_input_tokens", 0)]
    saida = uso["output_tokens"]
    if not all(type(n) is int and 0 <= n < 10**8 for n in (*insumos, saida)) or not sum(insumos) or not saida:
        raise ValueError(_FALHA)
    dados = r["structured_output"]
    if type(dados) is not dict or dados.keys() != {"texto", "proximo"}:
        raise ValueError(_FALHA)
    texto, proximo = dados["texto"], dados["proximo"]
    if (type(texto) is not str or not texto.strip() or len(texto) > 12000 or not texto.encode()
            or type(proximo) is not int or not 0 <= proximo <= 8):
        raise ValueError(_FALHA)
    return texto.strip(), proximo, sum(insumos), saida


def responder(prompt: str, modelo: str, cancelar: Event, *, conferir=None) -> tuple[str, int, int, int]:
    """Executar uma tentativa já reservada pelo controlador, sem repetir envios."""
    try:
        if modelo not in _ALIASES or type(prompt) is not str or not prompt.strip() or cancelar.is_set():
            raise ValueError(_FALHA)
        with TemporaryDirectory(prefix="wolf-claude-") as local:
            base, env = _cliente(), _ambiente()
            email = _conta(base, local, env)
            if conferir is not None:
                conferir(email)
            if cancelar.is_set():
                raise ValueError(_FALHA)
            # StructuredOutput é o formatador interno do cliente. Nenhuma ferramenta do usuário.
            cmd = [*base, "-p", "--model", modelo, "--output-format", "json", "--json-schema",
                   json.dumps(assinaturas._ESQUEMA), "--no-session-persistence", "--system-prompt-snapshot", "off",
                   "--system-prompt", "Atue como especialista de texto. Responda usando StructuredOutput.",
                   "--max-turns", "2", "--tools", "", "--disallowedTools", "mcp__*",
                   "--permission-mode", "dontAsk", "--permission-prompts", "none",
                   "--disable-slash-commands", "--no-chrome", "--prompt-suggestions", "off"]
            raw = assinaturas._executar(cmd, local, prompt.encode(), cancelar, ambiente=env)
            return _resultado(raw, modelo)
    except _ERROS:
        raise ValueError(_FALHA) from None
