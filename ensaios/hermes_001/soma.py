"""Prova 18.4 com uma única ferramenta sintética, em contêiner sem rede."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns

CASOS = [([12, 7, -3, -2], 14), ([9, -4, -5], 0), ([5, -8], -3)]


def executar():
    assert os.geteuid() != 0 and set(os.listdir("/sys/class/net")) == {"lo"}
    os.chdir("/tmp")
    os.environ.update(HOME="/tmp", HERMES_HOME="/tmp", HERMES_DISABLE_LAZY_INSTALLS="1", HERMES_SAFE_MODE="1")
    Path("config.yaml").write_text('tools:\n  tool_search:\n    enabled: "off"\n')
    sys.path[:0] = ["/runtime/hermes", "/runtime/deps"]
    from run_agent import AIAgent
    from tools.registry import registry
    from tools.toolsets import create_custom_toolset
    from openai.types.chat import ChatCompletion

    def somar(args, **kwargs):
        assert not usos and args == {"valores": valores} and all(type(v) is int for v in args["valores"])
        usos.append(sum(args["valores"]))
        return json.dumps({"total": usos[0]})

    def modelo(payload, *args, **kwargs):
        assert len(turnos) < 2
        assert [t["function"]["name"] for t in payload["tools"]] == ["somar"]
        turnos.append(1)
        if len(turnos) == 1:
            chamada = dict(id="s1", type="function",
                           function=dict(name="somar", arguments=json.dumps({"valores": valores})))
            msg = dict(role="assistant", content=None, tool_calls=[chamada])
            motivo = "tool_calls"
        else:
            resposta, = [m for m in payload["messages"] if m.get("role") == "tool"]
            msg = dict(role="assistant", content=str(json.loads(resposta["content"])["total"]))
            motivo = "stop"
        return ChatCompletion(id="sim", object="chat.completion", created=1800000000, model="synthetic",
                              choices=[dict(index=0, finish_reason=motivo, message=msg)])

    params = dict(type="object", additionalProperties=False, required=["valores"],
                  properties=dict(valores=dict(type="array", items=dict(type="integer"))))
    registry.register(name="somar", toolset="wolf", schema=dict(name="somar", description="Soma", parameters=params),
                      handler=somar)
    create_custom_toolset("wolf", "Soma", tools=["somar"])
    for i, (valores, esperado) in enumerate(CASOS):
        turnos, usos = [], []
        inicio = perf_counter_ns()
        agente = AIAgent(provider="custom", api_mode="chat_completions", model="synthetic",
                         base_url="http://127.0.0.1:1/v1", api_key="disabled", enabled_toolsets=["wolf"],
                         max_iterations=3, quiet_mode=True, skip_context_files=True, skip_memory=True,
                         skip_background_review=True, save_trajectories=False, verbose_logging=False,
                         checkpoints_enabled=False)
        assert set(agente.valid_tool_names) == {"somar"}
        agente._disable_streaming = agente._disable_streaming_seed = True
        agente._interruptible_api_call = modelo
        saida = agente.run_conversation(user_message=f"Some {valores}", task_id=f"soma-{i}")
        ms = (perf_counter_ns() - inicio) / 10**6
        assert not saida.get("error") and not saida.get("interrupted")
        assert saida["final_response"].strip() == str(esperado) and usos == [esperado] and len(turnos) == 2
        print("OK", i + 1, "ms", round(ms, 2), "ferramenta", len(usos), "simulador", len(turnos), flush=True)


def testar(runtime):
    from ensaios.hermes_001.ambiente import BASE, IMAGE, mount
    subprocess.run([*BASE, "--network=none", "--init", "--user=65534:65534", "--cpus=1", "--memory=768m",
                    "--tmpfs", "/tmp:rw,noexec,nosuid,size=128m", *mount(Path(__file__).resolve(), "/soma.py"),
                    "--mount", f"type=volume,source={runtime},target=/runtime,readonly", IMAGE,
                    "python", "-I", "-B", "-S", "/soma.py"], check=True, timeout=180)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Requer verificações habilitadas.")
    if sys.argv[0] == "/soma.py":
        executar()
    else:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from ensaios.hermes_001.ambiente import prepare
        with ExitStack() as stack:
            testar(prepare(stack, Path(sys.argv[1])))
