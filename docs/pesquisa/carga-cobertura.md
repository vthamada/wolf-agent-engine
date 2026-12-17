# Cobertura de dez mil mudanças

**WOLF 0.16.0 · 12/12/2026 · Base `c7f533f` com alterações locais.**

O [ensaio de carga](../../ensaios/carga_cobertura.py) concluiu o percurso de dois CSV sintéticos até a supervisão de uma rodada, no [limite de 5.000 itens por arquivo](../../packages/core/arquivos.py). **A cobertura devolveu as 10.000 mudanças sem repetição.** A inclusão conjunta de 100 itens persistiu após reabrir a fila. A tentativa posterior de incluir 101 itens livres foi recusada por inteiro.

## Como a fila tratou as mudanças

Os arquivos continham os valores inteiros de 0 a 4.999, com IDs de `a0000` a `a4999` no primeiro e de `b0000` a `b4999` no segundo. Para cada missão, a [fila](../../packages/orchestration/fila.py) importou o CSV, recebeu autorização, processou o lote e recebeu aprovação simulada. O verificador conferiu cada ID, valor e qualidade, inclusive os dois zeros. Foram 10.000 leituras locais e uma consolidação por missão.

Uma equipe com dois especialistas locais e teto de duas tentativas produziu dois pareceres confirmados. A regra [Cobertura](../../extensions/local/analistas.py) sinalizou as 5.000 saídas. As 5.000 entradas com valor conhecido ficaram sem alerta. Como os arquivos têm IDs disjuntos, Limiar recebeu zero pares de números comparáveis. A [consulta de cobertura](../../packages/orchestration/cobertura.py) manteve a indicação de item fora de um arquivo e a diferença numérica indefinida em todas as linhas.

| Estado conferido | Alertas automáticos | Inclusões manuais | Sem alerta | Disponíveis para inclusão |
| --- | ---: | ---: | ---: | ---: |
| Ao consolidar | 5.000 | 0 | 5.000 | 5.000 |
| Após incluir 100 e reabrir | 5.000 | 100 | 4.900 | 4.900 |
| Após a recusa de 101 e nova abertura | 5.000 | 100 | 4.900 | 4.900 |

A [ação de supervisão](../../packages/agents/analise.py) selecionou 100 entradas distribuídas da primeira até a última. A fila alterou o pedido e manteve os mesmos recibos. Para isolar o limite de tamanho, a tentativa seguinte usou o pedido atualizado e 101 entradas distintas ainda livres. A fila retornou `ValueError`. O ensaio reabriu o projeto duas vezes e conferiu a igualdade do estado da revisão, incluindo o pedido, e da lista de itens disponíveis. A rodada ficou em revisão. As missões aprovadas permaneceram intactas.

O ensaio bloqueou a abertura de subprocessos e novas leituras do conector após as coletas. Após a consolidação também bloqueou a criação e o despacho de pareceres. A consulta e a supervisão concluíram sem redisparo.

## Custos observados

Uma execução em contêiner Linux descartável usou Python 3.12.12 e SQLite 3.46.1, com limite de uma CPU, 384 MiB de memória e 128 MiB em `tmpfs`. A imagem local da [suíte](../../ensaios/validar.py) tinha identificador `sha256:f3fa41d74a768c2fce8016b98c191ae8c1bacd8f1152870a3f9f87d350920b7c`. O [aplicativo empacotado](../../scripts/empacotar.py) tinha SHA-256 `83d87bb2d974eb1eef389b7d1ec1a08e99f98ffb898301b29c87a3ebd086966c`.

O tempo de cada consulta cobre a chamada a `Fila.cobertura`. As conferências externas das linhas e a abertura da fila entram no tempo total. Os três tempos por estado são leituras consecutivas do mesmo projeto. No segundo estado, a primeira leitura precedeu a recusa e as duas seguintes ocorreram depois dela.

| Consulta em milissegundos | 1 | 2 | 3 | Mediana |
| --- | ---: | ---: | ---: | ---: |
| Antes das inclusões | 2.268,051 | 1.327,285 | 1.189,702 | 1.327,285 |
| Com 100 inclusões persistidas | 1.179,058 | 1.979,661 | 1.908,445 | 1.908,445 |

O percurso completo medido com `perf_counter_ns` levou **58,833 s**, desde a preparação das missões até a última conferência. A geração dos CSV e a execução até a aprovação levaram 13,313 s e 20,621 s, respectivamente para a primeira e a segunda missão. Publicar a equipe, criar e processar a rodada levou 4,480 s. A inclusão de 100 levou 1,121 s e a recusa de 101 levou 1,010 s. Cada uma dessas ações ocorreu uma vez.

Os arquivos do projeto somaram 6.733.824 bytes ao final. O pico de memória residente do processo Python foi 78.136 KiB, cerca de 76,3 MiB. O contador de CPU do processo registrou 61,147 s de usuário e sistema acumulados desde o início do Python, incluindo a carga do aplicativo anterior ao intervalo cronometrado.

Esta é uma prova de capacidade da API local. O armazenamento em memória não mede a latência de disco persistente ou a sobrevivência à perda do volume. O teste não cobre a janela gráfica, o maior tamanho possível em bytes dos IDs, a análise estatística de 5.000 pares conhecidos, concorrência ou custo de um provedor externo. A variação dos tempos no mesmo estado impede atribuir a diferença entre as medianas à inclusão dos itens.

## Reprodução

Na raiz da revisão medida, com Docker Linux local e a imagem da suíte já instalada, execute o comando abaixo. O roteiro confere o hash do programa antes de criar o contêiner e de novo antes de importar o aplicativo.

```powershell
python -I -B -S ensaios/carga_cobertura.py --linhas 5000
```

O programa entra pela entrada padrão. O contêiner roda sem rede, usuário privilegiado ou montagens do host. Usa raiz somente para leitura, um diretório temporário em memória e remoção automática ao sair. O prazo interno é de 335 segundos, com dois segundos adicionais para encerrar. O cliente tem limite de 350 segundos. Os tamanhos reduzidos de 1.000 e 2.500 linhas são opções de reprodução e ficaram fora desta medição.
