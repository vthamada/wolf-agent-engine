# Levantamento inicial de referências

Esta revisão cobre documentação e arquivos de licença em revisões específicas. Os ensaios de execução são uma etapa separada. Os links permanecem fixos para que a análise possa ser repetida.

## Hermes Agent

Origem consultada em [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent/blob/b0e36c38c91ba0bd9658c3f89f7e336acc61dd64/README.md). O executor é candidato a teste. Antes de usar uma cópia diferente, compare as revisões e a documentação correspondente.

| Observação documentada | Consequência para o ensaio |
| --- | --- |
| A [criação de perfis](https://github.com/NousResearch/hermes-agent/blob/b0e36c38c91ba0bd9658c3f89f7e336acc61dd64/apps/docs/content/en/user-guide/profiles.md#L61-L72) pode herdar chaves e compartilhar logins. Existe a opção `--no-credentials`. | Criar perfis vazios em ambientes separados. Verificar também variáveis de ambiente e diretórios. Um nome de perfil diferente é insuficiente para demonstrar isolamento. |
| O [filtro de ferramentas MCP](https://github.com/NousResearch/hermes-agent/blob/b0e36c38c91ba0bd9658c3f89f7e336acc61dd64/apps/docs/content/en/user-guide/features/mcp.md#L542-L620) aceita inclusão explícita e permite desabilitar recursos e prompts. | Expor uma única consulta por nome exato. Remover ferramentas auxiliares e verificar a recusa de escrita diretamente no conector. |
| É possível [reutilizar a identificação da tarefa](https://github.com/NousResearch/hermes-agent/blob/b0e36c38c91ba0bd9658c3f89f7e336acc61dd64/apps/docs/content/en/user-guide/features/kanban.md#L391-L401) mediante chave de idempotência. | Reenviar o pedido original no mesmo projeto e conferir a identidade da tarefa. Repetir a mesma chave em outro projeto e conferir a separação. |
| A [recuperação de uma tarefa interrompida](https://github.com/NousResearch/hermes-agent/blob/b0e36c38c91ba0bd9658c3f89f7e336acc61dd64/apps/docs/content/en/user-guide/features/kanban.md#L565-L568) pode perder o progresso da tentativa. | Interromper o lote após quatro itens confirmados. Conferir se a retomada preserva esses quatro resultados. Avaliar armazenamento externo de progresso se necessário. |

A [licença e o aviso sobre credenciais de terceiros](https://github.com/NousResearch/hermes-agent/blob/b0e36c38c91ba0bd9658c3f89f7e336acc61dd64/LICENSE) fazem parte da revisão de dependências. O ensaio não utiliza clientes OAuth ou logins de terceiros.

## OpenBot

Origem consultada em [nightly-labs/openbot](https://github.com/nightly-labs/openbot/blob/60b60d96bc837f65af734596f1b81b39b7bbcf82/README.md#L6-L34). A documentação descreve filas persistentes, pausa, retomada, cancelamento, colaboração e delegação com responsável explícito. Também apresenta um aviso sobre permissões amplas de execução.

Para o estudo, extrair perguntas de produto a partir do comportamento descrito.

- Quem é responsável por uma tarefa quando há mais de um agente?
- O que continua registrado após uma interrupção?
- Como interromper, devolver ou reatribuir trabalho sem perder o histórico?
- Como o usuário distingue o que foi solicitado, o que foi tentado e o que terminou?

A [licença da revisão](https://github.com/nightly-labs/openbot/blob/60b60d96bc837f65af734596f1b81b39b7bbcf82/LICENSE) é PolyForm Noncommercial 1.0.0. O escopo escolhido é a leitura da documentação pública. Não executar, integrar ou reproduzir a implementação do OpenBot neste projeto.

## agentes.chat

Referência complementar de produto incluída em 16/12/2026. A [ficha](pesquisa/agentes-chat.md) compara o [produto](https://agentes.chat/pt) com o [repositório na revisão 96755df](https://github.com/agentes-chat/agentes-chat/blob/96755dfa68a2f857b2fe707f967ff3dca317225d/README.md). Priorizar a ligação entre conversa, execução, decisão e recibo. A análise identifica as condições de licença e as diferenças entre a documentação inicial e a implementação consultada.

## Paperclip

Referência P1 incluída em 16/12/2026 nas trilhas 003, 007 e 009. A [ficha de engenharia](pesquisa/paperclip.md) acompanha a entrega desde a atribuição da tarefa até o recibo da mensagem na [revisão e80ea98](https://github.com/paperclipai/paperclip/blob/e80ea98ba0bb7a4961685902d42ebe611de30303/server/src/services/chat-completion-delivery.ts). Estudar como validar responsável, versão da tarefa e conversa ao recuperar uma entrega. A comparação inclui Microsoft Agent Framework e AutoGen.

## Hipótese a verificar

A solução mais simples pode ser um executor de consultas com um registro persistente por item. O Hermes será útil se reduzir manutenção ou oferecer capacidades necessárias sem prejudicar isolamento, custo ou recuperação. A [comparação](estudo-001.md) deve indicar o que foi apenas documentado, observado em código ou reproduzido em teste.
