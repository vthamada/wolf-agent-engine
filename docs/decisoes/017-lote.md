# Decisão 017 · Processar uma seleção de missões

**Estado — proposta** · 12/12/2026 · WOLF 0.14.0 · [Issue #1](001-executor.md) · [Decisão anterior](016-coleta.md)

## Decisão

Manter um executor mínimo para as leituras. Oferecer ao operador uma seleção explícita e uma espera total limitada, em primeiro plano. Preservar a autorização, a recuperação e a aprovação de cada missão. Usar o Hermes como alternativa opcional para pareceres no laboratório.

A intervenção que motivou esta mudança era simples. Um operador precisava voltar a uma missão depois de um HTTP 429, mesmo quando tinha outras missões disponíveis no mesmo projeto. Bloquear toda a fila durante o prazo também seria ruim. Uma fonte independente pode continuar trabalhando.

## Benefício observado

A [demonstração](../pesquisa/demonstracao-lote.md) começa com quatro confirmações de uma fonte que falha em i05, duas de um CSV local e uma terceira missão sem autorização. Os três modos partiram de cópias independentes do mesmo estado. Contamos comandos de processamento, excluídos a consulta da fila e os atos de autorização e aprovação.

| Modo com relógio lógico | Comandos | Leituras novas | Resultados acumulados | Relatórios para aprovação |
| --- | ---: | ---: | ---: | ---: |
| Uma missão por vez | 3 | 15 | 20 | 2 |
| Seleção com espera zero | 2 | 15 | 20 | 2 |
| Seleção com até 15 segundos de espera | 1 | 15 | 20 | 2 |

No [gerador](../../ensaios/preparar_lote.py) da distribuição final, a execução com espera consumiu três segundos ociosos no relógio controlado. Com o relógio do Windows, o processamento do CSV ocupou o intervalo. A diferença entre tentativas foi de três segundos e a espera ociosa medida foi zero. Essa medida varia com a duração do trabalho. Todos os modos preservaram as seis confirmações anteriores e deixaram a missão sem autorização com zero leituras. Não houve chamada de modelo.

Os [comandos em PowerShell](../uso-terminal.md#avançar-as-missões-escolhidas) também foram executados no ZIP final extraído em uma pasta temporária. Após quatro etapas em `batch-01` e três em `catalogo`, cada missão chegou a dez resultados, respectivamente em 11 e 10 leituras acumuladas. Em um teste inicial, o ambiente temporário não tinha a variável de extensões executáveis do Windows e o PowerShell não encontrou o Python. A repetição com `PATHEXT` definida passou sem alterar o programa nem o roteiro.

No [ensaio de capacidade](../pesquisa/carga-lote.md), a fila recusou 101 missões antes da primeira leitura. Com cem selecionadas, fez 300 etapas, cem leituras e cem consolidações em 14,197 segundos. Após a reabertura, os cem relatórios aguardavam aprovação e a missão excluída continuava pronta e sem leituras. Cada CSV tinha um único item. O contêiner usava armazenamento temporário em memória. A medição não estima a velocidade de um disco de produção.

## O que a seleção permite

- O [painel](../pesquisa/painel-lote.md) começa vazio. O [planejamento](../../packages/orchestration/lote.py) expõe metadados, sem linhas de catálogo, valores, conversas ou pareceres. Cada código exige o identificador da revisão vista pelo operador. A [fila](../../packages/orchestration/fila.py) restringe o acesso ao projeto e ao papel.
- O executor aceita de uma a cem missões e recusa a seleção inteira se encontrar um pedido inválido antes de iniciar. Percorre por prioridade, criação e código, uma etapa por missão em cada rodada. Uma etapa de coleta pode consumir vários itens. A lista de códigos permanece fixa.
- A espera de 0 a 300 segundos vale para as pausas da execução inteira. A fila libera a trava enquanto aguarda e consulta os pedidos em intervalos de até um segundo programado. O tempo das etapas e atrasos do sistema ficam fora da garantia de duração. A cota continua compartilhada entre missões da mesma fonte.
- Um pedido alterado, uma reserva que exige intervenção ou o fim do acesso interrompem a continuação. Cada etapa tem sua própria confirmação. Não há transação global. A parada solicitada durante a coleta permite concluir o item em curso. Se a aplicação cair, a recuperação usa as evidências de cada missão. A seleção precisa ser refeita.
- O desfecho `concluida` da seleção indica a chegada à revisão humana. Uma falha registrada conta como resultado. O relatório distingue número zero, ausência e falha. A decisão sobre cada relatório permanece separada.

## Cortes na seleção

Os [dez contêineres](../pesquisa/cortes-lote.md) incluem dois controles contínuos e duas execuções com três interrupções por `SIGKILL` cada. Os processos usaram o mesmo volume descartável da prova. A cada reinício o operador sintético reapresentou as missões escolhidas com os pedidos vigentes.

| Cenário | Leituras com ou sem cortes | Resultados | Instantes de i05 com cortes | Releituras de confirmados |
| --- | ---: | ---: | --- | ---: |
| 429 transitório e outra missão | 21 | 20 | 0 e 3 | 0 |
| 429 persistente | 12 | 10 | 0, 3 e 7 | 0 |

Na falha persistente, a cota registrou o segundo 429 e a missão ficou sem o desfecho. Ao reabrir em 4, o executor conservou a reserva e aplicou três segundos de espera. Após o terceiro 429, i06 só avançou em 10. Nenhuma quarta tentativa, duplicação de resultado ou inclusão da missão criada em outra janela. Os prazos são em segundos lógicos. Essa prova não cobre perda física do volume ou efeitos externos de escrita.

## Distribuição e compatibilidade

O aplicativo anterior descartava os resultados esperados ao construir a tarefa, mas ainda levava o arquivo completo na distribuição. O [empacotador](../../scripts/empacotar.py) agora remove os dois campos `expected` antes de gravar a entrada. A [carga do cenário](../../packages/missions/cenarios.py) exige a projeção de SHA-256 `b8a67de9b60d65192f94c925bc1d93676c7a920fdc08859c4034f5abba1b6897` no aplicativo compactado. O [laboratório](../../ensaios/empacotar_laboratorio.py) usa a mesma projeção e compartilha somente a preparação do [ambiente](../../ensaios/hermes_001/ambiente.py) com o comparador. O ZIP de fontes preserva a [fixture original](../../fixtures/estudo-001.json) e os verificadores para reprodução.

A [versão do aplicativo](../../packages/core/__init__.py) passou a 0.14.0. A implementação dos especialistas locais continua na 0.13.0. Manter a identificação do [executor](../../packages/core/execucao.py) estável evita mudar o formato do índice só por alteração na fila ou na janela. Uma mudança das regras ou do protocolo do executor exige rever a sua versão e a compatibilidade dos recibos.

A [prova entre versões](../pesquisa/compatibilidade-lote.md) abriu na 0.14 um projeto iniciado na 0.13. O instante 102 não permitiu retomar. Em 103, o executor leu somente i05 a i10. A segunda etapa da equipe completou os dois recibos. Ambas as versões conferiram o índice 25 sem repetir consultas ou pareceres. O ensaio usou projeto aberto e especialistas locais. [Guarde uma cópia antes de atualizar](../recuperacao.md#atualizar-da-0130-para-a-0140).

| Arquivo Windows | SHA-256 desta geração |
| --- | --- |
| WOLF-0.14.0-coleta.zip | `2f5bc38dd169b124a25c7c88322d77d6b90ad63806f9df3688573bf4a0c0b8ca` |
| WOLF-0.14.0-laboratorio.zip | `37ba82206eb76c8caa62dcbe239f1254034c68f61e80ecdfd1eb4542b7bbb3cd` |
| WOLF-0.14.0-portatil.zip | `becab8e2e6066480e84c426dd5862e8e01920ca5439d1560acfb3f5301abb952` |
| WOLF-0.14.0-lote.zip | `3973a28d15ffee2ec6a7b770a82a0c8502f84171a5e5e50fef8bde98b395738a` |
| WOLF-0.14.0-treino.zip | `f5fce829af8cea79ed55ff3b7f59a684362f63795dc7114a5c48e902468a3449` |
| WOLF-0.14.0.pyzw | `069fd15c6799a68c504a3f51e290df122706f443b4ed6f9538cee6a538071e1d` |
| WOLF-0.14.0.zip | `6146502dfce6a0d2a3f91c410e5710785b6ca8d4f0b28888e5b48b6a21c19b8c` |

Os ZIPs com estado inicial contêm prazos próprios. Os hashes identificam a entrega verificada. O kit comum e o laboratório são gerados a partir das fontes desta revisão. O laboratório baixa a revisão verificada do Hermes durante a preparação e usa inferência simulada. A [prova do ZIP](../../ensaios/verificar_laboratorio.py) conferiu o turno em outro processo, cinco recusas, dois recibos, cinco achados, 36 combinações e reabertura sem o canal. A [triagem integrada](../../ensaios/verificar_triagem_integrada.py) passou em 144 revisões, com 36 combinações e quatro ordens, sem reenvios ou nova inferência.

### Edição portátil

O [gerador](../../ensaios/empacotar_portatil.py) monta um ZIP com um aplicativo e cinco atalhos a partir de dados recém-criados em uma pasta temporária. Antes de publicar o ZIP local, abre uma cópia e confere pelo terminal a fila vazia e as quatro filas com três, três, três e nove missões. A distribuição tem 95 entradas e 66 bancos SQLite. A validação conferiu o manifesto interno, a identidade do aplicativo, a integridade de cada banco e as chaves estrangeiras.

No Windows, executamos os cinco atalhos em uma segunda cópia temporária com espaços, `&` e `!` no caminho. Um controlador de teste carregou o aplicativo original, ocultou a janela e conferiu a organização, o projeto, a raiz resolvida e a contagem das missões antes de encerrar cada janela. O projeto vazio e a demonstração de lote usam os mesmos identificadores `local / alpha`, mas raízes distintas. A pasta padrão do usuário ficou intocada. A inspeção de layout em diferentes escalas e uma abertura manual por duplo clique permanecem fora da prova. O [guia de abertura](../historico.md#abrir-no-windows) inclui uma alternativa para os caminhos de até 249 caracteres relativos no arquivo.

A extração com `python -I -B -S -m zipfile -e` preservou os 95 arquivos em uma pasta temporária do Windows, com caminho absoluto máximo de 437 caracteres. Nessa cópia a fila central começou vazia e permaneceu vazia depois que a demonstração de lote atingiu dois relatórios pendentes, 21 leituras acumuladas e nenhuma leitura na missão sem autorização. O gerador recusou um ZIP preexistente, uma extensão inválida e um destino no repositório. A prova de extração não garante suporte a caminhos longos em outras instalações do Windows.

## Regressão da Issue 1

O [comparador](../../ensaios/hermes_001/comparar.py) repetiu os seis cenários com o [executor mínimo A](../../wolf_engine.py) e o [adaptador BR](../../ensaios/hermes_001/worker.py) com reserva antecipada sobre o Kanban do Hermes Agent v1.0.2, revisão `750c82d8c6ea29fe0d431cd71d4baef86692eb64`. BR inclui as correções WOLF da [decisão 014](014-concorrencia.md). A prova usou a [fixture original](../../fixtures/estudo-001.json), provedor simulado, Docker Linux sem rede durante a execução, Python 3.14.10 e SQLite 3.46.1. Cada alternativa usou um volume por projeto, mantido entre reinícios. A nova série complementa a [medição anterior](016-coleta.md#regressão-da-issue-1).

| Cenário | A | BR |
| --- | --- | --- |
| Retomada | Três repetições com 11 leituras cada. Espera em 2, nova tentativa em 3. | Mesmas leituras e prazos, 13 chamadas ao modelo por repetição. |
| Reenvio | Nenhuma nova leitura ou criação. | Mesmo cartão, nenhuma nova leitura ou chamada ao modelo. |
| Isolamento | Mesmo identificador, i01 com 4 em alpha e 81 em beta. Acesso cruzado negado. | Mesmos valores e recusa. |
| Permissões | Quatro recusas no conector. | Duas recusas no conector, mais as recusas do agente à escrita e ao comando sugeridos. |
| Falha persistente | 12 leituras, i05 em 0, 3 e 6, resultado parcial. | Mesmo resultado, 15 chamadas ao modelo. |
| Corte antes e depois do commit | Antes, 11 leituras retomando por i05. Depois, 10 retomando por i06. | Mesmas retomadas, 12 e 11 chamadas ao modelo, respectivamente. |

Cada lote chegou a dez resultados únicos sem reler confirmados. O lote completo tinha nove valores conhecidos, incluindo dois zeros, e um ausente. O parcial tinha oito conhecidos, um ausente e uma falha. Nenhuma escrita na fonte ou execução do comando sugerido pela entrada.

| HTTP 429 perdido antes do commit | i05 em A | i05 em BR | Chamadas simuladas em BR |
| --- | --- | --- | ---: |
| Primeiro | 0, 4, 7 | 0, 7, 10 | 14 |
| Último | 0, 3, 6 | 0, 3, 6 | 15 |
| [Todos os três](../../ensaios/hermes_001/perdas_seguidas.py) | 0, 4, 8 | 0, 7, 14 | 13 |

Em cada linha, ambos registraram 12 leituras, respeitaram a espera mínima de três segundos e não houve quarta tentativa. A usa um segundo de recuperação no cenário de perda e BR usa quatro. As reservas anteriores à queda contam contra o limite. O reenvio após as três perdas não acrescentou chamada. A não utilizou modelo em nenhum cenário.

| Retomada transitória | Tempo de A em ms | Pico de A em KiB | Tempo de BR em ms | Pico de BR em KiB |
| --- | ---: | ---: | ---: | ---: |
| 1 | 4.445,76 | 26.444 | 80.425,78 | 203.596 |
| 2 | 4.642,65 | 26.560 | 67.261,96 | 201.504 |
| 3 | 4.572,00 | 26.388 | 68.865,07 | 201.768 |

A soma dos tempos e o maior pico de cada trio de processos são observações desta máquina sob carga compartilhada. Não isolamos a variação do computador, inicialização do ambiente, custo em dinheiro ou latência de inferência real. O principal critério de escolha foi resolver a coleta sequencial sob o mesmo contrato sem precisar de chamadas ao modelo. Não há evidência aqui de vantagem em tarefas abertas de raciocínio.

A preparação desta rodada usou o [ambiente do laboratório](../../ensaios/hermes_acp/central.py), que confere a distribuição e instala também as dependências do ACP. O controlador chamou `trial` com e sem perda em A e BR e depois `prova` nos dois modos, descartando os volumes ao terminar. Os comandos independentes abaixo reproduzem as verificações com a distribuição local. No comparador isolado, a preparação padrão dispensa as dependências opcionais de ACP.

## Controle das regressões locais

O [verificador em Linux](../../ensaios/validar.py) executou 444 dos 454 testes em Python 3.12.12 e SQLite 3.46.1. Os dez específicos do Windows passaram entre os 59 executados no Windows. Os nomes das dez omissões foram conferidos individualmente. A cobertura conjunta é de 454 testes distintos. Nos ensaios iniciais corrigimos dois testes que ainda simulavam a remoção de volume no comparador antigo e um que usava o nome incorreto da ação de suspender uma conta.

O [comparativo local](../../ensaios/sistema.py) completou 18 execuções, três por combinação de modo e adaptador. Cada uma fez 11 leituras e registrou duas intervenções. O modo determinístico dispensou o modelo. Os modos central e delegado fizeram uma chamada simulada cada, com duas mensagens adicionais no delegado. O adaptador de eventos recebeu 11 repetições sem aumentar as leituras. Nesta tarefa o uso de outro agente não reduziu consultas nem intervenções.

Os sete roteiros de janela em Tk oculto cobriram fila, acessos, equipes, consultas, treino, coleta e [seleção](../../ensaios/verificar_lote.py). Confirmamos a parada após o primeiro item, retomada sem releitura, recusa de pedido antigo, acesso expirado sem dados visíveis e encerramento com duas aprovações pendentes. A prova automatizada não avalia legibilidade em monitores diferentes. A [disputa entre janelas](../../ensaios/disputa_revisoes.py) preservou o par ocupado e liberou o outro para trabalho.

| Prova adicional | Cortes | Evidência |
| --- | ---: | --- |
| [Central](../../ensaios/cortes_central.py) | 6 | Antes e depois do commit do resultado houve 11 e 10 leituras. A perda de um 429 persistente resultou em tentativas em 0, 4 e 7, com uma consolidação parcial. |
| [Cota](../../ensaios/cortes_cota.py) | 12 | Uma decisão por série, mesmo prazo 14, vinte confirmações e nenhuma releitura nas três séries. |
| [Treino](../../ensaios/cortes_treino.py) | 16 | Quatro configurações, cada uma com 26 resultados preservados, um treino, dois pareceres confirmados e zero releituras. |
| [Migração de execução](../../ensaios/migracao_execucao.py) da 0.12 | 8 | Índices 19 e 20 passaram a 25 e 26. Vinte ou trinta itens preservados, cópia restaurada e nenhuma releitura. |
| [Migração de treinos](../../ensaios/migracao_treinos.py) da 0.12 | 4 | Índices 21 e 22 passaram a 27 e 28. Cada caso conservou 255 itens confirmados e 42 achados, com duas cópias restauradas e nenhuma releitura. |

## Reprodução

Base `c7f533f` com alterações locais, Windows com Python 3.12.10, Tk 8.6 e SQLite 3.49.1. Use pastas temporárias distintas e somente dados sintéticos. Os cortes exigem Docker Linux e as imagens indicadas nos verificadores. `$versao012` indica o aplicativo da distribuição 0.12.0 usada na [decisão 016](016-coleta.md). `$anterior` deve apontar para o aplicativo 0.13.0 identificado na prova de compatibilidade. Para o Hermes, `$arquivo` indica a distribuição verificada na [decisão 001](001-executor.md).

```powershell
python -I -B -S ensaios/validar.py --comparar
python -E -s -B -S -m unittest -v tests.test_lote tests.test_painel_lote tests.test_prova_hermes tests.test_coleta tests.test_cifra tests.test_cofre tests.test_copia
python -I -B -S ensaios/cortes_central.py
python -I -B -S ensaios/cortes_cota.py
python -I -B -S ensaios/cortes_treino.py
python -I -B -S ensaios/migracao_execucao.py $versao012
python -I -B -S ensaios/migracao_treinos.py $versao012
python -I -B -S ensaios/cortes_lote.py
python -I -B -S ensaios/carga_lote.py
python -I -B -S ensaios/compatibilidade_lote.py $anterior
python -I -B -S ensaios/verificar_lote.py
python -I -B -S ensaios/disputa_revisoes.py
python -I -B -S ensaios/verificar_triagem_integrada.py --sha256 069fd15c6799a68c504a3f51e290df122706f443b4ed6f9538cee6a538071e1d
python -I -B -S scripts/empacotar.py WOLF-0.14.0.zip
python -I -B -S ensaios/verificar_kit.py WOLF-0.14.0.zip
python -I -B -S ensaios/empacotar_laboratorio.py WOLF-0.14.0-laboratorio.zip
python -I -B -S ensaios/verificar_laboratorio.py WOLF-0.14.0-laboratorio.zip --arquivo $arquivo
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes A BR
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes A BR --loss-only
python -I -B -S ensaios/hermes_001/perdas_seguidas.py --archive $arquivo
```

Os dados de demonstração ficam em claro na pasta extraída. A aprovação local, a proteção de contas e o ensaio de isolamento não validam o uso com dados de clientes. A comparação está limitada ao contrato da Issue #1. O OpenBot permanece uma [referência documental](../pesquisa/README.md). Não medimos sua execução nem o desempenho de modelos comerciais.
