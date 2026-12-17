# Recuperar uma leitura confirmada pela cota após a queda do executor

**WOLF 0.19.0 · 12/12/2026 · proposta** · [Estudo 001](../estudo-001.md) · [Decisão 001](../decisoes/001-executor.md)

O [ensaio](../../ensaios/cortes_leitura.py) interrompeu 22 processos no mesmo volume. Em sete leituras, a fonte já tinha respondido e a cota estava confirmada, mas o executor ainda não havia confirmado o resultado ou a espera. A supervisão recuperou as sete sem nova consulta e sem novo débito de cota. Em um caso de controle, o processo caiu antes do envio. A fila recusou a recuperação e manteve a reserva pendente.

## Resultados

Cada caso começou com a mesma missão sintética `alpha / batch-01 / v1`, em uma pasta própria. A coluna de leituras conta chamadas ao conector, inclusive as que retornaram HTTP 429. A coluna de recuperações conta as decisões confirmadas, excluindo a autorização inicial e a aprovação do relatório.

| Caso | Cortes | Recuperações | Leituras | Resultados finais | Observação |
| --- | ---: | ---: | ---: | ---: | --- |
| Valor de i05 | 3 | 1 | 10 | 10 | `known`, valor 1 |
| Zero em i02 | 3 | 1 | 10 | 10 | `known`, valor 0 |
| Ausência em i06 | 3 | 1 | 10 | 10 | `missing`, valor nulo |
| 429 transitório em i05 | 3 | 1 | 11 | 10 | Nova tentativa em 3, valor 1 |
| 429 permanente em i05 | 9 | 3 | 12 | 10 | `failed`, valor nulo, lote parcial |
| Antes do envio de i05 | 1 | 0 | 4 | 4 | Cinco reservas, uma pendente |

Os cinco lotes terminados somaram 53 leituras e 50 resultados únicos nas respectivas missões. Cada lote teve uma consolidação. Reenviar a mesma missão após a aprovação preservou o estado. O monitor de chamadas e a trilha concordaram sobre cada item, tentativa e instante. Nenhum item com resultado confirmado foi relido. As três leituras adicionais foram as repetições permitidas de i05 depois dos 429. O controle com cota pendente encerrou o ensaio antes da reconciliação.

## O prazo da fonte sobreviveu

Os instantes abaixo são segundos de relógio lógico. Para cada 429, o supervisor iniciou a recuperação um segundo depois da consulta. O processo caiu antes de confirmar a decisão. No segundo seguinte, outro processo reenviou o mesmo pedido com o mesmo comprovante e caiu após o commit. A reabertura nesse instante recusou o processamento manual e o avanço pela fila. O operador pôde prosseguir no prazo original da fonte.

| Caso e tentativa de i05 | Consulta | Corte antes do commit da decisão | Decisão confirmada e avanço negado | Próxima leitura |
| --- | ---: | ---: | ---: | --- |
| Transitório, 1 | 0 | 1 | 2 | i05 em 3 |
| Permanente, 1 | 0 | 1 | 2 | i05 em 3 |
| Permanente, 2 | 3 | 4 | 5 | i05 em 6 |
| Permanente, 3 | 6 | 7 | 8 | i06 em 9 |

A terceira resposta 429 encerrou i05 com falha. Não houve quarta tentativa. O bloqueio da [cota compartilhada](../../packages/missions/cotas.py) continuou valendo para o item seguinte até 9. Nos três casos sem 429, a leitura recuperada entrou no relatório e o operador avançou para o item seguinte no instante 2.

## Evidência por transação

