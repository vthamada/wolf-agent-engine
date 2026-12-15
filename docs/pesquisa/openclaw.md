# OpenClaw · Roteamento e supervisão

**P0 · Trilhas 002, 003, 004, 006 e 009 · Adaptar o desenho de supervisão.** Em que ponto uma mensagem de canal vira uma tarefa autorizada e quem responde por ela quando um agente auxiliar cai?

Revisão estudada em 11/12/2026 — [openclaw/openclaw @ `36979ec9a6c5bdbdc2e0e8c88607b14c885a65d2`](https://github.com/openclaw/openclaw/commit/36979ec9a6c5bdbdc2e0e8c88607b14c885a65d2). Leitura estática dos arquivos vinculados. Nenhuma instalação ou execução.

## Do canal ao executor

- **Documentação.** O [gateway persistente](https://github.com/openclaw/openclaw/blob/36979ec9a6c5bdbdc2e0e8c88607b14c885a65d2/docs/concepts/architecture.md#L10-L17) concentra os canais de mensagem. Clientes de controle e nós se conectam por WebSocket. Um [vínculo de canal](https://github.com/openclaw/openclaw/blob/36979ec9a6c5bdbdc2e0e8c88607b14c885a65d2/docs/concepts/multi-agent.md#L9-L25) encaminha o contato a uma identidade de agente com diretório de trabalho, configurações, perfis e histórico de sessão em SQLite. O [agendador](https://github.com/openclaw/openclaw/blob/36979ec9a6c5bdbdc2e0e8c88607b14c885a65d2/docs/automation/cron-jobs.md#L12-L12) persiste trabalhos, acorda o agente e pode entregar a saída separadamente.
- **Código.** O [resolvedor](https://github.com/openclaw/openclaw/blob/36979ec9a6c5bdbdc2e0e8c88607b14c885a65d2/src/routing/resolve-route.ts#L561-L603) verifica restrições de escopo e procura a primeira correspondência em níveis de especificidade, passando de interlocutor a grupo, equipe, conta e canal. Existe um caminho para agente padrão quando não há correspondência. Para uma missão empresarial, exigir associação inequívoca entre identidade autenticada, projeto e operação antes de abrir qualquer sessão. Uma mensagem sem vínculo fica recusada, sem roteamento automático para o projeto padrão.
- **Isolamento documentado.** O [modelo de confiança](https://github.com/openclaw/openclaw/blob/36979ec9a6c5bdbdc2e0e8c88607b14c885a65d2/docs/gateway/security/index.md#L18-L23) pressupõe um operador ou equipe de confiança por gateway. O [diretório de trabalho e as skills](https://github.com/openclaw/openclaw/blob/36979ec9a6c5bdbdc2e0e8c88607b14c885a65d2/docs/concepts/multi-agent.md#L36-L47) admitem fontes compartilhadas, e o [sandbox](https://github.com/openclaw/openclaw/blob/36979ec9a6c5bdbdc2e0e8c88607b14c885a65d2/docs/gateway/sandboxing.md#L9-L9) é opcional e inicialmente desligado. Os [perfis de autenticação dos filhos](https://github.com/openclaw/openclaw/blob/36979ec9a6c5bdbdc2e0e8c88607b14c885a65d2/docs/tools/subagents/nesting.md#L99-L112) podem recorrer a perfis comuns. Uma instalação com vários agentes ainda exigiria fronteiras próprias por organização, diretórios e credenciais segregados, versões de skills autorizadas por projeto e fiscalização no conector.

## Coordenação e recuperação

Os [filhos](https://github.com/openclaw/openclaw/blob/36979ec9a6c5bdbdc2e0e8c88607b14c885a65d2/docs/tools/subagents.md#L12-L29) mantêm sessões e custo de contexto próprios e devolvem resultados para revisão. O sistema [registra a origem da delegação](https://github.com/openclaw/openclaw/blob/36979ec9a6c5bdbdc2e0e8c88607b14c885a65d2/docs/tools/subagents/nesting.md#L114-L124) com a revisão da sessão pai e a autoridade original. Três distinções documentadas mudam o desenho do WOLF.

| Ocorrência | Evidência documental | Decisão proposta para o WOLF |
| --- | --- | --- |
| O filho conclui e o pai está ocupado | A [entrega pode expirar](https://github.com/openclaw/openclaw/blob/36979ec9a6c5bdbdc2e0e8c88607b14c885a65d2/docs/tools/subagents/operations.md#L56-L64) mesmo com execução bem-sucedida. | Conservar o resultado confirmado e uma entrega pendente com identificador estável. Repetir apenas o aviso. O pai deduplica antes de consolidar. |
| O gateway encerra de forma ordenada | Há [marcador de retomada e revalidação da autoridade](https://github.com/openclaw/openclaw/blob/36979ec9a6c5bdbdc2e0e8c88607b14c885a65d2/docs/tools/subagents/operations.md#L109-L118). A recusa encerra o filho como interrompido. | Após queda abrupta, consultar primeiro os registros de item. Revalidar a política vigente e preservar o limite de tentativas. |
| O operador interrompe a árvore | O [cancelamento por execução](https://github.com/openclaw/openclaw/blob/36979ec9a6c5bdbdc2e0e8c88607b14c885a65d2/docs/tools/subagents/operations.md#L245-L258) alcança descendentes e pode deixar efeito de ferramenta incerto. | Propagar o cancelamento pelo identificador da execução. Rejeitar resultado tardio de uma atribuição já revogada e reconciliar efeitos incertos antes de repetir. |

## Limites e revisão da decisão

**Proposta.** Manter o executor único da [Issue 1](../estudo-001.md). Um futuro gateway pode traduzir mensagens em pedidos e exibir o andamento. O núcleo continua dono do estado e da atribuição. Cada consulta delegada recebe projeto, pai, versão da atribuição, prazo, orçamento e subconjunto das permissões do pai. O responsável pela missão consolida as evidências.

**Teste pendente.** Simular filho concluído, perda da entrega, cancelamento do pai e reinício. Exigir uma consolidação, nenhuma releitura confirmada e zero acesso cruzado. Comparar tempo, tokens acumulados na árvore e intervenções com um executor. Só reabrir a adoção de um gateway se houver dois canais necessários e economia mensurável de manutenção que compense o serviço persistente. A leitura não demonstra recuperação do lote sob interrupção forçada.

**Licença.** [MIT](https://github.com/openclaw/openclaw/blob/36979ec9a6c5bdbdc2e0e8c88607b14c885a65d2/LICENSE). Preservar avisos se houver reutilização. Rever permissões de cada canal e termos dos provedores antes de qualquer integração. Nenhum componente incorporado.
