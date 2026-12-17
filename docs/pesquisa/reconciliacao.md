# Recuperação do recibo de revisão

**Ensaio local · 12/12/2026 · Trilhas 005, 007 e 008.** A [decisão 003](../decisoes/003-missao-local.md) registrou uma queda depois da revisão que deixava o consumo desconhecido. Esta prova permite que o supervisor recupere a resposta já entregue, sem repetir a tarefa. A consulta ao provedor é simulada em SQLite.

## Operação

1. O [fluxo da missão](../../packages/missions/fluxo.py) vincula a reserva ao plano, organização, projeto, tarefa, versão da fonte, responsável, revisão corrente, instante e resumo dos resultados. Persiste `incerta` antes da saída. Nesse ponto tanto chamadas quanto unidades ficam nulas.
2. O [provedor simulado](../../packages/missions/recibos.py) usa outro arquivo SQLite na mesma partição. Uma transação de escrita verifica a chave antes de emitir a revisão. Uma entrega já registrada recusa novo disparo. O fluxo guarda o SHA-256 do recibo esperado. Só o banco do provedor guarda o recibo entregue, com a saída estruturada e a série de tentativas.
3. Na execução normal, o commit do provedor precede a confirmação do fluxo. Se o processo cair, a missão permanece `incerta`. O modo automático para. Somente o supervisor pode solicitar `reconciliar` ou `cancelar`, com o pedido da revisão atual. O relógio não pode regredir.
4. A consulta abre o registro do provedor para leitura. Confere escopo, reserva, resumo dos dados coletados e integridade do recibo. O registro válido recupera tentativas, consumo e omissões. Uma resposta bem formada passa a `conferida` e ainda exige consolidação e aprovação. Um recibo de revisão malsucedida contabiliza consumo e vai para `revisao`, sem liberar a conclusão.
5. A falta de recibo ou divergência preserva `incerta` e consumo desconhecido. É possível consultar novamente com o pedido atualizado. O operador pode cancelar. Um pedido antigo, uma missão já cancelada ou um prazo vencido não autorizam nova entrega.

## Limites independentes

| Controle | Política local |
| --- | --- |
| Chamadas | `Plano.limite` aceita de 0 a 2. Existe no máximo uma alternativa previamente definida. |
| Unidades sintéticas | `Plano.teto_unidades` aceita de 0 a 3. Cada disparo de `direto` custa 1 e de `eventos` custa 2, inclusive em timeout. A verificação determinística custa zero. |
| Ordem | [O cálculo](../../packages/missions/revisao.py) permite só as tentativas consecutivas que cabem nos dois limites. Se o titular excede o orçamento, não se despacha outro perfil em seu lugar. |
| Prazo | O instante e o prazo aceitam segundos inteiros até 2⁴⁰. A validade da aprovação vai de 1 a 3.600 segundos e nunca ultrapassa o prazo da missão. Os padrões de 3 unidades e 5 segundos preservam o resumo do plano v1. |

A cota de leitura da fonte permanece separada do custo do revisor. Esta extensão substitui a contagem de chamadas como única medida de orçamento usada na [prova anterior](prova-005.md). As unidades só representam os pesos do experimento.

## Evidência reproduzível

Em uma cópia temporária com ambiente mínimo e biblioteca padrão, execute a partir da raiz.

```powershell
python -E -s -S -B -m unittest -v tests.test_missao tests.test_revisao tests.test_reconciliacao
```

Em Windows com Python 3.12.10 e SQLite 3.49.1, os 25 testes dos três módulos passaram em 39,499 s, incluindo nove testes novos de reconciliação e limites.

A [prova integrada](../../tests/test_missao.py) termina o processo por `os._exit(73)` nos dois pontos abaixo e abre novamente a mesma partição. Usa o projeto alpha da [fixture original](../../fixtures/estudo-001.json), sem 429, adaptador por eventos e revisão delegada. A reconciliação acontece no instante 11 após o corte em 10.

| Ponto de interrupção | Resultado depois da consulta do supervisor |
| --- | --- |
| `antes_recibo_revisao`, após a emissão e antes de inserir o recibo | Dez leituras confirmadas. Estado incerto, recibo ausente, chamadas e unidades desconhecidas, sem repetição. |
| `apos_revisao`, após o commit do provedor e antes da confirmação da missão | Dez leituras preservadas, uma chamada de revisão, duas unidades e uma consolidação após o avanço seguinte. |

Os [testes de reconciliação](../../tests/test_reconciliacao.py) cobrem ainda o timeout seguido de alternativa, com duas chamadas e três unidades. Com teto de duas unidades ocorre apenas a primeira chamada de `eventos`. Recibos adulterados ou de outro escopo, evidências alteradas, papel indevido, entrega repetida e relógio regressivo não liberam o relatório. A trilha registra a recusa sem copiar entradas externas. O [verificador Docker](../../ensaios/cortes_missao.py) contém os mesmos dois cortes com `SIGKILL` para cada adaptador.

**Limites.** O papel vem do controlador local. Os hashes detectam divergências entre os dois registros e pressupõem integridade do banco da missão. Uma pessoa com acesso de escrita aos dois arquivos poderia alterá-los em conjunto. Não há autenticação remota, assinatura do provedor, estimativa de preço nem recuperação demonstrada para perda do disco. Uma integração real exigiria que o próprio serviço reconhecesse a chave e permitisse verificar o consumo.
