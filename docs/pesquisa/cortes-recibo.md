# Queda entre o recibo de uma leitura e a confirmação da cota

**WOLF 0.20.0 · 12/12/2026 · proposta** · [Estudo 001](../estudo-001.md) · [Decisão 001](../decisoes/001-executor.md)

O [ensaio de durabilidade](../../ensaios/cortes_recibo.py) interrompeu 17 processos no mesmo volume. A supervisão recuperou cinco respostas validadas que ainda ocupavam uma vaga na cota. Cada recuperação registrou uma decisão na missão e uma conclusão na auditoria. A confirmação da cota preservou o instante da leitura original. Em dois controles sem recibo válido, a fila manteve a vaga ocupada e recusou a recuperação.

## O que foi medido

Cada caso usou uma pasta própria com duas missões autorizadas no mesmo projeto sintético `alpha`. A missão `batch-01` sofreu as interrupções. A missão `outra` recebeu os mesmos dez identificadores, sem falha, usando a mesma cota. A tabela conta as chamadas físicas do conector, inclusive os HTTP 429. A cota permitia 30 consultas em dez segundos. Os casos terminaram dentro dessa janela.

| Caso | Cortes | Recuperações | Leituras de batch-01 | Leituras de outra | Resultados únicos por missão | Saldo comum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 429 transitório em i05 | 3 | 1 | 11 | 10 | 10 e 10 | 9 |
| 429 permanente em i05 | 9 | 3 | 12 | 10 | 10 e 10 | 8 |
| Zero em i02 | 3 | 1 | 10 | 10 | 10 e 10 | 10 |

Nos três casos, o monitor do conector e as trilhas das duas missões concordaram sobre missão, item, tentativa e instante. As 63 chamadas produziram 60 resultados distintos nos respectivos escopos. As três chamadas adicionais foram as novas tentativas permitidas para i05. Nenhum item com resultado confirmado foi relido. Cada lote teve uma única consolidação e preservou o estado ao reenviar a mesma entrada após a aprovação.

O valor zero de i02 permaneceu `known`. O valor ausente de i06 permaneceu `missing`. No 429 permanente, a terceira tentativa de i05 terminou em `failed`, com valor nulo e lote parcial. A outra missão obteve o valor conhecido de i05. A comparação usou o resumo dos resultados completos, com qualidade e valor, calculado separadamente para cada missão.

## O que outra conexão viu

A [prova da versão 0.19](cortes-leitura.md) começa com a cota já confirmada. Aqui a interrupção ocorre um passo antes. A [missão](../../packages/missions/fluxo.py) já persistiu um resumo da resposta validada pelo [executor](../../wolf_engine.py). A cota ainda está pendente. O verificador recalculou o resumo com a identificação do plano, o evento de leitura e o prazo.

| Ponto de interrupção | Missão | Cota | Auditoria da recuperação |
| --- | --- | --- | --- |
| `after_receipt` | Recibo válido, tentativa reservada | Pendente | Sem decisão para essa leitura |
| `antes_commit` | Mesmo recibo, tentativa ainda reservada | Pendente | Início do envio, sem conclusão |
| `apos_commit` | Decisão registrada, tentativa confirmada, recibo temporário removido | Encerrada como `ok` ou `429` | Uma conclusão pelo supervisor |

No projeto protegido, a recuperação anexou o índice e o banco da cota à conexão da missão com `ATTACH DATABASE`. Uma transação gravou a decisão, a tentativa, o eventual resultado, a confirmação da cota e a conclusão da auditoria. A abertura do envio já estava gravada no índice.

Em cada barreira, o verificador abriu conexões SQLite independentes para o índice, a [cota](../../packages/missions/cotas.py) e os dois bancos de missão. Conferiu integridade, chaves estrangeiras e ausência de tentativas da concorrente. Na reabertura, comparou o resumo SHA-256 do fluxo principal, seus eventos, resultados e tentativas, a auditoria de recuperação do índice e as reservas e o bloqueio da cota. Os estados observados em cada corte permaneceram iguais na retomada.

A [coleta](../../packages/orchestration/coleta.py) indicou origem `antes_cota` e situação `pendente`. A [fila](../../packages/orchestration/fila.py) recusou processar a missão antes da decisão, recuperar pelo operador, reconciliar a cota por outra ação e aplicar o comprovante na missão vizinha.

