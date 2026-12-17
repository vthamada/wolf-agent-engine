# Ensaios e distribuição

[Mapa do código](../docs/estrutura.md) · [Testes automatizados](../tests/README.md) · [Regras de homologação](../AGENTS.md)

Os scripts desta pasta têm requisitos e efeitos diferentes. Execute cada procedimento a partir da raiz, com o ambiente e o escopo indicados no guia correspondente.

| Finalidade | Entradas | Procedimento |
| --- | --- | --- |
| Conferir pastas, manifestos e links locais | [verificar_estrutura.py](verificar_estrutura.py) | `python -IBS ensaios/verificar_estrutura.py` |
| Verificar a retomada do executor e cortes em Docker | [docker_001.py](docker_001.py), [validar.py](validar.py) | [Decisão 001](../docs/decisoes/001-executor.md) |
| Comparar alternativas do Hermes | [hermes_001/](hermes_001/), [hermes_acp/](hermes_acp/) | [Laboratório](../docs/guia-laboratorio.md) |
| Gerar o Desktop e o ZIP de fontes | [Windows](../scripts/desktop/empacotar.py), [Linux](../scripts/desktop/empacotar_linux.py), [fontes](../scripts/desktop/empacotar_fontes.py) | [Montagem](../docs/instalacao-desktop.md#montagem) |
| Testar pacotes e o painel | [Ciclo Windows](desktop/verificar.py), [Debian](desktop/verificar_linux.py), [interface](desktop/verificar_limites.py) | [Reprodução da 053](../docs/decisoes/053-linux.md#reprodução) |
| Preparar e interromper a VM | [Imagem](desktop/preparar_linux053.py), [retomada](desktop/provar_retomada053.py) | [Preparação local](../docs/pesquisa/linux053.md) |
| Montar o Estúdio | [Aplicativo](../scripts/empacotar_estudio.py), [candidata](liberar_estudio.py) | [Guia do Estúdio](../docs/guia-estudio.md) |

Os scripts `cortes_*` simulam interrupções. Os grupos `migracao_*`, `disputa_*` e `carga_*` exercitam compatibilidade, concorrência e volume. Os roteiros de homologação com clientes reais ficam fora da suíte automática.

O produto importa [missões](../packages/missions/), [extensões](../extensions/local/) e [MCP](../integrations/mcp/) diretamente. Mantenha os experimentos e os simuladores nesta pasta, fora dos executáveis.
