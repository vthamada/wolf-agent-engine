# Disputa e perda de processo durante a preparação de Variação

**WOLF 0.21.0 · 12/12/2026 · proposta** · [Estudo 001](../estudo-001.md)

**A reserva passou a separar dois caminhos de retomada.** Antes dela, a perda do processo ou da autorização manteve o pedido válido e o saldo intacto. Depois dela, o encerramento sem recibo exigiu decisão de supervisão, mesmo no caso em que o [ensaio](../../ensaios/disputa_preparo.py) observou zero envios. Com o segundo parecer confirmado, bastou consolidar. Nenhuma reabertura disparou um especialista.

## Resultado observado

A equipe sintética começou com teto de três tentativas. Integridade já tinha consumido uma, confirmado um parecer local e deixado uma consulta histórica para Variação. O perfil de Variação previa Hermes e uma alternativa local. As duas colunas numéricas iniciais contam só as reservas e envios **de Variação até a barreira**. O último campo mostra o saldo após a aprovação.

| Interrupção | Reservas | Envios simulados | Reabertura e saldo | Retomada por comando explícito | Saldo final |
| --- | ---: | ---: | --- | --- | ---: |
| Encerramento durante o preparo | 0 | 0 | `pronta`, 2 | Um envio simulado de Variação | 1 |
| Encerramento entre reserva e envio | 1 | 0 | `incerta`, 1 | Supervisor resolveu e operador usou a alternativa local | 0 |
| Encerramento após o commit do parecer | 1 | 1 | `pronta`, 1 | Somente consolidação | 1 |
| Revogação durante o preparo | 0 | 0 | `pronta`, 2 | Um envio simulado de Variação | 1 |
| Revogação após o envio e antes do retorno | 1 | 1 | `incerta`, 1 | Supervisor resolveu e operador usou a alternativa local | 0 |

Nas revogações o gestor suspendeu e reativou a conta do primeiro operador enquanto o processo estava parado. A [sessão antiga](../../packages/security/acesso.py) continuou inválida. O operador perdeu tanto a autorização para agir quanto a de ler. A [revisão](../../packages/agents/analise.py) recusou a reserva no primeiro caso e descartou a entrega no segundo. Quando restou uma tentativa incerta, o operador ficou impedido de processar e de resolver. A [política das rotas](../../packages/agents/roteamento.py) conservou o débito sem recibo. A segunda resolução com o mesmo pedido foi recusada.

Todas as aprovações preservaram a primeira tentativa inteira e terminaram com dois pareceres confirmados e cinco achados. A consulta interna de `SKU-006` foi respondida com `queda`, usando a base histórica aprovada. Os dois processos monitoraram o importador e o conector, com zero novas consultas aos CSV ou leituras no conector. Os seis relatórios conservaram seus pedidos, resultados, dez leituras e uma consolidação por relatório.

## O que a segunda instância viu

Nos quatro casos em que o transporte ficou parado, a [posse do par](../../packages/orchestration/turnos.py) apareceu como `preparando` antes da reserva e `executando` depois dela, tanto na lista quanto no detalhe. A alternativa ficou indisponível. Em cada disputa, a [fila](../../packages/orchestration/fila.py) recusou cinco operações com `WorkerBusy` — passo, processamento, resolução, cancelamento e troca de rota. Foi possível criar a revisão de outro par no mesmo projeto. Um segundo projeto com os mesmos códigos de missão manteve a rodada original. Pedidos trocados entre projetos foram recusados e o recibo do primeiro parecer de um projeto não pôde ser conferido no outro.

No corte após o commit, a instância em execução ainda retinha a trava geral. Em todos os casos, conexões SQLite independentes em modo de leitura verificaram os eventos, o pedido e a integridade do índice antes e depois da interrupção. O resumo dos dados da rodada permaneceu idêntico entre essas leituras. Depois da reserva, o pedido anterior à reserva já não permitia avançar.

**Limite da auditoria.** Nas três mortes abruptas, a ação operacional `analise_passo` do primeiro operador deixou apenas `iniciada`, inclusive após gravar o recibo. Nas duas revogações houve `iniciada` e `negada`. Para distinguir os dois pareceres confirmados de uma reserva sem recibo, é preciso conferir o histórico da rodada. Repetir a ação com base apenas na ausência de `concluida` seria incorreto.

## Reprodução e limites

**Atualização de 13/12/2026.** O resultado acima descreve a 0.21. O roteiro do checkout atual exige a [correção da 0.22](../decisoes/025-auditoria.md). Para observar as duas versões com o mesmo corte após o segundo parecer, execute `python -I -B -S ensaios/migracao_auditoria.py .\WOLF-0.21.0.pyzw --janela` com o aplicativo anterior verificado.

Na raiz do repositório, execute

```powershell
python -I -B -S ensaios/disputa_preparo.py
```

O [empacotador](../../scripts/empacotar.py) gerou o aplicativo em memória. O ensaio verificou os catálogos de [base](../../fixtures/catalogo-base.csv), [exemplo](../../fixtures/catalogo-exemplo.csv) e [revisão](../../fixtures/catalogo-revisao.csv) e preparou os projetos em um processo descartável numa pasta temporária. Cada caso recebeu uma cópia dos bancos já fechados, sem os CSV. Os dois participantes usaram o mesmo índice durante a disputa e a retomada. As senhas aleatórias foram exclusivas da prova. O segundo processo recebeu a sua pela entrada padrão. Os diretórios de perfil e temporários apontaram para a pasta do ensaio.

O checkout local partiu de `c7f533f`, com as mudanças da versão em teste ainda sem commit. A execução ocorreu em Windows com Python 3.12.10 e SQLite 3.49.1. O primeiro ciclo com o aplicativo `1bf584fd536cb1f4bb54014e2dd5190815b59a447e102c57a467abda0c2b384d` preparou os relatórios a cada caso. O ciclo final, com o aplicativo `7b9854770e679b8e9231c773cd6d62b7a9163faf97df0765759562c3ce9b463d` e o roteiro `52a2515e5e5e9a0693719ea4171de0aaf164ab1723b53b242352ea16a643f326` em LF, repetiu os cinco resultados.

Os encerramentos usaram `Popen.kill()` em barreiras sincronizadas. O [canal preparável](../../packages/core/execucao.py) recebeu um transporte em memória, com resposta calculada pelo [analista sintético](../../extensions/local/analistas.py). A prova exercitou o controle de tentativas do WOLF com relógio lógico fixo e sem serviço externo. Não mediu o protocolo em um processo Hermes real, expiração por tempo, cobrança, interrupção de energia ou disponibilidade distribuída.
