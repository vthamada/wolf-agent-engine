"""Executa a suíte local em uma imagem já presente, sem montar o checkout ou o perfil."""

import argparse
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
IMAGE = "sha256:f3fa41d74a768c2fce8016b98c191ae8c1bacd8f1152870a3f9f87d350920b7c"
ARQUIVOS = (
    "tests/__init__.py", "LICENSE", "NOTICE", "MARCA.md", "TERCEIROS.md",
    "tests/test_recuperar_leitura.py", "tests/test_recibo_leitura.py",
    "tests/test_rotas.py", "tests/test_painel_rotas.py",
    "wolf_local/mcp.py", "wolf_local/consulta_mcp.py", "tests/test_mcp.py",
    "ensaios/mcp_001/conector.py", "ensaios/mcp_001/servidor.py", "tests/test_conector_mcp.py",
    "wolf_local/rodadas.py", "wolf_local/painel_rodadas.py", "tests/test_rodadas.py", "tests/test_painel_rodadas.py",
    "wolf_local/cobertura.py", "wolf_local/painel_cobertura.py", "tests/test_cobertura.py", "tests/test_painel_cobertura.py",
    "wolf_local/lote.py", "wolf_local/painel_lote.py", "tests/test_lote.py", "tests/test_painel_lote.py",
    "wolf_local/coleta.py", "tests/test_coleta.py", "wolf_local/painel_coleta.py", "tests/test_painel_coleta.py",
    "wolf_local/treinos.py", "tests/test_treino_modelos.py", "tests/test_treinos.py",
    "wolf_local/turnos.py", "tests/test_turnos.py",
    "ensaios/empacotar_laboratorio.py", "tests/test_kit_laboratorio.py", "ensaios/hermes_acp/central.py",
    "ensaios/hermes_001/preparar.py", "docs/guia-laboratorio.md", "tests/test_central_hermes.py",
    "ensaios/hermes_acp/operador.py", "ensaios/hermes_acp/ponte.py", "ensaios/hermes_acp/servidor.py",
    "tests/test_ponte_hermes.py", "tests/test_hermes_nativo.py",
    "wolf_local/conferencia.py", "wolf_local/painel_conferencia.py", "tests/test_conferencia.py",
    "wolf_local/avaliacao.py", "wolf_local/painel_avaliacao.py", "tests/test_avaliacao.py", "tests/test_painel_conferencia.py",
    "wolf_local/prioridades.py", "ensaios/extensoes/triagem.py", "tests/test_triagem.py", "tests/test_prioridades.py",
    "ensaios/avaliar_triagem.py", "tests/test_avaliar_triagem.py",
    "wolf_local/execucao.py", "tests/test_execucao.py",
    "tests/test_prova_hermes.py", "ensaios/hermes_acp/prova.py", "ensaios/hermes_001/ambiente.py",
    "ensaios/hermes_001/comparar.py",
    "ensaios/hermes_acp/cliente.py", "tests/test_cliente_hermes.py",
    "wolf_local/consultas.py", "fixtures/catalogo-base.csv", "tests/test_consultas.py", "tests/test_dialogo.py",
    "tests/test_painel_consultas.py", "ensaios/avaliar_consultas.py", "tests/test_avaliar_consultas.py",
    "fixtures/estudo-001.json", "wolf_engine.py", "wolf_run.py", "tests/test_wolf_engine.py",
    "tests/test_missao.py", "tests/test_revisao.py", "tests/test_protecao_missao.py", "tests/test_politicas.py",
    "tests/test_catalogo.py", "ensaios/extensoes/catalogo.py", "ensaios/missao/adaptadores.py",
    "ensaios/missao/fluxo.py", "ensaios/missao/cenarios.py", "ensaios/missao/revisao.py",
    "ensaios/missao/politicas.py", "ensaios/missao/painel.py", "ensaios/sistema.py", "tests/test_sistema.py",
    "ensaios/missao/recibos.py", "ensaios/missao/cotas.py", "tests/test_reconciliacao.py", "tests/test_cotas.py",
    "ensaios/missao/equipe.py", "tests/test_equipe.py", "tests/test_fila.py", "tests/test_cli_local.py",
    "wolf.py", "wolf_local/__init__.py", "wolf_local/cli.py", "wolf_local/arquivos.py",
    "wolf_local/fila.py", "fixtures/catalogo-exemplo.csv", "tests/test_arquivos.py",
    "wolf_local/acesso.py", "wolf_local/cifra.py", "wolf_local/operadores.py", "wolf_local/cofre.py",
    "wolf_local/times.py", "wolf_local/roteamento.py", "wolf_local/painel_times.py", "wolf_local/acp.py",
    "wolf_local/comparacao.py", "fixtures/catalogo-revisao.csv", "tests/test_comparacao.py",
    "wolf_local/copia.py", "wolf_local/janela.py", "docs/guia-local.md", "ensaios/empacotar.py",
    "tests/test_distribuicao.py", "tests/test_copia.py",
    "tests/test_roteamento.py", "tests/test_acp.py", "tests/test_times.py", "tests/test_painel_times.py",
    "tests/test_acesso.py", "tests/test_operadores.py", "tests/test_cifra.py", "tests/test_cofre.py", "tests/test_governanca.py",
    "wolf_local/analise.py", "wolf_local/mesa.py", "wolf_local/processo.py", "ensaios/extensoes/analistas.py",
    "tests/test_processo.py", "tests/test_analistas.py", "tests/test_mesa.py", "tests/test_analise.py",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--comparar", action="store_true", help="mede três rodadas por modo e adaptador")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="wolf-prova-") as tmp:
        pasta = Path(tmp)
        for nome in ARQUIVOS:
            destino = pasta / nome
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / nome, destino)
        base = ["docker", "run", "--rm", "--pull=never", "--network=none", "--init",
                "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
                "--user=65534:65534", "--cpus=1", "--memory=128m", "--pids-limit=32",
                "--tmpfs", "/tmp:rw,noexec,nosuid,mode=1777,size=64m", "-e", "HOME=/tmp",
                "--mount", f"type=bind,source={pasta},target=/app,readonly",
                "-w", "/app", IMAGE, "timeout", "-k", "5"]
        # Limite da suíte inteira. O contêiner encerra os filhos antes do prazo do cliente.
        python = ["python", "-E", "-s", "-B", "-S"]
        subprocess.run([*base, "900", *python, "-m", "unittest", "-v"], check=True, timeout=930)
        if args.comparar:
            subprocess.run([*base, "240", *python, "ensaios/sistema.py", "--comparar"], check=True, timeout=270)


if __name__ == "__main__":
    main()
