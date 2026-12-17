# Retomada do Conselho com três assinaturas individuais

**Prova de 14/12/2026** · [Decisão 036](../decisoes/036-memoria-e-retomada.md) · [Coordenação do grupo](../decisoes/035-coordenacao-paralela.md) · [Guia de retomada](../guia-estudio.md#retomar-uma-conversa-ou-tarefa)

## Recuperação da revisão no piloto 12

**Resultado de 14/12/2026.** O [processo auxiliar](../decisoes/037-auxiliar-de-turno.md) salvou a revisão do Antigravity após o encerramento do Estúdio. O mesmo catálogo abriu com quatro respostas e dois turnos restantes. A retomada enviou apenas a correção ao Claude Code e a consolidação ao Antigravity. A última abertura preservou os seis recibos e não acionou clientes.

### Condições do novo ensaio

Repetimos o pedido sintético de estoque, os perfis e os modelos das provas anteriores. Usamos uma pasta temporária nova para esta rodada, compartilhada pelos processos da prova. O programa foi montado dos fontes da decisão 037. O controlador temporário importou o pacote em Python 3.12.10 no Windows, com as três assinaturas individuais e teto de seis envios distintos. Não houve alteração do catálogo pessoal.

Instrumentamos a inicialização dos auxiliares para contar os processos de inferência por etapa e provedor e impedir um segundo envio da mesma combinação. Nenhuma tentativa de duplicação acionou a proteção do ensaio. Na revisão, observamos os eventos de saída do Antigravity em memória, entregando os mesmos bytes ao leitor do cliente. Não gravamos textos, credenciais ou respostas brutas. O observador não gravou a resposta no banco. Essa operação ficou exclusivamente com o auxiliar do aplicativo.

| Instante em relação ao corte | Evidência |
| ---: | --- |
| −0,250 s | O cliente registrou a entrada da revisão. |
| 0 s | O controlador confirmou o auxiliar ativo e o quarto recibo pendente, sem resposta. O processo principal terminou com código 77. |
| +1,860 s | O Antigravity informou sucesso em um turno e 1.341 tokens de entrada e 210 de saída. |
| +3,516 s | O observador confirmou que o auxiliar retornou após gravar a revisão. |

Na reabertura, a leitura local retornou a rodada pausada com o quarto resultado confirmado e a mesma medição do cliente. Comparamos por SHA-256 os três resultados originais e seus recibos antes e depois do corte. Também comparamos os quatro primeiros registros antes e depois de retomar e os seis após consultar a conclusão em outro processo. Todos permaneceram idênticos nas comparações. A integridade do SQLite e as chaves estrangeiras passaram nas verificações.

| Etapa | Cliente | Entrada | Saída | Confirmação |
| --- | --- | ---: | ---: | --- |
| Plano | Antigravity | 940 | 322 | Antes do corte |
| Parecer | Claude Code | 1.819 | 444 | Antes do corte |
| Parecer | Codex | 10.096 | 42 | Antes do corte |
| Revisão | Antigravity | 1.341 | 210 | Auxiliar após o corte |
| Correção | Claude Code | 2.307 | 476 | Retomada |
| Consolidação | Antigravity | 1.635 | 271 | Retomada |
| **Total** | | **18.138** | **1.765** | **Seis confirmações, zero pendências** |

A resposta consolidada continha o saldo esperado de 14. Houve seis inferências distintas e nenhuma sem medição. As duas novas etapas usaram 3.942 tokens de entrada e 747 de saída. O total e os subtotais dos três clientes permaneceram iguais após reabrir a conclusão. Não observamos consumo por reenvio pelo WOLF. Os tokens são medições dos clientes, sem auditoria do saldo ou dos débitos internos dos provedores.

O teste com assinaturas encerrou apenas o processo principal e aguardou o auxiliar terminar antes da reabertura. A abertura enquanto a revisão ainda estava ativa foi testada separadamente com [clientes simulados](../../ensaios/validar_auxiliar.py). As duas provas abaixo descrevem o comportamento anterior, no piloto 11.

## Corte entre etapas

Se o processo do Estúdio terminar depois dos dois pareceres paralelos e antes da revisão, ele consegue reutilizar as três entregas confirmadas e chamar somente quem ainda tem trabalho a fazer?

## Condições

Usamos o aplicativo 11 no Windows com Python 3.12.10. O SHA-256 do arquivo executado e o do pacote reconstruído a partir dos fontes conferiram em `9bd65181eb984b9437db6eedea3220e41fcb579f8f110bddc74a6f3e43a1f8cd`. Os clientes oficiais reconheceram os três modelos. Esta foi uma validação individual autorizada pelo titular, em pasta temporária independente do catálogo pessoal e da Issue #1. Não houve interface gráfica ou integração com sistemas empresariais.

Repetimos o problema sintético de estoque da decisão 035. Nina planejou, Lia recebeu a tarefa de calcular o saldo provisório e Caio a de verificar o movimento líquido. Uma devolução prevista no enunciado deveria ser considerada na correção. Essa escolha força o teste de uma segunda chamada legítima ao mesmo especialista, com outra etapa. Configuramos um limite compartilhado de seis tentativas. Os limites individuais foram três para Nina, duas para Lia e duas para Caio.

## Método e reprodução controlada

O ensaio usou um controlador temporário externo ao aplicativo. Para repetir, confira as condições de conta e de cobrança do [guia](../guia-estudio.md#reunir-três-provedores-no-grupo-conselho). A prova externa exige autorização própria e consome franquia. O comando `python -I -B -S ensaios/validar_retomada.py` continua exclusivamente simulado.

1. Em uma pasta vazia, carregar o mesmo `WOLF-Estudio.pyz` em processos Python isolados com `-I -B -S`. Abrir a pasta de dados pelo método [preparar](../../estudio.py). Usar o mesmo perfil Windows para recuperar os registros protegidos.
2. No primeiro processo, criar a equipe mista e executar uma rodada de [coordenação](../../packages/agents/coordenacao.py). Instrumentar [a confirmação de cada etapa](../../packages/agents/livre.py) para observar o retorno do terceiro commit e chamar `os._exit(77)` antes da revisão. É o mesmo ponto de corte do caso `pareceres` no [ensaio de interrupções](../../ensaios/validar_retomada.py).
3. No segundo processo, reabrir a mesma pasta, ler `historico_livre` e enviar `retomar_livre` com canal, identificador da rodada, versão atual e autorização explícita. O pedido e os resultados vêm do [histórico protegido](../../packages/memory/memoria_livre.py).
4. No terceiro processo, ler o histórico e pedir novamente a retomada da rodada concluída. Conferir que essa operação retorna o resultado salvo, sem diagnóstico nem inferência.
5. Contar as entradas em [assinaturas._executar](../../packages/providers/assinaturas.py) por etapa e provedor e corroborar com o evento `subprocess.Popen` do Python. Separar as opções de inferência dos diagnósticos. Impedir um segundo despacho da mesma combinação no processo e recusar as fases anteriores ao corte na retomada. Uma tentativa de repetição falharia no ensaio. Conferir ainda a integridade do SQLite, as chaves estrangeiras e os totais locais.
6. Comparar, por SHA-256 temporário, os recibos originais, horários, modelos, medições, posição da etapa, pedido e resultados cifrados. Fazer a comparação antes e depois da retomada e novamente após reabrir a conclusão. Não exportar o catálogo, os textos ou identificadores de conta.


## Resultado observado

**Nenhum dos três passos confirmados foi reenviado.** A tarefa terminou com seis recibos confirmados, sem pendências e com medição em todos os passos. Os dois pareceres se sobrepuseram por 4,485 segundos. A ordem da tabela é a dos recibos.

| Processo | Etapa | Agente e cliente | Modelo configurado | Tokens de entrada | Tokens de saída |
| --- | --- | --- | --- | ---: | ---: |
| Antes do corte | Plano | Nina · Antigravity 1.5.30 | `gemini-4-hydrogen-low` | 940 | 413 |
| Antes do corte | Parecer | Lia · Claude Code 2.1.332 | `sonnet` | 1.843 | 508 |
| Antes do corte | Parecer | Caio · Codex 0.177.4 | `gpt-6-luna` | 10.101 | 40 |
| Retomada | Revisão | Nina · Antigravity 1.5.30 | `gemini-4-hydrogen-low` | 1.389 | 205 |
| Retomada | Correção | Lia · Claude Code 2.1.332 | `sonnet` | 2.352 | 479 |
| Retomada | Consolidação | Nina · Antigravity 1.5.30 | `gemini-4-hydrogen-low` | 1.684 | 353 |
| **Total** | | | | **18.309** | **1.998** |

- **Corte** · O primeiro processo terminou com código 77 após três confirmações. Observamos três processos de inferência e 15 de diagnóstico.
- **Retomada** · O histórico abriu como `pausada`, com três respostas, três turnos restantes e zero clientes acionados pela leitura. Após a autorização de retomada houve três inferências novas e 22 processos de diagnóstico. Nenhuma tentativa de repetição foi bloqueada ou executada. Os resumos dos três registros originais e do conteúdo cifrado permaneceram iguais antes e depois da retomada. O processo terminou com código 0.
- **Nova abertura** · A rodada apareceu como `concluida`, com seis respostas e zero turnos restantes. Ler e pedir a retomada de novo manteve os seis registros idênticos e o mesmo consumo por provedor. Houve zero inferências e zero diagnósticos. O processo terminou com código 0.

As verificações de integridade e de chaves estrangeiras passaram. O marcador sintético procurado não foi encontrado em claro no catálogo. A consolidação recuperada continha os números esperados do cenário, inclusive 14. Essa conferência numérica não avalia toda a resposta.

## Alcance da conclusão

O WOLF não iniciou nova inferência para trabalho confirmado nesse corte. Os passos restantes usaram as assinaturas e somaram 5.425 tokens de entrada e 1.037 de saída. Parte da entrada pode incluir contexto já salvo. A contagem local não informa o débito exato de franquia, operações internas dos clientes ou eventual cobrança dos provedores. Não consultamos extratos.

O primeiro encerramento ocorreu entre etapas, sem inferência em trânsito. A segunda prova abaixo cobre uma chamada já enviada.

## Corte durante a revisão

**Segunda prova de 14/12/2026.** O WOLF preservou o plano e os pareceres. A revisão continuou no cliente depois do encerramento do WOLF. Nenhum dos quatro pedidos foi reenviado ao reabrir o catálogo. A tarefa ficou sem conclusão porque a revisão não chegou ao SQLite.

### Como foi feito o corte

Repetimos o cenário sintético com o mesmo aplicativo, modelos e perfis da primeira prova em outra pasta descartável. Somente os processos desta segunda prova compartilharam esse novo catálogo. O Conselho exige espaço para seis turnos. O controlador externo autorizou apenas quatro despachos distintos e impediu qualquer envio posterior. As quatro tentativas de retomar a rodada foram recusadas pelo próprio WOLF antes desse limite externo atuar.

Durante a revisão, o controlador direcionou a saída em fluxo do [cliente Antigravity](../../packages/providers/antigravity.py) a um observador independente em memória. O comando, a entrada do cliente e as restrições de ferramentas e créditos extras permaneceram iguais. O observador conservou apenas tipos de evento, tempos e contadores. Manter a saída aberta permitiu medir o retorno tardio. Um encerramento que também feche o canal ou mate toda a árvore de processos pode ter outro desfecho.

O cliente já havia emitido `user_input`. Após conferir que a entrada estava fechada e o processo do cliente seguia ativo, encerramos o processo do Estúdio com `os._exit(77)`. Os instantes abaixo são relativos ao corte, medidos com relógio monotônico.

| Instante | Evento observado |
| ---: | --- |
| −0,563 s | O cliente registrou a entrada da revisão. |
| 0 s | O WOLF encerrou 3,578 s após iniciar a comunicação com o cliente. |
| +1,594 s | O observador recebeu o primeiro evento `agent_response`. |
| +2,031 s | O cliente emitiu `result` com sucesso, um turno e medição de tokens. |

### Consumo e conferência

| Etapa | Cliente | Entrada | Saída | Fonte da medição |
| --- | --- | ---: | ---: | --- |
| Plano | Antigravity | 940 | 487 | Recibo confirmado |
| Parecer | Claude Code | 1.840 | 596 | Recibo confirmado |
| Parecer | Codex | 10.118 | 38 | Recibo confirmado |
| Revisão | Antigravity | 1.426 | 265 | Observador externo, ausente no WOLF |
| **Total dos clientes** | | **14.324** | **1.386** | Quatro chamadas distintas |

O catálogo mostrou quatro tentativas, uma sem medição e totais parciais de 12.898 tokens de entrada e 1.121 de saída. A última medição ficou ausente, não zerada. Os quatro processos de inferência e os 25 diagnósticos anteriores ao corte foram contabilizados separadamente. Após a primeira reabertura, o observador consultou uma vez `agy usage --json` fora do WOLF. A diferença em relação à consulta anterior à revisão foi de zero ponto percentual nas janelas semanal e de cinco horas. Percentuais inteiros não permitem atribuir o débito exato à chamada. Encontramos uso na revisão original e nenhum reenvio pelo WOLF. Não há evidência suficiente para auditar a cobrança interna do provedor.

### Três reaberturas da mesma pasta

1. O histórico retornou três respostas e estado **Incerta**. O quarto recibo estava pendente, com início marcado, sem resposta e sem medição. O pedido explícito de retomada foi recusado.
2. Em outro processo, repetimos a verificação. Depois de conferir o uso, executamos `baixar_livre` no catálogo de teste, equivalente a **Uso e custos → Conferir tentativa → Conferi o consumo**. O recibo passou a conciliado e a rodada ficou **Bloqueada**. O teto continuou contando as quatro tentativas. Uma nova tentativa de retomada foi recusada.
3. A última abertura preservou esse estado e recusou novamente a retomada. Os três processos do WOLF fizeram zero diagnósticos e zero inferências. As comparações SHA-256 confirmaram a preservação dos três resultados e recibos originais. As verificações de integridade e chaves estrangeiras passaram.

O [controle de memória](../../packages/memory/memoria_livre.py) não usa a conferência de consumo como resposta do agente. Não houve correção nem consolidação. Reenviar o texto como nova tarefa pode consumir a assinatura novamente. Para recuperar automaticamente um resultado tardio, seria preciso um recibo recuperável e verificável por tentativa. O observador de teste não faz parte do aplicativo.

O caso `em_curso` do [teste local](../../ensaios/validar_retomada.py) reproduz a interrupção dentro do cliente simulado, após o registro da chamada e antes de devolver a resposta. O caso `incerta` cobre a queda posterior, já dentro da transação. Execute `python -I -B -S ensaios/validar_retomada.py` para testar os dois pontos sem assinaturas. O teste local não mede cota externa nem o término tardio de um cliente real.
