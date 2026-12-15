# Temporal · Que garantia permanece quando um worker cai?

**P1 · 007 e 008 · Adiar o serviço, adaptar a separação entre decisão e efeito.** Revisão do servidor [`5ae82cbf8dd816591a2249ba1f425133eff93c13`](https://github.com/temporalio/temporal/blob/5ae82cbf8dd816591a2249ba1f425133eff93c13/service/history/history_engine.go#L470-L510). Código inspecionado e documentação pública consultada em 11/12/2026. Nenhum servidor ou SDK executado.

## Caminho da tarefa e janela de falha

O [histórico de execução](https://docs.temporal.io/workflow-execution#replays) permite reconstruir decisões de um workflow verificando os comandos gerados durante o replay. Uma [Activity](https://docs.temporal.io/activities) concentra operações que podem depender do ambiente. A separação impõe disciplina de determinismo e compatibilidade na evolução do workflow. Um [worker consulta a fila](https://github.com/temporalio/temporal/blob/5ae82cbf8dd816591a2249ba1f425133eff93c13/service/matching/matching_engine.go#L1259-L1306) e pode concluir uma leitura sem que a resposta de conclusão seja aceita pelo serviço.

O [estado da execução](https://github.com/temporalio/temporal/blob/5ae82cbf8dd816591a2249ba1f425133eff93c13/service/history/workflow/mutable_state_impl.go#L2331-L2365) recebe progresso por heartbeat. O [registro de conclusão](https://github.com/temporalio/temporal/blob/5ae82cbf8dd816591a2249ba1f425133eff93c13/service/history/workflow/mutable_state_impl.go#L4996-L5038) e o [tratamento da repetição](https://github.com/temporalio/temporal/blob/5ae82cbf8dd816591a2249ba1f425133eff93c13/service/history/workflow/mutable_state_impl.go#L7283-L7336) têm caminhos próprios. Um heartbeat não torna atômicas a gravação do destino e a confirmação no orquestrador. A [política de espera](https://github.com/temporalio/temporal/blob/5ae82cbf8dd816591a2249ba1f425133eff93c13/service/history/workflow/retry.go#L32-L115) considera o limite total incluindo a chamada inicial, a expiração e o intervalo calculado.

## Decisão e custo operacional

Para a fixture, um workflow pode coordenar o lote e uma Activity pode consultar um item. Se um worker completar a leitura e cair antes de comunicar o resultado, a execução seguinte precisa consultar o registro durável do item. Uma Activity que cuide do lote inteiro precisaria preservar esse progresso também. Antes de qualquer efeito externo futuro, exigir chave reconhecida pelo destino ou reconciliação. Um resultado incerto deve suspender nova tentativa automática se a operação não puder ser repetida com segurança.

O WOLF pode representar a espera atual com `retry_at` e retomada explícita. Um serviço durável passa a ter valor quando várias máquinas precisam reivindicar trabalho, temporizadores precisam disparar sem operador ou o ciclo de manutenção de filas e recuperação cresce. Somar operação do serviço, persistência, workers, compatibilidade, retenção e observabilidade. Não medimos custo, disponibilidade, taxa de despacho ou volume de histórico.

**Teste para reconsiderar.** Com os casos da [decisão 001](../decisoes/001-executor.md), simular perda de confirmação da Activity, duas máquinas disputando o mesmo item, cancelamento durante espera e atualização de versão com histórico antigo. Contar chamadas da fonte à parte dos retries do worker. Comparar com SQLite por correção, tempo de recuperação e custo operacional. Só avançar se uma exigência comprovada justificar a infraestrutura.

[Licença MIT do servidor](https://github.com/temporalio/temporal/blob/5ae82cbf8dd816591a2249ba1f425133eff93c13/LICENSE). Manter os avisos em cópias e revisar o SDK escolhido e eventual oferta comercial separadamente.
