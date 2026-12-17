# Recuperar uma resposta de CSV entre validação e commit

**WOLF 0.19.0 e 0.20.0 · 12/12/2026 · Base `c7f533f` com alterações locais.**

A [recuperação da 0.19](avaliacao-recuperacao.md) exigia a confirmação da cota usada pelo conector sintético. A importação de CSV não usa essa cota. Nos seis pares com CSV, a 0.20 permitiu aproveitar a resposta já validada, sem uma segunda leitura do item interrompido. **As consultas após reabrir caíram de 42 para 36.** Os dois caminhos finalizaram com os mesmos dez resultados por missão, inclusive os dois zeros e o valor ausente.

## Como a prova foi feita

O [verificador](../../ensaios/avaliar_recibo.py) gerou um CSV com cabeçalho `item;valor` e os dez itens de `project_a` da [Issue #1](../../fixtures/estudo-001.json). O campo de `i06` ficou vazio e o de `i02` recebeu o número zero. O [importador](../../packages/core/arquivos.py) validou os identificadores e valores. A [fila](../../packages/orchestration/fila.py) usou referências internas posicionais, respectivamente `i00006` e `i00002`. Apenas o verificador calculou as saídas esperadas.

Cada versão abriu um **projeto novo** por execução. Não houve migração de uma missão interrompida da 0.19 para a 0.20. O recibo da 0.20 exige uma resposta validada durante a própria coleta. O ensaio criou três pares independentes para cada alvo e alternou a ordem das versões. Um segundo projeto, chamado `controle`, recebeu o mesmo CSV, código de missão `a` e ponto de corte para testar o isolamento. As consultas de preparação desse controle auxiliar ficam fora das contagens e dos tempos da missão principal.

1. O primeiro processo importou o CSV, autorizou a missão e chamou `Fila.agir` com a ação `avancar` em `t=0`. No projeto auxiliar, uma exceção controlada desfez a transação no ponto escolhido. No principal, `os._exit(81)` interrompeu o processo em `before_commit` sem finalizadores, com a tentativa reservada e a resposta observada, antes da confirmação do resultado no SQLite.
2. O controlador conferiu o arquivo e encerrou a pasta temporária da entrada. Um novo processo reabriu o mesmo projeto em `t=1` sem o CSV disponível. Uma leitura contada nesta prova é uma chamada a `LocalConnector.call` sobre a projeção importada. Nenhuma das versões precisou do arquivo de origem para retomar.
3. A 0.19 não ofereceu comprovante para o CSV e recusou uma tentativa de recuperação sem prova válida. O processamento normal reservou a tentativa 2 para o item interrompido. Na 0.20, `Fila.coleta` indicou uma leitura recuperável de origem `arquivo`. A supervisão usou `Fila.recuperar_leitura` com o pedido vigente e o comprovante correspondente. O item foi confirmado na tentativa 1. A prova reabriu a fila e conferiu a decisão, o resultado e as reservas antes de continuar.
4. Os dois caminhos usaram `Fila.processar` para alcançar a aprovação. Depois de uma consolidação e da aprovação simulada, o verificador conferiu o estado persistido. Comparou as chamadas observadas com a trilha e as tentativas, e os resumos dos resultados com os dados esperados, na ordem de importação. Nenhum modelo foi chamado.

## Resultados por execução

| Item no corte | Resultado esperado | Confirmados antes do corte | Leituras até o corte | Após reabrir 0.19 → 0.20 | Total 0.19 → 0.20 |
| --- | --- | ---: | ---: | ---: | ---: |
| `i00002` | `known`, valor 0 | 1 | 2 | 9 → 8 | 11 → 10 |
| `i00006` | `missing`, valor nulo | 5 | 6 | 5 → 4 | 11 → 10 |

Em cada um dos seis pares houve uma releitura a menos. As chamadas totais, incluindo o prefixo anterior ao corte, passaram de 66 para 60. Nenhum item com resultado confirmado foi relido e nenhuma missão teve duplicação de resultados. Os dez registros finais incluíram nove valores conhecidos, dos quais dois eram zero, e um ausente.

**Isolamento e reenvio.** A 0.20 recusou a troca de comprovantes entre projetos nos dois sentidos e o uso do pedido da outra partição. Também recusou reutilizar o comprovante consumido, tanto com o pedido original quanto com o pedido atualizado. O projeto auxiliar conservou as evidências originais. Nenhuma dessas operações consultou o conector. Os identificadores do CSV e os campos de valor ficaram fora da trilha e da consulta de coleta. Os comprovantes dos dois projetos ficaram fora da trilha da missão principal.

**Controle negativo.** Em uma execução adicional da 0.20, o processo foi encerrado em `before_receipt` no segundo item. A observação existia, mas o recibo do primeiro item já havia sido retirado e o do segundo ainda não estava gravado. A recuperação foi recusada. O processamento normal releu apenas `i00002`, totalizou onze consultas e preservou o zero. Esse caso avulso não integra as comparações de tempo.

## Custo observado

O [executor](../../wolf_engine.py) valida a resposta antes de emitir um recibo. O [fluxo da missão](../../packages/missions/fluxo.py) registra em SQLite o resumo da resposta validada e substitui essa evidência ao iniciar outra observação. Na 0.20, a prova contou a gravação após cada consulta validada até o corte. Na retomada, a [verificação da coleta](../../packages/orchestration/coleta.py) confere a origem importada, o histórico, o pedido e o recibo. O pedido também depende do recibo enquanto ele existe. A confirmação elimina o campo temporário.

A coluna `fluxo.dados` no corte passou de 357 para 403 bytes nas duas situações. O campo de recibo tinha 64 caracteres hexadecimais. O acréscimo líquido de 46 bytes também reflete a mudança na serialização do JSON. A trilha final serializada como JSON compacto passou de 2732 para 2783 bytes no caso zero e de 2734 para 2785 no ausente. Essas medidas são comprimentos lógicos. Não medem o tamanho dos bancos ou o volume de gravações físicas.

O cronômetro `perf_counter_ns` mediu separadamente a chamada de avanço até o corte, a decisão de recuperação quando existente e o processamento restante, em milissegundos. O tempo de retomada soma decisão e processamento até a etapa de aprovação. As medianas usam três execuções por versão e alvo. Partida do processo, obtenção do comprovante, importação, conferências, encerramento, reabertura, recusas e aprovação final ficaram fora dos tempos.

| Item | Versão | Até o corte, mediana | Decisão, mediana | Processar, mediana | Retomada 1 | Retomada 2 | Retomada 3 | Retomada, mediana |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| i00002 | 0.19 | 353,180 | — | 1245,235 | 1534,301 | 1245,235 | 1195,469 | 1245,235 |
| i00002 | 0.20 | 378,760 | 298,240 | 1806,409 | 1933,634 | 9499,710 | 2090,139 | 2090,139 |
| i00006 | 0.19 | 451,320 | — | 1524,321 | 2033,567 | 1524,321 | 1366,831 | 1524,321 |
| i00006 | 0.20 | 531,703 | 144,258 | 1126,790 | 873,135 | 1271,048 | 2394,879 | 1271,048 |

**A retomada da 0.20 levou mais tempo em quatro dos seis pares.** Para o segundo item, a mediana passou de 1245,235 para 2090,139 ms. Para o sexto, passou de 1524,321 para 1271,048 ms. A tabela mantém a observação de 9499,710 ms. A mediana dos tempos totais pode diferir da soma das medianas de cada operação.

Houve carga concorrente variável na máquina. Três repetições por caso não isolam o custo do SQLite das demais fontes de variação. O ganho demonstrado foi evitar a segunda consulta do item interrompido. A consulta usa a projeção local de dez linhas e a 0.20 acrescenta gravações de recibo e uma decisão de supervisão. Os tempos não demonstram uma redução geral de latência.

## Reprodução e limites

Em Windows com Python 3.12.10 e SQLite 3.49.1, indique o caminho da cópia preservada do pacote 0.19.0. O verificador compara o SHA-256 da versão anterior com `8b91182e838f633299364db1530cb01c66dc90ca5eb76576d397a71d680e2553`. Também confere o pacote candidato gerado em memória pelo [empacotador](../../scripts/empacotar.py). O CSV sintético gerado tinha SHA-256 `1015df408cd7f8b69e33b271c071e505c707841a2c730b0fa0fe1e8ab357fccb`.

```powershell
python -I -B -S ensaios/avaliar_recibo.py .\WOLF-0.19.0.pyzw --sha256 9d3bcd64432d9ea63d10e104b9fb894489e678ef70259d926b44e57d4ab80a73
```

Estes resultados valem para dez linhas sintéticas, sem cota compartilhada, em projetos locais descartáveis sem contas. A prova não avalia arquivos reais, proteção contra alteração de bancos por terceiros, provedores externos ou perda física de armazenamento. O resumo vincula dados e eventos locais. A decisão humana e o custo de uma operação remota não foram medidos.
