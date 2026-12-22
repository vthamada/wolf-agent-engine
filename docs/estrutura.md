# Mapa do código

[Documentação](README.md) · [Testes](../tests/README.md) · [Orientações para agentes](../AGENTS.md)

## Pontos de entrada

| Quero trabalhar em | Começar por | Acompanhar em |
| --- | --- | --- |
| Desktop e Estúdio | [estudio.py](../estudio.py) com ou sem `--desktop` | [Página](../apps/studio/web/index.html), [controle da interface](../apps/studio/web/app.js) e [servidor local](../estudio.py) |
| Conversas e grupos | [Interface de grupos](../apps/studio/web/grupos.js) | [Grupos](../packages/agents/catalogo_grupos.py), [coordenação](../packages/agents/coordenacao.py) e [memória](../packages/memory/memoria_livre.py) |
| Provedores e custos | [Configuração](../packages/providers/config_modelos.py) | [HTTP](../packages/providers/modelos_http.py), [assinaturas](../packages/providers/assinaturas.py) e [consumo](../packages/providers/consumo.py) |
| Rotinas | [Painel](../apps/studio/web/rotinas.js) | [Executor](../packages/orchestration/rotinas.py), [supervisor](../packages/browser/supervisao050.py) e [vínculos](../packages/browser/vinculos050.py) |
| Computador e VM | [Painel](../apps/studio/web/computador051.js) | [Permissões](../packages/computer/computador051.py), [diário](../packages/computer/desktop053.py), [QEMU](../packages/computer/maquina053.py) e [convidado](../packages/computer/convidado053.py) |
| Missões e recuperação | [Fluxo](../packages/missions/fluxo.py) | [Fila](../packages/orchestration/fila.py), [recibos](../packages/missions/recibos.py) e [operações](../packages/enterprise/operacao.py) |
| Evolution | [Pesquisa](../packages/evolution/pesquisa.py) | [Avaliação](../packages/evolution/evolution.py) e [engenharia](../packages/evolution/engenharia.py) |
| Executor da Issue #1 | [Núcleo](../wolf_engine.py) e [CLI](../wolf_run.py) | [Fixture](../fixtures/estudo-001.json) e [regressão](../tests/test_wolf_engine.py) |

A [entrada local](../wolf.py) e o [atalho Windows](../WOLF.pyw) pertencem ao fluxo da edição portátil. [wolf_servico.py](../wolf_servico.py) inicia o trabalhador de operações locais. [homologar.py](../homologar.py) pertence ao piloto de provedores.

## Onde colocar uma mudança

- [apps/](../apps/) reúne [CLI](../apps/cli/), [Desktop](../apps/desktop/) e [Estúdio](../apps/studio/). Registre os [recursos web](../apps/studio/web/) em `estudio.py` e no [manifesto do Estúdio](../scripts/empacotar_estudio.py).
- [packages/](../packages/) concentra as regras compartilhadas. O [executor mínimo](../wolf_engine.py) continua independente e pode ser montado sozinho no contêiner. [Missões](../packages/missions/) e [núcleo](../packages/core/) preservam os contratos de execução.
- [integrations/](../integrations/) guarda adaptadores de sistemas e protocolos. [extensions/](../extensions/) guarda estratégias de análise. Evite dependências de interface, ensaios e distribuição em ambas as pastas.
- [scripts/](../scripts/) monta as distribuições. O [gerenciador Windows](../infrastructure/windows/gerenciar.py) também funciona dentro da instalação, sem o checkout.
- [tests/](../tests/README.md) contém a regressão automática. Os [dados de referência](../fixtures/) são sintéticos. [ensaios/](../ensaios/README.md) reúne procedimentos de homologação, comparações e cortes deliberados.
- [docs/](README.md) concentra guias, [decisões](decisoes/README.md), [pesquisas](pesquisa/README.md) e [planejamento](roadmap.md).

## Contratos compartilhados

Use as [interfaces da etapa 055](decisoes/055-contratos.md) para identidade persistente, validação de caminhos, estado do Desktop e ciclo de vida de processos Windows. Evite importar auxiliares privados de outro domínio.

## Empacotar uma mudança

O [manifesto portátil](../scripts/empacotar.py) é a base. O [Estúdio](../scripts/empacotar_estudio.py) acrescenta serviços, conectores e a interface web. Windows e Linux recebem o mesmo aplicativo. O [pacote de fontes](../scripts/desktop/empacotar_fontes.py) acrescenta guias, scripts de montagem e testes selecionados. Um arquivo novo só entra pela lista explícita. Os inicializadores de pacotes Python são derivados dos módulos selecionados.

Execute a [verificação de estrutura](../ensaios/verificar_estrutura.py) e a [regressão](../tests/README.md) antes de empacotar. Confira também subprocessos, recursos do ZIP e reinstalação. Os sufixos numéricos dos módulos existentes identificam revisões de origem e ainda participam dos imports.

## Dados locais

O código-fonte fica em uma pasta local fora de sincronização. Os dados do Desktop pertencem ao perfil do usuário. `.private/` guarda insumos locais de laboratório e empacotamento. Confira o [guia de instalação](instalacao-desktop.md) antes de restaurar uma estação. Os [arquivos ignorados](../.gitignore) ficam fora da distribuição por padrão.
