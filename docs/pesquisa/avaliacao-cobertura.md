# O que as três rodadas deixaram sem alerta

**WOLF 0.16.0 · 12/12/2026 · Base `c7f533f` com alterações locais.**

**Três das doze mudanças ficaram fora de todas as rodadas.** A união dos pareceres encontrou seis dos oito incidentes fictícios. A [consulta de cobertura](../../packages/orchestration/cobertura.py) tornou visíveis as três mudanças restantes. A supervisão simulada escolheu duas delas para inclusão conjunta na terceira rodada.

| Item sem alerta | Evidência nos dois relatórios | Variação | Supervisão simulada | Validação original |
| --- | --- | ---: | --- | --- |
| `i09` | Sem valor registrado → 7 | Indefinida | Incluir recuperação | Incidente |
| `i08` | 1.000 → 910 | −90 | Incluir queda | Incidente |
| `i12` | 100 → 102 | +2 | Manter fora | Sem incidente |

O primeiro arquivo continha a linha de `i09` com valor ausente. Substituir a ausência por zero daria uma variação artificial de +7. A prova exige que a cobertura preserve a mudança de qualidade e deixe a diferença numérica indefinida.

## Quanto foi necessário conferir

O [roteiro](../../ensaios/avaliar_cobertura.py) reutiliza as entradas e as três rodadas da [avaliação anterior](avaliacao-rodadas.md). Os dois CSV sintéticos têm 17 e 19 linhas. Dos 20 identificadores distintos, 12 mudaram e oito ficaram estáveis. A referência e o controle selecionaram os mesmos sete itens, com regras iguais e provedores diferentes. A candidata mudou as regras e sinalizou seis itens. A [cobertura da terceira rodada](../../packages/orchestration/fila.py) separou seis alertas próprios, três mudanças com alerta apenas em rodadas anteriores e três sem alerta algum.

| Seleção | IDs selecionados | Incidentes encontrados | Falsos positivos | Incidentes omitidos |
| --- | ---: | ---: | ---: | ---: |
| Referência ou controle | 7 | 5 | 2 | 3 |
| Candidata | 6 | 4 | 2 | 4 |
| União das três rodadas | 9 | 6 | 3 | 2 |
| Candidata após a inclusão conjunta | 8 | 6 | 2 | 2 |
| União das rodadas com as duas inclusões | 11 | 8 | 3 | 0 |
| Todas as mudanças | 12 | 8 | 4 | 0 |

**As duas seleções com seis acertos deixaram escapar incidentes diferentes.** A união inicial omitiu `i08` e `i09`. A candidata revisada recuperou os dois e continuou sem `i03` e `i05`, presentes na referência. As duas uniões e a seleção integral são hipóteses calculadas pelo verificador. A única ampliação gravada foi o lote de dois itens na candidata.

O esforço foi estimado pela quantidade de identificadores distintos a examinar. Partindo dos seis alertas da candidata, conferir os três casos sem alerta exigiu examinar nove itens para terminar com oito selecionados. Quem já examinou os nove itens da união precisa conferir os três restantes para chegar aos onze da união ampliada. Isso equivale a examinar todas as doze mudanças. O ganho observado é localizar as omissões e evitar contar o mesmo alerta de várias rodadas mais de uma vez. A prova não mede minutos de trabalho humano.

## Efeito de mudar o critério de validação

O [gerador](../../ensaios/avaliar_rodadas.py) prepara os dados e os pareceres no aplicativo empacotado. Um segundo processo lê a cobertura, escolhe as mudanças classificadas como queda ou recuperação entre as que ficaram sem alerta e aplica a ação. Só o controlador externo recebe os oito rótulos de validação, depois de encerrar as três repetições. Os arquivos, as marcações humanas simuladas da referência e os pareceres são os mesmos nas três hipóteses abaixo.

| Conjunto de oito incidentes | Acertos da candidata após a ação | Acertos da união ampliada | Acertos ao considerar todas as mudanças |
| --- | ---: | ---: | ---: |
| Original | 6 | 8 | 8 |
| Substituir `i08` por `i12` | 5 | 7 | 8 |
| Substituir `i08` e `i09` por `i12` e `i13` | 4 | 6 | 7 |

Com a mesma seleção, o ganho sobre os quatro acertos da candidata variou de dois a zero. Na última hipótese, `i13` permaneceu em 10 nas duas fontes. Uma revisão limitada a mudanças jamais o alcançaria. A regra de seleção foi escolhida para exercitar este exemplo já conhecido. Essas variações mostram a sensibilidade ao gabarito, sem demonstrar capacidade de generalização.

## Persistência e consumo

Em cada repetição, as duas coletas fizeram 36 leituras no total. A primeira rodada teve dois especialistas locais. A segunda e a terceira usaram ACP simulado e um processo separado. As seis tentativas tiveram recibos confirmados. O [aplicativo](../../scripts/empacotar.py) foi reaberto antes da consolidação da última rodada. A partir daí o ensaio bloqueou o conector, a geração de pareceres, o despacho, a classificação e a abertura de subprocessos. A consolidação, a cobertura, a decisão e a reabertura concluíram sem outra consulta ou tentativa.

- Uma seleção com dois itens disponíveis e um alerta automático foi recusada por inteiro. Uma exceção antes do commit de um lote válido também deixou intactos o pedido e a cobertura após a reabertura.
- A [inclusão conjunta](../../packages/agents/analise.py) gravou duas referências manuais distintas no mesmo instante, com uma passagem antes e uma depois do commit. A candidata permaneceu em revisão, sem marcação automática de prioridade humana nos itens incluídos. O saldo continuou em uma tentativa.
- Com o pedido antigo, a fila recusou até a inclusão de um item livre. Com o pedido atualizado, recusou a mistura desse item com outro já incluído. As coberturas históricas das rodadas 1 e 2 permaneceram intactas.

As três repetições começaram em diretórios temporários distintos, com as mesmas ocorrências em ordens diferentes. O relógio de validade foi o do sistema. O tempo medido por `perf_counter_ns` cobre uma leitura da cobertura da terceira rodada e uma ação válida de inclusão conjunta por repetição. A interrupção foi uma exceção controlada no processo. Os dados são sintéticos, sem acesso a contas, serviços de inferência ou sistemas externos.

| Operação em milissegundos | 1 | 2 | 3 | Mediana |
| --- | ---: | ---: | ---: | ---: |
| Cobertura | 92,524 | 73,049 | 62,807 | 73,049 |
| Inclusão de dois itens | 93,493 | 83,573 | 73,534 | 83,573 |

## Reprodução

A prova usou Windows, Python 3.12.10 e SQLite 3.49.1. Na raiz do repositório, o comando gera o aplicativo temporário e exige o SHA-256 da versão medida.

```powershell
python -I -B -S ensaios/avaliar_cobertura.py --sha256 83d87bb2d974eb1eef389b7d1ec1a08e99f98ffb898301b29c87a3ebd086966c
```

Para repetir em outra revisão, omita `--sha256` e registre o novo hash informado. Os tempos variam com a carga da máquina. O roteiro exige que a ordem das entradas preserve as seleções, os motivos das mudanças sem alerta e as contagens de chamadas.
