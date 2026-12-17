# Decisão 019 · Conferir as mudanças que ficaram sem alerta

**Estado — proposta** · 12/12/2026 · WOLF 0.16.0 · [Issue #1](001-executor.md) · [Decisão anterior](018-rodadas.md)

## Decisão

Na [avaliação anterior](../pesquisa/avaliacao-rodadas.md), comparar os achados de duas equipes revelou dois alertas de prioridade alta ausentes na candidata. Dois outros incidentes ficaram de fora de todas as rodadas. Um acordo entre especialistas não comprova cobertura completa.

Propomos exibir todas as mudanças dos relatórios aprovados, mesmo na primeira rodada. O operador pode investigar uma mudança que não recebeu alerta e a supervisão pode incluir uma seleção em uma transação. Mantemos o executor mínimo na coleta. A conferência reaproveita as evidências locais sem consultar os agentes ou as fontes.

## Como conferir

Na edição portátil, abra **Abrir rodadas.cmd**. Em **Revisões**, abra a rodada 3 e clique em **Processar**. Feche a rodada, volte a **Revisões**, selecione a rodada 3 e escolha [Cobertura](../pesquisa/painel-cobertura.md). Para repetir pelo terminal, use o [roteiro em PowerShell](../uso-terminal.md#conferir-a-cobertura-das-mudanças).

Há doze mudanças em vinte itens. Seis aparecem nos pareceres da candidata e três aparecem somente em rodadas anteriores. Confira as três restantes no filtro inicial.

| Item | Anterior | Atual | Escolha no exercício |
| --- | ---: | ---: | --- |
| i08 | 1.000 | 910 | Conferir a redução de 90. |
| i09 | Ausente | 7 | Conferir a recuperação do valor. Não se pode calcular a diferença. |
| i12 | 100 | 102 | Manter fora dos achados, pois o aumento estava previsto na simulação. |

Selecione i08 e i09 com **Ctrl** e clique em **Incluir seleção**. Depois de confirmar, apenas i12 continua sem alerta e os dois itens entram em **Manuais nesta rodada**. A supervisão precisa decidir separadamente as prioridades e a aprovação. Em caso de vencimento, abra a rodada, renove o prazo e confira a cobertura de novo.

## Quanto a seleção acrescentou

O [verificador independente](../pesquisa/avaliacao-cobertura.md) conservou oito rótulos de incidente fora do processo avaliado. Três repetições em ordens diferentes produziram os mesmos conjuntos. As marcas, decisões e ocorrências são sintéticas.

| Resultado do exercício | Selecionados | Acertos | Falsos positivos | Omissões |
| --- | ---: | ---: | ---: | ---: |
| Candidata inicial | 6 | 4 | 2 | 4 |
| Candidata com as duas inclusões gravadas | 8 | 6 | 2 | 2 |
| União hipotética dos achados originais | 9 | 6 | 3 | 2 |
| União hipotética após as duas inclusões | 11 | 8 | 3 | 0 |

As duas seleções de seis acertos omitiram incidentes diferentes. A candidata ampliada continuou sem i03 e i05. Chegar aos oito acertos na união hipotética exigiu examinar as doze mudanças. Trocando os rótulos e preservando os mesmos dados e decisões, o benefício da inclusão variou de dois a zero. Um incidente em item estável ficou fora de qualquer avaliação limitada a mudanças. A mediana de três consultas de cobertura foi 73,049 ms e a da inclusão foi 83,573 ms no Windows.

## Contrato e recuperação

A [fila](../../packages/orchestration/fila.py) confere o acesso antes e depois da leitura. A [projeção](../../packages/orchestration/cobertura.py) usa o conjunto das mudanças entre os relatórios. Valida toda a sequência, mas considera apenas as aprovações anteriores e a rodada escolhida, já em revisão ou aprovada. Cada mudança entra em um único grupo. Uma ausência repetida nas duas fontes pode ser um alerta do especialista e ainda assim ficar fora da lista de mudanças. Ausência, falha, registro fora de um relatório e valor zero permanecem distintos.

O [histórico do item](../../apps/desktop/painel_cobertura.py) mostra as ocorrências, com equipe, versão, base, motivo e prioridades. Não atribuímos tempo ou consumo de um parecer a um item específico. Mudar de página ou filtro limpa a seleção. A supervisão pode escolher de uma a cem linhas disponíveis na mesma página. Na [API e no terminal](../../apps/cli/cli.py), a ação `incluir-lote` exige o pedido vigente e uma lista de identificadores distintos.

A [revisão](../../packages/agents/analise.py) confere todas as referências e revalida acesso e prazo antes de salvar. Registra um evento `incluir` por item, em ordem de referência interna, com uma única atualização condicionada ao pedido anterior. Em projeto protegido, a conclusão de auditoria é gravada na mesma transação. Não há cópia de prioridade humana nem alteração dos pareceres.

Na [prova de recuperação](../pesquisa/cortes-cobertura.md) com dez interrupções por `SIGKILL` no mesmo volume, uma conexão SQLite independente observou zero ou cem inclusões no primeiro lote conforme o lado do commit. Uma inclusão posterior elevou o total a 101. Houve cinco conclusões para duas inclusões de lote, duas marcações e uma aprovação. As sete seleções inválidas foram recusadas integralmente. As 120 leituras originais e os quatro recibos foram preservados. A aplicação nunca repetiu uma leitura ou parecer durante a recuperação.

Após uma queda, [confira o histórico e a cobertura](../recuperacao.md#atualizar-da-0150-para-a-0160) antes de decidir se precisa enviar de novo. A prova cobre a transação local com armazenamento preservado. Perda física do volume e execução distribuída permanecem fora do ensaio.

## Capacidade

A [prova de carga](../pesquisa/carga-cobertura.md) usou dois CSV com cinco mil identificadores cada, sem interseção. Foram dez mil mudanças, cinco mil saídas com alerta e cinco mil entradas sem alerta. A inclusão de cem entradas levou 1,121 s. A reabertura preservou as cem inclusões e a recusa de uma seleção de 101 itens livres deixou 4.900 disponíveis.

Em três consultas, a mediana foi 1,327 s antes e 1,908 s após a inclusão. O percurso completo levou 58,833 s e o processo atingiu 78.136 KiB de memória residente. O contêiner teve uma CPU e armazenamento temporário em memória. É uma medição da API local, sem renderização de dez mil linhas na interface ou avaliação do desempenho em disco persistente.

## Equipes e continuidade

Na [prova do laboratório](../../ensaios/verificar_laboratorio.py), o servidor ACP do Hermes Agent v1.0.2, revisão `750c82d8c6ea29fe0d431cd71d4baef86692eb64`, executou Variação na primeira rodada e Integridade na segunda. A consulta histórica pendente foi respondida pelo ACP simulado do WOLF. Os dois arranjos produziram cinco achados comuns. A cobertura confirmou sete mudanças em onze identificadores, das quais duas sem alerta. A restauração sem canal Hermes preservou a mesma projeção, as duas rodadas e quatro recibos. A inferência foi simulada e a execução do Hermes ocorreu sem rede externa.

O aplicativo passou à versão 0.16.0. Mantivemos o formato do índice e a versão 0.13.0 do executor dos especialistas. O novo comando grava eventos individuais já reconhecidos pelas revisões anteriores.

O [ensaio de compatibilidade](../../ensaios/compatibilidade_lote.py) iniciou projetos nas versões 0.13, 0.14 e 0.15, completou a coleta e a revisão na 0.16 e incluiu SKU-001 e SKU-006 em uma seleção. Reabrimos cada projeto na versão de origem e novamente na 0.16. O índice 25, os dez resultados em onze leituras, os dois recibos e as duas inclusões coincidiram. As consultas de conferência preservaram os bytes do índice. Em [projetos da 0.12](../../ensaios/migracao_execucao.py), os formatos 19 e 20 passaram para 25 e 26 sem releituras. Os [dois casos com treino](../../ensaios/migracao_treinos.py) passaram de 21 e 22 para 27 e 28, preservando 255 confirmações e 42 achados por caso.

O [teste de disputa](../../ensaios/disputa_revisoes.py) observou cinco recusas durante o turno ativo e permitiu processar outro par de relatórios. Tanto com retorno normal como após o corte do primeiro processo, a rodada terminou com dois recibos e nenhuma leitura nova. Antes de atualizar um projeto local, [salve uma cópia](../recuperacao.md#atualizar-da-0150-para-a-0160).

## Regressão da Issue 1

Repetimos os seis cenários com o [executor mínimo A](../../wolf_engine.py) na infraestrutura do [comparador](../../ensaios/hermes_001/comparar.py), em Docker Linux sem rede, Python 3.14.10, SQLite 3.46.1 e relógio lógico. Cada retomada reutilizou o volume do respectivo projeto. A [comparação com o Kanban BR](018-rodadas.md#regressão-da-issue-1) é a da 0.15. Conferimos byte a byte o executor, a [fixture](../../fixtures/estudo-001.json), o trabalhador, o comparador, o roteiro de perdas seguidas e os dois módulos de preparação contra o ZIP de fontes daquela distribuição. Os sete arquivos coincidiram. O novo ensaio ACP de revisão é independente do Kanban.

| Cenário | Resultado em A |
| --- | --- |
| Retomar | Três repetições com onze leituras. Quatro itens confirmados antes da espera. Sem leitura em 2 e nova tentativa de i05 em 3. |
| Reenviar | Mesma tarefa e mesmos resultados, zero leitura adicional. |
| Isolar | i01 permaneceu com 4 em alpha e 81 em beta. Leitura cruzada negada. |
| Permissões | Quatro recusas no conector. Nenhuma gravação na fonte nem comando liberado. |
| Falha persistente | Doze leituras, tentativas em 0, 3 e 6. Oito números conhecidos, uma ausência e uma falha. |
| Commit interrompido | Antes do commit, onze leituras retomando por i05. Depois, dez retomando por i06. |

Cada lote de alpha terminou com dez resultados únicos e nenhuma releitura de confirmado. Na falha transitória, nove valores eram conhecidos, inclusive dois zeros, e um ausente. Com perda da primeira resposta 429 permanente, as tentativas de i05 foram em 0, 4 e 7. Com perda da última foram em 0, 3 e 6. Nas [três perdas seguidas](../../ensaios/hermes_001/perdas_seguidas.py), ocorreram em 0, 4 e 8. Doze leituras nos três casos. Nenhuma quarta tentativa e nenhuma chamada de modelo.

| Retomada transitória | Soma dos tempos dos três processos em ms | Maior pico em KiB |
| --- | ---: | ---: |
| 1 | 4.754,09 | 26.336 |
| 2 | 6.428,06 | 26.384 |
| 3 | 5.317,31 | 26.360 |

As durações variam com a carga compartilhada. A recomendação continua baseada na correção com o mesmo orçamento de consultas e na ausência de chamadas ao modelo. Os dados não demonstram vantagem em raciocínio aberto ou custo monetário de produção. O OpenBot permanece uma [referência documental](../pesquisa/openbot.md).

## Distribuição

A [suíte de regressão](../../ensaios/validar.py) passou em 474 dos 484 testes no Linux com Python 3.12.12 e SQLite 3.46.1. Os dez omitidos foram conferidos por nome entre os casos aprovados no Windows com Python 3.12.10 e SQLite 3.49.1. A execução de 76 testes no Windows omitiu um subcaso de vínculo físico em pasta restrita. Repetimos esse teste em pasta temporária com a criação do vínculo disponível e ele passou. São **484 testes distintos aprovados**. Nas 18 comparações de modos e adaptadores houve onze leituras por execução. A [triagem integrada](../../ensaios/verificar_triagem_integrada.py) passou nas 144 revisões e 36 combinações sem reenvio ou nova inferência.

O [portátil](../../ensaios/empacotar_portatil.py) tem 107 entradas. Conferimos as 106 somas do manifesto interno, a integridade e as chaves estrangeiras dos 75 bancos SQLite. A extração pelo Python preservou todos os bytes. Em cópia temporária, os seis atalhos iniciaram as filas previstas em janelas ocultas. Uma prova de seleção de missões levou dois relatórios à revisão em 21 leituras, mantendo vazia a fila central. Para recomeçar sem misturar projetos, use uma nova pasta.

O [ensaio em duas instâncias sucessivas](../../ensaios/verificar_portatil.py) combinou a inclusão de i03 na comparação com as inclusões de i08 e i09 na cobertura. A segunda abertura encontrou nove achados na candidata, três manuais sem marca humana, saldo de uma tentativa e i12 como única mudança sem alerta. Os [dois roteiros do terminal](../uso-terminal.md#comparar-rodadas-gravadas) foram executados em cópias limpas separadas. A janela foi testada com Tk oculto e confirmações simuladas. A prova não avalia duplo clique manual ou legibilidade em diferentes monitores físicos.

| Arquivo Windows | SHA-256 desta geração |
| --- | --- |
| WOLF-0.16.0-coleta.zip | `cb33c091576f3187b2b899f07eacf1cb1223950d0cbf42f75326e7193fa4087c` |
| WOLF-0.16.0-laboratorio.zip | `2d976f241febbee59e3fcb88aab74fc1b6d15edf2a4a039bec7da8431a081445` |
| WOLF-0.16.0-lote.zip | `64ff6d2eb9390317fb65db6d67817175b5cf90418ee2d0baeae0110090d7a914` |
| WOLF-0.16.0-portatil.zip | `e86ea63e46d37cdecfddd0ce4c531af5bb579e67a1e98561821c25489b8b50ae` |
| WOLF-0.16.0-treino.zip | `e6d193f39dd3e178ed48c50a5ce1696024f6d96c1682d88ac5c2df9a03b645fc` |
| WOLF-0.16.0.pyzw | `83d87bb2d974eb1eef389b7d1ec1a08e99f98ffb898301b29c87a3ebd086966c` |
| WOLF-0.16.0.zip | `0b6ea54391665ac374da07f43e540f5d81a48b8b28b9df7176c9987f0d7e6b61` |

As demonstrações têm prazos e estado gerados na preparação. Para executar a verificação com outra geração local, informe a soma conferida da nova distribuição por `--sha256`. A verificação exige também um programa idêntico ao gerado pelo checkout. A edição comum requer Python 3.12 com Tk no Windows. Os projetos locais ficam em claro. Use somente dados sintéticos.

## Reprodução

Base `c7f533f` com alterações locais. Use arquivos novos em pastas temporárias. Os cortes e a carga exigem Docker Linux com as imagens verificadas indicadas pelos roteiros. `$arquivo` representa o pacote do Hermes identificado na [decisão 001](001-executor.md), `$portatil` o ZIP portátil da tabela e `$anterior` um aplicativo de controle indicado no [verificador de compatibilidade](../../ensaios/compatibilidade_lote.py). Use em `$v012` o aplicativo original 0.12.0. A preparação do laboratório baixa as dependências verificadas. A execução utiliza inferência simulada.

```powershell
python -I -B -S ensaios/validar.py --comparar
python -E -s -B -S -m unittest -v tests.test_cobertura tests.test_painel_cobertura tests.test_rodadas tests.test_painel_rodadas tests.test_lote tests.test_coleta tests.test_cifra tests.test_cofre tests.test_copia
python -I -B -S ensaios/avaliar_cobertura.py --sha256 83d87bb2d974eb1eef389b7d1ec1a08e99f98ffb898301b29c87a3ebd086966c
python -I -B -S ensaios/verificar_cobertura.py
python -I -B -S ensaios/cortes_cobertura.py
python -I -B -S ensaios/carga_cobertura.py --linhas 5000
python -I -B -S ensaios/compatibilidade_lote.py $anterior
python -I -B -S ensaios/migracao_execucao.py $v012
python -I -B -S ensaios/migracao_treinos.py $v012
python -I -B -S ensaios/disputa_revisoes.py
python -I -B -S ensaios/verificar_triagem_integrada.py --sha256 83d87bb2d974eb1eef389b7d1ec1a08e99f98ffb898301b29c87a3ebd086966c
python -I -B -S ensaios/hermes_001/comparar.py --modes A
python -I -B -S ensaios/hermes_001/comparar.py --modes A --loss-only
python -I -B -S ensaios/hermes_001/perdas_seguidas.py
python -I -B -S scripts/empacotar.py WOLF-0.16.0.zip
python -I -B -S ensaios/verificar_kit.py WOLF-0.16.0.zip
python -I -B -S ensaios/empacotar_laboratorio.py WOLF-0.16.0-laboratorio.zip
python -I -B -S ensaios/verificar_laboratorio.py WOLF-0.16.0-laboratorio.zip --arquivo $arquivo
python -I -B -S ensaios/verificar_portatil.py $portatil
```

O [guia](../historico.md#abrir-no-windows) descreve a geração do portátil. O ensaio local não habilita cobrança, serviços permanentes, acesso a clientes ou implantação.
