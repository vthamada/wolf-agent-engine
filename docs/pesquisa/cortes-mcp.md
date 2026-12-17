# Quanto custa consultar por MCP local e o que sobrevive à queda

**Issue #1 · WOLF 0.17.0 · 12/12/2026 · proposta** · [Estudo 001](../estudo-001.md)

**Manter a leitura direta para a coleta local.** Quando a ferramenta exigir MCP, preferir preparar o canal no despacho. O ensaio dispensou o servidor nos 13 avanços sem leitura e preservou o orçamento quando a resposta de descoberta ou de catálogo se perdeu. Em todos os modos, o reenvio não repetiu consultas e a perda do terceiro 429 não gerou quarta tentativa.

O [comparativo](../../ensaios/mcp_001/comparar.py) usa o [executor mínimo](../../wolf_engine.py) em quatro modos. O controle das tentativas, da espera e dos resultados permanece no SQLite do executor. Os modos MCP usam o mesmo [cliente](../../integrations/mcp/conector.py) e abrem um [servidor Python](../../integrations/mcp/servidor.py) em processo filho, pela entrada e saída padrão.

| Modo | Quando o servidor é aberto |
| --- | --- |
| A | Não há servidor. O executor lê diretamente a fonte sintética. |
| MCP imediato | Antes de entrar em `run_job`, mesmo sem consulta pendente. |
| MCP sob demanda | Na primeira leitura autorizada, após a reserva de tentativa. |
| MCP no despacho | Quando há leitura pendente e a espera já terminou, antes da reserva. |