1. No ponto `before_commit` do [executor](../../wolf_engine.py), outra conexão SQLite viu a tentativa como `reserved`, sem prazo nem resultado para aquele item. A [trilha da missão](../../packages/missions/fluxo.py) já continha o desfecho da consulta e a cota já tinha o recibo `ok` ou `429`.
2. No ponto `antes_commit` da [recuperação](../../packages/orchestration/coleta.py), a auditoria do índice mostrava o início do envio. A tentativa continuava reservada. A decisão da supervisão ainda não aparecia na missão.
3. No ponto `apos_commit`, a missão tinha um único evento `recuperar_leitura` para aquela tentativa e o índice tinha uma única conclusão correspondente. A tentativa guardava o desfecho e o prazo, quando aplicável. Um 429 com nova tentativa disponível continuou sem resultado final.

A [fila](../../packages/orchestration/fila.py) verifica o papel do usuário. A rotina de recuperação abre a transação no banco da missão e anexa o índice protegido com `ATTACH DATABASE` para registrar a conclusão. O banco da cota já tinha a resposta e permaneceu separado dessa transação. O verificador leu os três bancos em conexões independentes. Após cada interrupção, comparou o resumo SHA-256 do fluxo, trilha, auditoria de recuperação, reservas, tentativas e resultados com o observado no ponto de corte. Conferiu também a integridade e as chaves estrangeiras.

A conta de operador foi recusada nas sete recuperações. A conta de supervisor recebeu recusas para comprovante alterado, pedido já utilizado e reaproveitamento de comprovante com o pedido atualizado. Nas tentativas 2 e 3 do 429 permanente, uma nova leitura já podia ser recuperada. O teste cruzou o pedido anterior com o comprovante atual e o pedido atual com o comprovante anterior. Ambas as combinações foram recusadas.

No controle `before_call`, a missão tinha uma reserva para i05 e nenhuma leitura daquele item. A única ação de supervisão oferecida foi `reconciliar_cota`. O teste tentou recuperar com uma sequência de 64 zeros e verificou a recusa, a ausência de nova decisão e a manutenção do bloqueio. A [prova de reconciliação da cota](cortes-cota.md) cobre a continuação desse fluxo.

## Reprodução

Na raiz do repositório, com Python e a imagem Linux da [suíte local](../../ensaios/validar.py) já disponível no Docker, execute

```powershell
python -I -B -S ensaios/cortes_leitura.py
```

O controlador verifica os [dados sintéticos](../../fixtures/estudo-001.json), gera o [aplicativo](../../scripts/empacotar.py) em pasta temporária e mantém o gabarito fora dos contêineres. Os 28 contêineres usam o mesmo volume descartável, usuário sem privilégios, entradas somente para leitura e nenhuma rede externa. As contas são locais, com senhas aleatórias exclusivas do ensaio. Houve 22 saídas 137 após `SIGKILL` e seis saídas zero nas verificações finais. O controlador conferiu a remoção do volume.

| Identificação | Valor |
| --- | --- |
| Base com alterações locais | `c7f533f` |
| Ambiente nos contêineres | Python 3.12.12 e SQLite 3.46.1 |
| SHA-256 de `WOLF.pyzw` 0.19.0 | `8b91182e838f633299364db1530cb01c66dc90ca5eb76576d397a71d680e2553` |
| SHA-256 de `cortes_leitura.py` com finais LF | `27667c4fc0513a3434c287451bbf15964649baa880cf527c9f38a0e2e3b01cdd` |
| SHA-256 da referência de entrada com finais CRLF | `ef96400361338d08e84801d7c2b63c34f5a11a37e99acca7bab8f936f9677aba` |

**Limites.** O valor recuperado vem da projeção sintética imutável. Um recibo `ok` sem o valor original não bastaria para reconstruir uma resposta de fonte mutável. O ensaio cobre intervenção explícita em projetos protegidos, nas fronteiras do commit. Ficam fora da prova a interrupção dentro do commit físico do SQLite, perda de disco, fontes CSV ou remotas e execução sem intervenção. A [disputa entre supervisores](../decisoes/022-recuperar-leitura.md#dois-supervisores-com-o-mesmo-pedido) foi testada separadamente no Windows. Estes casos complementam os critérios da Issue #1.
