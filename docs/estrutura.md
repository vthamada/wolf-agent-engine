# Mapa do código

[Documentação](README.md) · [Testes](../tests/README.md) · [Orientações para agentes](../AGENTS.md)

## Pontos de entrada

| Quero trabalhar em | Começar por | Acompanhar em |
| --- | --- | --- |
| Desktop e Estúdio | [estudio.py](../estudio.py) com ou sem `--desktop` | [Página](../estudio/index.html), [controle da interface](../estudio/app.js) e [servidor local](../estudio.py) |
| Conversas e grupos | [Interface de grupos](../estudio/grupos.js) | [Grupos](../wolf_local/grupos_ui.py), [coordenação](../wolf_local/coordenacao.py) e [memória](../wolf_local/memoria_livre.py) |
| Provedores e custos | [Configuração](../wolf_local/config_modelos.py) | [HTTP](../wolf_local/modelos_http.py), [assinaturas](../wolf_local/assinaturas.py) e [consumo](../wolf_local/consumo.py) |
| Rotinas | [Painel](../estudio/rotinas.js) | [Executor](../wolf_local/rotinas.py), [supervisor](../wolf_local/supervisao050.py) e [vínculos](../wolf_local/vinculos050.py) |
| Computador e VM | [Painel](../estudio/computador051.js) | [Permissões](../wolf_local/computador051.py), [diário](../wolf_local/desktop053.py), [QEMU](../wolf_local/maquina053.py) e [convidado](../wolf_local/convidado053.py) |
| Missões e recuperação | [Fluxo](../ensaios/missao/fluxo.py) | [Fila](../wolf_local/fila.py), [recibos](../ensaios/missao/recibos.py) e [operações](../wolf_local/operacao.py) |
| Evolution | [Pesquisa](../wolf_local/pesquisa.py) | [Avaliação](../wolf_local/evolution.py) e [engenharia](../wolf_local/engenharia.py) |
| Executor da Issue #1 | [Núcleo](../wolf_engine.py) e [CLI](../wolf_run.py) | [Fixture](../fixtures/estudo-001.json) e [regressão](../tests/test_wolf_engine.py) |

A [entrada local](../wolf.py) e o [atalho Windows](../WOLF.pyw) pertencem ao fluxo da edição portátil. [wolf_servico.py](../wolf_servico.py) inicia o trabalhador de operações locais. [homologar.py](../homologar.py) pertence ao piloto de provedores.

## Onde colocar uma mudança

- **[wolf_local/](../wolf_local/)** contém serviços e adaptadores Python. Mantenha o [executor mínimo](../wolf_engine.py) independente de cliente, interface e provedor.
- **[estudio/](../estudio/)** reúne HTML, CSS, JavaScript e imagens. Ao adicionar um recurso, confira seu registro em `estudio.py` e a inclusão no [pacote do Estúdio](../ensaios/empacotar_estudio.py).
- **[tests/](../tests/)** contém módulos de teste descobertos por `unittest`. Os [dados de referência](../fixtures/) são sintéticos.
- **[ensaios/](../ensaios/README.md)** reúne procedimentos executados explicitamente e scripts de distribuição. Parte do código dessa pasta ainda é usada pelo produto.
- **[docs/](README.md)** concentra guias de uso, [decisões](decisoes/README.md), [pesquisas](pesquisa/README.md) e [planejamento](roadmap.md). Registre resultados vinculados à revisão e mantenha o README da raiz como entrada de uso.

## Dependências que exigem cuidado

O nome `ensaios` hoje cobre componentes com ciclos de vida diferentes. Por exemplo, [mesa.py](../wolf_local/mesa.py) importa [analistas](../ensaios/extensoes/analistas.py). A [lista do núcleo](../ensaios/empacotar.py) e a [lista do Estúdio](../ensaios/empacotar_estudio.py) incluem módulos de missão, extensões e conectores. Excluir a pasta inteira de um pacote ou renomeá-la quebra essas dependências.

A próxima separação deve começar pelos módulos reutilizáveis de missão. Antes de mover cada grupo, confira imports, caminhos em processos filhos, pacotes, manifestos e testes de reinstalação. Em seguida, separe conectores específicos e scripts de distribuição dos experimentos. Os sufixos numéricos dos módulos existentes identificam revisões de origem e ainda participam dos imports.

## Dados locais

O código-fonte fica em uma pasta local fora de sincronização. Os dados do Desktop pertencem ao perfil do usuário. `.private/` guarda insumos locais de laboratório e empacotamento. Confira o [guia de instalação](instalacao-desktop.md) antes de restaurar uma estação. Os [arquivos ignorados](../.gitignore) ficam fora da distribuição por padrão.
