# WOLF Agent Engine

Projeto de um núcleo reutilizável para coordenar tarefas de agentes com acesso limitado a ferramentas, registro de decisões e retomada após falhas.

**Fase atual — estudo de arquitetura.** Este repositório contém a especificação do primeiro ensaio. Ainda não há serviço em execução, provedor conectado ou escolha definitiva de tecnologia.

## Primeira decisão

Vale a pena usar o Hermes Agent como executor, combinar o Hermes com um controle externo de progresso ou manter um executor mínimo próprio? A comparação começa com uma única tarefa de leitura, sem chamadas pagas. O OpenBot entra como referência de comportamento para filas e delegação.

## Por onde começar

1. Leia as [orientações para agentes](AGENTS.md).
2. Confira o [levantamento inicial e as versões analisadas](docs/referencias.md).
3. Siga o [roteiro de avaliação](docs/estudo-001.md) com os [casos sintéticos](fixtures/estudo-001.json).
4. Entregue uma recomendação com evidências, limitações e custo de manutenção. Uma capacidade descrita na documentação continua pendente de teste até que exista um resultado reproduzível.

## Limites do núcleo

| Componente | Responsabilidade |
| --- | --- |
| Núcleo | Identificar projeto e tarefa, aplicar limites, registrar progresso e expor o resultado. |
| Executor | Receber trabalho autorizado e devolver resultados estruturados. Deve ser substituível. |
| Conector | Aplicar permissões na origem, consultar a fonte e devolver dados com horário, versão e erros explícitos. |
| Módulo de projeto | Definir regras de negócio, dados, prioridades e critérios de revisão próprios. Deve ficar fora do núcleo compartilhado. |

A primeira entrega deve demonstrar que dois projetos podem usar o mesmo identificador de tarefa sem compartilhar resultados ou permissões. A necessidade de múltiplos agentes será avaliada com base no trabalho que uma segunda função conseguir melhorar.

## Limites desta fase

Usar somente dados sintéticos e conectores simulados. Manter credenciais, históricos, regras de clientes, exemplos reais e arquivos de execução fora deste repositório. Não há necessidade de configurar contas, instalar o OpenBot ou alterar serviços existentes para revisar a proposta.

## Programa de estudos ampliado

O [programa de estudos técnicos](docs/programa-de-estudos.md) reúne 16 referências e dez trilhas de investigação para o núcleo reutilizável, incluindo Hermes Agent, OpenBot, OpenClaw, Codex e protocolos de interoperabilidade. A Issue #1 continua como primeiro ensaio. As referências complementares não são dependências aprovadas.
