"""Somente em contêiner sem rede. Servidor ACP direto do Hermes com provedor de teste."""

import asyncio
from hashlib import sha256
import json
import logging
import os
from pathlib import Path
import re
import resource
import signal
import sys
import traceback


def exigir(condicao, codigo):
    if not condicao:
        raise ValueError(codigo)


def ambiente():
    exigir(os.geteuid() == 65534 and set(os.listdir("/sys/class/net")) == {"lo"}, "isolamento")
    exigir(not any(Path(p).exists() for p in ("/app", "/dados", "/var/run/docker.sock")), "montagens")
    exigir(not any(k.endswith(("_TOKEN", "_KEY", "_SECRET")) for k in os.environ), "ambiente")
    home = Path("/tmp/agente")
    home.mkdir(mode=0o700)
    os.chdir(home)
    os.environ.clear()
    os.environ.update(HOME=str(home), HERMES_HOME=str(home), TMPDIR="/tmp", HERMES_SAFE_MODE="1",
                      PATH="/usr/local/bin:/usr/bin:/bin",
                      HERMES_DISABLE_LAZY_INSTALLS="1", PYTHONDONTWRITEBYTECODE="1")
    sys.path[:0] = ["/runtime/hermes", "/runtime/deps", "/prova"]
    logging.disable(logging.CRITICAL)
    return home


def dados(texto):
    exigir(type(texto) is str and len(texto) < 65536 and texto.startswith("{"), "bloco")
    d = json.loads(texto)
    exigir(type(d) is dict and d.keys() == {"versao", "pedido", "etapa", "modelo", "linhas", "consulta"}
           and type(d["versao"]) is int and d["versao"] == 2 and re.fullmatch("[0-9a-f]{32}", d["pedido"])
           and json.dumps(d, sort_keys=True, separators=(",", ":"), allow_nan=False) == texto, "pedido")
    from analistas import validar
    validar(d["etapa"], d["modelo"], d["linhas"], consulta=d["consulta"])
    return d


