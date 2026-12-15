# Integridade do histórico de consultas com reserva antecipada

**Issue #1 · 12/12/2026 · proposta · ensaio em memória**

A [decisão 001](../decisoes/001-executor.md) trata da retomada de uma consulta após queda. Nesta prova, a pergunta é se o controlador consegue identificar uma lacuna ao reconstruir o histórico da alternativa BR. Essa alternativa é o adaptador WOLF com reserva antecipada sobre o Kanban do [Hermes Agent v1.0.2](hermes-001.md#origem-e-ambiente), revisão `750c82d8c6ea29fe0d431cd71d4baef86692eb64`.

O [adaptador estudado](../../ensaios/hermes_001/worker.py) lê os comentários de reserva e de resultado em listas distintas. Conta por item as reservas e os eventos de agendamento e exclui do plano os itens com resultado. Ele recusa resultados repetidos e, no cartão concluído, confere também os recibos contra o resultado do cartão. Uma contagem por item sozinha não comprova a sequência dos ordinais nem que todos os itens anteriores tenham recibo.

## Decisão proposta

Verificar a coerência dos registros antes de reconstruir um plano e novamente antes de aceitar o resumo. Uma inconsistência exige suspender a continuação e reconciliar a evidência. **Uma sequência compatível não autoriza reenvio.** Uma reserva sem desfecho já consome uma tentativa. A posse, o limite, a duração da espera e a autorização do conector continuam sendo controles independentes.

O [verificador](../../ensaios/hermes_001/integridade.py) é uma função pura de ensaio. O [roteiro autônomo](../../ensaios/hermes_001/verificar_integridade.py) não importa o adaptador, não abre um banco e não chama o Hermes. As falhas são representadas por cópias das listas sintéticas em memória. Não há evidência aqui de perda de comentários no produto Hermes. O adaptador e o comparador originais permanecem inalterados.

## Contrato de leitura

```python
from ensaios.hermes_001.integridade import verificar

resumo = verificar(job, reservations, history, scheduled,
                   now=now, calls=calls, status=status, retry_at=retry_at)
```

Os quatro primeiros argumentos são obrigatórios. A projeção de [Job.from_source](../../wolf_engine.py) fornece o escopo, a ordem e os valores sintéticos esperados da fonte, a falha simulada e os limites. A prova não usa o gabarito `expected` da [fixture](../../fixtures/estudo-001.json). Cada lista abrange um único caso e cartão em ordem cronológica de gravação. Não ordenar por item ou tentativa para corrigir um histórico recebido fora de ordem.

| Argumento | Origem e controle |
| --- | --- |
| `reservations` | Comentários `reserve` decodificados com `item`, `attempt` e `at`. Cada item tem ordinais consecutivos desde 1. Os instantes inteiros não podem regredir. |
| `history` | Comentários `study` com `item`, `quality` e `value`. Os resultados formam um prefixo dos itens. Cada recibo requer reserva e preserva tipo e valor. O último ordinal esgotado pode terminar em `failed` mesmo sem uma resposta 429 observada. |
| `scheduled` | Lista dos motivos JSON decodificados dos eventos `scheduled`, com `item`, `attempt`, `due` e `recovered`. A saída padrão do adaptador não inclui essa lista. É preciso observá-la separadamente no controlador da prova. |
| `now` | Segundo relativo do relógio da prova. Permite recusar uma reserva ou uma recuperação futura. |
| `calls` | Trilha externa completa e acumulada de chamadas permitidas, na ordem observada. Inclui as que retornaram 429. Exclui recusas e eventos de modelo. Aceita o formato do conector com ou sem `kind="connector"`. Omitir essa evidência tem significado diferente de informar uma lista vazia. |
| `status`, `retry_at` | Estado do cartão e prazo relativo ao relógio da prova. Um cartão `done` exige cobertura integral. O prazo do cartão `scheduled` deve coincidir com o agendamento pendente. Fora desse estado, o prazo do cartão deve ser nulo. |

Um agendamento normal exige tentativa com 429 e prazo igual ao instante da reserva mais a espera da falha sintética. Na recuperação, o instante da reserva é o limite inferior para o início da espera. O motivo do evento não comprova o instante exato da retomada. Cada nova tentativa deve respeitar o prazo anterior. Na série sem falha configurada e com espera de recuperação zero, uma reserva interrompida pode ser seguida de outra sem agendamento.

O retorno inclui as contagens `confirmados`, `reservas` e `agendamentos`, o primeiro item `pendente` ou nulo, a indicação `incerta` de reserva sem desfecho e o `prazo` do agendamento pendente ou nulo. Uma inconsistência produz `ValueError` com código fixo, sem reproduzir dados ou respostas. O resultado não escreve decisões, não distingue uma consulta executada de uma reserva sem envio por simples contagem e não substitui uma verificação de acesso por projeto.

## Evidência e limites

O ensaio executado no Windows com Python 3.12.10 passou em **24 verificações de sequências compatíveis e 94 recusas esperadas**. São verificações de listas, incluindo variações da evidência disponível sobre os mesmos dados. Algumas sequências compatíveis são ambíguas. A prova inclui o caso com dois zeros conhecidos, o item ausente, a falha explícita após o limite, os valores distintos em alpha e beta, a espera e os cortes antes ou depois da chamada.

- Cada uma das 12 reservas, 10 confirmações e 2 agendas do caso persistente foi omitida separadamente. As 24 cópias foram recusadas mesmo sem fornecer a trilha externa, mantendo a indicação de cartão concluído.
- O controlador recusou uma quarta tentativa, inversões, estruturas inesperadas, antecipação, regressão de relógio, divergências de qualidade e trocas entre zero, valor ausente e falha. A ausência de cada uma das 11 chamadas do lote transitório concluído também foi recusada.
- A conferência da trilha externa cobre projeto, tarefa, versão da fonte, ferramenta, versão da ferramenta, item, ordinal, instante e desfecho. Quando a reserva termina em recuperação ou falha por esgotamento, a chamada pode ter ocorrido ou não, como na [prova de reservas sem envio](reservas-sem-envio.md).

| Observação incompleta | Outra explicação compatível | Evidência que pode revelar a perda |
| --- | --- | --- |
| A última reserva e a consulta existem, o recibo final falta. | A queda ocorreu após a chamada e antes do commit. | Um cartão previamente concluído ou um registro independente da confirmação. Uma resposta observada no conector não comprova o commit. |
| A reserva e o recibo do último item faltam. | A fila ainda não chegou a esse item. | A consulta final na trilha do conector mostra que houve ao menos uma tentativa. Se também faltar essa trilha, o prefixo continua coerente. |
| A reserva e a chamada com 429 existem, o agendamento falta. | A queda ocorreu antes de gravar a espera. | O estado `scheduled` com prazo ainda presente denuncia a divergência. Sem ele, a reserva é incerta. |

Uma perda completa de sufixo que preserve um prefixo válido é indistinguível de uma execução legitimamente mais curta quando todas as testemunhas daquele sufixo também desaparecem. Três listas separadas preservam a ordem interna de cada lista, sem provar a intercalação exata entre comentários e eventos. Os registros de reserva e resultado não carregam o escopo completo. A origem confiável do cartão e da tarefa é uma pré-condição, especialmente se os projetos tiverem os mesmos dados. A prova verifica coerência, não autenticidade, durabilidade física nem concorrência.

## Reprodução

Em uma cópia descartável da raiz do repositório, apenas com a biblioteca padrão do Python e os quatro arquivos usados pelo roteiro, execute

```powershell
python -I -B -S ensaios/hermes_001/verificar_integridade.py
```

Base local `c7f533f` com alterações de trabalho. SHA-256 calculado com quebras de linha LF.

| Arquivo | SHA-256 |
| --- | --- |
| `wolf_engine.py` | `387e0a49b8e8c5eab6e590f1b14b76fbd635b530e835237e3b423c7c79f8db08` |
| `fixtures/estudo-001.json` | `99677a14e90b6ac511f76850d728bba527080d60539a986fac0c7ee5d2f35ce9` |
| `ensaios/hermes_001/integridade.py` | `fcd17d95325e8888686a2733d5f7825fb5274cf7130cbafe334964536c9d758d` |
| `ensaios/hermes_001/verificar_integridade.py` | `59848fb7b1139844d378f816d7db5d5f754e711ace2615f8cd5c3a72cca84f5f` |
| `ensaios/hermes_001/worker.py` (somente leitura do contrato) | `365eb7ac410f2a86450168f6eff13b8af6b409e58dc3f60734bf3e40fa44e2e6` |
