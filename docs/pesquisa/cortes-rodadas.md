# Decisões de revisão após seis interrupções no mesmo volume

**WOLF 0.15.0 · 12/12/2026 · proposta** · [Estudo 001](../estudo-001.md)

O [ensaio de recuperação](../../ensaios/cortes_rodadas.py) encontrou uma diferença entre o histórico da rodada e a auditoria de acesso. Sob interrupção imediatamente após cada commit de decisão, a versão 0.14.0 preservou as três decisões da supervisão, mas deixou cada operação com apenas o registro de início. A versão 0.15.0 gravou uma conclusão de auditoria junto com cada decisão. O teste não executou uma reconciliação retroativa de registros antigos.

## Caso sintético

O teste importou os dez itens do [catálogo anterior](../../fixtures/catalogo-exemplo.csv) e os dez do [catálogo atual](../../fixtures/catalogo-revisao.csv). O par reúne onze identificadores distintos. Os dois relatórios foram aprovados antes do teste de revisão. O projeto foi protegido com contas descartáveis e as revisões passaram a usar papéis separados de operador e supervisor.

| Rodada | Integridade | Variação | Achados automáticos |
| --- | --- | --- | ---: |
| 1, referência aprovada | Cadastro em ACP simulado | Limiar em processo local | 5 |
| 2, candidata | Cobertura em processo local | Limiar em ACP simulado | 4 |

A única mudança de regra foi a troca de Cadastro por Cobertura. Na referência, o novo item `SKU-011` tinha prioridade humana alta. A candidata deixou esse item de fora. Cada rodada usou duas das três tentativas permitidas. A supervisão marcou os quatro itens comuns como normais nas duas rodadas.

A [comparação da 0.15](../../packages/orchestration/rodadas.py) mostrou cinco identificadores na união dos achados, uma prioridade alta ausente e seis identificadores sem achados em nenhuma rodada. O supervisor incluiu o quinto item manualmente. A nova inclusão ficou com prioridade pendente e bloqueou a aprovação até receber uma decisão própria. O teste marcou prioridade normal na candidata e validou que a referência continuou com prioridade alta. A 0.14.0 recebeu as mesmas ações diretamente, pois ainda não oferecia a comparação.

## Evidência no limite do commit

Para cada versão, o controlador iniciou sete contêineres sucessivos sobre um único volume novo. Os seis primeiros receberam `SIGKILL` na barreira e saíram com código 137. O sétimo conferiu o resultado e saiu com código zero. Uma conexão SQLite independente e somente para leitura conferiu o estado visível imediatamente antes de cada interrupção. A reabertura conferiu a mesma revisão, o mesmo identificador de pedido e a mesma contagem da auditoria.

| Instante lógico | Ação do supervisor | Corte | Decisões gravadas na candidata desde o início dos cortes | Conclusões na auditoria 0.14.0 | Conclusões na auditoria 0.15.0 |
| ---: | --- | --- | ---: | ---: | ---: |
| 20 | Incluir | Antes | 0 | 0 | 0 |
| 21 | Incluir | Depois | 1 | 0 | 1 |
| 22 | Marcar normal | Antes | 1 | 0 | 1 |
| 23 | Marcar normal | Depois | 2 | 0 | 2 |
| 24 | Aprovar | Antes | 2 | 0 | 2 |
| 25 | Aprovar | Depois | 3 | 0 | 3 |

Os números da auditoria contam apenas conclusões das três operações submetidas ao corte no mesmo par de relatórios. Em ambas as versões, a conexão viu `iniciada` antes do commit. Uma tentativa interrompida nesse ponto não concluiu a operação. O mesmo pedido pôde ser reenviado. Após o commit, o pedido antigo foi recusado. A versão nova também recusou comparar com o identificador antigo da candidata.

Na 0.14, a [fila](../../packages/orchestration/fila.py) registrava o sucesso depois da devolução do controle pela [revisão](../../packages/agents/analise.py). A interrupção na saída da transação podia impedir esse registro. Na 0.15, a fila fornece à revisão uma função que grava o sucesso dentro da mesma transação da decisão. O começo da operação continua separado. Uma linha de início isolada exige conferir a decisão antes de repetir uma ação.

Os vinte resultados dos relatórios e os quatro recibos das revisões permaneceram disponíveis. O ensaio recusou o envio das decisões pelo operador. Após cada interrupção, exigiu nova autenticação. As verificações impediram consultas ao conector, importação de CSV, novos despachos locais ou ACP e nova triagem durante a comparação e a retomada. As reservas, os recibos, os pareceres automáticos e a prioridade da referência foram preservados. As verificações de integridade e de chaves estrangeiras no índice SQLite passaram.

## Reprodução

Na raiz da cópia de estudo, com Python 3.12 e Docker Linux local, informe em `$anterior` o arquivo `WOLF-0.14.0.pyzw` da [distribuição verificada](../decisoes/017-lote.md#distribuição-e-compatibilidade).

```powershell
python -I -B -S ensaios/cortes_rodadas.py --controle $anterior
python -I -B -S ensaios/cortes_rodadas.py
```

O segundo comando gera o [aplicativo local](../../scripts/empacotar.py) em uma pasta temporária. A prova usa a imagem Linux da [suíte](../../ensaios/validar.py), sem baixar dependências, sem rede, sem privilégios administrativos e com os arquivos de entrada montados para leitura. As contas sintéticas vivem apenas no ambiente de teste. Cada execução descarta o volume que criou e confere sua remoção.

| Identificação | Valor |
| --- | --- |
| Base do checkout com alterações locais | `c7f533f` |
| Ambiente nos contêineres | Python 3.12.12 e SQLite 3.46.1 |
| Aplicativo de controle 0.14.0 | `069fd15c6799a68c504a3f51e290df122706f443b4ed6f9538cee6a538071e1d` |
| Aplicativo 0.15.0 verificado | `636ba400d67f4133a9140a665487df3630e209778082fe2192d924b7a9371be5` |
| Verificador `cortes_rodadas.py` com finais de linha LF | `d0490ae898cb7a4b7742322065e1b850bd2482d5d412b6c10ce873bce78aa6be` |

A prova cobre a inclusão, a marcação e a aprovação nessa revisão protegida. Não cobre perda do volume, falha física do disco, serviços externos ou todas as operações da fila. A prioridade humana diferente na segunda rodada foi uma escolha deliberada do roteiro. A comparação aponta desacordos e não determina qual prioridade deveria ser usada.