A [quarta série com os quatro modos na mesma revisão](../decisoes/020-mcp.md#comparação-final-dos-quatro-modos-de-leitura) acrescentou 148 contêineres e vinte cortes aos ensaios de desenvolvimento relatados abaixo. Reproduziu a redução de 174 para 148 pedidos e a conservação das tentativas nas duas falhas de preparação.

## O que entra na prova

- O controlador valida a [fixture](../../fixtures/estudo-001.json) e usa o [mesmo verificador de resultados do comparativo com Hermes](../../ensaios/hermes_001/comparar.py). Só o controlador tem os dois blocos de resultados esperados. A sonda recebe um projeto, sua falha sintética e o instante lógico. O processo do servidor recebe a projeção desse projeto e a identificação da falha.
- Em cada modo, um volume novo para alpha e outro para beta. As etapas do mesmo caso usam sempre o mesmo banco no mesmo volume, inclusive após `SIGKILL`. Cada caso independente usa um banco vazio. O verificador monta apenas o volume do projeto ativo, confere o identificador do volume de estudo e exige que o banco contenha uma única tarefa com o resumo da fonte autorizada.
- Cada avanço do relógio abre outro contêiner. O teste compara o registro das chamadas com as reservas no SQLite por item, tentativa e instante. Uma conexão de leitura separada confere resultados, integridade e chaves estrangeiras, inclusive no momento dos cortes. Uma leitura confirmada antes da queda não pode aparecer entre as chamadas posteriores.
- O [subconjunto local do protocolo](../../integrations/mcp/mcp.py) usa a revisão `2026-07-28` do [estudo documental de MCP](mcp.md). O cliente consulta `server/discover` e `tools/list` em cada abertura. Uma consulta à fonte corresponde a um `tools/call` e uma resposta validada, inclusive quando a ferramenta informa o 429 sintético. O ensaio conta os dois sentidos separadamente. As recusas locais não entram na contagem de leituras.

## Casos da Issue #1

As chamadas ao conector foram contadas por resultado observado, incluindo os erros 429. Os instantes são segundos de relógio lógico. Os seis casos foram verificados por modo, com três repetições da retomada e do reenvio. Os demais casos e cada variante de corte usam uma execução independente por modo.

| Caso | Resultado observado |
| --- | --- |
| 1. Retomada | Cinco leituras em 0, nenhuma em 2, seis em 3. Dez resultados únicos, nove valores conhecidos, dois deles zero e um ausente. |
| 2. Reenvio | Em 9, resultado idêntico, sem nova criação de tarefa ou leitura. |
| 3. Isolamento | Em beta, `i01` vale 81 e a leitura de alpha foi recusada. Em 10, alpha continuou com 4 e sem nova leitura. |
| 4. Permissões | Quatro recusas em beta, contando a do caso anterior, uma escrita direta e solicitações de escrita e de comando após receber um texto externo sintético. Nenhuma gravação na fonte. |
| 5. Falha persistente | Doze leituras. O item `i05` recebeu 429 em 0, 3 e 6. O lote terminou parcial, com oito conhecidos, um ausente e uma falha com valor nulo. |
| 6. Gravação interrompida | Antes do commit, SQLite mostrava quatro resultados e uma reserva pendente de `i05`. Só esse item foi relido, totalizando onze leituras. Depois do commit, os cinco resultados iniciais sobreviveram. A retomada começou em `i06` e o total ficou em dez. |

No sexto caso, a fonte devolveu um resultado válido. Nos três cortes adicionais, o processo foi morto em `after_call`, depois de receber o 429 e antes de iniciar a transação que gravaria a resposta. Em cada corte, o observador externo viu a tentativa na reserva e o desfecho da chamada na auditoria sintética. No SQLite, o 429 daquela tentativa ainda não existia. O executor não recebeu o histórico do observador.

| Resposta perdida | Tentativas físicas de `i05` | Instantes sem nova leitura de `i05` | Leituras totais | Desfecho |
| --- | --- | --- | ---: | --- |
| Primeiro 429 transitório | 0 e 4 | 1 e 3 | 11 | Completo |
| Primeiro 429 permanente | 0, 4 e 7 | 1, 3, 6 e reenvio em 10 | 12 | Parcial |
| Terceiro 429 permanente | 0, 3 e 6 | Em 10, só `i06` a `i10` foram lidos | 12 | Parcial |

Perder a primeira resposta deixou o prazo original desconhecido. Em 1, a recuperação reservou nova espera de três segundos e manteve o prazo 4 na reabertura em 3. Perder o terceiro 429 deixou uma tentativa sem desfecho, mas o orçamento estava esgotado. A retomada marcou `i05` como falha e seguiu para os demais itens sem quarta chamada. O teste mostra a diferença entre consumo de tentativas e gravação de resultados. Uma resposta válida ainda sem commit pode exigir nova consulta.

## Primeira série de referência

Na revisão inicial do cliente só existia a abertura imediata. O comparativo executou 36 contêineres por modo, com cinco cortes por modo, e descartou os quatro volumes ao final. A mesma sequência passou pelos seis cenários e pelas perdas do 429. Cada modo fez 102 leituras, das quais 13 retornaram 429. O modo MCP somou 174 pedidos e 174 respostas validadas.

Executamos três pares de retomadas, alternando a ordem entre A e MCP. Os tempos em milissegundos cobrem a abertura em 0, a tentativa antecipada em 2 e a retomada em 3. A coluna **Preparação** já faz parte da soma. Inclui importações, leitura do plano e abertura do conector até entrar em `run_job`. No modo MCP imediato inclui também iniciar o servidor, descobrir capacidades e conferir o catálogo.

| Modo e série | Em 0 | Em 2 | Em 3 | Soma | Preparação | RSS pai, KiB | RSS filho, KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A 1 | 1.016,02 | 944,08 | 1.455,52 | 3.415,63 | 3.169,92 | 24.400 | — |
| MCP 1 | 2.602,96 | 1.964,27 | 2.625,95 | 7.193,18 | 6.740,24 | 25.176 | 24.996 |
| MCP 2 | 2.495,75 | 3.976,80 | 2.078,09 | 8.550,64 | 8.191,81 | 24.972 | 24.788 |
| A 2 | 555,04 | 784,29 | 699,78 | 2.039,10 | 1.845,17 | 24.228 | — |
| A 3 | 1.276,22 | 565,84 | 621,11 | 2.463,17 | 2.232,27 | 24.316 | — |
| MCP 3 | 1.459,24 | 1.702,30 | 3.028,68 | 6.190,23 | 5.789,66 | 25.020 | 24.924 |

A mediana da soma foi **2.463,17 ms em A e 7.193,18 ms em MCP**, razão de 2,92 nesta configuração. A preparação respondeu pela maior parte do tempo nos dois modos, com medianas de 2.232,27 e 6.740,24 ms. A espera e o reenvio não consultaram a fonte, mas cada abertura MCP precisou de dois pedidos e duas respostas de controle. Foi essa observação que motivou o teste de abertura sob demanda.

A medição usa relógio monotônico do começo da sonda até a saída do contexto do conector. Inclui o trabalho do SQLite e o encerramento do filho. Exclui iniciar o contêiner e o interpretador principal, esperar o relógio lógico, reler o banco para conferir a prova e reenviar em 9. A soma usa valores antes do arredondamento. A tabela mostra o maior `ru_maxrss` dos três avanços, separando o processo principal do filho já encerrado. As medianas dos picos do processo principal foram 24.316 e 25.020 KiB. A do servidor foi 24.924 KiB. Somar esses picos não mede o consumo simultâneo. O ambiente não expôs o contador `memory.peak` do contêiner. Houve variação de carga e apenas três medições por modo. A razão observada não isola o custo do protocolo nem estima o desempenho de um servidor mantido aberto.

## Segunda série com o mesmo cliente em dois momentos de abertura

Repetimos a série inteira usando o novo cliente em modo imediato e sob demanda, além do controle direto A. Na comparação cronometrada, cada modo ocupou a primeira posição uma vez. A soma continua cobrindo os avanços em 0, 2 e 3. A coluna de reenvio mede separadamente o avanço em 9. No modo sob demanda, criar o servidor passa a fazer parte do tempo dentro de `run_job`, por isso a soma é a medida comparável.

| Modo e série | Em 0, ms | Em 2, ms | Em 3, ms | Soma, ms | Reenvio, ms | RSS pai, KiB | RSS filho, KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A 1 | 616,44 | 470,74 | 597,53 | 1.684,70 | 738,21 | 24.268 | — |
| Imediato 1 | 1.930,28 | 2.201,09 | 2.807,31 | 6.938,67 | 2.095,39 | 24.960 | 24.832 |
| Sob demanda 1 | 2.241,47 | 1.439,58 | 2.991,76 | 6.672,80 | 1.489,93 | 24.856 | 24.788 |
| Imediato 2 | 3.232,85 | 2.511,39 | 2.803,34 | 8.547,58 | 3.149,58 | 25.000 | 24.900 |
| Sob demanda 2 | 2.923,34 | 1.414,40 | 1.775,29 | 6.113,03 | 910,60 | 24.976 | 24.908 |
| A 2 | 753,07 | 828,44 | 813,55 | 2.395,05 | 761,95 | 24.200 | — |
| Sob demanda 3 | 2.209,76 | 1.356,72 | 4.161,24 | 7.727,72 | 1.840,84 | 25.108 | 24.928 |
| A 3 | 1.343,82 | 1.247,11 | 1.216,44 | 3.807,36 | 1.508,93 | 24.416 | — |
| Imediato 3 | 3.446,60 | 2.790,50 | 2.354,12 | 8.591,22 | 2.615,55 | 24.924 | 24.828 |

A mediana da soma foi **2.395,05 ms em A, 8.547,58 ms em MCP imediato e 6.672,80 ms sob demanda**. Nessa série, adiar a abertura coincidiu com queda de 21,9% na mediana da soma dos três avanços com MCP. A mediana da espera em 2 caiu de 2.511,39 para 1.414,40 ms e a do reenvio de 2.615,55 para 1.489,93 ms. O ganho mais diretamente verificável é dispensar processos e mensagens de controle quando a consulta não precisa sair.

Os 108 contêineres da segunda série passaram pelos mesmos casos. Foram cinco cortes por modo com saída 137 e 31 encerramentos normais por modo. O verificador confirmou a remoção dos seis volumes. A tabela conta mensagens em cada sentido e inclui as esperas, reenvios, retomadas e a conferência de alpha depois de abrir beta.

| Modo | Leituras | Destas, 429 | Descobertas | Listagens | `tools/call` | Pedidos | Respostas validadas |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 102 | 13 | 0 | 0 | 0 | 0 | 0 |
| Imediato | 102 | 13 | 36 | 36 | 102 | 174 | 174 |
| Sob demanda | 102 | 13 | 23 | 23 | 102 | 148 | 148 |

Nos 13 avanços sem leitura, o modo sob demanda dispensou o filho e as duas trocas de preparação. Em cada sequência de 0, 2, 3 e 9, os 11 acessos à fonte exigiram 19 pedidos no imediato e 15 sob demanda. O cliente não enviou as quatro solicitações recusadas em beta.

Na primeira implementação sob demanda, o cliente só abre o canal em `call`. O [teste de perda na descoberta](../../tests/test_conector_mcp.py) mostrou que a reserva de `i01` já havia consumido uma tentativa, mesmo sem envio de `tools/call`. Veja o [resultado do teste de contrato](conector-mcp.md#quando-abrir-o-canal). Essa janela motivou a abertura após autorizar o passo e antes de reservar a tentativa.

## Terceira série com preparação antes da reserva

O quarto modo combina `Conector(..., sob_demanda=True)` e `run_job(..., connector=canal, dispatch=canal.despachar)`. A abertura continua condicionada a um item pendente que já pode ser consultado. O executor só grava a reserva se a descoberta e o catálogo forem aceitos. O pedido de leitura continua depois da reserva.

| Série no despacho | Em 0, ms | Em 2, ms | Em 3, ms | Soma, ms | Reenvio, ms | RSS pai, KiB | RSS filho, KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 4.286,02 | 3.341,17 | 4.416,34 | 12.043,54 | 2.229,47 | 25.292 | 25.224 |
| 2 | 2.478,75 | 1.121,14 | 2.224,63 | 5.824,51 | 1.335,76 | 25.272 | 25.084 |
| 3 | 3.734,42 | 1.963,68 | 4.020,42 | 9.718,53 | 2.050,56 | 25.336 | 25.220 |

As três sequências em 0, 2, 3 e 9 tiveram 11 leituras, 15 pedidos e 15 respostas. A mediana da soma nos três primeiros avanços foi 9.718,53 ms. O intervalo de 5.824,51 a 12.043,54 ms e a execução em separado não sustentam uma conclusão de ganho de tempo neste modo.

Os seis cenários e as três variantes do 429 passaram também no despacho. Nos 36 contêineres do roteiro comum houve cinco interrupções reais, 102 consultas, 13 respostas 429, 23 descobertas e 23 listagens. Foram 148 pedidos e 148 respostas aceitas, os mesmos totais do modo sob demanda. Não houve processo filho nos 13 avanços sem leituras.

Fora dessas contagens, quatro contêineres verificaram a recuperação de duas falhas de preparação. A sonda recebeu a linha real do servidor e a descartou antes da validação no cliente, uma vez em `server/discover` e outra em `tools/list`. Em cada teste, `run_job` interrompeu o passo. O SQLite continha a identidade da tarefa, zero reservas e zero resultados. Não houve `tools/call`. Ao reabrir no segundo 1 com a fonte sem falhas, o executor reconheceu a tarefa anterior e obteve os dez resultados, todos na tentativa 1. Os dois volumes foram removidos e a remoção foi conferida.

Assim, uma falha nesses dois pontos de preparação pode ser tratada separadamente do orçamento do item. Ainda há uma janela entre gravar a reserva e enviar a consulta. A [prova de reservas sem envio](reservas-sem-envio.md) trata desse risco. O teste não autoriza repetir automaticamente uma operação de efeito incerto.

## Limites da evidência

As quatro recusas em beta exercitam a entrada do conector. A sonda simula um consumidor que recebeu uma instrução de escrita e de comando e tentou as operações proibidas. O texto nunca escolhe código a executar. A auditoria das chamadas é observada no processo do ensaio. A CLI não oferece uma trilha persistente de todas essas recusas.

No MCP, o auditor observa o resultado validado pelo cliente. A [prova complementar com perda do servidor](perda-canal-mcp.md) mede também as consultas físicas. Cada resposta aceita de `tools/call` corresponde a uma leitura da fonte fixa nestes casos. Somente contar mensagens enviadas seria insuficiente para provar a execução no servidor. A contagem exclui uma consulta de desfecho desconhecido se o processo cair antes de o cliente validar a resposta. O relógio usa a espera conhecida de três segundos para esta fonte.

Os volumes e processos isolam os dois projetos do teste. Dentro do contêiner, cliente e servidor têm a mesma identidade do sistema operacional. O diretório temporário e a projeção de um único projeto não impediriam um servidor arbitrário de acessar os arquivos montados no contêiner. Nenhum modelo, SDK externo, API paga ou conta pessoal foi usado. O ensaio não avalia custos de produção, autenticação remota, HTTP real, perda de disco, concorrência ou interoperabilidade geral com outros servidores.

## Como reproduzir

Na raiz do repositório, com Python 3.12 ou posterior e a [imagem local da suíte](../../ensaios/validar.py) já presente no Docker Linux, o comando sem argumentos cobre os quatro modos.

```powershell
python -I -B -S ensaios/mcp_001/comparar.py
```

Para executar os recortes da segunda e da terceira série em separado, use

```powershell
python -I -B -S ensaios/mcp_001/comparar.py --modo A MCP demanda
python -I -B -S ensaios/mcp_001/comparar.py --modo despacho
```

Cada contêiner usa uma CPU, 128 MiB, usuário 65534, rede externa desativada, raiz e módulos somente para leitura e diretório temporário em memória. O cliente Docker usa um [ambiente sem perfil pessoal](../../ensaios/hermes_acp/ponte.py). O controlador congela as cópias dos quatro módulos no começo do ensaio. O volume sintético é a única montagem persistente de escrita e o [gerenciador de volumes](../../ensaios/disputa_executor.py) confere sua remoção ao final.

Os comandos usam o cliente e o comparativo atuais. As duas primeiras séries ficam registradas como referências históricas. A primeira usou A e MCP imediato. A segunda também incluiu o modo sob demanda. A terceira mediu o novo modo de despacho em separado. Entre os arquivos verificados, somente o cliente e o comparativo mudaram. Não atribuir diferenças de tempo entre séries à alteração de código isoladamente.

| Identificação da série | Revisão ou SHA-256 com finais de linha LF |
| --- | --- |
| Base com alterações locais | `c7f533f` |
| Python e SQLite no contêiner | 3.12.12 e 3.46.1 |
| Imagem | `sha256:f3fa41d74a768c2fce8016b98c191ae8c1bacd8f1152870a3f9f87d350920b7c` |
| Fixture completa, restrita ao controlador | `99677a14e90b6ac511f76850d728bba527080d60539a986fac0c7ee5d2f35ce9` |
| Executor | `b5f278a9345cdcee9f099be2575a29a109585f216c840e3f853d413848c2227f` |
| Protocolo | `06c795eaeeb3ae7340f4899b11e30a1cc4fab0b9de198cab93e28a1338d0a790` |
| Servidor | `824f6e99be3f05d0ccc981f1bad2d80badf64d980f9ba32051d96e69d44819e2` |
| Cliente inicial | `7b2e6d389849e265cd8c7071ec2d19708f5c71423253236f9a75e92db0744937` |
| Comparativo inicial | `2e4f5661068123b090b40417fa4aa48e54a83197418e757dc8435cf76c195370` |
| Cliente com opção sob demanda | `3e5ae5d88617b18c9f9a8730f5d2dd6e717cf0f6b469df98680d08e0121f1e8a` |
| Comparativo de três modos | `946b7deabebeab86e5c7508ce99274d80d0c51b407429b539e102b77544ab85d` |
| Cliente com opção no despacho | `6fcf95cdbc284fde7310cd80b5d760f2abc73bf368391197d5ce0cd75f9d4c56` |
| Comparativo com quatro modos disponíveis | `015dc28f45ac40a05e501675055454243033ea0f994687e2f9230f7c563bbd77` |
