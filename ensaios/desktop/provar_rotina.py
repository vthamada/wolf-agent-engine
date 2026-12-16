"""Exercita uma única sugestão com o Ollama homologado em perfil descartável."""
from hashlib import file_digest
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from wolf_local import config_modelos, contas, rotinas


def exigir(ok):
    if not ok:
        raise RuntimeError("Confira a versão local, o modelo e o recibo da rotina.")


def provar():
    exe = Path(shutil.which("ollama.exe"))
    contas._arquivo(exe, 512 * 1024 * 1024)
    with exe.open("rb") as arq:
        exigir(file_digest(arq, "sha256").hexdigest() ==
               "617acbf666264a4cce56b068280261f3e21eda9cc8983dee124c3a2791c6d00f")
    with TemporaryDirectory(dir=ROOT / ".private") as d:
        tmp = Path(d)
        contas._modelo(Path.home() / ".ollama/models", tmp / "modelos")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            porta = s.getsockname()[1]
        host = "127.0.0.1:" + str(porta)
        ambiente = dict.fromkeys(("USERPROFILE", "HOME", "TEMP", "TMP", "APPDATA", "LOCALAPPDATA"), d)
        ambiente.update(SystemRoot=os.environ["SystemRoot"], OLLAMA_HOST=host,
                        OLLAMA_MODELS=str(tmp / "modelos"), OLLAMA_NO_CLOUD="1", OLLAMA_NOHISTORY="1",
                        OLLAMA_NOPRUNE="1", OLLAMA_NUM_PARALLEL="1", OLLAMA_MAX_LOADED_MODELS="1",
                        CUDA_VISIBLE_DEVICES="-1", GGML_VK_VISIBLE_DEVICES="-1")
        proc = subprocess.Popen([str(exe), "serve"], env=ambiente, cwd=d, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        terminar = None
        try:
            terminar = contas._isolar(proc)
            for _ in range(30):
                exigir(proc.poll() is None)
                try:
                    exigir(contas._local(porta, "version")["version"] == "0.40.22")
                    break
                except ConnectionRefusedError:
                    time.sleep(.1)
            else:
                raise RuntimeError("Servidor local indisponível.")
            modelos = contas._local(porta, "tags")["models"]
            exigir(len(modelos) == 1 and modelos[0]["digest"] == contas._ORIGINAL)
            with patch.dict(os.environ, LOCALAPPDATA=d):
                config_modelos.administrar(dict(acao="configurar_conexao", provedor="ollama",
                    url="http://" + host, chave="", max_saida=384, modelos=[contas._MODELO], limite=0))
                ia = dict(provedor="ollama", modelo=contas._MODELO, confirmar=True,
                          objetivo="Planejar 20 minutos de estudo sobre o funcionamento do Git.")
                servico = rotinas.Rotinas()
                with patch.object(servico, "iniciar"):
                    servico.executar(dict(acao="criar", id=str(uuid4()), tipo="lembrete",
                        nome="Hora de estudar", agente="Estudos", termo="", alvo="", limite=1,
                        intervalo=0, atraso=0, confirmar=True, ia=ia))
                cmd = [sys.executable, "-I", "-B", "-S", str(ROOT / "estudio.py"), "rotinas", "executar"]
                for _ in range(2):
                    subprocess.run(cmd, check=True, timeout=220)
                    p = servico.executar({"acao": "painel"})
                    exigir(len(p["avisos"]) == 1 and p["rotinas"][0]["estado"] == "concluida")
                    aviso = p["avisos"][0]
                    resposta = aviso["sugestao"]
                    exigir(resposta["texto"] and resposta["entrada"] and resposta["saida"])
                    print(json.dumps(dict(modelo=resposta["modelo"], avisos=len(p["avisos"]),
                         entrada=resposta["entrada"], saida=resposta["saida"],
                         numero=aviso["numero"], duracao_ms=aviso["duracao_ms"])))
        finally:
            if terminar:
                terminar()
            elif proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=20)


if __name__ == "__main__":
    provar()
