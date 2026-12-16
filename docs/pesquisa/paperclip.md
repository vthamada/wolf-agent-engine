# Paperclip · Devolver o resultado da tarefa à conversa certa

16/12/2026 · Pesquisa de engenharia por Codex · WOLF `c37f920` · [Programa P1](../programa-de-estudos.md) · Trilhas 003, 007 e 009

**Proposta.** Estudar o [Paperclip](https://github.com/paperclipai/paperclip/blob/e80ea98ba0bb7a4961685902d42ebe611de30303/README.md) como referência para vincular missão, responsável e entrega na conversa. O [agentes.chat](agentes-chat.md) mostra como consultar um especialista enquanto o coordenador continua trabalhando. O Paperclip ajuda a responder à pergunta seguinte. Se o especialista terminou e o processo caiu antes de avisar o coordenador, que evidência permite entregar a resposta sem repetir o trabalho?

## Escolha entre referências ausentes do catálogo inicial de 17

O critério foi a recuperação de uma entrega específica após uma interrupção. Procuramos o vínculo com a conversa de origem, a atribuição de responsabilidade e uma maneira de conferir se a resposta já chegou. A comparação foi documental, com inspeção adicional do código do Paperclip. Não houve medição de desempenho nem instalação dos projetos.

| Projeto e revisão | Evidência consultada | Decisão para o WOLF |
| --- | --- | --- |
| [Paperclip `e80ea98`](https://github.com/paperclipai/paperclip/blob/e80ea98ba0bb7a4961685902d42ebe611de30303/docs/start/architecture.md#L71-L98) | A arquitetura separa o controle das tarefas dos adaptadores que chamam os agentes. A implementação registra o destinatário e a entrega de cada conclusão. | Priorizar a entrega recuperável por versão da tarefa. Manter o executor mínimo como referência. |
| [Microsoft Agent Framework `5f42285`](https://github.com/microsoft/agent-framework/blob/5f422857b36431eb6aef4ee5202c7331b34454cf/README.md#L46-L52) | Orquestração por grafo, execução concorrente, transferência de trabalho, pontos de retomada e intervenção humana. [Licença MIT](https://github.com/microsoft/agent-framework/blob/5f422857b36431eb6aef4ee5202c7331b34454cf/LICENSE). | Rever se o WOLF precisar comparar grafos de execução complexos. A descrição de um ponto de retomada, sozinha, não demonstra entrega única na conversa. |
| [AutoGen `8390985`](https://github.com/microsoft/autogen/blob/8390985108cb1e3881f5f7297765758d8ad2540c/README.md#L15-L31) | A própria Microsoft informa arquivamento e recomenda o Agent Framework para projetos novos. [Código MIT](https://github.com/microsoft/autogen/blob/8390985108cb1e3881f5f7297765758d8ad2540c/LICENSE-CODE) e [licença geral CC BY 4.0](https://github.com/microsoft/autogen/blob/8390985108cb1e3881f5f7297765758d8ad2540c/LICENSE). | Preservar como referência histórica. Evitar introduzir uma dependência arquivada. |

## Como o Paperclip trata uma entrega

1. **Origem e destinatário.** Ao aceitar a delegação, o [serviço de entrega](https://github.com/paperclipai/paperclip/blob/e80ea98ba0bb7a4961685902d42ebe611de30303/server/src/services/chat-completion-delivery.ts#L38-L73) confere a empresa, o participante e a geração da sessão. O [esquema](https://github.com/paperclipai/paperclip/blob/e80ea98ba0bb7a4961685902d42ebe611de30303/packages/db/src/schema/chat_completion_deliveries.ts#L8-L34) guarda a associação à conversa e ao agente. O resultado fica na tarefa de origem.
2. **Conclusão e aviso.** O [registro da conclusão](https://github.com/paperclipai/paperclip/blob/e80ea98ba0bb7a4961685902d42ebe611de30303/server/src/services/chat-completion-delivery.ts#L75-L108) prevê que a mudança de estado e a criação do aviso usem a mesma transação. O índice permite uma entrega por tarefa e versão do estado. Uma reabertura torna o aviso pendente anterior obsoleto. Antes de apresentar a informação, é necessário verificar se a conversa ainda pertence ao destinatário daquela geração.
3. **Recuperação.** Na [entrega em segundo plano](https://github.com/paperclipai/paperclip/blob/e80ea98ba0bb7a4961685902d42ebe611de30303/server/src/services/chat-completion-delivery.ts#L319-L390), o trabalhador reserva o aviso por prazo limitado e procura a execução já associada à tentativa. A confirmação liga o aviso ao identificador da mensagem. Em outro fluxo, a [retomada de tarefas pausadas](https://github.com/paperclipai/paperclip/blob/e80ea98ba0bb7a4961685902d42ebe611de30303/server/src/services/issue-tree-resume.ts#L243-L274) procura um recibo antes de despachar, abandona a retomada se mudou o responsável ou já existe execução mais nova, e mantém pendências bloqueadas para nova avaliação.
4. **Limite da deduplicação.** Um [caminho complementar](https://github.com/paperclipai/paperclip/blob/e80ea98ba0bb7a4961685902d42ebe611de30303/server/src/services/chat-completion-delivery.ts#L179-L210) examina até 20 respostas candidatas, combinando eventos de leitura e referência textual à tarefa. No WOLF, exigir vínculo explícito entre pedido, versão, parecer e mensagem. Dois especialistas podem produzir o mesmo texto legitimamente. Uma simples menção à tarefa também pode ser apenas uma pergunta.

O [README sobre consumo](https://github.com/paperclipai/paperclip/blob/e80ea98ba0bb7a4961685902d42ebe611de30303/README.md#L305-L317) ressalva que chamadas em andamento e medições tardias podem atrasar o bloqueio por orçamento. Um recibo de agendamento, uma mensagem publicada e a cobrança pelo provedor são evidências distintas. Manter a reserva antes da chamada e impedir reenvio automático de uma tentativa externa sem resultado verificável.

## Ensaio no WOLF

A [decisão 045](../decisoes/045-entrega-protegida.md) registra a implementação local em transação única, as duas provas com assinaturas e os cortes de processo. A matriz a seguir preserva as perguntas originais.

Usar os [dados sintéticos da Issue 1](../../fixtures/estudo-001.json) e preservar os [seis critérios](../estudo-001.md). Cada especialista recebe somente a projeção autorizada dos itens já consultados. Contar separadamente leituras da fonte, chamadas aos especialistas, pareceres persistidos e entregas ao coordenador.

| Interrupção ou disputa | Evidência exigida após reabrir o mesmo armazenamento |
| --- | --- |
| Parecer confirmado antes de avisar o coordenador | Recuperar o aviso pendente. Nenhuma nova leitura da fonte ou chamada ao especialista que já respondeu. |
| Mensagem gravada antes da confirmação de entrega | Conciliar pelo identificador persistido. Uma única resposta visível, inclusive com duas retomadas concorrentes. |
| Dois especialistas devolvem texto idêntico | Preservar ambos os pareceres, cada um ligado à sua consulta e incorporado uma vez na consolidação. |
| Conversa reiniciada ou tarefa reatribuída durante a espera | Não publicar no destino novo. Manter a evidência anterior no escopo autorizado e exigir nova decisão de encaminhamento. |
| Queda após envio ao cliente, sem recibo verificável | Marcar a tentativa como incerta, manter o consumo pendente e aguardar conciliação. Não transformar a ausência de resposta em falha confirmada. |

A [decisão 044](../decisoes/044-consultas-assincronas.md) registra as provas locais de retomada do WOLF. Dois pareceres com o mesmo texto e autores distintos preservaram dois recibos. O WOLF invalidou destinos antigos nos testes locais de reatribuição e reinício da conversa. A entrega a sistemas externos permanece fora dessa prova. A [suíte do Paperclip](https://github.com/paperclipai/paperclip/blob/e80ea98ba0bb7a4961685902d42ebe611de30303/server/src/services/native-runtime/agent-chat-response-recovery.test.ts#L644-L854) descreve recuperação concorrente e isolamento entre empresas. Os testes externos não foram executados. A leitura estática não comprova as garantias de uma instalação real.

## Uso e licença

A [licença MIT na raiz](https://github.com/paperclipai/paperclip/blob/e80ea98ba0bb7a4961685902d42ebe611de30303/LICENSE) exige preservar os avisos de direitos autorais e permissão nos casos abrangidos. Verificar as licenças dos pacotes específicos e as condições dos provedores antes de incorporar dependências. A ficha registra mecanismos e critérios de teste. Nenhum componente externo foi instalado, importado ou executado.
