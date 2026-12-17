# Trilhas 003 e 005 · Revisão de cobertura com dois provedores simulados

**Ensaio local · 12/12/2026 · Contrato de revisão v1.** A [decisão 002](../decisoes/002-fronteiras.md) propõe perfis por agente. A pergunta desta prova é se um segundo agente encontra omissões que uma conferência de identificadores deixa passar e em quais situações a troca de provedor pode prosseguir.

**Decisão proposta.** Usar a conferência determinística para verificar cobertura. A revisão simulada encontrou as mesmas omissões, acrescentou chamadas e introduziu novos caminhos de falha. Reavaliar um segundo agente quando houver uma tarefa de interpretação, com uma referência independente de qualidade.

## Limite da revisão

O [módulo de ensaio](../../packages/missions/revisao.py) recebe apenas tuplas de IDs sintéticos previamente autorizados pelo coordenador. O escopo de organização, projeto e missão continua sob responsabilidade do chamador. Um ID como `i01` sozinho não distingue projetos. O revisor não acessa a fonte, as ferramentas ou os valores. Um item com falha ou dado ausente também precisa aparecer no relatório.

- `conferir` devolve as omissões na ordem original. Recusa duplicatas, IDs adicionais ou formato indevido.
- `revisar` compara a resposta do provedor com essa referência. O estado `ok` confirma a validade da revisão. É preciso examinar `omitidos` antes de aprovar a cobertura. O estado `revisao` impede a aprovação, mesmo com lista vazia.
- A saída registra somente o estado, os IDs omitidos, a contagem de chamadas, o provedor e as tentativas com número, provedor e desfecho. Política desconhecida ou alternativa igual à origem gera erro. Evidências inválidas ou limite zero impedem o despacho.

| Perfil | Resposta aceita | Falha injetada após a saída |
| --- | --- | --- |
| `direto` | Objeto com a lista exata de omissões | Lista nula exige revisão |
| `eventos` | Omissões acumuladas e fim confirmado | Erro final descarta todo o progresso |

Os [testes](../../tests/test_revisao.py) repetem as trocas nas duas direções. Uma chamada corresponde a uma unidade sintética de orçamento, inclusive quando expira. Não há serviço remoto, preço, estimativa de tokens ou cobrança de API.

| Situação | Chamadas | Resultado observado |
| --- | ---: | --- |
| Sucesso inicial | 1 | Resultado conferido. A alternativa não é usada. |
| Cota simulada do modelo ou tempo esgotado antes de saída, sem alternativa ou sem saldo restante | 1 | Revisão necessária. |
| Mesmas falhas com alternativa autorizada e saldo | 2 | A segunda tentativa usa a outra configuração. |
| Retorno tardio da primeira após a troca | 2 | O retorno antigo é descartado mesmo se a segunda resposta falhar. |
| Resposta inválida, campo adicional, omissão inventada ou erro terminal | 1 | Sem repetição após saída. |

O teste de cota pressupõe dois provedores fictícios com limites independentes e troca autorizada pelo chamador. O HTTP 429 do conector na [Issue #1](../estudo-001.md) é tratado separadamente. A revisão não redefine o prazo nem o orçamento da coleta. Uma cota de serviço real, tarifa incerta ou timeout com efeitos pendentes exigiria reconciliação. A ordem das respostas atrasadas é simulada em memória. Não há prova de concorrência ou de persistência da revisão neste módulo.

## Resultado e reprodução

Windows, Python 3.12.10, biblioteca padrão em cópia temporária descartável com ambiente reduzido. A [fixture do estudo 001](../../fixtures/estudo-001.json) forneceu somente os dez IDs de alpha ao revisor. O teste gerou todas as 1.024 combinações de presença, inclusive nenhuma e todas as evidências, e inverteu a ordem de entrada. Cada perfil e o verificador detectaram as 5.120 omissões acumuladas sem falso positivo. Os oito testes passaram.

| Caminho | Chamadas por rodada | Rodada 1, ms | Rodada 2, ms | Rodada 3, ms | Mediana, ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Conferência local | 0 | 70,574 | 65,379 | 72,521 | 70,574 |
| Direto com conferência | 1.024 | 114,948 | 103,982 | 81,905 | 103,982 |
| Eventos com conferência | 1.024 | 98,745 | 99,096 | 82,990 | 98,745 |

Cada medição cobre 1.024 combinações sem falha, variando a ordem dos três caminhos por rodada. Inclui validação, simulação e contagem, exclui iniciar Python, abrir a fixture e montar a entrada. Há variação de carga no host. Estes tempos não estimam latência de inferência ou desempenho empresarial.

Em uma cópia descartável sem credenciais, executar na raiz do projeto.

```powershell
python -E -s -S -B -m unittest -v tests.test_revisao
python -E -s -S -B -c "from tests.test_revisao import medir; medir()"
```
