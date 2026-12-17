# Trilha 010 · Fila de revisão de catálogo sintético

**Prova local de 12/12/2026.** A [extensão](../../ensaios/extensoes/catalogo.py) aplica duas políticas de revisão aos mesmos resultados do [executor mínimo](../../wolf_engine.py). A pergunta da [decisão 002](../decisoes/002-fronteiras.md#primeira-aplicação-empresarial) é se trocar a política altera as evidências ou gera novas consultas.

## Contrato sintético v1

O chamador seleciona um único projeto, tarefa e versão da fonte e entrega a `propostas(resultados, perfil)` apenas os registros finais de um lote `complete` ou `partial`. Cada registro tem `item`, `quality` e `value`. A função devolve uma fila de revisões humanas com `item`, `motivo` e `prioridade`. O menor número vem primeiro, com desempate por identificador. Os perfis abaixo são hipóteses para teste.

| Evidência | Motivo da revisão | Risco sob avaliação | qualidade | disponibilidade |
| --- | --- | --- | ---: | ---: |
| `missing` com valor nulo | `dado_ausente` | Cadastro incompleto | 1 | 3 |
| `failed` com valor nulo | `consulta_falhou` | Fonte indisponível após esgotar tentativas | 2 | 2 |
| `known` com zero | `valor_zero` | Verificar o contexto de um zero observado | 3 | 1 |

O zero permanece conhecido. A prova não atribui unidade comercial a ele. Outros valores conhecidos ficam fora da fila. Campos extras, repetições de item e pares inválidos de qualidade e valor invalidam o lote inteiro. A função não lê a fonte, não guarda dados entre chamadas e não executa as propostas.

## Evidência e limites

Quatro [testes](../../tests/test_catalogo.py) passaram em cópia descartável com Python 3.12.10 e SQLite 3.49.1, somente biblioteca padrão. Para reproduzir na raiz de uma cópia descartável, sem credenciais, execute `python -E -s -B -S -m unittest -v tests.test_catalogo`.

- O cenário permanente da [fixture v1](../../fixtures/estudo-001.json) gerou dez registros após 12 consultas. As duas políticas selecionaram quatro revisões. Em qualidade, i06 veio primeiro. Em disponibilidade, i02 e i08 tiveram prioridade 1. As evidências permaneceram idênticas e o reenvio manteve as 12 consultas.
- Para testar colisões, um caso adicional substituiu em memória a lista de beta por i02 ausente e i06 zero. Alpha manteve i02 zero e i06 ausente. No mesmo SQLite, as filas tiveram três e duas revisões, respectivamente. Reabrir alpha após beta preservou a fila de alpha. A fixture no repositório permaneceu intacta.
- O valor conhecido 81 do projeto beta original gerou fila vazia. Os testes negativos incluíram campo de instrução extra, identificador inválido, booleano, número não finito, duplicata e falha convertida em zero.

Os registros individuais não identificam o projeto. O chamador precisa manter o vínculo com a missão e verificar a conclusão do lote. A extensão sozinha não detecta mistura de itens distintos de projetos diferentes. O ensaio mede a ordem das revisões e o custo em consultas. Nenhum ganho comercial ou permissão de escrita foi avaliado.
