# 024 · Reservar o parecer quando a sessão do Hermes estiver pronta

**Estado** · proposta · 12/12/2026 · WOLF 0.21.0 · Base `c7f533f` com alterações locais.

## Problema

Uma revisão com dois especialistas e teto de duas tentativas pode perder a última tentativa ao abrir o canal do segundo especialista. Na [versão anterior](023-recibo-leitura.md#conferência-do-pacote), a primeira prova da janela do Hermes terminou sem confirmar a observação do envio. A repetição isolada passou, sem determinar a causa. A [comparação controlada](../pesquisa/avaliacao-preparo.md) identificou uma consequência reproduzível de uma falha de abertura. A 0.20 debitava o turno antes de saber se o servidor conseguiria iniciar.

## Decisão proposta

No [laboratório Hermes](../guia-laboratorio.md), preparar a sessão antes de reservar. **Gravar a reserva antes de escrever o primeiro byte do pedido de análise.** Essa ordem distingue uma falha de abertura de uma entrega incerta. O prazo da equipe inclui a preparação. A abertura pode consumir tempo, CPU e memória mesmo quando não há débito de tentativa. A autorização é local e vale uma única vez. A supervisão continua responsável pela escolha explícita de uma alternativa antes da reserva.

| Evidência ao atualizar a rodada | O que aconteceu | Ação possível |
| --- | --- | --- |
| Preparando | O par está ocupado. A nova etapa ainda não consumiu saldo. | Consultar a rodada e aguardar. As outras duplas de relatórios continuam disponíveis. |
| Pronta após falha de abertura | O pedido e o saldo da etapa foram preservados. **Processar** pode já ter concluído uma etapa anterior. | Atualizar, conferir os recibos e tentar outra vez ou escolher a alternativa publicada. |
| Em execução | Há reserva e o par ainda está ocupado. | Aguardar. O estado, por si só, não prova recebimento pelo agente. |
| Incerta | Há reserva durável e falta recibo depois de liberar o par. | Conferir a tentativa. A supervisão pode resolver ou cancelar, mantendo o custo. |
| Bloqueada após interrupção do envio | O controlador registrou falha sem entrega íntegra. | Conferir o motivo. A falha não autoriza troca automática de provedor. |
| Parecer confirmado | O recibo e os achados já constam da rodada. | Seguir à próxima etapa ou à consolidação. |

### Como a ordem é garantida

1. A [fila](../../packages/orchestration/fila.py) confere o acesso, a rodada e o pedido do operador. A [trava do par](../../packages/orchestration/turnos.py) impede mutações concorrentes. O controle geral do projeto fica livre durante a abertura do servidor. A fila calcula **Preparando** e **Em execução** em cada consulta. Nenhum dos dois rótulos fica preso no banco se o processo morrer.
2. O [lançador](../../ensaios/hermes_acp/central.py) limita o canal às projeções dos três catálogos sintéticos. A [ponte](../../ensaios/hermes_acp/ponte.py) confere os módulos e o volume. O [cliente](../../ensaios/hermes_acp/cliente.py) negocia `initialize` e `session/new`, valida a identidade declarada, a sessão e o modelo sintético. Esses dois pedidos não contêm os itens da análise. O adaptador local já tem as projeções em memória. A garantia depende de um adaptador confiável que cumpra o contrato.
3. Antes de `session/prompt`, a [revisão](../../packages/agents/analise.py) readquire o controle geral, verifica a sessão do operador, o prazo e o registro original. Grava a reserva com o instante da decisão. A ponte só tenta o envio depois desse commit. Uma falha no controle de acesso ou no commit impede o envio. Depois da reserva, mesmo uma interrupção antes da escrita pode deixar saldo consumido.
4. A revisão revalida o acesso e a reserva antes de aceitar o parecer. Rejeita uma resposta sem autorização ou com autorização repetida. O [encadeamento de recibos](../../packages/core/execucao.py) e o [limite por etapa](../../packages/agents/roteamento.py) continuam em vigor. Os demais transportes preservam o caminho conservador de reservar antes de chamar o adaptador.
5. Na [janela](../../apps/desktop/mesa.py), falhas de abertura mostram a fase afetada com vocabulário fixo e atualizam a rodada. A operação não é reenviada. O laboratório oferece execução local como alternativa para cada perfil Hermes de sua equipe inicial. Uma equipe anterior conserva a configuração publicada.

### Alternativas

- Debitar assim que o operador clica mantinha a lógica simples, mas podia exigir outra rodada e repetir um parecer confirmado.
- Reservar depois do envio deixaria uma janela em que a análise poderia ocorrer sem débito. Mantemos o mesmo princípio da [reserva antecipada no Kanban](001-executor.md#variação-do-caso-6--429-recebido-antes-de-registrar-a-resposta).
- Devolver automaticamente o saldo em caso de silêncio confundiria uma resposta perdida com ausência de envio. Uma reconciliação automática dependeria de recibo verificável do provedor.

## Evidências e limites

**Controles locais.** Com o [mesmo primeiro parecer](../pesquisa/avaliacao-preparo.md), a indisponibilidade do canal e a escolha posterior da rota local, a 0.20 usou duas rodadas e quatro reservas. A 0.21 usou uma rodada e duas reservas. A economia se refere às tentativas locais, sem estimativa de cobrança do provedor. Na [prova de janela](../pesquisa/painel-preparo.md), o operador viu a primeira etapa já confirmada após a falha da segunda. O texto bruto do transporte não apareceu. A janela foi exercitada por automação Tk oculta.

**Disputa, revogação e interrupção.** Nos [cinco cenários](../pesquisa/disputa-preparo.md) com transporte sintético em dois processos no Windows, o ensaio interrompeu o processo em três pontos e revogou o acesso em dois. Vinte operações conflitantes foram recusadas. Não houve releitura das fontes ou reenvio automático. Antes da reserva, a revogação impediu qualquer envio. Depois do envio, a sessão revogada não pôde gravar o parecer. Ficou uma reserva para a supervisão resolver.

**Auditoria.** A auditoria geral de uma operação de processamento pode ainda mostrar apenas `iniciada` após a queda no retorno do commit. O recibo da rodada e o estado de cada tentativa permitem conferir se o especialista concluiu. No corte depois do segundo parecer bastou consolidar. O aviso da fase de abertura é transitório. Não há histórico durável de todas as negociações sem reserva.

**Regressão encontrada e corrigida.** A primeira implementação tentava abrir uma trava inválida até ao consultar uma rodada pronta. O [teste de regressão](../../tests/test_turnos.py) exigia preservar a consulta e recusar as mutações. A leitura da rodada sem reserva volta a mostrar o estado persistido. A fila continua recusando alterações e cópias com a trava inválida.

### Laboratório com o servidor ACP do Hermes

O [verificador da janela](../../ensaios/verificar_laboratorio.py) usou o kit distribuído, com o servidor ACP do Hermes v1.0.2 em contêiner Linux e resposta de modelo simulada. O procedimento verificou primeiro a igualdade do ZIP com a compilação local. O servidor recebeu a inicialização e a abertura da sessão. Depois de validar a sessão, o verificador interrompeu a ponte imediatamente antes de escrever o pedido de análise. A interrupção foi provocada no cliente. O código de limpeza encerrou o contêiner. O ensaio não desligou o mecanismo do Docker nem a máquina.

Observamos a rodada em outro processo, primeiro durante a preparação e depois durante o envio autorizado. A cada vez o observador consultou o estado e recebeu cinco recusas ao tentar modificar a rodada ou copiar o projeto. No primeiro corte, nenhum item foi transmitido ao agente e o único recibo continuou sendo o de Integridade. Havia saldo de duas tentativas em três. A alternativa local, o pedido e a consulta pendente continuaram iguais. Um novo comando explícito processou a etapa. A janela conferiu dois recibos, cinco achados e 36 combinações de triagem. A abertura posterior sem canal preservou os dados.

**Divergência.** Na primeira execução, o teste acima passou e a troca posterior de papéis encontrou `PreparoIndisponivel` na rodada 2. O registro não identifica a causa técnica da indisponibilidade. Acrescentamos ao verificador a fase e o tempo decorrido, sem exportar as mensagens do servidor. Repetimos o ensaio desde o início com o mesmo ZIP e prazo de 60 segundos, depois de encerrar a suíte Linux. Os dois pareceres medidos nas rodadas seguintes chegaram em 16,17 e 13,72 segundos. Essa repetição passou. Uma repetição bem-sucedida não prova estabilidade sob carga nem identifica o motivo da falha original.

Na repetição completa o Hermes assumiu o papel de Variação e, em outra rodada, o de Integridade. A segunda equipe respondeu à consulta pendente por ACP local. As duas rodadas deixaram quatro recibos distintos e os mesmos cinco achados. Na terceira rodada, uma cópia restaurada sem canal manteve o parecer do Hermes e a consulta pendente. A troca supervisionada para a rota local produziu os cinco achados com duas reservas de duas e zero releituras.

### Testes de regressão

A [suíte local](../../ensaios/validar.py) descobriu 570 casos. Em Linux com Python 3.12.12 e SQLite 3.46.1 passaram 560 em 500,589 segundos. Os dez casos reservados ao Windows CNG passaram no Windows com Python 3.12.10 e SQLite 3.49.1. A seleção do Windows aprovou 87 testes em 534,163 segundos, incluindo o [arquivo de trava inválido](../../tests/test_turnos.py), o [modelo incorreto antes da autorização](../../tests/test_ponte_hermes.py) e os [controles de revogação, prazo e confirmação](../../tests/test_hermes_nativo.py). Os 570 casos distintos passaram em pelo menos um ambiente.

As [18 execuções integradas](../../ensaios/sistema.py) mantiveram onze consultas cada, mesmo nas rodadas que repetiram onze entregas de eventos. As [144 revisões de triagem](../../ensaios/verificar_triagem_integrada.py) exercitaram 36 combinações e quatro ordens, sem reenvio nem nova inferência na retomada. Na [disputa de um turno já reservado](../../ensaios/disputa_revisoes.py), uma segunda instância conseguiu conduzir outro par durante o parecer, tanto no retorno normal quanto no corte.

**Distribuição e retomada.** O [verificador do portátil](../../ensaios/verificar_portatil.py) conferiu dois recibos de leitura com retomada em outro processo, três decisões de recuperação, a troca de provedor e a consulta de quatro e depois dez resultados por MCP. As nove pastas abriram em Tk oculto com a central separada dos exemplos. A seleção de duas missões pelo [terminal](../uso-terminal.md#recuperar-por-recibo-e-processar-em-lote) terminou com dez resultados por missão e dez e onze leituras, respectivamente, antes de aprovar. O [teste entre versões](../../ensaios/compatibilidade_lote.py) retomou projetos da 0.19 e da 0.20 com índice 25, dois recibos e duas inclusões manuais. Em cada caso, dez resultados com 11 leituras e zero releituras de confirmados.

Na [disputa sobre o recibo de leitura](../../ensaios/disputa_recibos.py), quatro interrupções de dois supervisores antes e depois do commit preservaram uma única conclusão por caso, com reenvio recusado e zero novas consultas. Os três comprovantes da edição portátil 0.19 continuaram utilizáveis em uma cópia na 0.21. O [ensaio MCP](../../ensaios/verificar_mcp.py) verificou a mudança do pedido após 429, as recusas por escopo e CSV e o lote parcial com oito conhecidos, um ausente e uma falha. Após as provas, não restaram volumes Docker com o rótulo do estudo 001.

## Regressão da Issue 1

Repetimos os seis cenários de A em contêineres Linux com Python 3.14.10 e SQLite 3.46.1. Nas três rodadas transitórias, foram 11 leituras para dez resultados distintos, sem modelo e sem releitura de confirmados. A soma dos tempos por lote foi 2,431 s, 3,947 s e 4,172 s. Os picos de memória foram 26.488, 26.484 e 26.568 KiB. A medição segue o [método anterior](001-executor.md#consumo-de-a-e-br-na-nova-série). O reenvio fez zero consultas. Beta leu 81 e alpha manteve 4 no mesmo item. O conector recusou quatro operações indevidas. A falha permanente consumiu 12 consultas e terminou parcial. A retomada do corte antes do commit começou em i05 e somou onze leituras. Depois do commit, começou em i06 e somou dez. Perder a primeira resposta 429 deixou as chamadas de i05 nos instantes 0, 4 e 7. Perder só a terceira preservou 0, 3 e 6. Perder todas manteve 0, 4 e 8. Nenhuma quarta tentativa foi executada.

Conferimos a [entrada](../../fixtures/estudo-001.json), o [executor](../../wolf_engine.py) e os dez módulos Python de [ensaio do Kanban](../../ensaios/hermes_001/comparar.py) contra os fontes da versão 0.20.0. Os doze arquivos permaneceram idênticos. A preparação do parecer é uma etapa de revisão depois da coleta e da aprovação dos relatórios. Não muda nenhuma das seis condições da [decisão 001](001-executor.md#seis-critérios-sob-o-mesmo-contrato). A medição de BR com o agente e o Kanban do Hermes v1.0.2, revisão `750c82d8c6ea29fe0d431cd71d4baef86692eb64`, permanece a da [série 0.20](023-recibo-leitura.md#regressão-da-issue-1).

## Reprodução

Use o diretório dos fontes, Python 3.12 com Tk e cópias dos artefatos verificados em pastas locais. Os comandos de contêiner usam Docker Linux. Para o laboratório, a etapa de preparação obtém o código público e as dependências verificadas. A execução do agente ocorre sem rede e com modelo simulado. Veja o [guia](../guia-laboratorio.md) antes de abrir.

```powershell
$candidata = '7b9854770e679b8e9231c773cd6d62b7a9163faf97df0765759562c3ce9b463d'
$anterior = '.\WOLF-0.20.0.pyzw'
$portatil = '.\WOLF-0.21.0-portatil.zip'
$laboratorio = '.\WOLF-0.21.0-laboratorio.zip'
python -I -B -S ensaios/validar.py --comparar
python -E -s -B -S -m unittest -v tests.test_cifra tests.test_cofre tests.test_turnos tests.test_mesa tests.test_painel_rotas tests.test_hermes_nativo tests.test_central_hermes tests.test_ponte_hermes
python -I -B -S ensaios/avaliar_preparo.py $anterior --sha256 $candidata
python -I -B -S ensaios/disputa_preparo.py
python -I -B -S ensaios/verificar_preparo.py
python -I -B -S ensaios/verificar_laboratorio.py $laboratorio --obter
python -I -B -S ensaios/verificar_portatil.py $portatil
python -I -B -S ensaios/disputa_recibos.py $portatil --anterior .\WOLF-0.19.0-portatil.zip
python -I -B -S ensaios/compatibilidade_lote.py $anterior
python -I -B -S ensaios/compatibilidade_lote.py .\WOLF-0.19.0.pyzw
python -I -B -S ensaios/verificar_mcp.py --sha256 $candidata
python -I -B -S ensaios/verificar_triagem_integrada.py --sha256 $candidata
python -I -B -S ensaios/hermes_001/comparar.py --modes A
python -I -B -S ensaios/hermes_001/comparar.py --modes A --loss-only
python -I -B -S ensaios/hermes_001/perdas_seguidas.py
```

## Conferência da distribuição

| Artefato | SHA-256 |
| --- | --- |
| `WOLF-0.21.0-coleta.zip` | `a142b9f0d4558519488d683ef2ec262a25a215e6417c35e5e6339cc14b393406` |
| `WOLF-0.21.0-laboratorio.zip` | `7b1a35db827e63a1b318022adbde2c4b3017bd30d1f10129bbc3cd7f745dd706` |
| `WOLF-0.21.0-lote.zip` | `ff53a95f1230ab1ea1ea7d0d8bedc77c7dc75444dd642f8291336a389496a78e` |
| `WOLF-0.21.0-portatil.zip` | `90682c9901cbe92cbe984de3401fa12375f154a71724b01aef54ed0183f8e5aa` |
| `WOLF-0.21.0-treino.zip` | `f9c15c0287b78cfb10e89bf0c6d79b84553992044514e36bd8d706d5305d3807` |
| `WOLF-0.21.0.pyzw` | `7b9854770e679b8e9231c773cd6d62b7a9163faf97df0765759562c3ce9b463d` |
| `WOLF-0.21.0.zip` | `500d591f05c7345dd2e7aff3a043af2ac5c7a18751e9114ae766fcc12f246f89` |

O [verificador de entrega](../../ensaios/verificar_entrega.py) confere os sete arquivos desta tabela e os fontes pelo manifesto externo. Rode `python -I -B -S ensaios/verificar_entrega.py $pasta --sha256 $resumo` com o SHA-256 do manifesto recebido separadamente. Os exemplos contêm estado temporário de preparação. Ao gerar de novo, os hashes dos exemplos podem mudar.
