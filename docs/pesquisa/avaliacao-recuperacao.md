# Recuperar uma leitura interrompida antes do commit

**WOLF 0.18.0 e 0.19.0 · 12/12/2026 · Base `c7f533f` com alterações locais.**

Em quinze interrupções no [executor local](../../wolf_engine.py), a supervisão evitou **nove consultas repetidas**. O aproveitamento da leitura anterior à queda funcionou para zero, ausência e valor positivo. No HTTP 429 transitório, preservou o horário original de retorno. No terceiro HTTP 429 permanente, registrou a falha final sem abrir uma quarta tentativa. Os dois caminhos terminaram com os mesmos dez resultados únicos por projeto.

## Onde ocorreu a interrupção

O [ensaio](../../ensaios/avaliar_recuperacao.py) abriu quinze projetos sintéticos independentes na 0.18.0, três para cada caso. Todos usaram a projeção de [alpha na Issue #1](../../fixtures/estudo-001.json), tarefa `batch-01`, versão `v1`, com uma missão determinística e o conector local. O [empacotador](../../scripts/empacotar.py) remove os campos esperados da entrada. Nenhum modelo, credencial ou serviço remoto participou.

O processo filho chamou `Fila.agir` com a ação `avancar`. No ponto `before_commit`, o conector já havia registrado a consulta na trilha e a cota já conhecia o desfecho. A transação da missão ainda não havia confirmado a atualização da tentativa e, quando aplicável, o resultado do item. O ensaio encerrou o processo com `os._exit(81)`, sem finalizadores do Python. A releitura encontrou a tentativa reservada, a cota confirmada e o resultado ausente.

Depois que o processo terminou, o verificador duplicou integralmente o diretório fechado, incluindo os arquivos temporários do SQLite. Cada versão recebeu uma réplica independente. O ensaio comparou um resumo criptográfico das tentativas, cota, resultados, trilha e pedido na reabertura. Os relógios das réplicas marcaram um segundo lógico após a interrupção. A ordem das versões alternou entre casos e repetições.

- **0.18.0** prosseguiu com o processamento normal, preservando a tentativa consumida.
- **0.19.0** usou o pedido e o comprovante mostrados por [`Fila.coleta`](../../packages/orchestration/fila.py) para chamar `recuperar_leitura`. A [validação](../../packages/orchestration/coleta.py) cruzou a tentativa, a projeção imutável da fonte, a trilha e a [cota](../../packages/missions/cotas.py). O ensaio verificou o registro da decisão do supervisor, a mudança do pedido, a manutenção da cota e das reservas e a ausência de chamada ao conector durante essa decisão. Depois reabriu a fila e continuou o processamento.

## Leituras e espera

A tabela mostra uma repetição. Os números se repetiram nas três. As colunas com seta mostram a passagem da 0.18.0 para a 0.19.0. Os instantes são segundos do relógio lógico do projeto desde a autorização. As leituras totais incluem as anteriores à interrupção.

| Caso e resultado final do item | Corte | Consultas ao item na 0.18 | Consultas ao item na 0.19 | Leituras totais | Leituras após reabrir | Espera após reabrir |
| --- | ---: | --- | --- | ---: | ---: | ---: |
| Zero · `i02` conhecido, 0 | 0 | 0, 1 | 0 | 11 → 10 | 9 → 8 | 0 → 0 |
| Ausente · `i06` sem valor | 0 | 0, 1 | 0 | 11 → 10 | 5 → 4 | 0 → 0 |
| Normal · `i05` conhecido, 1 | 0 | 0, 1 | 0 | 11 → 10 | 6 → 5 | 0 → 0 |
| 429 transitório · `i05` conhecido, 1 | 0 | 0, 4 | 0, 3 | 11 → 11 | 6 → 6 | 3 → 2 |
| 429 permanente · `i05` falhou, sem valor | 6 | 0, 3, 6 | 0, 3, 6 | 12 → 12 | 5 → 5 | 2 → 2 |

As colunas de consultas ao item registram cada chamada ao alvo, inclusive as que retornaram 429. As três repetições somaram **93 leituras após a reabertura na 0.18 e 84 na 0.19**. Incluindo o prefixo comum anterior ao corte em cada caminho, os totais foram 168 e 159. A diferença vem apenas dos três casos de resposta válida. Nenhum item com resultado confirmado antes do corte foi relido.

No 429 transitório, a 0.18 iniciou a espera conservadora de três segundos ao reabrir em `t=1`. A 0.19 restaurou o prazo da consulta feita em `t=0`. O segundo envio continuou necessário. No 429 permanente, ambas respeitaram o limite de três chamadas a `i05`. A 0.19 recuperou o desfecho da terceira tentativa e gravou `failed` em `t=7`. A fonte permaneceu bloqueada até `t=9` nas duas versões, inclusive para consultar `i06`.

O verificador confrontou cada chamada ao conector com as tentativas, os horários e a trilha. Também comparou o resumo dos dez registros finais com os valores e qualidades calculados à parte. Nos quatro primeiros casos, nove itens ficaram conhecidos, dois deles zero, e um ficou ausente. No permanente, oito ficaram conhecidos, dois deles zero, um ausente e um com falha. Somente este último lote ficou parcial. Houve uma única consolidação por execução. Após aprovação simulada, uma nova submissão idêntica devolveu o resultado sem consultar a fonte.

A 0.19 recusou o comprovante incorreto, o pedido incorreto e duas reutilizações do comprovante consumido, com o pedido antigo e com o pedido atual. Nos casos de 429, ambas recusaram avançar um segundo antes do prazo, sem consulta adicional.

## Cópia imediatamente após a queda

Antes de recuperar ou avançar, cada réplica abriu a missão e consultou a coleta e a cota. Restaram dois arquivos temporários em todas as réplicas, observados como `missao.sqlite-journal` e `missao.sqlite.runner.sqlite-journal` no diagnóstico inicial. A 0.18.0 recusou as **15 cópias** pelo aplicativo nessa janela. A 0.19.0 conseguiu **salvar e restaurar as 15**. O ensaio comparou estado, coleta, comprovante de recuperação e cota da restauração com a réplica que a originou. Não houve leitura do conector nessa etapa. A comparação de processamento prosseguiu nas próprias réplicas.

O [mecanismo de cópia](../../packages/memory/copia.py) da 0.19 permite que o SQLite verifique o banco associado aos arquivos temporários reconhecidos sob trava exclusiva. Só o conteúdo dos bancos entra na cópia. O ensaio não removeu os arquivos temporários para facilitar o teste. A recusa na versão anterior foi observada imediatamente após este corte específico. A missão continuou processável.

## Tempo de processamento até a etapa de aprovação

| Caso | Versão | 1 (ms) | 2 (ms) | 3 (ms) | Mediana (ms) |
| --- | --- | ---: | ---: | ---: | ---: |
| Zero | 0.18 | 1152,121 | 1740,165 | 805,365 | 1152,121 |
| Zero | 0.19 | 983,020 | 2876,256 | 765,834 | 983,020 |
| Ausente | 0.18 | 877,964 | 1370,880 | 978,471 | 978,471 |
| Ausente | 0.19 | 815,881 | 1398,827 | 814,091 | 815,881 |
| Normal | 0.18 | 801,910 | 679,906 | 1517,102 | 801,910 |
| Normal | 0.19 | 785,882 | 620,188 | 1347,664 | 785,882 |
| 429 transitório | 0.18 | 1444,553 | 1032,532 | 2304,337 | 1444,553 |
| 429 transitório | 0.19 | 1312,540 | 1095,332 | 1560,457 | 1312,540 |
| 429 permanente | 0.18 | 1742,887 | 847,723 | 3065,903 | 1742,887 |
| 429 permanente | 0.19 | 1437,900 | 853,001 | 11398,293 | 1437,900 |

Cada total soma as chamadas bem-sucedidas de `recuperar_leitura`, quando usada, e de `Fila.processar` necessárias para alcançar a etapa de aprovação. O cronômetro real usa `perf_counter_ns`. A geração de projetos, a partida dos processos, as cópias, as reaberturas, a obtenção do comprovante, os testes negativos, a conferência e a aprovação ficaram fora da medição. O tempo de espera foi simulado separadamente com relógio lógico. A prova não mede o tempo de decisão humana, latência de rede ou cobrança de API.

A 0.19 apresentou mediana menor nos cinco casos, mas levou mais tempo em cinco dos quinze pares. Mantivemos a observação de 11398,293 ms na terceira repetição do 429 permanente. O ensaio usou uma máquina com carga concorrente variável, sem monitorar a causa das oscilações. Só há três pares por caso. Esses dados não demonstram uma vantagem geral de tempo.

## Reprodução e limites

No Windows com Python 3.12.10 e SQLite 3.49.1, substitua o primeiro argumento pelo pacote local da 0.18.0. O ensaio exige o SHA-256 `11b41c63410c3f326984c6d3e97a568995a0c63dc1d72964a4d95b70818af42d` da versão anterior. A candidata é montada em memória a partir do checkout e conferida antes da primeira execução.

```powershell
python -I -S -B ensaios/avaliar_recuperacao.py .\WOLF-0.18.0.pyzw --sha256 8b91182e838f633299364db1530cb01c66dc90ca5eb76576d397a71d680e2553
```

A cópia física de diretórios fechados foi um recurso experimental para preparar réplicas equivalentes. Para uso normal, siga o procedimento de cópia do aplicativo. Os projetos desta prova eram descartáveis e sem contas. O teste simulou uma interrupção de processo local com as respostas sintéticas da Issue #1. Ele não cobre falha de energia, corrupção de disco, administração de permissões, acesso simultâneo ou uma origem mutável. A recuperação depende de uma resposta determinística reconstituível, com cota e trilha consistentes. Não há garantia de consulta única fora dessa janela.
