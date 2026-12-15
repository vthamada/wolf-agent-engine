"""Prova descartável com três somas, sem acesso aos perfis de agentes."""
import argparse
import ast
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from wolf_local import contas


def diagnosticar_hermes():
    """Inspeciona o instalador editável sem importar o finder nem abrir o perfil."""
    pacotes = Path(sys.executable).parent / "Lib" / "site-packages"
    finder = pacotes / "__editable___hermes_agent_0_7_0_finder.py"
    if not finder.is_file() or finder.is_symlink():
        return {"estado": "instalacao_nao_identificada"}
    codigo = finder.read_bytes()
    if sha256(codigo).hexdigest() != "39e955c05bf00cffffa2ba6dfba57f27a4bb1b141cc3671cfb817009fcc3d07d":
        return {"estado": "revisao_necessaria"}
    caminho = next(ast.literal_eval(x.value)["run_agent"] for x in ast.parse(codigo).body
                   if isinstance(x, ast.AnnAssign) and x.target.id == "MAPPING")
    pasta = Path(caminho).parent
    return dict(versao_metadados="0.7.0", pasta_fonte=pasta.is_dir(),
                executor=(pasta / "run_agent.py").is_file(), executado=False)


def avaliar(texto, esperado):
    s = texto.strip()
    if s == str(esperado):
        return "correto"
    if re.fullmatch(r"-?[0-9]+", s):
        return "inteiro_divergente" if int(s) != esperado else "grafia_divergente"
    return "formato_divergente"


def provar(modelos, executavel, soma):
    local = contas._local
    amostra = iter((14, 0, -3))
    testes = []

    def comparar(porta, caminho, pedido=None):
        if caminho != "generate":
            return local(porta, caminho, pedido)
        esperado = next(amostra)
        linha = {}
        for nome in ("livre", "inteiro"):
            dados = dict(pedido, keep_alive="1m") if nome == "livre" else dict(pedido, format={"type": "integer"})
            inicio = time.perf_counter_ns()
            r = local(porta, caminho, dados)
            ms = round((time.perf_counter_ns() - inicio) / 1e6, 1)
            if r.get("model") != contas._MODELO or r.get("done") is not True:
                raise ValueError("Sem confirmação.")
            linha[nome] = dict(ms=ms, resultado=avaliar(r["response"], esperado),
                               entrada=r.get("prompt_eval_count"), saida=r.get("eval_count"))
            if nome == "livre":
                original = r
        testes.append(linha)
        return original

    # Aproveita as verificações de integridade e o processo isolado do controlador.
    # O tempo externo de provar_ollama inclui as duas chamadas e não entra nas métricas.
    with patch.object(contas, "_local", comparar):
        prova = contas.provar_ollama(modelos, executavel, soma)
    if len(testes) != 3 or not all(x["local_ok"] for x in prova["testes"]):
        raise ValueError("Amostra incompleta.")
    return dict(versao=prova["versao"], modelo=prova["modelo"], testes=testes,
                direto_ns=[x["local_ns"] for x in prova["testes"]])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--modelos", type=Path)
    p.add_argument("--executavel", type=Path)
    p.add_argument("--sha256")
    args = p.parse_args()
    print(json.dumps(diagnosticar_hermes()), flush=True)
    if args.modelos or args.executavel or args.sha256:
        if not (args.modelos and args.executavel and args.sha256):
            p.error("Forneça a pasta de modelos, o executável e a soma.")
        try:
            print(json.dumps(provar(args.modelos, args.executavel, args.sha256.lower())))
        except Exception as exc:
            p.exit(1, f"Prova interrompida ({type(exc).__name__}).\n")
