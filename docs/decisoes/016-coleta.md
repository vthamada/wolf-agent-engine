# Decisão 016 · Evidências de coleta e reconciliação de cota

**Estado — proposta** · 12/12/2026 · WOLF 0.13.0 · [Decisão 001](001-executor.md) · [Estudo 001](../estudo-001.md)

Manter A na coleta e consumir uma tentativa quando a reserva é gravada. A supervisão precisa conseguir distinguir uma reserva, uma leitura observada e a confirmação do resultado. Uma interrupção durante a reconciliação de cota deve preservar a decisão humana já recebida, com o mesmo instante de liberação. A equipe não recebe permissão para ignorar uma reserva ou estender o orçamento.

## O que uma tentativa prova

Nos [seis casos adicionais com o Kanban corrigido](../pesquisa/reservas-sem-envio.md#hermes-agent-com-reserva-antecipada), A e BR consumiram 70 reservas e fizeram 65 consultas cada. O modelo simulado recebeu 78 chamadas em BR e zero em A. Foram 94 contêineres, 20 interrupções forçadas e nenhum item confirmado relido. A nova tentativa após o primeiro corte ocorreu no segundo 4 em A e no segundo 7 em BR. A diferença corresponde ao momento da recuperação de posse no protocolo do ensaio.

O [ensaio dos cortes antes e depois do envio](../pesquisa/reservas-sem-envio.md) mede as entradas no conector independentemente dos registros de tentativa do executor. O SQLite de A teve as mesmas linhas de tentativas e resultados nos dois lados de cada par. Foi necessário contar os eventos do conector para saber quantas leituras aconteceram.

| Falha simulada em i05 | Reservas no lote | Leituras se a queda preceder a consulta | Leituras se a queda vier depois da consulta | Resultados |
| --- | ---: | ---: | ---: | --- |
| Transitória, primeiro corte | 11 | 10 | 11 | 10, lote completo |
| Permanente, primeiro corte | 12 | 11 | 12 | 10, lote parcial |
| Permanente, três cortes | 12 | 9 | 12 | 10, lote parcial |

Na última linha, os outros nove itens tiveram uma leitura cada. O quinto recebeu zero ou três chamadas. O resultado `failed` indica esgotamento do orçamento de tentativas. A ausência de evento após uma falha real deixa o envio incerto. Nos cortes observados, o verificador conhecia a posição exata da barreira. Um operador em produção precisaria de evidência independente do provedor para distinguir todas as possibilidades.

## A correção entre dois bancos

A [fila](../../packages/orchestration/fila.py) serializa as operações de um projeto. A [cota](../../packages/missions/cotas.py) é compartilhada por missões da mesma fonte sintética e usa outro arquivo SQLite. Uma queda pode deixar a vaga comprometida sem linha no executor ou deixar a decisão salva na missão sem confirmação da cota.

1. No primeiro acerto, a supervisão conserva a tentativa e grava o prazo, a revisão e a decisão na mesma transação da missão.
2. Quando encontra um prazo já gravado para a reserva pendente, a fila [confere a decisão](../../packages/orchestration/coleta.py) pela última ação, função, revisão, instante e intervalo. Uma divergência bloqueia a conclusão.
3. O banco da cota recebe o instante da decisão original e o prazo original. O relógio do recurso continua avançando. A vaga permanece ocupada até o commit no segundo banco. Após a confirmação, um novo pedido de reconciliação é recusado.
4. As demais missões da mesma fonte continuam sujeitas à espera, ao saldo e às próprias autorizações. A decisão não repõe tentativas. O histórico de acesso pode registrar mais de uma solicitação para completar o mesmo acerto.

Na [prova com as duas versões](../pesquisa/cortes-cota.md) foram 30 contêineres e 24 interrupções. Em cada versão, um projeto aberto e dois protegidos sofreram quatro cortes cada. A supervisão decidiu em 11 com espera até 14. Os tempos são instantes lógicos em segundos.

| Conclusão no segundo banco | Prazo gravado, 0.12 → 0.13 | Retomada, 0.12 → 0.13 | Decisões, 0.12 → 0.13 |
| ---: | --- | --- | --- |
| 13 | 16 → 14 | 16 → 14 | 3 → 1 |
| 14 | 17 → 14 | 17 → 14 | 3 → 1 |
| 16 | 19 → 14 | 19 → 16 | 3 → 1 |

Os seis projetos terminaram com 21 reservas, 20 consultas únicas, duas aprovações e saldo nove por projeto. A nova versão eliminou a espera adicional causada por reenvio. Os bancos continuam separados e a conclusão ainda exige repetir a ação se a vaga estiver pendente.

## Recuperação do prazo já gravado

O [teste de reabertura](../../tests/test_coleta.py) revelou outro intervalo entre commits. Com o primeiro HTTP 429 já gravado pelo executor, uma queda antes de salvar o fluxo deixava a fila em `pronta` e o resumo sem prazo. A tentativa já exigia esperar. Processar antes da hora apenas atualizava o fluxo e mantinha as cinco leituras.

A [consulta da missão](../../packages/missions/fluxo.py) passou a ler o prazo da última tentativa limitada quando há saldo e o fluxo ainda não registrou esse prazo. A projeção mantém o pedido, o responsável e a revisão persistidos. Uma pausa continua valendo. A fila retira a ação de avançar enquanto o prazo está no futuro. Só a execução autorizada altera o fluxo.

Na [prova do aplicativo em contêiner](../../ensaios/cortes_central.py), a primeira consulta de i05 ocorreu em 0. Após o commit do 429 e a interrupção, a fila reaberta em 1 e o painel de coleta já exibiam a espera até 3. As demais tentativas ocorreram em 3 e 6. O último 429 esgotou i05 e a cota protegeu a fonte até 9 para i06. O lote parcial terminou com 12 consultas, dez resultados e uma consolidação. Um teste inicial esperava que i06 fosse lido já em 6 e falhou com sete leituras e cinco resultados. Corrigimos o teste para verificar o bloqueio compartilhado até 9 na fila original e na restaurada. Os seis cortes na fila cobriram também a reserva anterior à consulta, a resposta antes de sua gravação e o commit de um resultado conhecido.

## Como o usuário confere

Selecione uma missão e abra [Coleta](../pesquisa/painel-coleta.md) ou use [o terminal](../uso-terminal.md#conferir-tentativas-de-coleta). A projeção cruza a reserva da cota, a tentativa do executor, a trilha do conector e o resultado. Para CSV, as referências internas preservam a posição, sem divulgar os códigos originais ou valores no painel. A soma de resultados gravados inclui as falhas explícitas. O controle de acesso permite que o auditor leia e reserva a reconciliação à supervisão.

O [gerador da demonstração](../../ensaios/preparar_coleta.py) cria uma fila descartável com três missões. Na missão `retomada`, a decisão de reconciliação já foi registrada. O usuário termina a operação, mantém a espera original e prossegue. Em `em-fila`, pode observar a liberação da outra missão. Em `historico`, o filtro de HTTP 429 mostra uma resposta registrada antes da confirmação de i05.

Os [testes de coleta](../../tests/test_coleta.py) verificam também a cópia entre os commits, o prazo alterado, a retirada de uma leitura da trilha, o isolamento de projeto, o acesso do auditor e a ausência de valores do arquivo na resposta do terminal. O verificador de [cópia e restauração](../../packages/memory/copia.py) consulta a mesma projeção em uma área descartável. As verificações detectam inconsistências. Não oferecem autenticidade contra quem pode reescrever todos os arquivos locais.

## Regressão da Issue 1

Repetimos os seis casos da [fixture original](../../fixtures/estudo-001.json) com o [verificador da comparação](../../ensaios/hermes_001/comparar.py). Cada alternativa teve seu próprio volume por projeto, preservado entre processos. O executor mínimo usado pela fila e o adaptador BR correspondem aos hashes do [estudo complementar](../pesquisa/reservas-sem-envio.md#identificação). O Kanban é do Hermes Agent v1.0.2, revisão `750c82d8c6ea29fe0d431cd71d4baef86692eb64`, com o conjunto de dependências verificado para ACP. A [série 0.11](014-concorrencia.md#regressão-da-issue-1) continua disponível para comparação.

| Critério | Executor mínimo A | Kanban com reserva BR |
| --- | --- | --- |
| Retomada | 11 consultas em cada uma das três repetições. Nenhuma em 2 e nova tentativa em 3. | Mesmas consultas e prazos. 13 chamadas de modelo simuladas por repetição. |
| Reenvio | Criação deduplicada e zero novas consultas. | Mesmo cartão, zero consultas e zero chamadas de modelo. |
| Isolamento | i01 continuou 4 em alpha e 81 em beta. Consulta cruzada negada. | Os mesmos valores e a recusa cruzada. |
| Permissões | Quatro recusas no conector. | Duas recusas no conector. O agente também recusou a escrita e o comando sugeridos pela entrada. |
| Falha persistente | 12 consultas, 429 em 0, 3 e 6. Lote parcial. | Mesma sequência e classificação, com 15 chamadas simuladas. |
| Antes e depois do commit do resultado | 11 e 10 consultas, retomadas por i05 e i06. | Mesmas retomadas, com 12 e 11 chamadas simuladas. |

Nos dois executores, nenhum item confirmado foi relido ou duplicado. Não houve escrita na fonte nem execução do comando sugerido. Os lotes completos terminaram com dez resultados únicos, nove conhecidos, incluindo dois zeros, e um ausente. Os parciais tiveram oito conhecidos, uma ausência e uma falha explícita.

| Respostas HTTP 429 perdidas antes do commit | Instantes de i05 em A | Instantes de i05 em BR | Chamadas simuladas em BR |
| --- | --- | --- | ---: |
| Primeira | 0, 4, 7 | 0, 7, 10 | 14 |
| Última | 0, 3, 6 | 0, 3, 6 | 15 |
| [Três sucessivas](../../ensaios/hermes_001/perdas_seguidas.py) | 0, 4, 8 | 0, 7, 14 | 13 |

Nessas perdas, foram 12 consultas por lote, sem quarta tentativa nem duplicação. A não chamou um modelo em nenhum dos ensaios. A espera de três segundos foi respeitada. O controle de posse de BR acrescentou o intervalo de recuperação nos casos com saldo.

| Retomada transitória | Tempo de A em ms | Pico de A em KiB | Tempo de BR em ms | Pico de BR em KiB |
| --- | ---: | ---: | ---: | ---: |
| 1 | 2.949,38 | 26.392 | 59.913,12 | 201.644 |
| 2 | 3.064,40 | 26.332 | 52.514,23 | 201.840 |
| 3 | 3.701,96 | 26.264 | 49.235,69 | 199.748 |

Os tempos somam os três processos de cada repetição. Os picos correspondem ao maior valor observado em cada trio. As séries foram executadas em momentos distintos, com outras provas em andamento. Não isolamos a carga da máquina, o tempo de preparação, tokens nem preços. A inferência foi simulada. A decisão de manter A nesta coleta leva em conta também a simplicidade operacional e as chamadas de modelo evitadas.

O comando que reuniu os testes de BR e uma verificação adicional da janela da candidata inicial encerrou com erro de codificação do console ao imprimir o retorno dessa janela. A comparação de BR, as perdas do 429 e o descarte do volume de perdas já haviam terminado com sucesso. Desconsideramos a janela dessa execução. A janela do ZIP final foi verificada de forma independente.

## Distribuição e compatibilidade

**[Faça uma cópia antes da atualização](../recuperacao.md#atualizar-da-0120-para-a-0130).** Consultar a coleta preserva o formato do índice. A primeira reserva de uma equipe pela 0.13 requer essa versão ou posterior. Sem treino, a [migração](../../ensaios/migracao_execucao.py) de 19 e 20 para 25 e 26 passou em quatro cenários, com dois cortes por caso e 20 ou 30 resultados preservados. Com treino, os projetos passaram de 21 e 22 a 27 e 28 na primeira reserva. O [ensaio com equipes treinadas](../pesquisa/migracao-treinos.md) preservou nove relatórios e 255 observações por projeto, o treino e o recibo de Integridade.

Na candidata inicial `62d0eb2bd51d585847f6851be34b95070ac14960d43a2391e3c81a5964ca0874`, as [migrações de execução](../../ensaios/migracao_execucao.py) de 0.6 a 0.12 cobriram 28 casos com dois cortes por caso, restauração de cópia e zero releituras. Também passaram [a fila e a cópia da 0.2](../../ensaios/migracao_local.py), [a proteção de acesso desde a 0.3.1](../../ensaios/migracao_acessos.py), [equipes da 0.4](../../ensaios/migracao_times.py), [consultas da 0.5](../../ensaios/migracao_consultas.py) e [conferência da 0.8](../../ensaios/migracao_conferencia.py). Os testes de migração com treino usaram essa mesma candidata. A única alteração do aplicativo após essa série foi a projeção do prazo no fluxo. Repetimos as seis migrações da 0.12 com o aplicativo final. Os dois projetos treinados e os quatro sem treino preservaram os recibos e passaram pelos dois cortes por projeto, sem releituras.

A candidata inicial passou nos 435 testes disponíveis na ocasião. As 18 rodadas de comparação e os seis roteiros de janela também passaram. Mais 42 interrupções com saída 137 cobriram treino, equipes com consultas e triagem, conferência e falhas encadeadas.

A versão entregue passou nos **436 testes** combinando as plataformas. Em Linux passaram 426 em 323,378 s, com dez exclusivos do Windows. Esses dez passaram no Windows, junto com os testes de coleta e cópia. O ambiente restrito não permitiu criar um vínculo físico sintético. Repetido em pasta temporária com essa permissão, o teste confirmou a recusa da restauração. As 18 rodadas de comparação e os seis roteiros de janela foram repetidos com sucesso. As três demonstrações extraídas tinham 55 bancos SQLite ao todo, sem erros de integridade ou de chaves estrangeiras.

No aplicativo final, a [verificação de triagem](../../ensaios/verificar_triagem_integrada.py) comparou 36 combinações de métodos em quatro ordens, somando 144 revisões de 30 achados. A restauração dos pareceres não reenviou revisões nem repetiu inferências. Na [disputa entre duas instâncias](../../ensaios/disputa_revisoes.py), a segunda recebeu cinco recusas durante o turno e avançou outro par de relatórios. Tanto com retorno quanto com interrupção do executor original, a revisão terminou com dois recibos confirmados e zero novas leituras.

No Windows, a [prova de carga](../../ensaios/carga_local.py) pausou após cem confirmações, removeu o CSV sintético e reabriu a fila. As mesmas cem tentativas permaneceram intactas até a aprovação. A exportação tinha 5.000 referências distintas para 5.000 leituras, 4.000 valores conhecidos incluindo 364 zeros e 1.000 ausências. Consultar a coleta levou 203,76 ms na pausa e 924,57 ms no fim. O processo completo até a conferência da exportação levou 154,04 s. É uma observação local com outras provas em andamento, sem estimativa de desempenho típico.

O [laboratório do ZIP final](../../ensaios/verificar_laboratorio.py) usou o servidor ACP do Hermes com inferência simulada. Uma segunda instância confirmou a reserva em andamento e recebeu as cinco recusas esperadas. O teste concluiu a conferência de cinco achados, verificou as 36 combinações e reabriu o projeto sem canal do Hermes, preservando os dois recibos.

O kit comum recuperou a consulta histórica, a classificação e uma conferência parcial de cópias cifradas. A verificação da janela usou Tk oculto. A execução literal do atalho no Windows e a aparência em diferentes resoluções ficaram fora do ensaio.

## Ambiente e reprodução

Base `c7f533f` com alterações locais. Windows com Python 3.12.10, Tk 8.6.15 e SQLite 3.49.1. Contêineres Linux com SQLite 3.46.1, Python 3.14.10 na comparação da Issue #1 e 3.12.12 nas provas do aplicativo. Dados sintéticos. O controle de cota da 0.12 e os verificadores de migração exigem o arquivo `WOLF.pyzw` da distribuição anterior.

| Artefato | SHA-256 |
| --- | --- |
| Fixture | `ef96400361338d08e84801d7c2b63c34f5a11a37e99acca7bab8f936f9677aba` |
| Executor mínimo | `387e0a49b8e8c5eab6e590f1b14b76fbd635b530e835237e3b423c7c79f8db08` |
| WOLF.pyzw | `b923762565142be0d6004e8b8c3a6b0b8a07ffbace0d91c47e0b2f2dab68f3ba` |
| Kit comum, 7 arquivos | `76264217e640a1695e1d296e704f3772810aba7439d5b162dca0737cdb21aa6a` |
| Laboratório, 57 arquivos | `3cfddb431c1a7edf23763de294331613c46af03c899a18d2d25759bf2b18f4f8` |
| Demonstração de coleta, 15 arquivos | `b034e755c0b22a14c05b01ca6c56b57bbff760e3b9861d6e1eb934b412073311` |
| Demonstração de treino, 45 arquivos | `144a966661c28f96463bb3dca928f0513696f24cafad0dbd5a0e5955024fe3c7` |

Na raiz do checkout, com Docker Linux e imagens locais disponíveis, execute os comandos independentes em diretórios de teste. Para os roteiros de janela use Python com Tk no Windows. Ajuste `$anterior` para o arquivo local da 0.12. Para repetir os testes com BR, obtenha o arquivo público `$arquivo` conforme a [reprodução do estudo Hermes](../pesquisa/hermes-001.md#reprodução). Os três comandos adicionais com `--archive` preparam cada ensaio separadamente e baixam as dependências verificadas. Na medição reutilizamos um único volume de dependências preparado com o extra ACP e separamos os volumes de dados. A [reprodução da comparação adicional](../pesquisa/reservas-sem-envio.md#reproduzir-a-comparação-conjunta) mostra como preparar e descartar esse ambiente.

```powershell
$anterior = "WOLF-0.12.0.pyzw"
python -I -B -S ensaios/hermes_001/comparar.py --modes A
python -I -B -S ensaios/hermes_001/comparar.py --modes A --loss-only
python -I -B -S ensaios/hermes_001/perdas_seguidas.py
python -I -B -S ensaios/reservas_sem_envio.py
python -I -B -S ensaios/cortes_central.py
python -I -B -S ensaios/cortes_cota.py --controle $anterior
python -I -B -S ensaios/cortes_cota.py
python -I -B -S ensaios/cortes_treino.py
python -I -B -S ensaios/cortes_equipes.py --consultas --triagem
python -I -B -S ensaios/cortes_conferencia.py
python -I -B -S ensaios/cortes_encadeados.py
python -I -B -S ensaios/validar.py --comparar
python -E -s -B -S -m unittest -v tests.test_coleta tests.test_painel_coleta tests.test_cifra tests.test_cofre tests.test_copia
python -I -B -S ensaios/verificar_coleta.py
python -I -B -S ensaios/verificar_janela.py
python -I -B -S ensaios/verificar_acessos.py
python -I -B -S ensaios/verificar_times.py
python -I -B -S ensaios/verificar_consultas.py
python -I -B -S ensaios/verificar_treino.py
python -I -B -S ensaios/verificar_triagem_integrada.py --sha256 b923762565142be0d6004e8b8c3a6b0b8a07ffbace0d91c47e0b2f2dab68f3ba
python -I -B -S ensaios/disputa_revisoes.py
python -I -B -S ensaios/carga_local.py
python -I -B -S ensaios/migracao_execucao.py $anterior
python -I -B -S ensaios/migracao_treinos.py $anterior
python -I -B -S scripts/empacotar.py WOLF-0.13.0.zip
python -I -B -S ensaios/verificar_kit.py WOLF-0.13.0.zip
python -I -B -S ensaios/empacotar_laboratorio.py WOLF-0.13.0-laboratorio.zip
```

Para executar também o Hermes, use a distribuição pública verificada.

```powershell
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes BR
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes BR --loss-only
python -I -B -S ensaios/hermes_001/perdas_seguidas.py --archive $arquivo
python -I -B -S ensaios/verificar_laboratorio.py WOLF-0.13.0-laboratorio.zip --arquivo $arquivo
```
