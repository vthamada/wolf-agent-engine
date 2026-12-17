# O que uma segunda rodada permite recuperar

**WOLF 0.15.0 · 12/12/2026 · Base `c7f533f` com alterações locais.**

A supervisão encontrou duas prioridades altas da referência entre as seis mudanças que a candidata deixou fora dos achados. No [ensaio](../../ensaios/avaliar_rodadas.py), **uma delas era um incidente e a outra era uma entrada programada**. Uma inclusão deliberada recuperou o incidente sem acrescentar falsos positivos. A candidata permaneceu em revisão, com os mesmos recibos e o mesmo saldo.

## O que foi comparado

O programa capturou dois CSV fictícios com 17 e 19 linhas. São 20 identificadores e 12 mudanças ao todo. Os dois relatórios aprovados permaneceram os mesmos nas três rodadas da [fila](../../packages/orchestration/fila.py). Não houve base histórica adicional, treino, triagem automática ou alternativa de execução. O limite por rodada foi de três tentativas. Cada especialista teve prazo de 30 segundos.

| Rodada | Equipe e versão | Integridade | Variação | Achados |
| --- | --- | --- | --- | ---: |
| 1 · Referência | origem v1 | Local, Cadastro | Local, Limiar | 7 |
| 2 · Controle | mista v1 | ACP simulado, Cadastro | Processo separado, Limiar | 7 |
| 3 · Candidata | mista v2 | ACP simulado, Cobertura | Processo separado, Robusto | 6 |

Ao trocar apenas a execução, os sete achados e seus motivos coincidiram. A referência tinha marcações humanas e o controle estava sem marcas. A [comparação](../../packages/orchestration/rodadas.py) não tratou uma marca ausente como voto contrário. Os resultados mudaram com a troca das [regras](../../extensions/local/analistas.py).

A referência e a candidata tiveram quatro achados em comum. Um deles, `i11`, passou de 100 para 50. Limiar registrou queda de pelo menos 50% e Robusto indicou queda abaixo do padrão do grupo. A referência destacou também três entradas de cadastro. Só a candidata destacou as quedas de 29% e de 20%. Isso produziu seis divergências, cinco de presença e uma de motivo.

## Quanto trabalho vale a pena fazer

O [verificador externo](../../ensaios/avaliar_rodadas.py) definiu oito incidentes sintéticos por identificador, independentemente dos cálculos dos especialistas. Só o verificador conhece esse conjunto. O processo temporário recebeu o aplicativo, as duas entradas e o código da simulação de supervisão. As marcas da referência foram fixadas antes da execução da candidata. As decisões humanas na prova são simuladas.

| Seleção | Achados | Incidentes encontrados | Falsos positivos | Incidentes omitidos |
| --- | ---: | ---: | ---: | ---: |
| Referência ou controle | 7 | 5 | 2 | 3 |
| Candidata | 6 | 4 | 2 | 4 |
| Candidata após uma inclusão conferida | 7 | 5 | 2 | 3 |
| Hipótese de copiar as duas altas ausentes | 8 | 5 | 3 | 3 |
| Hipótese de unir todos os achados | 9 | 6 | 3 | 2 |

As duas últimas linhas são cálculos sobre conjuntos, sem alterações na fila. Na ação executada, a supervisão examinou primeiro as duas altas ausentes, escolheu `i03` e preservou `i04` fora da seleção por se tratar de uma entrada programada. A inclusão foi registrada como manual, sem importar a prioridade da rodada anterior. A candidata passou de quatro para cinco acertos. Copiar ambas as prioridades teria aumentado o trabalho de revisão sem recuperar outro incidente.

**Conferir só as altas deixa lacunas.** A terceira entrada, `i05`, era um incidente com marca normal na referência. Dos onze itens sem achado em nenhuma rodada, dois eram incidentes. O valor de `i08` caiu de 1.000 para 910 e `i09` voltou a ter valor após uma ausência. Os dois permaneceram entre as outras mudanças. As seis mudanças inicialmente fora dos achados da candidata incluíam quatro incidentes. A lista de duas altas orientou a ordem de conferência, sem demonstrar que se possa encerrar a revisão depois delas.

## Custo observado

Em cada repetição, a coleta fez 36 leituras e as três rodadas consumiram seis reservas, duas por rodada, todas confirmadas. A medição compara rodadas que já estavam disponíveis. Criar outra rodada para obter um parecer adicional exige executar seus especialistas.

O ensaio vetou novas chamadas ao conector após a coleta. Para comparar, incluir e reabrir a fila, também vetou novos pareceres, recálculos pelos analistas, classificação e criação de processos. O consumo das rodadas e a fila de origem permaneceram intactos. A versão do pedido da candidata mudou com a inclusão. As duas rodadas aprovadas conservaram seus pedidos.

Cada repetição partiu de uma nova pasta com outra ordem de linhas nos CSV e relógio lógico fixo. O tempo real foi medido com `perf_counter_ns`. Os tempos das equipes incluem somente a chamada a `processar`, com as reservas e os recibos. A comparação cobre a leitura das rodadas 1 e 3. A inclusão corresponde a uma ação de supervisão. Tempos em milissegundos.

| Operação | 1 | 2 | 3 | Mediana |
| --- | ---: | ---: | ---: | ---: |
| Referência | 362,740 | 272,304 | 364,550 | 362,740 |
| Controle | 1369,762 | 1396,305 | 1940,290 | 1396,305 |
| Candidata | 4482,625 | 1150,422 | 2572,845 | 2572,845 |
| Comparação | 176,096 | 196,623 | 262,038 | 196,623 |
| Inclusão | 209,552 | 212,703 | 291,664 | 212,703 |

A prova usou Windows, Python 3.12.10, SQLite 3.49.1 e o [aplicativo empacotado](../../scripts/empacotar.py) com SHA-256 `636ba400d67f4133a9140a665487df3630e209778082fe2192d924b7a9371be5`. A ordem das operações foi fixa e o tamanho do histórico aumentou ao longo de cada repetição. As durações variam com a carga da máquina e a abertura de processos. Não medimos trabalho humano em minutos, preços de provedores, qualidade de modelos generativos ou desempenho comercial. As três repetições usaram as mesmas ocorrências em ordens diferentes.

## Reprodução

Na raiz do repositório, com Python 3.12, execute o comando abaixo. O roteiro gera o programa da cópia local em uma pasta temporária, confere o hash e descarta os projetos ao terminar. O resumo contém apenas contagens e tempos, versões e identificação do pacote.

```powershell
python -I -B -S ensaios/avaliar_rodadas.py --sha256 636ba400d67f4133a9140a665487df3630e209778082fe2192d924b7a9371be5
```

Para medir outra revisão, omita `--sha256` e registre o novo valor emitido. A prova recusa verificações desabilitadas e um hash diferente do solicitado.
