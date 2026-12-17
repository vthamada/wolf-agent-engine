# Trilha 007 · Cota compartilhada entre missões

**Prova local de 12/12/2026.** A [decisão 002](../decisoes/002-fronteiras.md#execução-e-reconciliação) identifica o risco de duas missões consumirem o mesmo saldo. A [autoridade de cotas](../../packages/missions/cotas.py) simula o controle de um recurso comum com SQLite, uma máquina e relógio lógico. Na [Issue #1](../estudo-001.md) o atraso pertence ao item i05. Essa regra permanece separada.

## Contrato e recuperação

Usar a mesma raiz descartável e a mesma combinação de organização, projeto e recurso em todas as missões que compartilham a cota. Cada combinação abre seu próprio arquivo. O nome deriva de um SHA-256. O limite de unidades, a duração da janela e a concorrência ficam fixos no primeiro uso. Uma segunda configuração incompatível é recusada. O controlador fornece o escopo, o instante não regressivo e uma chave estável por missão, etapa e tentativa, inclusive após uma troca de responsável.

1. `reservar` adquire a transação de escrita com `BEGIN IMMEDIATE`, confere a chave e o saldo, e grava a reserva antes de permitir a saída. Duas missões podem ter consultas pendentes ao mesmo tempo. As decisões de admissão são serializadas por arquivo. Uma negativa não cria reserva. Reenviar uma chave já consumida retorna `repetida`, mesmo depois da janela.
2. A janela móvel usa o instante da reserva. Uma reserva confirmada em qualquer desfecho pesa no saldo enquanto seu início for posterior a `agora - janela`. Uma pendência continua ocupando unidades e vaga até ser reconciliada. O campo `proximo` é o instante em que as restrições de tempo conhecidas permitem nova avaliação do pedido. Se faltar recibo, vaga ou informação de prazo, o instante pode ser nulo. Nenhum prazo garante saldo futuro.
3. `consultar` distingue uma chave ausente de uma reserva com `desfecho` nulo e de uma já confirmada. Após interrupção, buscar evidência do desfecho antes de chamar `confirmar`. Uma reserva sem recibo não comprova que a consulta saiu. A repetição da mesma confirmação é inócua. Um resultado contraditório é recusado.
4. `resumo` apresenta gasto, saldo, pendências, falhas e estado do disjuntor. Os instantes de consulta do resumo também avançam o relógio persistente.

O disjuntor abre por uma janela após dois erros consecutivos. Um sucesso normal zera a série. Um 429 suspende novos pedidos até o instante absoluto `retry_at`. Prazos concorrentes conservam o mais restritivo. Um 429 sem prazo exige revisão. O controlador pode complementar a confirmação original com um prazo futuro, preservando o horário do desfecho. Depois da espera, o estado `meio_aberto` admite uma única consulta de teste quando as pendências antigas já terminaram. Só o sucesso dessa consulta fecha o circuito. Um erro reabre a espera. Os limiares são parâmetros experimentais deste cenário.

## Resultados e reprodução

Oito [testes](../../tests/test_cotas.py) passaram em Windows, Python 3.12.10 e SQLite 3.49.1, com biblioteca padrão e ambiente reduzido sem credenciais. Para repetir, copiar apenas o teste e o módulo, preservando os caminhos relativos em uma pasta descartável. A partir da raiz da cópia, executar o comando abaixo.

```powershell
python -E -s -B -S -m unittest -v tests.test_cotas
```

| Caso | Evidência observada |
| --- | --- |
| Quatro processos alinhados por barreira, saldo 2 e concorrência 4 | Duas reservas, duas recusas por saldo, nenhum saldo negativo e `PRAGMA integrity_check` igual a `ok`. |
| Processo encerrado por `os._exit(73)` logo após reservar duas unidades em 1 | No instante 11, a janela de dez unidades de tempo já tinha passado. A reserva seguia pendente e o segundo pedido só entrou após confirmação explícita do primeiro. Integridade verificada na reabertura. |
| Limite 4, concorrência 1, duas saídas com peso 2 em 0 e 3 | Enquanto a primeira ocupava a vaga, a segunda foi recusada. Após ambas, o pedido de peso 3 só coube em 13. |
| Prazos de 429 em 9 e 6, seguidos de sucesso de uma consulta anterior | O sucesso tardio preservou o bloqueio até 9. No instante 9, uma única consulta entrou até confirmar recuperação. |
| Erros em 2 e 3, janela 5 | O primeiro teste de recuperação em 8 falhou e o próximo em 13 fechou o circuito. Repetir recibos não contou duas falhas. |
| Resposta 429 sem prazo | A espera indefinida persistiu até a revisão em 20. O prazo informado na revisão só permitiu nova tentativa em 24. |
| Mesma chave em outra organização, projeto ou recurso | Arquivos e saldos independentes. As outras partições não puderam confirmar a reserva original. Alteração do limite na mesma partição foi recusada. |
| Relógio regressivo, tipo incorreto ou desfecho conflitante | Operações recusadas sem modificar o recibo confirmado ou acrescentar gasto. |

**Limites.** O chamador é confiável e precisa compartilhar o mesmo relógio e arquivo entre processos. O ensaio não cobre armazenamento em rede, relógios de máquinas distintas, autenticação, cobrança real, perda do disco, expurgo do histórico de chaves ou garantia de envio único a terceiros. Uma reserva pode permanecer bloqueada por prazo indeterminado se a fonte não permitir reconciliação. A decisão de usá-la exige uma cota de fato comum às missões.