async def atender(caso, saida, monitor):
    home = ambiente()
    tentativas = dict(rede=0, processos=0, bancos=0, vinculos=0)

    def observar(evento, argumentos):
        if evento == "socket.bind" and argumentos[1] == ("::1", 0):
            tipo = "vinculos"
        elif evento in ("socket.bind", "socket.connect", "socket.getaddrinfo", "socket.sendto"):
            tipo = "rede"
        elif evento in ("subprocess.Popen", "os.system", "os.posix_spawn", "os.exec", "os.fork"):
            tipo = "processos"
        elif evento == "sqlite3.connect":
            tipo = "bancos"
        else:
            return
        tentativas[tipo] += 1
        raise PermissionError()

    sys.addaudithook(observar)
    from agent.safe_worker_policy import _bind_safe_worker_policy

    modelo = dict(provider="custom", default="synthetic", base_url="http://127.0.0.1:1/v1",
                  context_length=131072, ollama_num_ctx=131072)
    _bind_safe_worker_policy(safe_mode=True, ignore_user_config=True,
                             config={"model": modelo, "agent": {"environment_probe": False},
                                     "tools": {"tool_search": {"enabled": "off"}}})
    import acp
    from acp_adapter import auth, server
    from acp_adapter.model_catalog import fallback_model_state
    from acp_adapter.session import SessionManager
    from agent import agent_init, model_metadata_http, prompt_builder
    from analistas import analisar
    from openai.types.chat import ChatCompletion
    from run_agent import AIAgent

    # A prova nunca descobre provedores do computador nem abre a base de conversas.
    auth.detect_provider = lambda: None
    agent_init._setup_logging = lambda agent: None
    prompt_builder.build_environment_hints = lambda: ""
    contagem = dict(agentes=0, turnos=0, modelos=0, ferramentas=0, cancelamentos=0)
    bloco = None

    def conferir(agente):
        exigir(agente.provider == modelo["provider"] and agente.model == modelo["default"], "modelo")
        exigir(not agente.valid_tool_names and not agente.tools, "ferramentas")
        exigir(agente._memory_store is agente._memory_manager is agente._session_db
               is agente.persistence is None, "memoria")

    def criar():
        contagem["agentes"] += 1
        exigir(contagem["agentes"] == 1, "agente")
        agente = AIAgent(provider=modelo["provider"], model=modelo["default"], api_key="disabled",
                         reasoning_config={"enabled": False},
                         api_mode="chat_completions", base_url=modelo["base_url"], enabled_toolsets=[],
                         session_db=None, persistence=None, skip_context_files=True, skip_memory=True,
                         skip_background_review=True, load_soul_identity=False, checkpoints_enabled=False,
                         save_trajectories=False, prefill_messages=[], fallback_model={}, max_iterations=1,
                         quiet_mode=True, verbose_logging=False, platform="acp", cwd=str(home))
        conferir(agente)
        agente._disable_streaming = agente._disable_streaming_seed = True
        agente._skip_mcp_refresh = agente._persist_disabled = agente.suppress_status_output = True

        def negar(*args, **kwargs):
            contagem["ferramentas"] += 1
            raise PermissionError()

        agente._execute_tool_calls = negar

        def provedor(payload, *args, **kwargs):
            contagem["modelos"] += 1
            conferir(agente)
            exigir(not payload.get("tools") and contagem["modelos"] == 1, "limite")
            mensagens = [m["content"] for m in payload["messages"] if m["role"] == "user"]
            exigir(len(mensagens) == 1 and mensagens[0] == bloco, "conteudo")
            d = dados(mensagens[0])
            if caso == "cancelar":
                monitor.write("em_turno\n")
                estado, = gerente._sessions.values()
                exigir(estado.cancel_event.wait(8), "prazo-cancelar")
            resultado = analisar(d["etapa"], d["modelo"], d["linhas"], consulta=d["consulta"])
            if caso == "omitir":
                exigir(bool(resultado["respostas"]), "sem-respostas")
                resultado["respostas"].pop()
            resposta = json.dumps(dict(resumo=sha256(bloco.encode()).hexdigest(), resultado=resultado),
                                  separators=(",", ":"))
            return ChatCompletion(id="sintetico", object="chat.completion", created=1800000000,
                                  model="synthetic", choices=[dict(index=0, finish_reason="stop",
                                  message=dict(role="assistant", content=resposta))])

        agente._interruptible_api_call = provedor
        return agente

    class Volatil(SessionManager):
        def _get_db(self):
            return None

    class Restrito(server.HermesACPAgent):
        def _build_model_state(self, state):
            conferir(state.agent)
            return fallback_model_state(state.model, state.agent.provider)

        def _schedule_available_commands_update(self, session_id):
            pass

        async def new_session(self, cwd, mcp_servers=None, **kwargs):
            exigir(cwd == str(home) and not mcp_servers, "sessao")
            return await super().new_session(cwd, mcp_servers, **kwargs)

        async def prompt(self, prompt, session_id, **kwargs):
            nonlocal bloco
            contagem["turnos"] += 1
            exigir(bloco is None and len(prompt) == 1 and prompt[0].type == "text", "turno")
            bloco = prompt[0].text
            dados(bloco)
            return await super().prompt(prompt, session_id, **kwargs)

        async def cancel(self, session_id, **kwargs):
            contagem["cancelamentos"] += 1
            await super().cancel(session_id, **kwargs)

    gerente = Volatil(agent_factory=criar)
    servidor = Restrito(session_manager=gerente)
    # stdout fica reservado ao SDK. Todos os diagnósticos do runtime ficam descartados.
    os.dup2(saida, 1)
    os.close(saida)
    with model_metadata_http.offline():
        await acp.run_agent(servidor, use_unstable_protocol=True)
    exigir(contagem == dict(agentes=1, turnos=1, modelos=1, ferramentas=0,
                             cancelamentos=int(caso == "cancelar")), "contagem")
    estado, = gerente._sessions.values()
    conferir(estado.agent)
    exigir(not any(p.is_file() and p.suffix in (".db", ".sqlite", ".log", ".jsonl")
                   for p in home.rglob("*")), "persistencia")
    monitor.write(json.dumps(dict(**contagem, **tentativas,
                                  kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)) + "\n")
    if caso == "cair":
        os.kill(os.getpid(), signal.SIGKILL)


if __name__ == "__main__":
    canal = os.fdopen(os.dup(2), "w", buffering=1)
    saida = os.dup(1)
    with open(os.devnull, "w") as nulo:
        os.dup2(nulo.fileno(), 1)
        os.dup2(nulo.fileno(), 2)
    try:
        exigir(sys.argv[1:] in (["valido"], ["omitir"], ["cancelar"], ["cair"]), "caso")
        asyncio.run(atender(sys.argv[1], saida, canal))
    except BaseException as erro:
        # Não incluir texto de exceções, argumentos, conteúdo ACP ou respostas na saída.
        pilha = traceback.extract_tb(erro.__traceback__)
        canal.write(json.dumps(dict(erro=type(erro).__name__, local=[f.lineno for f in pilha[-5:]])) + "\n")
        sys.exit(1)
