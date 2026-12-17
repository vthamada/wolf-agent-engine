# Quanto a triagem ajuda na primeira conferência?

**Protocolo local · 12/12/2026 · Revisão `c7f533f` com alterações locais.**

**Quando a política é conhecida, a regra explícita foi a melhor escolha neste teste.** Ela colocou dez críticos nos dez primeiros lugares e marcou os 15 críticos da fila. A melhor combinação de classificadores para a cobertura marcou os mesmos 15, mas elevou três casos normais. Mesmo com os dez primeiros acertos, a supervisão precisa percorrer o restante da fila. Há pelo menos cinco críticos além desse recorte.

## Hipótese registrada antes da avaliação

Uma pessoa tem tempo para conferir dez achados de uma fila de trinta. O indicador principal é a quantidade de incidentes críticos nesses dez lugares. Registrar também quantos críticos ficam fora do topo, quais recebem prioridade normal e quantos não críticos recebem prioridade alta. Uma troca de posição ajuda somente se conservar todos os achados, sem repetir itens, e melhorar a média de críticos nos dez primeiros lugares frente à ordem original. Uma queda em qualquer uma das quatro permutações deve ser relatada. Prioridades que mudem apenas pela troca de identificador invalidam o tratamento.

O [verificador](../../ensaios/avaliar_triagem.py) fixou entradas, permutações, orçamento e respostas esperadas antes de examinar os modelos. O gabarito é uma hipótese de negócio para um ensaio sintético. Ele prioriza a perda de informação ou uma falha atual em Integridade. Em Variação, prioriza passagem a zero, inversão de sinal ou queda relativa de pelo menos 70% em relação ao módulo do valor de referência. O mesmo critério se aplica quando a referência é a base histórica. Crescer a partir de zero fica em prioridade normal. Nada no ensaio representa uma decisão automática de negócio.

| Grupo | Posições de origem | Críticos esperados |
| --- | --- | --- |
| Integridade | 1 a 12 | 3, 6, 8, 10, 11, 12 |
| Variação entre valores conhecidos | 13 a 24 | 15, 17, 19, 21, 22, 23 |
| Variação com base histórica | 25 a 30 | 26, 28, 30 |
| Controles históricos sem alerta | 31 e 32 | Nenhum. Não entram na fila de achados. |

As posições 14, 15 e 23 representam quedas de 3170 para 952, 951 e 950. Somente as duas últimas atingem o limiar. Os casos 19 e 20 passam de −940 para −1598 e −1597. Somente o primeiro atinge o limiar. Entre as consultas históricas, as posições 26 e 27 passam de 230 para 69 e 70. Somente a primeira deve receber prioridade alta. O verificador conserva uma cópia explícita das classes esperadas e não as calcula por meio dos modelos.

Serão observadas as 25 combinações entre os dois especialistas, cada um sem triagem ou com uma de quatro opções locais. As quatro ordens renomeiam as referências de entrada e mantêm os fatos. A ordem de partida segue os achados de Integridade, de Variação e das respostas históricas. A visão de triagem traz as altas para o início sem alterar a ordem entre empates. Achados sem classificação mantêm a ordem relativa às prioridades normais. O orçamento do topo não limita a quantidade de altas que um classificador pode sugerir.

## Resultados das 25 combinações

Cada célula é a média de **críticos entre os dez primeiros**, com o perfil de Integridade na linha e o de Variação na coluna. Os [analistas](../../ensaios/extensoes/analistas.py) usaram Cadastro e Limiar. Os [classificadores locais](../../ensaios/extensoes/triagem.py) receberam apenas as referências opacas, evidências da respectiva etapa e os motivos dos achados. Somente o verificador conhecia a correspondência entre referências e posições de origem.

| Integridade ↓ / Variação → | Sem triagem | Bayes padrão | Bayes cauteloso | 3 vizinhos | 5 vizinhos |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sem triagem | 4,5 | 7,5 | 7,5 | 7,5 | 7,5 |
| Bayes padrão | 6 | 9 | 10 | 9 | 10 |
| Bayes cauteloso | 5,75 | 8,75 | 10 | 8,75 | 10 |
| 3 vizinhos | 6 | 9 | 10 | 9 | 10 |
| 5 vizinhos | 6 | 9 | 10 | 9 | 10 |

Todas as filas preservaram os 30 achados, incluíram os seis históricos e excluíram os dois controles sem alerta. Nenhuma combinação caiu abaixo da ordem original em qualquer permutação. As prioridades individuais ficaram estáveis sob a troca de identificador, embora a ordem de desempate mude a composição do topo. Por exemplo, com Variação em Bayes cauteloso e Integridade sem triagem, o número de críticos no topo variou de seis a nove.

