# Retomar a rodada quando o canal Hermes está indisponível

**WOLF 0.17.0 e 0.18.0 · 12/12/2026 · Base `c7f533f` com alterações locais.**

Após restaurar uma revisão com o primeiro parecer confirmado, a versão 0.18.0 conseguiu concluir a rodada com **um único despacho adicional**. Na 0.17.0, a recuperação sem Hermes precisou de dois despachos. As duas chegaram aos mesmos cinco achados, com quatro sugestões de prioridade alta e uma normal. A alternativa local de Variação já estava publicada antes da cópia.

## O mesmo ponto de partida

O [ensaio](../../ensaios/avaliar_rotas.py) criou o projeto na versão 0.17.0 com três arquivos sintéticos de dez linhas. A fila autorizou, processou e aprovou os relatórios de [base](../../fixtures/catalogo-base.csv), [exemplo](../../fixtures/catalogo-exemplo.csv) e [revisão](../../fixtures/catalogo-revisao.csv). Foram 30 leituras locais. A primeira versão da equipe tinha limite de três tentativas e prazo de 15 segundos por especialista.

| Especialista | Provedor principal | Alternativa | Regra | Triagem |
| --- | --- | --- | --- | --- |
| Integridade | Local | Nenhuma | Cobertura | Bayes padrão |
| Variação | Hermes | Local | Robusto | Três vizinhos |

O ensaio simulou a disponibilidade do canal Hermes apenas para publicar a equipe e iniciar a revisão. A confirmação local de Integridade gerou dois achados e [uma consulta à base](../../packages/orchestration/consultas.py). Em `SKU-006`, o exemplo tinha valor ausente e a revisão tinha 2. O relatório de base forneceu o valor anterior 8. A consulta aguardava Variação para comparar 8 com 2. O [mecanismo de cópia](../../packages/memory/copia.py) guardou a rodada nesse instante.

Em cada repetição, as versões restauraram a mesma cópia em diretórios novos, em processos distintos, sem o canal. A conferência comparou a identidade do pedido, a reserva, o recibo, os achados e a consulta pendente. Ambas recusaram avançar uma etapa ou processar tudo sem uma decisão. Essas recusas preservaram a revisão e o saldo. A prova bloqueou a abertura de subprocessos dentro da aplicação, o transporte ACP e novas consultas ao conector depois da coleta. Nenhuma execução utilizou Hermes real, modelo remoto, credenciais ou tráfego de rede.

## O que mudou na recuperação

Na 0.17.0, a equipe disponível dependia de Hermes e a ação de redirecionar ainda não existia. Para concluir sem reativar o canal, a supervisão cancelou a rodada, publicou a versão 2 da equipe com Variação local, reiniciou com a mesma base e processou. O primeiro recibo continuou verificável no histórico cancelado. A segunda rodada solicitou outro parecer de Integridade, refez as duas classificações e gerou novamente a consulta histórica.

Na 0.18.0, a supervisão indicou o número da rodada, o pedido vigente e a etapa `variacao` na [ação de redirecionamento](../../packages/agents/analise.py). A decisão [registrou a troca de Hermes para Local](../../packages/agents/roteamento.py) e mudou o identificador do pedido. A equipe e os perfis, o primeiro parecer e seu recibo, as duas classificações, a consulta pendente e o saldo de duas tentativas permaneceram intactos. A fila reabriu o projeto e processou apenas Variação e a consolidação.

| Medida por projeto | 0.17.0 | 0.18.0 |
| --- | ---: | ---: |
| Ações bem-sucedidas da recuperação até a revisão | 4 | 2 |
| Novos despachos após restaurar | 2 | 1 |
| Novas execuções de triagem | 2 | 1 |
| Rodadas armazenadas, incluindo canceladas | 2 | 1 |
| Tentativas confirmadas em todas as rodadas | 3 | 2 |
| Classificações de achados em todas as rodadas | 7 | 5 |
| Releituras da fonte após restaurar | 0 | 0 |
| Saldo da rodada final | 1 | 1 |

Nas três repetições, o quociente de despachos após restaurar os projetos foi **3/6 = 0,50** (0.18.0 sobre 0.17.0). A triagem teve a mesma proporção. Contando também a execução anterior à cópia de cada projeto, o quociente de tentativas confirmadas foi 6/9, cerca de 0,67.

Em ambas as versões, Variação recebeu uma única referência histórica com os valores 8 e 2, classificou a queda e respondeu à consulta. A prova comparou integralmente os achados com suas prioridades e as consultas finais. Após aprovação simulada, reabriu a fila e conferiu os recibos das tentativas nas respectivas rodadas, inclusive a cancelada.

## Limites de operação

