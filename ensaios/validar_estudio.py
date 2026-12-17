"""Exercita o pacote do Estúdio no navegador local com dados e perfil temporários."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import os
import secrets
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch
from zipfile import ZipFile

AQUI = Path(__file__).resolve().parent


def entregar_missao(raiz, senha):
    """Exercita os mesmos controles do projeto que o navegador acabou de criar."""
    from packages.enterprise.empresa import Empresa
    contas = {}
    for nome in ("gestor", "operador", "lia", "auditor", "supervisor"):
        conta = Empresa(raiz, "demonstracao", "operacao")
        conta.fila.entrar(nome, senha)
        contas[nome] = conta
        if nome == "gestor":
            conta.fila.operador("criar", "lia", "operador", senha)

    def agir(nome, acao, **dados):
        return contas[nome].executar("equipe", dict(missao="lote", evento=acao, acao=acao, **dados))

    try:
        agir("gestor", "criar", aprovador="supervisor", auditor="auditor", coordenador="operador",
             especialistas=["lia"], objetivo="Conferir 7 + 7", prazo=600, teto=2, rodadas=1,
             canais=[["operador", "lia"], ["lia", "operador"]],
             etapas=[dict(id="saldo", criterio="Somar", responsavel="lia", deps=[], risco=False)])
        agir("operador", "consultar", destino="lia", texto="Conferir a origem")
        agir("lia", "iniciar_consulta", consulta="consultar", versao=2)
        agir("lia", "responder_consulta", consulta="consultar", tentativa=1,
             desfecho="entregue", texto="<em>TesteProtegido</em>")
        agir("lia", "iniciar", etapa="saldo", versao=4)
        agir("lia", "responder", etapa="saldo", tentativa=2, texto="14", desfecho="entregue", divergencia="")
        agir("operador", "consolidar", texto="Saldo aprovado 14", versao=6)
        agir("auditor", "auditar", texto="Certo", favoravel=True, versao=7)
        agir("supervisor", "decidir", texto="Aprovado", aprovar=True, versao=8)
    finally:
        for conta in contas.values():
            conta.fila.sair()


def validar(pasta, saida, conversas=False, livre=False, misto=False, evolution=False, empresa=False):
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Instale Node.js com WebSocket nativo para o ensaio de navegador.")
    kit = pasta / "estudio.zip"
    sys.path.insert(0, str(AQUI.parent))
    from scripts.empacotar_estudio import criar
    criar(kit)
    with ZipFile(kit) as pacote:
        for linha in pacote.read("SHA256SUMS.txt").decode().splitlines():
            soma, nome = linha.split("  ")
            if sha256(pacote.read(nome)).hexdigest() != soma:
                raise ValueError("Soma divergente.")
        app = Path(pacote.extract("WOLF-Estudio.pyz", pasta))
    sys.path.insert(0, str(app))
    import estudio
    if Path(estudio.__loader__.archive) != app:
        raise ValueError("O ensaio exige o programa empacotado.")
    with patch("estudio.iniciar") as abrir:
        runpy.run_path(str(app), run_name="__main__")
        abrir.assert_called_once_with(pasta / "dados-estudio-18")
    print("SHA256 do aplicativo", sha256(app.read_bytes()).hexdigest(), flush=True)
    saida.mkdir(exist_ok=False)
    def paralelo(prompt):
        etapa = json.loads(prompt.split("\n")[-1]).get("etapa")
        return {
            "preparacao": ("Conferir saldo e devoluções.", 0, 40, 8),
            "plano": ("1|Calcule o saldo provisório.\n2|Confira o movimento líquido.", 0, 81, 17),
            "revisao": ("Lia, desconte os dois livros devolvidos ao fornecedor.", 1, 94, 14),
            "correcao": ("Corrigi o saldo para 14 livros.", 0, 48, 11),
            "final": ("O saldo provisório era 16. Após a devolução, restam 14 livros.", 0, 114, 21),
        }.get(etapa)

    def claude(prompt, modelo, cancelar):
        if '"etapa": "parecer"' in prompt:
            return "O saldo provisório é de 16 livros.", 0, 53, 13
        return paralelo(prompt) or ("Proposta inicial · 12 + 7 − 3 = 16 livros.", 2, 23, 12)

    def responder(prompt, modelo, cancelar):
        if misto:
            if '"etapa": "parecer"' in prompt:
                return "Movimento líquido de 4 livros.", 0, 43, 8
            if "Proposta inicial" not in prompt:
                raise AssertionError("Faltou a entrega da origem.")
            if '"destinos": []' in prompt:
                return "Conferência concluída. O saldo final é de 16 livros.", 0, 28, 11
            return "O cálculo confere. Solicito uma revisão final.", 3, 28, 11
        if "Teste de parada" in prompt:
            cancelar.wait(12)
            raise ValueError("Interrompido")
        if "Teste individual" in prompt:
            return "Canal individual", 0, 11, 8
        if modelo == "modelo-a":
            return "A soma é 16. Encaminho para revisão.", 2, 21, 9
        return "Conferi os dois valores. O total é 16.", 0, 25, 10

    def antigravity(prompt, modelo, cancelar):
        if '"etapa":' in prompt:
            if '"etapa": "revisao"' in prompt and "Pausar na revisão" in prompt:
                cancelar.set()
            return paralelo(prompt)
        if "Teste direto" in prompt:
            return "Conversa individual confirmada.", 0, 10, 5
        if '"entrega_anterior": null' in prompt:
            return "Cheguei a 16 livros. Lia, confira as entradas e saídas.", 1, None, None
        if "O cálculo confere" not in prompt:
            raise AssertionError("A revisão exige a análise intermediária.")
        return "Revisão concluída. O saldo final é de 16 livros.", 0, None, None

    # O ensaio de navegador nunca acessa credenciais, mesmo se um teste sair do fluxo previsto.
    from packages.orchestration import turno
    with (patch.object(turno, "_enviar", turno.processar),
          patch("packages.providers.assinaturas._cliente", side_effect=AssertionError),
          patch("packages.providers.assinaturas.modelos_chatgpt", return_value=["modelo-a", "modelo-b"]),
          patch("packages.providers.assinaturas.responder_chatgpt", side_effect=responder),
          patch("packages.providers.claude.modelos", return_value=["sonnet", "haiku"]),
          patch("packages.providers.claude.responder", side_effect=claude),
          patch("packages.providers.antigravity.modelos", return_value=["gemini-4-hydrogen-low"]),
          patch("packages.providers.antigravity.responder", side_effect=antigravity),
          estudio.Estudio(estudio.preparar(pasta / "dados")) as servidor):
        thread = Thread(target=servidor.atender)
        thread.start()
        try:
            def rodada(aprovacoes):
                return subprocess.run(
                    [node, str(AQUI / "estudio.cjs"), estudio.navegador(), str(pasta / ("perfil2" if aprovacoes else "perfil")), str(saida),
                     *(["--aprovacoes"] if aprovacoes else []),
                     *(["--conversas"] if conversas else []), *(["--livre"] if livre else []),
                     *(["--misto"] if misto else []), *(["--evolution"] if evolution else []),
                     *(["--empresa"] if empresa else [])],
                    env={**os.environ, "WOLF_TESTE_SENHA": senha},
                    input=(servidor.origem + "/#" + servidor.chave).encode(), cwd=pasta,
                    stderr=subprocess.DEVNULL, timeout=240).returncode
            senha = secrets.token_urlsafe(24)
            falha = rodada(False)
            if falha or not empresa:
                return falha
            entregar_missao(servidor.central.raiz, senha)
            return rodada(True)
        finally:
            servidor.fim = True
            thread.join()


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--empresa", action="store_true", help="Testar projeto protegido com contas sintéticas.")
    cli.add_argument("--capturas", type=Path, help="Nova pasta opcional para guardar as capturas.")
    cli.add_argument("--conversas", action="store_true", help="Usar somente a equipe de exemplo em catálogo vazio.")
    cli.add_argument("--livre", action="store_true", help="Testar conversa livre com cliente substituído.")
    cli.add_argument("--misto", action="store_true", help="Testar o grupo com três clientes substituídos.")
    cli.add_argument("--evolution", action="store_true", help="Testar o laboratório de evolução com dados sintéticos.")
    args = cli.parse_args()
    destino = args.capturas
    with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        sys.exit(validar(Path(tmp), destino.resolve() if destino else Path(tmp) / "capturas",
                         args.conversas, args.livre, args.misto, args.evolution, args.empresa))