| Integridade / Variação | Críticos no topo em cada ordem | Fração média no topo | Críticos marcados / 15 | Falsos positivos | Falsos negativos |
| --- | --- | ---: | ---: | ---: | ---: |
| Sem triagem / sem triagem | 4, 6, 4, 4 | 45% | — | — | — |
| Bayes padrão / 3 vizinhos | 9, 9, 9, 9 | 90% | 15 | 3 | 0 |
| Bayes padrão / 5 vizinhos | 10, 10, 10, 10 | 100% | 11 | 0 | 4 |
| Bayes cauteloso / 5 vizinhos | 10, 10, 10, 10 | 100% | 10 | 0 | 5 |
| Regra de impacto / regra de impacto, controle adicional | 10, 10, 10, 10 | 100% | 15 | 0 | 0 |

Uma sugestão alta sobre um achado normal conta como falso positivo. Uma sugestão normal sobre um crítico conta como falso negativo. O traço indica ausência de classificação. Em combinações parciais, os campos `sem_classe` e `criticos_sem_classe` do JSON separam esses itens dos erros. A fração no topo usa dez como denominador e a cobertura das sugestões usa os 15 críticos da fila inteira.

- Com Bayes padrão em Integridade e três vizinhos em Variação, as posições 14, 20 e 27 receberam prioridade excessiva. Entre 18 altas havia 15 críticos, o que dá precisão de 83,3%. Seis críticos ficaram além do décimo lugar, todos sinalizados.
- Com cinco vizinhos na segunda etapa, os críticos 15, 19, 23 e 26 receberam sugestão normal. O topo melhorou um lugar, mas a cobertura dos críticos caiu de 100% para 73,3%. O Bayes cauteloso em Integridade acrescentou uma omissão na posição 11, uma falha após ausência.

## Controle complementar e decisão

Após o protocolo original, acrescentamos um controle direto para separar o ganho de **ordenar a fila** do ganho específico de **aprender a prioridade por exemplos**. As 25 combinações originais e seus rótulos foram mantidos. A função `_criterio` aplica a política declarada aos pares de qualidades e inteiros. Para valores de mesmo sinal, compara `10 × (antes − depois)` com `7 × |antes|`. A regra não lê o gabarito nem o treino. O verificador confronta cada uma das 30 sugestões da opção `regra:impacto` com esse cálculo nas quatro ordens, antes de pontuar o controle contra as classes esperadas.

O controle e a opção do aplicativo coincidiram em todos os casos. A igualdade era esperada por construção da política. A proposta é preferir a regra quando a equipe adotar expressamente esse critério. Os modelos ficam como alternativas experimentais, com cobertura e custo de revisão a conferir em novos casos antes de qualquer adoção. A triagem não autoriza remover achados ou dispensar revisão humana.

## Reprodução e limites

Windows, Python 3.12.10, biblioteca padrão, execução em pasta temporária com ambiente reduzido e dados fictícios. Na raiz de uma cópia descartável do projeto, use os comandos abaixo.

```powershell
python -I -B -S ensaios/avaliar_triagem.py
python -E -s -B -S -m unittest -v tests.test_avaliar_triagem
```

Os [oito testes](../../tests/test_avaliar_triagem.py) passaram. Incluem a recusa de duplicação, omissão, referência alheia, troca de classes que conserva os totais e um classificador que usa o identificador. A saída do primeiro comando é um JSON agregado com os resultados por combinação, os erros por posição sintética, as quatro ordens e o controle complementar. Para reproduzir o resumo da saída, use os bytes originais com uma quebra de linha LF no fim.

| Evidência | SHA-256 |
| --- | --- |
| Entradas, gabarito e preparação antes de anexar o avaliador, até a linha `return indices, integridade, a, variacao, historico, b`, inclusive LF | `aac204e802cec94fa2a8667831b0c626e713ed74f94ad29cb527236ddecf000d` |
| Implementação dos classificadores e da regra local | `3898aafd1bf5e45b826d9c2c7694ec95b93fd4e0b4e6ea770d70e549f78c033e` |
| JSON da execução com controle complementar | `a7c73c6944ba9e38a095fa91398ae20154b94e4245d24487d98f3247d6f9f646` |

O ensaio mede uma única população de 30 achados. As quatro ordens não multiplicam a amostra. A avaliação e o treino foram escritos separadamente, com a mesma definição de prioridade. As combinações de qualidade são finitas e aparecem também nas contagens de treino. Alguns pares numéricos distintos caem nas mesmas faixas de atributos. Os limiares sintéticos e a concentração de casos perto de 70% limitam conclusões sobre generalização. A prova chama as funções dos especialistas em memória e reproduz o critério de ordenação da visão de triagem. Não mede a interface, a duração da análise humana, o impacto comercial ou a qualidade de provedores externos.

Como verificação separada, a [prova do aplicativo empacotado](../../ensaios/verificar_triagem_integrada.py) confrontou o resultado da revisão com o avaliador nas 36 combinações que incluem a regra de impacto e a opção desligada. Nas quatro ordens, todas as 144 revisões preservaram os achados. A reabertura do SQLite não acionou especialistas ou classificadores. A [decisão 011](../decisoes/011-triagem.md) detalha o ambiente e o procedimento.