Nenhuma das duas missões apareceu como elegível para o lote enquanto a cota estava pendente. A execução da seleção foi recusada e o avanço pela fila não disparou nenhuma leitura. Antes do commit, o mesmo pedido e comprovante continuaram válidos e o ensaio os reenviou explicitamente. Após o commit, o pedido antigo foi recusado. Nas tentativas 2 e 3 do erro permanente, a supervisão também tentou intercambiar os pedidos e comprovantes de duas tentativas consecutivas. Nenhuma combinação incorreta foi aceita.

## Disputa pela cota e prazo do 429

Os instantes são segundos lógicos. Enquanto a cota estava pendente, a concorrente tentou processar e foi recusada. A recuperação foi interrompida um segundo depois da consulta e confirmada no segundo seguinte. Após confirmar cada 429, a concorrente voltou a disputar a vaga, recebeu o prazo original e ficou em espera sem reservar, consultar ou gastar cota.

| Resposta de i05 | Consulta | Decisão confirmada e concorrente em espera | Próximo avanço |
| --- | ---: | ---: | --- |
| Transitória, tentativa 1 | 0 | 2 | Concorrente e nova consulta de i05 em 3 |
| Permanente, tentativa 1 | 0 | 2 | Segunda tentativa de i05 em 3 |
| Permanente, tentativa 2 | 3 | 5 | Terceira tentativa de i05 em 6 |
| Permanente, tentativa 3 | 6 | 8 | Concorrente e consulta de i06 em 9 |

Nos instantes 3 e 6 do erro permanente, o roteiro deu a vez ao lote principal e ele recebeu novo 429. Na liberação final de cada caso, o roteiro processou a concorrente primeiro e prosseguiu com o lote interrompido no mesmo segundo lógico. No caso do zero, a cota ficou livre com a decisão no instante 2. O ensaio alternou as missões de forma determinística. Não houve dois escritores simultâneos.

## Dois controles sem recibo válido

Os dois casos adicionais interromperam a primeira resposta 429 de i05. Em um, o monitor terminou o processo após o retorno do conector e antes da validação pelo executor. No outro, o corte `before_receipt` ocorreu após a validação e antes da persistência do recibo. Em cada controle, havia cinco leituras na trilha, quatro resultados confirmados e uma cota pendente. O resumo correspondente à quinta resposta ainda não estava gravado. O recibo temporário de i04 também já tinha sido removido, no mesmo commit em que a missão registrou a consulta de i05.

Em ambos, a fila ofereceu à supervisão somente `reconciliar_cota`. A tentativa de recuperação foi recusada. O controle encerrou nessa condição e não tentou repetir a consulta. A [prova de reconciliação](cortes-cota.md) examina a continuação desse fluxo.

## Reprodução

Na raiz do repositório, com Python e a imagem Linux da [suíte local](../../ensaios/validar.py) já disponível no Docker, execute

```powershell
python -I -B -S ensaios/cortes_recibo.py
```

O controlador confere os [dados sintéticos](../../fixtures/estudo-001.json), gera o [aplicativo](../../scripts/empacotar.py) e monta a sonda e o aplicativo somente para leitura. O gabarito permanece fora dos contêineres. O ensaio usa contas locais descartáveis com senhas aleatórias, sem perfil pessoal ou rede externa. Dos 22 contêineres, 17 terminaram com código 137 por `SIGKILL` e cinco com código zero após as verificações. O controlador verificou a remoção do volume.

| Identificação | Valor |
| --- | --- |
| Base com alterações locais | `c7f533f` |
| Ambiente nos contêineres | Python 3.12.12 e SQLite 3.46.1 |
| SHA-256 de `WOLF.pyzw` 0.20.0 | `9d3bcd64432d9ea63d10e104b9fb894489e678ef70259d926b44e57d4ab80a73` |
| SHA-256 de `cortes_recibo.py` com finais LF | `545db94aa2d20301cae3ac08654a658a63ce9f26dc9fdcd0ee5cbd64f5d56293` |

A prova depende da projeção sintética imutável para recuperar o valor. A intervenção é explícita. Permanecem fora do ensaio a interrupção dentro do commit físico do SQLite, perda do volume, corrupção de disco, fontes externas e recuperação automática. Os cinco casos complementam os seis cenários de coleta da Issue #1.
