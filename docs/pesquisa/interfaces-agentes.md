# Como retomar uma missão sem perder o contexto

**Proposta de interface · Consulta documental de 13/12/2026.** A pergunta para o WOLF é o que uma pessoa precisa ver ao voltar a um projeto para decidir se pode continuar. Os quatro produtos oferecem referências complementares.

| Referência pública | Comportamento documentado | Proposta para o WOLF |
| --- | --- | --- |
| [ChatGPT · projetos](https://help.openai.com/en/articles/10169521-projects-in-chatgpt) e [busca](https://help.openai.com/en/articles/10056348-finding-your-chats-projects-and-files-in-chatgpt) | A navegação agrupa conversas por projeto. A busca permite reabrir conteúdo que saiu da lista recente. | Manter o projeto ativo visível e restringir a busca às missões autorizadas desse projeto. Preservar a seleção ao atualizar a lista. |
| [OpenBot · agentes e filas](https://github.com/nightly-labs/openbot/blob/daf3f2913890c9f0f3c8d8f09fd4e30f30ad3aba/README.md#L30-L39) | Cada agente tem contexto próprio. Há mensagens entre agentes e uma fila persistente com pausa e retomada. | Mostrar quem enviou o pedido, quem deve responder e qual etapa já tem recibo. Identificar a simulação junto ao agente para evitar confusão com uma chamada real. |
| [Claude · artefatos](https://support.claude.com/en/articles/17153992-what-are-artifacts-and-how-do-i-use-them) e [navegação pelo teclado](https://support.claude.com/en/articles/17457950-use-artifacts-with-a-keyboard-or-screen-reader) | O artefato pode abrir ao lado da conversa. Na experiência documentada, o foco entra no painel e pode voltar à origem ao fechá-lo. | Permitir ler um parecer sem perder a posição na atividade. Em tela estreita, oferecer retorno à etapa de origem, inclusive por teclado. |
| [Antigravity · revisão de artefatos](https://antigravity.google/docs/artifact-review/) | No modo de planejamento com revisão solicitada, o agente pausa para a pessoa conferir a proposta antes de autorizar a execução. | Separar a abertura de uma evidência da ação que consome um turno. Mostrar o efeito da ação, a permissão exigida e o motivo de eventual bloqueio. |

## Como avaliar a proposta

1. Reabrir a [rodada sintética](../decisoes/028-cooperacao.md) após o parecer de Integridade. O operador deve identificar Variação como próximo responsável e consultar o parecer sem novo débito.
2. Conferir o lote do [estudo 001](../estudo-001.md). A pessoa deve distinguir zero, ausência e falha de consulta, inclusive sem depender de cores.
3. Simular uma reserva incerta. O histórico deve indicar o que falta conferir. Fechar o detalhe ou atualizar a tela deve preservar o bloqueio e a seleção.

Esses critérios são propostas para teste. A documentação pública não mede a usabilidade do WOLF nem comprova garantias de execução dos demais produtos. O OpenBot foi consultado exclusivamente como referência funcional na revisão `daf3f2913890c9f0f3c8d8f09fd4e30f30ad3aba`, sob [PolyForm Noncommercial 1.0.0](https://github.com/nightly-labs/openbot/blob/daf3f2913890c9f0f3c8d8f09fd4e30f30ad3aba/LICENSE). Não foram usados código, telas, prompts ou ativos de terceiros. As demais fontes são páginas públicas sem revisão imutável indicada. As experiências podem variar por plano e plataforma.
