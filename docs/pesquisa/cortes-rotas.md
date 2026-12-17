# Quedas durante a troca de provedor antes do primeiro envio

**WOLF 0.18.0 · 12/12/2026 · proposta** · [Estudo 001](../estudo-001.md)

O [ensaio de retomada](../../ensaios/cortes_rotas.py) interrompeu seis processos no mesmo volume. Cada troca confirmada deixou uma única decisão e uma única conclusão de auditoria. A troca do segundo especialista preservou o recibo do primeiro e a consulta que aguardava resposta. Das três tentativas disponíveis, a equipe consumiu duas, uma por parecer. A aprovação conservou o saldo de uma tentativa.

## Decisões e resultados

Um supervisor escolheu a alternativa de Integridade antes da primeira reserva. O operador solicitou um único passo. Com o parecer de Integridade confirmado, o supervisor trocou o provedor de Variação. Só então o operador mandou processar o restante e encaminhou a revisão para aprovação.

Os números abaixo são cumulativos. Cada linha corresponde a um processo encerrado com `SIGKILL` e saída 137. Uma segunda conexão abriu o índice SQLite para leitura no ponto de corte. O processo seguinte conferiu no mesmo volume o identificador do pedido, os eventos da rodada e a auditoria das decisões. A coluna de conclusões conta somente as duas decisões de rota e a aprovação.

| Decisão | Instante do corte | Formato do índice | Trocas | Reservas | Saldo | Conclusões |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Integridade, de ACP para processo | Antes do commit | 10 | 0 | 0 | 3 | 0 |
| Integridade, de ACP para processo | Após o commit | 30 | 1 | 0 | 3 | 1 |
| Variação, de local para ACP | Antes do commit | 30 | 1 | 1 | 2 | 1 |
| Variação, de local para ACP | Após o commit | 30 | 2 | 1 | 2 | 2 |
| Aprovação | Antes do commit | 30 | 2 | 2 | 1 | 2 |
| Aprovação | Após o commit | 30 | 2 | 2 | 1 | 3 |

Em cada corte anterior ao commit, o pedido permaneceu válido e a auditoria daquele envio registrou apenas `iniciada`. O ensaio reenviou explicitamente o pedido. Após o commit, o novo envio já aparecia como concluído e o pedido antigo foi recusado tanto para repetir a decisão quanto para avançar um passo. A mesma decisão também foi recusada com o pedido atualizado. Nenhuma retomada disparou um especialista por conta própria.

A [fila](../../packages/orchestration/fila.py) registra a abertura da ação separadamente. A [revisão](../../packages/agents/analise.py) grava o evento e a conclusão na mesma transação. Na primeira troca, também gravou a mudança de formato do índice protegido de 10 para 30. O formato inicial decorre da [publicação da equipe com triagem](../../packages/agents/times.py). O ensaio verificou a integridade do índice e suas chaves estrangeiras em cada leitura independente.

## O que persistiu

A preparação aprovou os três catálogos sintéticos [anterior](../../fixtures/catalogo-exemplo.csv), [atual](../../fixtures/catalogo-revisao.csv) e [histórico](../../fixtures/catalogo-base.csv). Foram dez leituras e uma consolidação por relatório. As verificações seguintes monitoraram o importador de CSV e o conector de leitura. Nenhum dos dois recebeu outra chamada. O ensaio comparou um resumo SHA-256 dos pedidos e resultados das três fontes, da equipe publicada, das tentativas, dos achados e das consultas. Esse resumo permaneceu igual em todas as comparações entre o corte e a respectiva retomada.

A rodada usou a versão 1 da equipe, com triagem Bayes para Integridade e Vizinhos para Variação. Antes da primeira decisão, o gestor publicou uma versão 2 sem alternativas e com limite de quatro tentativas. A rodada conservou os perfis, o limite e as alternativas da versão 1. O [controle das tentativas](../../packages/agents/roteamento.py) atribuiu uma reserva confirmada a cada provedor escolhido, sem falhas ou registros sem recibo.

O monitor observou um despacho para o processo local de Integridade e um para o adaptador ACP simulado de Variação, com uma classificação por especialista. A [consulta histórica](../../packages/orchestration/consultas.py) de `SKU-006` preservou a distinção entre o dado ausente no relatório anterior e o valor 8 na base. Variação recebeu a referência interna e o par de valores 8 e 2, respondeu com o motivo `queda` e a revisão terminou com cinco achados. As duas reservas e os dois recibos puderam ser conferidos individualmente após a aprovação.

A cada reabertura, o ensaio verificou a recusa do acesso sem autenticação. Gestor e operador tentaram as seis ações reservadas ao supervisor. As doze recusas constaram na auditoria. O supervisor também teve pedidos negados ao selecionar uma rodada inexistente, dirigir a troca ao outro especialista ou tentar redirecionar após a aprovação.

## Reprodução

Na raiz do repositório, com Python e a imagem Linux da [suíte local](../../ensaios/validar.py) já disponível no Docker, execute

```powershell
python -I -B -S ensaios/cortes_rotas.py
```

O comando confere os hashes dos CSV, gera o [aplicativo](../../scripts/empacotar.py) em pasta temporária e monta as entradas somente para leitura. Os sete contêineres usam o mesmo volume descartável, sem rede externa, com usuário sem privilégios, limite de uma CPU, 128 MiB e até 32 processos. As três senhas aleatórias são exclusivas do ensaio e entram pela entrada padrão. O último contêiner saiu com código zero e o controlador conferiu a remoção do volume.

| Identificação | Valor |
| --- | --- |
| Base com alterações locais | `c7f533f` |
| Ambiente nos contêineres | Python 3.12.12 e SQLite 3.46.1 |
| SHA-256 de `WOLF.pyzw` 0.18.0 | `11b41c63410c3f326984c6d3e97a568995a0c63dc1d72964a4d95b70818af42d` |
| SHA-256 de `cortes_rotas.py` com finais LF | `3e1a4d103340aae0e067bd30f0f77a8c078a9402a3e82b349361cf7b22c3c06c` |

Após a mudança na validação do histórico, repetimos o ensaio com o aplicativo identificado acima. As contagens dos seis cortes coincidiram com as da execução anterior. Na última reabertura, o supervisor tinha três decisões concluídas e a auditoria registrava doze recusas por papel. As 30 leituras iniciais, os dois recibos e uma tentativa disponível foram preservados, sem releituras.

A prova cobre quedas de processo nas duas fronteiras de commit, em um projeto protegido sem treino publicado. Ficam fora do ensaio a recuperação de envios incertos, a concorrência entre supervisores, a falha física do disco, a perda do volume e o uso de provedores externos. É uma verificação complementar aos seis cenários de coleta da Issue #1.
