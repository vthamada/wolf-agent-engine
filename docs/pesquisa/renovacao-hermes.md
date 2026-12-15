# Quando o Kanban do Hermes renova a posse de uma tarefa

**Issue #1 · 12/12/2026 · Decisão proposta.** Na [disputa anterior](disputa-hermes.md), dois contêineres usavam o mesmo rótulo de posse sem registrar um PID. A pergunta agora é o que acontece ao vencer o prazo quando o próprio Kanban consegue identificar o processo responsável no mesmo contêiner.

## O que a revisão implementa

Conferimos o [Hermes Agent v1.0.2](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/pyproject.toml) antes de executar o ensaio. A distribuição oficial tem SHA-256 `59492b2b1db24563ed8597791d257ff09f4eb88da4789284d1061c919efed119` e o cabeçalho PAX identifica o commit `750c82d8c6ea29fe0d431cd71d4baef86692eb64`. O [verificador](../../ensaios/hermes_001/renovacao.py) também confere os dois módulos estudados por SHA-256 antes de importá-los. A [licença MIT](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/LICENSE) e as restrições de uso de dependências estão descritas no [roteiro de origem](hermes-001.md#origem-e-ambiente).

- A [aquisição](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db.py#L2138-L2170) aceita um rótulo explícito. Por padrão o identificador leva o [prefixo da máquina](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db.py#L1000-L1012). O [registro do PID](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db_dispatch.py#L1464-L1483) guarda também uma marca de criação usada ao [verificar a identidade do processo](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db_dispatch.py#L278-L381).
- A [varredura de posses vencidas](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db.py#L2284-L2396) seleciona vencimentos estritamente anteriores ao instante consultado. No caminho de renovação por PID, ela exige posse local e processo vivo. Um último sinal de atividade registrado há mais de uma hora impede esse caminho.
- A [renovação](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db.py#L2412-L2439) calcula um novo vencimento a partir da hora da varredura, com o [prazo do ambiente ou o padrão de 900 segundos](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db.py#L281-L302). Ela atualiza o cartão e a execução e emite `claim_extended`.

## Método

Cada cenário cria um cartão sintético `alpha/batch-01` em SQLite temporário. Em zero, `claim_task` recebe `ttl_seconds=3`. Para os casos com PID, o próprio ensaio abre um processo Python que só aguarda a entrada padrão. A sonda registra a identidade dele com `_set_worker_pid` e exige que o Hermes reconheça a marca de criação. Ao fechar a entrada, espera a saída normal e confere que o processo desapareceu.

Usamos segundos lógicos no relógio de `kanban_db`. A verificação do processo é real. Chamamos diretamente `release_stale_claims` e substituímos apenas o [envio de sinais de encerramento](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db_dispatch.py#L410-L466) por uma função que exige o PID já encerrado e devolve `ProcessLookupError`. Nenhum agente, conector ou provedor é iniciado. A sonda não envia sinais de atividade.

Uma segunda conexão confere os prazos em `tasks` e `task_runs`, a identidade da execução e a recusa de outra aquisição enquanto o cartão segue ocupado. Após a recuperação, o ensaio tenta [concluir com o identificador antigo](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db.py#L2607-L2711) durante a execução sucessora. O banco é reaberto ao final para conferir resultados, integridade e chaves estrangeiras.

## Resultados

Em 12/12/2026, os cinco cenários passaram com Python 3.14.10 e SQLite 3.46.1. Em todos, a primeira execução manteve a posse nos instantes 2 e 3. A primeira varredura com o prazo vencido ocorreu em 4. Os números abaixo são segundos lógicos contados desde a aquisição.

| Cenário | Processo e posse | Vencimentos após renovar | Liberação |
| --- | --- | --- | ---: |
| `sem-pid` | Posse local sem processo registrado | Nenhum | 4 |
| `encerrado` | Processo local encerrado antes da primeira varredura | Nenhum | 4 |
| `vivo` | Processo local ativo em 4, encerrado logo depois | 904 | 905 |
| `vivo-curto` | Processo local ativo em 4 e 10, encerrado após a segunda renovação | 9 e 15 | 16 |
| `rotulo-br` | Processo ativo com o rótulo `synthetic` | Nenhum | 4 |

Com o prazo padrão, a rotina prorrogou a posse por 900 segundos, apesar dos três segundos pedidos na aquisição. Com `HERMES_KANBAN_CLAIM_TTL_SECONDS=5`, aplicou cinco segundos em cada renovação. Depois da saída do filho, a varredura seguinte e a do instante exato de vencimento conservaram a posse nos dois casos. A recuperação ocorreu no segundo seguinte. Varrer de novo no mesmo instante de cada renovação ou recuperação não duplicou eventos.

Nas cinco bases, a liberação devolveu o cartão a `ready`, com uma falha consecutiva e um único evento `reclaimed`. O responsável antigo teve a conclusão recusada. O novo confirmou o resultado. A reabertura mostrou duas execuções por cartão, com desfechos `reclaimed` e `completed`, uma única conclusão e nenhum erro de integridade ou de chave estrangeira. O verificador confirmou o descarte do volume.

## Consequência para a Issue #1

O [adaptador BR](../../ensaios/hermes_001/worker.py) usa `claimer="synthetic"` e não publica o PID. O último cenário acrescentou um PID válido a esse rótulo apenas na sonda. Ele continuava vivo quando a posse mudou, pois o rótulo não tinha o prefixo da máquina. Acrescentar só o PID ao adaptador seria insuficiente. A proposta da [decisão 001](../decisoes/001-executor.md) continua com o executor mínimo na coleta. Para ensaios com Hermes, preservar a conferência da execução vigente a cada gravação, inclusive quando existir renovação.

O teste isola uma rotina da [fase de recuperação do dispatcher](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db_dispatch.py#L2010-L2032). Outras rotinas podem reconhecer uma queda antes da expiração. Os 905 segundos observados não estimam a demora de um serviço completo. Não testamos o dispatcher inteiro, atividade registrada há mais de uma hora, reciclagem de PID, relógios de máquinas distintas nem reinício do host. O processo propositalmente inativo recebeu renovação enquanto vivo. Esse resultado por si só não demonstra avanço da missão ou execução única de uma consulta.

## Reprodução

Na raiz do repositório, com Python 3.12 ou superior e Docker Linux com a imagem local `sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604`, execute

```powershell
python -I -B -S ensaios/hermes_001/renovacao.py --obter
```

Para fornecer o arquivo oficial já disponível, use `--arquivo $arquivo` no lugar de `--obter`. Essa opção ainda obtém as wheels. A [preparação compartilhada](../../ensaios/hermes_acp/central.py) usa o [cliente Docker sem perfil pessoal](../../ensaios/hermes_acp/ponte.py) e a rede apenas para a distribuição e as wheels verificadas. O instalador trabalha sem rede. Cada cenário ganha um contêiner próprio sem rede externa, com usuário 65534, uma CPU, 768 MiB e base de dados em memória temporária. A raiz e o volume comum de dependências são montados somente para leitura.
