# Programa de estudos técnicos — WOLF Agent Engine

Atualização de 16/12/2026. O programa reúne 18 referências em dez trilhas. Catálogo de referências e trilhas de investigação, não lista de dependências aprovadas. O núcleo será reutilizável entre organizações, com dados, credenciais, memória e políticas segregados. A primeira aplicação empresarial será comercial; o estudo do núcleo continua exclusivamente com fixtures sintéticas. A Issue #1 e o estudo 001 permanecem a prioridade de execução.

## 1. Referências prioritárias (P0)

| Projeto / fonte oficial | Objeto de estudo | Decisão a fundamentar |
| --- | --- | --- |
| [Hermes Agent](https://github.com/NousResearch/hermes-agent) | Agent loop, perfis, memória, skills, compressão, delegação, kanban, checkpoints, MCP, cron, plugins e isolamento | Integrar como runtime, reutilizar componentes licenciados ou implementar executor próprio; testar as lacunas de retomada e isolamento |
| [OpenBot — Nightly Labs](https://github.com/nightly-labs/openbot) | Documentação pública sobre equipes, sessões, filas, delegação, aprovação, pausa/cancelamento, interface e adapters | Extrair requisitos funcionais; implementação independente, sem copiar código, prompts, interface ou ativos sujeitos à PolyForm Noncommercial |
| [OpenClaw](https://github.com/openclaw/openclaw) | Gateway, agentes persistentes, workspaces, subagentes, agendamentos, canais de comunicação, sandbox e permissões | Separar gateway, executor e núcleo; decidir se há componentes úteis |
| [OpenAI Codex](https://github.com/openai/codex) | Harness, CLI, SDK, App Server, sessões, eventos, ferramentas, subagentes, aprovação e sandbox | Definir contrato de adapter e ciclo de vida de execuções |
| [MCP](https://modelcontextprotocol.io/) ([repositório](https://github.com/modelcontextprotocol/modelcontextprotocol)) | Transporte, autenticação, descoberta, schemas, ferramentas, recursos, erros e fronteiras de confiança | Contrato de conectores e autorização externa por projeto, agente e operação |
| [ACP](https://github.com/agentclientprotocol/agent-client-protocol) | Sessões, eventos, permissões e interoperabilidade cliente/agente | Avaliar adapter de runtime padronizado, sem presumir equivalência entre MCP e ACP |

## 2. Referências complementares (P1)

| Projeto / fonte oficial | Objeto de estudo | Quando aprofundar |
| --- | --- | --- |
| [OpenAI Agents SDK](https://github.com/openai/openai-agents-python) | Handoffs, ferramentas, tracing, guardrails, sessões | Comparar orquestração e observabilidade |
| [Claude Agent SDK](https://github.com/anthropics/claude-agent-sdk-python) | Execução, ferramentas, sessões, permissões e políticas de autenticação | Adapter Anthropic; verificar separadamente termos e cobrança |
| [Gemini CLI](https://github.com/google-gemini/gemini-cli) | Runtime oficial, MCP, execução não interativa, permissões e limites | Adapter Google; comparar CLI e APIs autorizadas; confirmar modalidade vigente |
| [LangGraph](https://github.com/langchain-ai/langgraph) | Grafos, estados, checkpoints, interrupções, retomada | Workflows complexos, após medir necessidade |
| [Temporal](https://github.com/temporalio/temporal) | Execução durável, retries, timers, idempotência, workers | Quando fila simples não satisfizer requisitos de recuperação |
| [CrewAI](https://github.com/crewAIInc/crewAI) | Equipes especializadas, crews, flows, delegação | Comparar coordenação de múltiplas funções |
| [LiteLLM](https://github.com/BerriAI/litellm) | Roteamento, adapters de API, fallback, limites e custos | Quando houver dois provedores homologados; conferir licença de cada componente |
| [Ollama](https://github.com/ollama/ollama) | Runtime local, consumo de recursos, modelos e ferramentas | Avaliar qualidade, latência, hardware e licença individual do modelo |
| [A2A](https://github.com/a2aproject/A2A) | Descoberta, mensagens, tarefas, artefatos e comunicação remota entre agentes | Somente se houver necessidade de interoperabilidade entre executores independentes |
| [agentes.chat](https://agentes.chat/pt) ([repositório](https://github.com/agentes-chat/agentes-chat)) | Canais com pessoas e agentes, consultas assíncronas, memória, contas, orçamento, aprovações e tarefas | Integrar conversa e missão protegida, com um responsável e recibos recuperáveis. Ver a [ficha de produto](pesquisa/agentes-chat.md). |
| [Paperclip](https://github.com/paperclipai/paperclip) | Responsável por tarefa, versão do resultado e recibo de entrega à conversa | Comparar a retomada após concluir uma tarefa e antes de avisar o coordenador. Ver a [ficha de engenharia](pesquisa/paperclip.md). |
| [Agent Skills](https://agentskills.io/) ([repositório](https://github.com/agentskills/agentskills)) | Formato portável, metadados, descoberta e distribuição de skills | Biblioteca versionada, validação, promoção e rollback de competências |

A conferência inicial das 16 referências no GitHub ocorreu em 11/12/2026. As fichas do [agentes.chat](pesquisa/agentes-chat.md) e do [Paperclip](pesquisa/paperclip.md) registram as revisões consultadas em 16/12/2026. Isso não constitui auditoria do código, das licenças ou validação funcional. A documentação fixada em revisões de Hermes e OpenBot permanece em [referencias.md](referencias.md). Para cada referência, registre commit/tag, arquivo, link permanente, licença e eventuais termos adicionais. Não use credenciais OAuth de terceiros, não contorne limites de assinaturas, não presuma que a licença de um SDK autorize qualquer uso do serviço remoto. Não execute OpenBot neste estudo. Para Hermes e demais componentes, verifique licença e dependências antes de incorporar código.

## 3. Trilhas de estudo (backlog proposto, não autorização de implementação)

| ID | Pergunta e escopo | Entregável e teste de decisão |
| --- | --- | --- |
| 001 — Executor | Próprio vs Hermes vs Hermes com controle externo | Executar [estudo 001](estudo-001.md) e seis testes existentes; ADR 001. Não alterar critérios nem fixtures sem justificativa |
| 002 — Contratos e arquitetura | Núcleo universal, runtime, conector, extensão de domínio; MCP e ACP | ADR de fronteiras e contratos versionados; executar a mesma tarefa simulada com dois adapters, sem dependência de domínio |
| 003 — Coordenação multiagentes | OpenBot (documentação), OpenClaw, Hermes, CrewAI, Agents SDK, LangGraph, agentes.chat, Paperclip | Comparar orquestração central, delegação e workflow determinístico; tarefa com dependências, cancelamento, responsável único e consolidação; medir ganho sobre executor único |
| 004 — Memória e skills | Hermes, Agent Skills, runtimes e persistência | Proveniência, escopo, retenção, compressão e aprovação de versões; impedir vazamento entre projetos e promoção automática de skill que amplie permissões |
| 005 — Multiprovedores | Codex, Claude Agent SDK, Gemini CLI, LiteLLM, Ollama | Matriz de capacidades, modalidades autorizadas, custo, fallback, timeout e erro; simular limites e comparar saídas com esquema comum. Nenhuma chamada paga no estudo |
| 006 — Segurança e governança | MCP/ACP, Codex, Hermes, OpenClaw; ameaça por conteúdo externo | Modelo de ameaças, menor privilégio, sandbox, segredo isolado, aprovação externa e trilha de auditoria; testes negativos de escrita, prompt injection e acesso cruzado |
| 007 — Execução durável | Temporal, LangGraph, Hermes, Paperclip, executor mínimo | Comparar persistência, deduplicação, checkpoints, limites de concorrência, circuit breaker, recuperação e efeitos externos; demonstrar recuperação sem duplicar efeitos confirmados |
| 008 — Observabilidade e avaliação | Agents SDK, Codex, Hermes, LiteLLM | Métricas por tarefa, custo, latência, qualidade, intervenção humana, logs sem segredos; critérios reproduzíveis e comparação com baseline |
| 009 — Integração e experiência de gestão | OpenBot (documentação), OpenClaw, A2A, ACP, MCP, agentes.chat, Paperclip | Especificação de supervisão, fila, estado, evidências, aprovações e extensões; protótipo apenas sintético se necessário |
| 010 — Validação de domínio | Extensão de comércio como primeiro caso de uso, sem regras privadas no núcleo | Contrato sintético de catálogo, risco e propostas, fila priorizada e teste de dois projetos isolados; futura homologação real será tarefa separada autorizada |

## 4. Método e prioridade

1. Concluir o estudo 001 e entregar a decisão proposta antes de escolher arquitetura definitiva.
2. Em paralelo, quando houver capacidade, realizar investigação documental P0 e inventariar as referências P1. Evitar repetir leituras e manter o custo baixo. Não transformar a lista em pré-requisito de conclusão de todos os estudos para o primeiro MVP.
3. Para cada referência, produzir uma ficha em `docs/pesquisa/` com revisão, pergunta, arquitetura, componentes, trade-offs, licença, evidência classificada (documentação / código / teste), lacunas, decisão (adotar / adaptar / integrar / referência / adiar) e critérios para rever a escolha.
4. Usar o mesmo contrato, fixtures e métricas nas comparações. Registrar comandos, versão, ambiente, consumo, resultado e limitações. Não usar produção, dados comerciais, credenciais ou contas pagas.
5. Propor ADRs e issues incrementais após a decisão do estudo 001, preservando o trabalho em andamento. Não implantar serviços, conectar organizações ou criar nova plataforma monolítica sem revisão.
6. O projeto deve ser reutilizável, mas a extensão comercial inicial deve validar utilidade antes de expandir a outros domínios. O trabalho comercial com ferramentas existentes segue independente deste programa.

## 5. Critério de sucesso

Escolher a menor arquitetura capaz de cumprir segurança, isolamento, retomada, rastreabilidade, custo e execução útil. A adoção de múltiplos agentes, runtimes, protocolos ou frameworks precisa justificar benefício medido frente ao baseline. Não considerar popularidade, lista de funcionalidades ou documentação como prova de superioridade.
