"""Prova voluntária de inferência e reabertura com um servidor local real."""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


def executar(provedor, modelo, pergunta, pacote=None, url=None):
    sys.path.insert(0, str(pacote or Path(__file__).resolve().parents[1]))
    from estudio import preparar

    with TemporaryDirectory(prefix="wolf-local-") as pasta:
        anterior = os.environ.get("LOCALAPPDATA")
        os.environ["LOCALAPPDATA"] = pasta
        try:
            raiz = Path(pasta) / "dados-estudio-18"
            mesa = preparar(raiz, desktop=True)
            c = mesa.executar({"acao": "catalogo"})
            if c["agentes"] or c["grupos"] or c["uso"]["tentativas"]:
                raise RuntimeError("Perfil inicial preenchido.")
            if url:
                mesa.livre.executar(dict(acao="configurar_conexao", provedor=provedor, url=url,
                                         chave="", modelos=[], limite=0, max_saida=2048))
            consulta = mesa.livre.executar(dict(acao="consultar_provedores", provedores=[provedor]))
            if modelo not in consulta["modelos"].get(provedor, []):
                raise RuntimeError("Modelo indisponível neste servidor.")
            agente = dict(id="", nome="Assistente WOLF", instrucoes="Responda em português de forma objetiva.",
                          icone="shield", cor="teal", permissoes=[], ferramentas=[], provedor=provedor,
                          modelo="cobertura", modelo_real=modelo, teto=1)
            c = mesa.executar(dict(acao="agente", versao=c["versao"], dados=agente))
            chave = c["agentes"][0]["id"]
            canal = dict(canal="direto", id=chave)
            perfil = dict(modelo=modelo, teto=1, provedor=provedor, confirmado=True,
                          revisao=consulta["conexoes"][provedor]["revisao"])
            resposta = mesa.livre.executar(dict(acao="livre", **canal, texto=pergunta, destino=chave,
                                                perfis={chave: perfil}, versao=c["versao"], autorizo=True,
                                                maximo=1, teto=1))
            primeiro = resposta["respostas"][0]
            if not primeiro["texto"].strip():
                raise RuntimeError("Resposta vazia.")
            reaberta = preparar(raiz, desktop=True)
            historico = reaberta.livre.executar(dict(acao="historico_livre", **canal))
            recuperado = reaberta.livre.executar(dict(acao="retomar_livre", **canal, autorizo=True,
                                                      rodada=resposta["rodada"], versao=historico["versao"]))
            uso = reaberta.executar(dict(acao="catalogo"))["uso"]
            if (len(historico["trocas"]) != 1 or historico["trocas"][0]["estado"] != "concluida"
                    or recuperado["respostas"][0]["texto"] != primeiro["texto"]
                    or uso["tentativas"] != 1 or uso["pendente"]):
                raise RuntimeError("Histórico ou contagem divergente.")
            print(json.dumps(dict(provedor=provedor, tentativas=uso["tentativas"], recuperado=True,
                                  entrada=primeiro["entrada"], saida=primeiro["saida"])))
        finally:
            if anterior is None:
                del os.environ["LOCALAPPDATA"]
            else:
                os.environ["LOCALAPPDATA"] = anterior


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("provedor", choices=("ollama", "llamacpp", "lmstudio"))
    cli.add_argument("modelo")
    cli.add_argument("--pacote", type=Path)
    cli.add_argument("--url")
    args = cli.parse_args()
    pergunta = input("Pergunta pública para o modelo local: ").strip()
    if not pergunta:
        cli.error("Informe uma pergunta.")
    executar(args.provedor, args.modelo, pergunta, args.pacote, args.url)