Em uma restauração independente, o ensaio tornou o canal simulado disponível de novo e injetou `TimeoutError` no envio à alternativa local. A fila registrou uma tentativa local, preservou o primeiro recibo e bloqueou a rodada com `sem_alternativa`, mesmo com saldo de uma tentativa. O provedor principal permaneceu fora da rota e um novo pedido de processamento foi recusado. A prova simula a exceção sem esperar 15 segundos.

O primeiro redirecionamento mudou o formato do índice do projeto sem treino de 25 para 29. Uma cópia adicional foi tirada imediatamente após essa decisão e restaurada pela 0.18.0. A 0.17.0 recusou abrir o projeto nesse ponto e recusou restaurar a cópia. O arquivo do índice permaneceu idêntico após a recusa. Para voltar à versão antiga, preserve a cópia anterior à decisão. Ela não inclui as ações posteriores.

O exercício compara as rotas possíveis com a equipe cadastrada nesse projeto. Uma equipe local já publicada em separado poderia dispensar a republicação na 0.17.0. A medição não estima a qualidade de uma resposta real do Hermes ou o custo financeiro de um provedor. O ganho verificado foi preservar a parte já confirmada ao continuar com a alternativa prevista.

## Tempo observado

A prova foi executada no Windows com Python 3.12.10 e SQLite 3.49.1. As três repetições partiram de projetos novos, com relógio lógico fixo em 100. Em cada repetição, a versão 0.17.0 criou uma cópia e as duas versões a restauraram separadamente. A ordem foi alternada, com a 0.17.0 primeiro nas repetições 1 e 3. O cronômetro real usou `perf_counter_ns`.

### Série final com a 0.18.0 de SHA-256 iniciado por `11b41c63`

| Ação em milissegundos | 1 | 2 | 3 | Mediana |
| --- | ---: | ---: | ---: | ---: |
| 0.17 · Cancelar | 666,837 | 382,154 | 221,936 | 382,154 |
| 0.17 · Publicar a equipe | 145,938 | 74,745 | 56,881 | 74,745 |
| 0.17 · Reiniciar | 554,879 | 313,023 | 313,291 | 313,291 |
| 0.17 · Processar | 984,251 | 561,822 | 434,057 | 561,822 |
| 0.17 · Total | 2351,905 | 1331,744 | 1026,165 | 1331,744 |
| 0.18 · Redirecionar | 436,496 | 340,486 | 267,914 | 340,486 |
| 0.18 · Processar | 415,285 | 267,313 | 462,324 | 415,285 |
| 0.18 · Total | 851,781 | 607,799 | 730,238 | 730,238 |

Cada total soma as chamadas bem-sucedidas à API local da recuperação até a rodada ficar em revisão. A mediana usa os três totais. A criação do cenário, as cópias, as reaberturas, os testes negativos, a conferência dos recibos e a aprovação final ficaram fora do cronômetro. Os tempos incluem trabalho local de SQLite e triagem. A medição não estima a duração da decisão humana.

### Comparação com a série provisória

A medição anterior, com a candidata `a6b26923597275dddb88bb7bc4ee60c1e4e41593192bf67d20ee95d6b66295bf`, usou o mesmo roteiro. As contagens de despachos e triagens coincidiram com as da série final.

| Total provisório em milissegundos | 1 | 2 | 3 | Mediana |
| --- | ---: | ---: | ---: | ---: |
| 0.17 | 610,876 | 681,355 | 699,840 | 681,355 |
| 0.18 | 379,877 | 908,953 | 787,645 | 787,645 |

A recuperação na 0.18.0 foi mais rápida nas três repetições finais e mais lenta em duas das três provisórias. A máquina tinha carga concorrente variável e a mediana do mesmo pacote de controle 0.17.0 passou de 681,355 para 1331,744 ms. Com três pares por série e um único cenário, não é possível atribuir essa mudança à correção da candidata nem inferir uma vantagem geral de latência. **A redução de despachos se repetiu nas duas séries.**

## Reprodução

Use a cópia preservada do pacote 0.17.0 e os arquivos desta revisão do [empacotador](../../scripts/empacotar.py). O roteiro verifica o SHA-256 do pacote anterior `34621f2d86ea29f8727fdf5824de8291a87781e57f42501b5584b95c5f15828b` antes de executá-lo, confere os três CSV e exige o hash da candidata indicado no comando. Somente os projetos temporários criados pela prova recebem alterações.

```powershell
python -I -B -S ensaios/avaliar_rotas.py .\WOLF-0.17.0.pyzw --sha256 11b41c63410c3f326984c6d3e97a568995a0c63dc1d72964a4d95b70818af42d
```

Substitua o primeiro argumento pelo arquivo local da versão anterior. Para medir outra compilação da 0.18.0, omita `--sha256` e registre o novo valor apresentado. As verificações exigem Python sem otimização.
