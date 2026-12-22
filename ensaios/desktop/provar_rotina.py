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
from packages.platforms.windows import isolar_processo
from packages.providers import config_modelos, contas
from packages.orchestration import rotinas


def exigir(ok):
    if not ok:
        raise RuntimeError("Confira a versão local, o modelo e o recibo da rotina.")


def provar_equipe(base):
    from estudio import preparar
    raiz = base / "WOLF" / "Desktop"
    raiz.mkdir(parents=True)
    mesa = preparar(raiz / "dados-estudio-18", desktop=True)
    catalogo = mesa.livre.catalogo
    c = catalogo.executar(dict(acao="catalogo"))
    for nome, instrucao in (("Orientador", "Sugira um exercício curto de Git para iniciantes."),
                            ("Revisor", "Transforme o parecer anterior em uma tarefa de estudo de dez minutos.")):
        perfil = dict(id="", nome=nome, instrucoes=instrucao, provedor="ollama", modelo_real=contas._MODELO,
                      permissoes=["enviar", "receber"], ferramentas=[], teto=0, modelo="cobertura",
                      icone="book", cor="blue")
        c = catalogo.executar(dict(acao="agente", versao=c["versao"], dados=perfil))
    c = catalogo.executar(dict(acao="grupo", versao=c["versao"], dados=dict(
        id="", nome="Estudos", membros=[a["id"] for a in c["agentes"]])))
    s = rotinas.Rotinas()
    destino = next(d for d in s.executar(dict(acao="painel"))["destinos"] if d["canal"] == "grupo")
    canal = dict(id=destino["id"], canal="grupo")
    v = dict(canal, referencia=destino["referencia"], confirmar=True, modo="analisar",
             objetivo="Entender o que muda quando faço um commit.")
    with patch.object(s, "iniciar"):
        s.executar(dict(acao="criar", id=str(uuid4()), tipo="lembrete", nome="Estudar Git",
                        agente=destino["nome"], termo="", alvo="", limite=1, intervalo=0,
                        atraso=0, confirmar=True, vinculo=v))
    # Ponto de corte após o primeiro commit de parecer, antes de reservar o próximo.
    corte = """import os, sys
sys.path.insert(0, sys.argv[1])
from packages.orchestration.rotinas import Rotinas
class Corte(Rotinas):
    def _banco(self):
        from contextlib import contextmanager
        @contextmanager
        def transacao():
            with Rotinas._banco(self) as db:
                yield db
                parar = any(r.get("entre") and len(r["equipe"]) == 1 for r in self._abertas(db))
            if parar:
                os._exit(77)
        return transacao()
Corte().trabalhar()
"""
    saida = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", corte, str(ROOT)], timeout=220)
    exigir(saida.returncode == 77)
    painel = s.executar(dict(acao="painel"))
    exigir(not painel["avisos"] and len(painel["rotinas"][0]["equipe"]) == 1)
    primeiro = painel["rotinas"][0]["equipe"][0]
    for i in range(2):
        subprocess.run([sys.executable, "-I", "-B", "-S", str(ROOT / "estudio.py"), "rotinas",
                        "supervisionar"], check=True, timeout=230)
        avisos = s.executar(dict(acao="canal", **canal))["avisos"]
        exigir(len(avisos) == 1 and len(avisos[0]["equipe"]) == 2 and avisos[0]["equipe"][0] == primeiro)
        if not i:
            recibo = avisos[0]
        exigir(avisos[0] == recibo)
        rotina, = s.executar(dict(acao="painel"))["rotinas"]
        historico = s.executar(dict(acao="historico", id=rotina["id"], versao=rotina["versao"]))
        item, = historico["execucoes"]
        exigir(item["numero"] == recibo["numero"] and item["situacao"] == "aviso")
        exigir([(m["entrada"], m["saida"]) for m in item["respostas"]] ==
               [(m["entrada"], m["saida"]) for m in recibo["equipe"]])
        exigir(all("texto" not in m for m in item["respostas"]))
    for a in c["agentes"]:
        exigir(not s.executar(dict(acao="canal", canal="direto", id=a["id"]))["avisos"])
    exigir(all(m["texto"] and m["entrada"] and m["saida"] for m in recibo["equipe"]))
    print(json.dumps(dict(modelo=contas._MODELO, corte=77, confirmados_antes=1, avisos=len(avisos),
        tokens=[[m["entrada"],m["saida"]] for m in recibo["equipe"]], duracao_ms=recibo["duracao_ms"],
        recibo_preservado=True, historico_verificado=True, avisos_em_outros_canais=0)))


def provar(equipe=False):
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
            terminar = isolar_processo(proc)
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
                if equipe:
                    return provar_equipe(Path(d))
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
    exigir(sys.argv[1:] in ([], ["--grupo"]))
    provar(equipe=bool(sys.argv[1:]))
