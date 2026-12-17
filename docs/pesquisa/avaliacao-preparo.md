# Quando reservar uma tentativa para o Hermes

**Série final · WOLF 0.20.0 e 0.21.0 · 12/12/2026 · Base `c7f533f` com alterações locais.**

Após corrigir a consulta de uma revisão com arquivo de trava inválido, repetimos os sete pares com o executável `7b9854770e679b8e9231c773cd6d62b7a9163faf97df0765759562c3ce9b463d`. A série abaixo registra essa repetição. A primeira série, com `1bf584fd`, produziu as mesmas contagens de tentativas.

Com duas tentativas para dois especialistas, perder uma reserva durante a abertura do canal obrigava a supervisão a cancelar a rodada para usar a alternativa local. Nos três pares com falha de preparo, a 0.21 conservou o primeiro parecer e concluiu na mesma rodada. **A recuperação passou de quatro reservas distribuídas em duas rodadas para duas reservas em uma rodada.** O limite original de duas por rodada permaneceu intacto.

## Ponto de partida

O [ensaio](../../ensaios/avaliar_preparo.py) usou o mesmo conjunto da [avaliação de rotas](avaliacao-rotas.md), com o teto reduzido para duas tentativas. A 0.20 autorizou, processou e aprovou os relatórios de [base](../../fixtures/catalogo-base.csv), [exemplo](../../fixtures/catalogo-exemplo.csv) e [revisão](../../fixtures/catalogo-revisao.csv). A preparação consumiu trinta leituras dos três CSV sintéticos.

| Especialista | Principal | Alternativa publicada | Modelo | Triagem | Prazo |
| --- | --- | --- | --- | --- | ---: |
| Integridade | Local | Nenhuma | Cobertura | Bayes padrão | 15 s |
| Variação | Hermes simulado | Local | Robusto | Três vizinhos | 15 s |

A primeira etapa entregou dois achados e uma [consulta histórica](../../packages/orchestration/consultas.py) para Variação. No sexto item, o relatório anterior não tinha valor. A base indicou 8 e a revisão indicou 2. O ensaio preservou uma [cópia](../../packages/memory/copia.py) com esse parecer confirmado, saldo de uma tentativa e a consulta pendente. Cada processo restaurou uma réplica própria e conferiu a mesma projeção por resumo criptográfico. Foi ativado o controle de acesso local com contas descartáveis de gestor, operador e supervisor. O ensaio bloqueou subprocessos e novas leituras do conector durante a comparação.

## O que o ensaio chamou de envio

A [equipe](../../packages/agents/analise.py) usou o adaptador [ACP](../../packages/providers/acp.py) com uma função de transporte em memória nas duas versões. Na 0.21, o [canal preparável](../../packages/core/execucao.py) fornece uma função para autorizar o envio. A simulação separou três instantes.

1. Abertura do canal. Uma conexão SQLite independente, somente para leitura, consultou as reservas já confirmadas. A 0.20 tinha duas, Local e Hermes. A 0.21 tinha apenas a de Integridade, Local.
2. Autorização para enviar. Na 0.21 o transporte chamou `antes_de_enviar()`. Quando a abertura foi bem-sucedida, as duas versões já tinham a reserva Hermes persistida antes do envio.
3. Envio simulado do turno. O contador avançou uma vez nesse ponto, inclusive quando a resposta se perdeu. Nas execuções bem-sucedidas, a função calculou o parecer com o [especialista sintético](../../extensions/local/analistas.py).

O transporte local já recebeu as linhas projetadas e a referência histórica interna na abertura. A fronteira de autorização testada é a transmissão ao servidor por um adaptador que respeita o contrato. O ensaio mede a ordem dos eventos locais. Nenhum processo Hermes foi iniciado e nenhum prompt saiu pela rede.

## Falha de abertura e rota alternativa

O canal simulou `ConnectionRefusedError` antes de pedir autorização para enviar o turno. A 0.20 registrou uma tentativa interrompida e bloqueou a rodada. A 0.21 sinalizou `PreparoIndisponivel`. O pedido, o primeiro recibo, os achados, o saldo e a consulta histórica continuaram idênticos ao estado inicial.

| Medida por execução da rota local | 0.20 | 0.21 |
| --- | ---: | ---: |
| Tentativas reservadas após a falha | 2 | 1 |
| Pareceres confirmados até a falha | 1 | 1 |
| Saldo após a falha | 0 | 1 |
| Alternativa disponível após a falha | Não | Sim |
| Aberturas simuladas do canal | 1 | 1 |
| Envios simulados ao Hermes | 0 | 0 |
| Novos despachos locais após a falha | 2 | 1 |
| Rodadas até o fim, incluindo canceladas | 2 | 1 |
| Reservas acumuladas | 4 | 2 |
| Pareceres confirmados acumulados | 3 | 2 |

