# Limite de missões por seleção

**WOLF 0.14.0 · 12/12/2026 · Estudo 001**

O [ensaio de carga](../../ensaios/carga_lote.py) criou e autorizou **101 missões** no mesmo projeto. A [fila](../../packages/orchestration/lote.py) recusou a seleção das 101 antes de qualquer leitura. O roteiro verificou que as 101 continuavam disponíveis, com os mesmos pedidos. Em seguida, retirou apenas `m100` e chamou `Fila.executar_lote` uma vez, sem espera.

| Medição | Resultado |
| --- | ---: |
| Criar e autorizar 101 missões | 8,836 s |
| Executar a seleção de 100 | 14,197 s |
| Etapas executadas | 300 |
| Itens confirmados e leituras locais | 100 de cada |
| Relatórios aguardando aprovação | 100 |
| Relatórios aprovados | 0 |
| Leituras da missão excluída | 0 |
| Chamadas a provedores | 0 |

Cada missão importou um CSV sintético com um item próprio. O roteiro removeu o CSV antes de executar a seleção. Depois de reabrir a fila, conferiu o identificador e o valor de cada item de `m000` a `m099`, inclusive o valor zero. Cada missão selecionada registrou uma leitura, um resultado e uma consolidação. A missão excluída permaneceu pronta, sem resultados e com o pedido original. A conclusão da seleção deixa cada relatório pendente de decisão humana. Em projetos protegidos, cabe ao supervisor aprovar.

## Reprodução

Na raiz de uma cópia descartável, com Docker para Linux e a imagem local `python:3.12.12-slim`, execute o comando abaixo. O [empacotador](../../scripts/empacotar.py) monta o aplicativo da cópia atual em memória. O roteiro envia os bytes pela entrada padrão e informa o SHA-256 ao final.

```powershell
python -I -B -S ensaios/carga_lote.py
```

A rodada usou Python 3.12.12 e SQLite 3.46.1. O SHA-256 do `WOLF.pyzw` testado foi `069fd15c6799a68c504a3f51e290df122706f443b4ed6f9538cee6a538071e1d`.

O contêiner foi executado sem rede, sem diretórios do computador montados e sem privilégios de administrador. O sistema de arquivos da imagem permaneceu somente para leitura. O trabalho usou uma pasta temporária em memória de até 256 MiB. A reprodução não baixa imagens.

A medição usa `perf_counter` e exclui a inicialização do contêiner, o teste de recusa e a conferência após reabrir a fila. O relógio de execução inclui as verificações e o resumo da própria chamada de seleção. O resultado vale para esta carga de um item por missão, com armazenamento em memória. O [ensaio de retomada](demonstracao-lote.md) trata da espera. A duração de uma seleção em disco, com arquivos maiores ou concorrência, permanece em aberto.
