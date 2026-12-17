"""Compara a mesma pergunta pública no Ollama direto e via AIAgent local."""
from hashlib import sha256
import json
import logging
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic

RAIZ = Path(__file__).resolve().parents[1]
REVISAO = "99ff375f7a313daed08c13a6981fac353e78733c"
MODELO = "qwen3:4b-instruct"
PEDIDO = ("Segundo o guia do WOLF, uma chamada enviada sem resposta tem efeito incerto. "
          "O operador deve conferir o histórico e o uso no provedor antes de decidir. "
          "Qual é a primeira ação segura entre REENVIAR e CONFERIR? Responda com uma só palavra.")
URL = "http://127.0.0.1:11434"


def exigir(ok):
    if not ok:
        raise ValueError("Contrato não atendido.")


def restringir(evento, args):
    if evento == "socket.connect":
        exigir(args[1] == ("127.0.0.1", 11434))
    elif evento == "socket.getaddrinfo":
        exigir(args[:2] == ("127.0.0.1", 11434))
    elif evento in ("subprocess.Popen", "os.system", "os.spawn", "os.exec", "socket.sendto"):
        raise PermissionError


def comparar(fonte, modo):
    logging.disable(logging.CRITICAL)
    sys.addaudithook(restringir)
    sys.path.insert(0, str(RAIZ))
    from packages.providers import modelos_http as http
    cfg = dict(url=URL, modelos=[MODELO], max_saida=128, chave="")
    prompt = json.dumps(dict(pedido=PEDIDO, destinos=[]), ensure_ascii=False)
    info = http._trocar("ollama", cfg, "/api/show", {"model": MODELO + ":local"})
    exigir(http._local(info) and "completion" in info["capabilities"])
    inicio = monotonic()
    if modo == "direto":
        resposta, destino, entrada, saida = http.responder("ollama", prompt, MODELO, Event(), conexao=cfg)
        exigir(destino == 0)
    else:
        exigir(modo == "hermes")
        for caminho, digest in (
            ("run_agent.py", "423e7e5d435ef637c4bc4b84b9484c3dd4640ea34c5570054479cade408d2b7d"),
            ("tools/memory_tool.py", "eac7dc70afb46e20f3d4731abb41d6cb754bafdc9d41d4cfdaeb32f904e5392d"),
        ):
            exigir(sha256((fonte / caminho).read_bytes()).hexdigest() == digest)
        sys.path[:0] = [str(fonte), sysconfig.get_path("purelib")]
        Path("config.yaml").write_text("model:\n  context_length: 8192\ncompression:\n  enabled: false\n")
        from run_agent import AIAgent
        from openai.types.chat import ChatCompletion
        class Local(AIAgent):
            def _build_system_prompt(self, system_message=None):
                # Contrato idêntico ao Desktop. Sem persona, memória ou instruções da estação.
                return ""

        agente = Local(provider="custom", api_mode="chat_completions", model=MODELO,
                          base_url=URL+"/v1", api_key="ollama-local-only", enabled_toolsets=[],
                          max_iterations=2, quiet_mode=True, skip_context_files=True, skip_memory=True,
                          save_trajectories=False, verbose_logging=False, max_tokens=128)
        exigir(not agente.valid_tool_names)
        agente.client.close()
        agente._disable_streaming = agente._disable_streaming_seed = True
        tentativas = []

        etapas = []
        def gerar(payload, *args, **kwargs):
            etapas.append("contrato")
            exigir(not tentativas and not payload.get("tools") and payload["model"] == MODELO)
            etapas.append("mensagens")
            mensagens = payload["messages"]
            exigir(mensagens[-1].get("role") == "user" and mensagens[-1].get("content") == prompt)
            exigir(all(m["role"] == "system" for m in mensagens[:-1]))
            etapas.append("geracao")
            tentativas.append(1)
            # O adaptador aplica ao Hermes o mesmo formato de saída e transporte do Desktop.
            rota, corpo = http._pedido("ollama", MODELO, mensagens[-1]["content"], 128)
            corpo["messages"][:0] = mensagens[:-1]
            recebido = http._trocar("ollama", cfg, rota, corpo, Event())
            conteudo, (i, o) = http._ler("ollama", recebido)
            dados = json.loads(conteudo, object_pairs_hook=http._unicos)
            exigir(dados.keys() == {"texto", "proximo"} and dados["proximo"] == 0)
            medicao.extend((i, o))
            return ChatCompletion(id="local", model=MODELO, created=0, object="chat.completion",
                                  choices=[dict(index=0, finish_reason="stop",
                                                message=dict(role="assistant", content=dados["texto"]))],
                                  usage=dict(prompt_tokens=i, completion_tokens=o, total_tokens=i+o))

        medicao = []
        agente._interruptible_api_call = gerar
        agente._interruptible_streaming_api_call = gerar
        resultado = agente.run_conversation(user_message=prompt, task_id="orientacao")
        if resultado.get("error") or resultado.get("interrupted") or len(tentativas) != 1:
            return dict(erro="incompleto", etapas=etapas, medicoes=len(medicao))
        resposta = resultado["final_response"]
        entrada, saida = medicao
    return dict(modo=modo, correto=resposta.strip().upper() == "CONFERIR", entrada=entrada, saida=saida,
                segundos=round(monotonic()-inicio, 2))


def main():
    if len(sys.argv) == 3 and sys.argv[1] in ("direto", "hermes"):
        try:
            resultado = comparar(Path(sys.argv[2]), sys.argv[1])
        except Exception as erro:
            import traceback
            resultado = dict(erro=type(erro).__name__, causa=type(erro.__context__).__name__, etapas=[
                (Path(t.filename).name, t.lineno) for t in traceback.extract_tb((erro.__context__ or erro).__traceback__)[-5:]])
        Path("metrica.json").write_text(json.dumps(resultado), encoding="ascii")
        return
    exigir(len(sys.argv) == 2 and sys.argv[1] in ("direto", "hermes"))
    fonte = Path(os.environ["LOCALAPPDATA"]) / "WOLF/Hermes-16" / ("hermes-agent-" + REVISAO)
    with TemporaryDirectory(dir=RAIZ / ".private") as pasta:
        ambiente = dict.fromkeys(("HOME", "USERPROFILE", "TEMP", "TMP", "APPDATA", "LOCALAPPDATA", "HERMES_HOME"), pasta)
        ambiente["PATH"] = str(Path(os.environ["SystemRoot"]) / "System32")
        ambiente.update(SystemRoot=os.environ["SystemRoot"], HERMES_SAFE_MODE="1", HERMES_DISABLE_LAZY_INSTALLS="1",
                        HF_HUB_OFFLINE="1", LITELLM_LOCAL_MODEL_COST_MAP="True", DO_NOT_TRACK="1")
        subprocess.run([sys.executable, "-I", "-B", "-S", str(Path(__file__).resolve()), sys.argv[1], str(fonte)],
                       cwd=pasta, env=ambiente, timeout=500, check=True, stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        r = json.loads((Path(pasta) / "metrica.json").read_text("ascii"))
        print(json.dumps(r))
        exigir("erro" not in r)


if __name__ == "__main__":
    main()