Na 0.20, a supervisão cancelou a rodada bloqueada. O operador reiniciou a mesma versão da equipe com a mesma base e refez Integridade. O primeiro recibo permaneceu no histórico cancelado. Na 0.21, a rodada 1 continuou com o parecer original. A supervisão escolheu a alternativa [já publicada](../../packages/agents/roteamento.py) e o operador pediu o processamento. A autorização para mudar a rota foi negada ao operador nas duas versões. A escolha manteve perfis, saldo, reservas, achados e consulta intactos até o próximo processamento.

Os resultados coincidiram nos três pares. A consulta foi respondida como queda e a aprovação encerrou a revisão com cinco achados, quatro de prioridade alta. Na 0.20, o terceiro parecer acumulado corresponde à repetição de Integridade na rodada nova.

## Controles de fronteira

Cada linha a seguir corresponde a um par independente. Não houve envio automático na abertura malsucedida. A consulta de estado e a reapresentação de pedidos obsoletos não iniciaram outra sessão.

| Situação | 0.20 | 0.21 |
| --- | --- | --- |
| Nova solicitação explícita depois de o canal voltar | Rodada bloqueada, nenhuma transmissão | Segunda abertura, um envio simulado, aprovação na rodada 1 |
| Interrupção depois da reserva e antes do envio | Duas reservas, nenhum envio, rodada bloqueada | Mesmo resultado |
| Perda da resposta depois do envio | Duas reservas, um envio, rodada bloqueada | Mesmo resultado |
| Canal disponível na primeira solicitação | Duas reservas, um envio, dois pareceres, aprovação | Mesmo resultado |

A primeira linha representa uma decisão nova do operador, com o pedido ainda vigente na 0.21. O primeiro preparo fracassou sem envio. Todas as conclusões, por Hermes simulado ou Local, tiveram os mesmos achados e a mesma consulta respondida. Depois da reserva, a tentativa permaneceu consumida mesmo no caso em que a simulação ainda não havia transmitido o turno. A fila não autorizou repetir o passo ou redirecionar a etapa bloqueada.

## Tempo observado

O relógio da fila ficou fixo em 100. A medição real usou `perf_counter_ns` e somou a primeira chamada de `passo`, que encontrou a falha, e as ações necessárias para chegar à revisão. Na 0.20, foram incluídos cancelamento, reinício, o novo passo de Integridade, a decisão de rota e o processamento. Na 0.21 foram incluídos a decisão de rota e o processamento. A verificação da reserva por SQLite durante a chamada está incluída. Os tempos excluem a preparação do projeto, o restauro, a criação das contas locais, as recusas de controle e a aprovação final. A 0.20 foi executada primeiro nos pares 1 e 3, e a 0.21 no par 2.

| Versão | 1 (ms) | 2 (ms) | 3 (ms) | Mediana (ms) |
| --- | ---: | ---: | ---: | ---: |
| 0.20 | 1648,814 | 1699,660 | 1138,127 | 1648,814 |
| 0.21 | 748,128 | 715,673 | 555,472 | 715,673 |

A recuperação da 0.21 levou menos tempo nos três pares da série final. As três repetições usam o mesmo conjunto de dados com carga concorrente variável. Não medimos duração de negociação de um servidor real, decisão humana, tokens ou cobrança de provedor. Os quatro controles de fronteira têm apenas uma execução por versão e ficam fora da comparação de tempo.

## Reprodução e limites

Windows com Python 3.12.10 e SQLite 3.49.1. O verificador exige SHA-256 `9d3bcd64432d9ea63d10e104b9fb894489e678ef70259d926b44e57d4ab80a73` para o pacote anterior e confere os três arquivos com os resumos do [ensaio de rotas](../../ensaios/avaliar_rotas.py). A candidata é gerada em memória pelo [empacotador](../../scripts/empacotar.py). Ajuste o primeiro argumento para a cópia local da 0.20. O comando abaixo testa o pacote posterior à correção da trava.

```powershell
python -I -B -S ensaios/avaliar_preparo.py .\WOLF-0.20.0.pyzw --sha256 7b9854770e679b8e9231c773cd6d62b7a9163faf97df0765759562c3ce9b463d
```

A comparação representa um canal local controlado que cumpre o protocolo de autorização. O transporte da 0.20 recebeu a função simulada diretamente. A 0.21 usou `CanalPreparavel` com a mesma função. A economia de tentativas depende desse contrato. Aberturas malsucedidas ainda podem consumir recursos antes da autorização, mesmo quando nenhuma tentativa de parecer é debitada. O operador deve reavaliar o canal ou escolher a rota disponível com a supervisão. A prova não estabelece envio único em uma rede real ou recuperação automática de uma resposta perdida.
