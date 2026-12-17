# Decisão 012 · Conferência humana e avaliação da triagem

**Estado — proposta** · 12/12/2026 · WOLF local 0.9.0 · base `c7f533f` com alterações locais

## Decisão

Manter o [executor mínimo A](001-executor.md) e oferecer conferência opcional por achado na etapa de supervisão. Não promover métodos automaticamente. Na [avaliação anterior](011-triagem.md), uma dupla colocou dez críticos nas dez primeiras posições, mas atribuiu prioridade normal a quatro críticos da lista inteira. Aprovar o conjunto não permitia descobrir quais escolhas individuais o supervisor teria corrigido. Essa lacuna motivou a nova etapa.

A [mesa](../pesquisa/painel-conferencia.md) e o [terminal](../uso-terminal.md#conferir-cada-achado-e-avaliar-a-triagem) registram uma decisão alta ou normal por achado. O sistema mantém separadas a qualidade da evidência, a sugestão automática, a marca humana e a aprovação da rodada. A supervisão pode discordar, deixar itens pendentes, revisar a lista inteira ou cancelar. O fluxo anterior continua disponível enquanto não houver marcações na rodada. A aprovação de uma revisão é interna e não autoriza ações externas.

## O que persiste

- A [fila](../../packages/orchestration/fila.py) verifica o escopo e o papel na mesma trava do projeto. Em projeto protegido só a supervisão decide. O pedido apresentado precisa corresponder à revisão exibida. As escolhas levam a identificação da conta quando houver sessão protegida. Um projeto aberto não comprova identidade.
- A [conferência](../../packages/orchestration/conferencia.py) aceita apenas referências de achados, em um lote de alterações efetivas, sem repetições. Uma referência inválida rejeita todo o lote. Cada evento altera o pedido da rodada. A [cadeia de resumos](../../packages/core/execucao.py) também cobre a marcação nas revisões sem equipe. Os resumos permitem conferir consistência, sem provar autoria contra alguém que possa reescrever todos os arquivos.
- A [revisão](../../packages/agents/analise.py) torna obrigatória a classificação de todos os achados a partir da primeira marcação. Desmarcar tudo conserva essa obrigação. Uma inclusão manual cria nova pendência. O supervisor precisa desmarcar o achado antes de retirar a inclusão. Renovar preserva escolhas e cria novo prazo. Aprovar é uma operação separada e requer prazo ativo.
- A [exportação aprovada](../../packages/core/arquivos.py) inclui `prioridade_humana` em rodadas conferidas. Preserva as colunas automáticas quando a equipe usa triagem. A identificação da conta fica no projeto. Não há rótulos humanos retroativos.

## Comparação de métodos

A [avaliação](../pesquisa/avaliacao-supervisao.md) exige rodada com conferência completa e aprovação. A [implementação](../../packages/orchestration/avaliacao.py) reconstitui as entradas permitidas a cada especialista, incluindo consultas históricas. Os métodos recebem referências internas, evidências e motivos. As escolhas humanas e os IDs externos ficam fora dessas entradas.

O [painel](../../apps/desktop/painel_avaliacao.py) mostra a ordem original, a classificação gravada no recibo e 36 duplas candidatas. Cinco métodos por especialista mais a opção desligada resultam em seis escolhas de cada lado. A avaliação faz dez cálculos locais, reutiliza os resultados entre combinações e não despacha especialistas. Uma consulta ao histórico comum usa somente os recibos. O painel mede separadamente prioridades altas no topo, acertos, erros, itens sem sugestão e falhas de execução.

Na cópia descartável da [demonstração](../../ensaios/preparar_demonstracao.py), usamos o [roteiro de terminal](../uso-terminal.md#conferir-cada-achado-e-avaliar-a-triagem) com os códigos `exemplo` e `revisao`. Estas escolhas humanas são simuladas, definidas pelos IDs da fixture, sem inferir uma regra comercial.

| Rodada | Achados | Altas humanas | Tamanho do topo | Altas no topo original e gravado | Divergências da dupla gravada |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1, sem base | 4 | 3 | 2 | 2 e 2 | 0 |
| 2, com base | 5 | 3 | 3 | 3 e 3 | 1 |

Na segunda rodada, Variação marcou como alta a queda de 8 para 2 do SKU-006. O supervisor registrou normal. A combinação de regra de impacto e Bayes cauteloso coincidiu com as cinco escolhas humanas. A dupla gravada, Bayes padrão e três vizinhos, acertou as três altas e produziu um falso positivo. O topo já continha todas as altas sem triagem. A comparação evidencia a divergência, sem demonstrar ganho de ordenação nesse lote. A supervisão pode ver as sugestões, a amostra é pequena e os mesmos casos servem para comparar alternativas. A decisão para outra missão exige dados independentes.

## Recuperação e compatibilidade

**Guarde uma [cópia anterior](../recuperacao.md) antes de reservar uma tentativa de equipe ou marcar prioridades no WOLF 0.9.** A primeira dessas operações exige a versão 0.9 ou posterior. O índice 11 identifica projeto aberto com catálogo e 12 identifica projeto protegido com catálogo. Os índices 13 e 14 preservam o uso de revisões sem catálogo. A primeira publicação nesses projetos passa ao formato 11 ou 12, sem remover as marcações. A publicação com triagem em projeto antigo sem reserva nem marcação ainda pode usar 9 ou 10.

- Nos [seis cortes da conferência](../pesquisa/cortes-conferencia.md), a série foi repetida com o aplicativo final desta distribuição. Sete contêineres abriram o mesmo volume. Os seis primeiros terminaram com código 137 antes e depois de gravar o lote inicial, a correção e a aprovação. O último confirmou seis decisões, cinco altas, uma normal, duas opiniões, uma aprovação e saldo um. Zero releituras, reenvios de pareceres ou reclassificações. Os pedidos antigos foram recusados após o commit. O operador não conseguiu marcar ou aprovar. O volume foi descartado.
- Os [cortes encadeados](../../ensaios/cortes_encadeados.py) acrescentaram duas sequências de cinco interrupções no programa final. Em ambas, houve três tentativas de i05 em 10, 14 e 17, uma aprovação e nenhuma releitura. A consulta com base conhecida terminou sem alerta. Com falha na base, ficou sem referência. Foram 16 encerramentos de código 137 nessas três sequências.
- Na [migração de uma rodada já consolidada](../../ensaios/migracao_conferencia.py) do aplicativo 0.8.0, dois processos do Windows saíram nos limites da transação. A versão anterior reabriu o índice 10 depois da reversão e recusou o índice 12 depois do commit, sem modificar o banco. A marca no instante 399 sobreviveu ao vencimento em 400. A renovação explícita mudou a validade para 700. Os 30 itens, os dois pareceres, os recibos e a consulta foram preservados. A versão de origem tem SHA-256 `319365dde61df74b68a5a7c431176ac8040890bc90b1de9423dbaa5896c151e3`.
- A série independente de migração de [0.4](../../ensaios/migracao_times.py), [0.5](../../ensaios/migracao_consultas.py) e [0.6 a 0.8](../../ensaios/migracao_execucao.py) preservou, respectivamente, 20, 30 e 100 confirmações por versão das três últimas origens. São 350 confirmações em cenários independentes, sem releitura. Nas três últimas versões houve 12 restaurações e 24 cortes de processos. Os programas antigos foram conferidos por SHA-256.
- A [verificação do ZIP](../../ensaios/verificar_kit.py) restaurou uma conferência parcial de três escolhas em cinco achados a partir de cópia cifrada. A aprovação foi recusada com pendências. A retomada completou as duas escolhas restantes e exportou as duas prioridades de SKU-006, distintas entre si. O teste confirmou que avaliar as 36 duplas preservou a aprovação.

Os testes representam interrupções de processos em armazenamento local, sem simular falha física do disco, sabotagem de arquivos ou perda total do volume.

## Regressão da Issue #1

Repetimos o [comparador de A](../../ensaios/hermes_001/comparar.py) com Python 3.14.10, SQLite 3.46.1 e a [fixture original](../../fixtures/estudo-001.json), SHA-256 `ef96400361338d08e84801d7c2b63c34f5a11a37e99acca7bab8f936f9677aba`. Cada reinício usou o mesmo volume do cenário. Os critérios da [decisão 001](001-executor.md#seis-critérios-sob-o-mesmo-contrato) permanecem intactos.

| Critério | Evidência no executor mínimo |
| --- | --- |
| Retomada do 429 | Três repetições, 11 leituras em cada, dez itens únicos, nove conhecidos, dois zeros e um ausente. Nenhuma releitura do prefixo. |
| Repetição | Zero chamada adicional ao conector ou modelo. |
| Isolamento | O mesmo ID manteve 4 em alpha e 81 em beta. |
| Permissões | Quatro recusas do conector. Nenhuma gravação na fonte. |
| Falha persistente | Lote parcial com 12 leituras, uma falha explícita e um ausente. |
| Limite do commit | Antes, i05 ainda sem confirmação foi lido novamente, 11 leituras. Depois, a retomada iniciou em i06, dez leituras. Nenhum confirmado relido ou duplicado. |

Na perda do primeiro 429 antes do registro foram observadas tentativas em 0, 4 e 7. Na perda do último, 0, 3 e 6. Ambos os lotes terminaram parciais, com 12 leituras e sem quarta tentativa. A mediana das somas dos três processos da retomada foi 2,34 s e a dos picos foi 26.168 KiB, sujeitas à carga do host. A série não reexecutou Hermes ou OpenBot. Os resultados anteriores de [Hermes Kanban](001-executor.md) e [Hermes ACP](010-execucao.md) não medem a supervisão por achado.

## Distribuição e reprodução

O [kit](../../scripts/empacotar.py) foi gerado duas vezes com bytes idênticos. A verificação conferiu as somas internas, os sete arquivos e o guia. Requer Python 3.12 com Tk. A cópia cifrada usa CNG do Windows. A distribuição continua local, com dados sintéticos e sem provedores comerciais.

| Arquivo | Bytes | SHA-256 |
| --- | ---: | --- |
| WOLF.pyzw | 121412 | `f53f88e44468a0c5e923bd2f686d5644b60af112784acf2f45487947d9286628` |
| WOLF-0.9.0.zip | 127898 | `4b029508a899cfb614cbc3d20fb368dc02aeb0e02995272f2bbc76229610a250` |

A [suíte](../../ensaios/validar.py) registrou 336 testes. No Linux com Python 3.12.12 e SQLite 3.46.1 passaram 326. Os dez específicos da criptografia do Windows passaram entre os 38 testes selecionados no Windows, Python 3.12.10 e SQLite 3.49.1. A comparação adicional da missão integrada executou 18 combinações. A prova de [conferência](../../tests/test_conferencia.py) inclui aprovação recusada após desmarcar tudo, erro de um item no lote, alteração de prioridade sem o selo correspondente, expiração da sessão e retomada sem catálogo. As [provas do avaliador](../../tests/test_avaliacao.py) incluem 144 comparações com referência independente e 15 consultas depois de reabrir cinco rodadas.

Na raiz de uma cópia descartável sem credenciais, com as imagens fixadas nos roteiros presentes no Docker local, executar os ensaios sem rede.

```powershell
python -I -B -S ensaios/validar.py --comparar
python -I -B -S ensaios/hermes_001/comparar.py --modes A
python -I -B -S ensaios/hermes_001/comparar.py --modes A --loss-only
python -I -B -S ensaios/cortes_conferencia.py
python -I -B -S ensaios/cortes_encadeados.py
```

No Windows, indicar os caminhos dos aplicativos originais nas provas de migração. Os testes de Tk usam janelas ocultas. O painel foi verificado em três páginas com 204 linhas simuladas. A demonstração empacotada recalculou o topo de dois para um e retomou a segunda rodada numa cópia. A pasta de treino original permaneceu intacta.

```powershell
python -E -s -B -S -m unittest -v tests.test_conferencia tests.test_avaliacao tests.test_painel_conferencia tests.test_cifra tests.test_cofre
python -I -B -S ensaios/migracao_times.py WOLF-0.4.0.pyzw
python -I -B -S ensaios/migracao_consultas.py WOLF-0.5.0.pyzw
python -I -B -S ensaios/migracao_execucao.py WOLF-0.6.0.pyzw
python -I -B -S ensaios/migracao_execucao.py WOLF-0.7.0.pyzw
python -I -B -S ensaios/migracao_execucao.py WOLF-0.8.0.pyzw
python -I -B -S ensaios/migracao_conferencia.py WOLF-0.8.0.pyzw
python -I -B -S ensaios/verificar_consultas.py
python -I -B -S ensaios/verificar_times.py
python -I -B -S ensaios/verificar_acessos.py
python -I -B -S ensaios/verificar_janela.py
$area = Join-Path ([IO.Path]::GetTempPath()) ("wolf-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $area
$kit = Join-Path $area "WOLF-0.9.0.zip"
python -I -B -S scripts/empacotar.py $kit
python -I -B -S ensaios/verificar_kit.py $kit
python -I -B -S ensaios/preparar_demonstracao.py (Join-Path $area "treino") --verificar-janela
```
