# Assinaturas em conversas com vários agentes

**Atualização do piloto 10.** A [decisão 035](../decisoes/035-coordenacao-paralela.md) mede a sobreposição de duas chamadas de especialistas em clientes diferentes. Um terceiro cliente planejou a distribuição, revisou as duas respostas, pediu uma correção e consolidou o resultado. As assinaturas continuam individuais.

**Atualização do piloto 09.** A [decisão 034](../decisoes/034-antigravity.md) substitui a restrição de revisão final da primeira prova. O Antigravity pode atender sozinho ou coordenar um pedido do titular usando o agente personalizado do cliente oficial. O WOLF valida o destino indicado antes de autorizar outra assinatura.

**Atualização do piloto 08.** A [decisão 033](../decisoes/033-grupo-misto.md) registra a prova real posterior a este levantamento, a confirmação do titular para o que os clientes não informam e os controles disponíveis nas versões testadas.

**Consulta documental de 14/12/2026 · Proposta.** Um grupo neste estudo reúne perfis de software operados por um titular. Distribuir pedidos de vários usuários pela assinatura de uma pessoa exige outra avaliação. A [decisão 026](../decisoes/026-provedores.md) registrou Claude Code 2.1.332 e Antigravity 1.5.27. As páginas consultadas são atualizadas pelos fornecedores. Não verificamos instalações, contas, franquias ou cobranças nesta pesquisa.

## Claude Code

A [nota de 30/10/2026 sobre o Agent SDK](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan) confirma que o titular autenticado pelo plano consome a franquia ao executar `claude -p`. Se ativados, [créditos de uso adicionais](https://support.claude.com/en/articles/12429409-manage-usage-credits-for-paid-claude-plans) podem assumir a cobrança automaticamente ao esgotar o limite.

As [condições de integração](https://code.claude.com/docs/en/legal-and-compliance) permitem oferecer o binário original sob condições comerciais, com autenticação individual pelos fluxos do fornecedor. Restringem intermediação de credenciais e o uso de planos pessoais para atender outros usuários. O WOLF deve deixar o login no cliente oficial. O [modo programático](https://code.claude.com/docs/en/headless) carrega por padrão recursos locais como hooks, extensões e servidores MCP. A opção `--bare` limita essa descoberta e também impede o login por assinatura.

**Recomendação.** Antes de incluir esse cliente em grupos autônomos, verificar com o fornecedor a modalidade de integração, comprovar bloqueio de excedentes e testar o isolamento sem herdar ferramentas. O diagnóstico de login da [decisão 027](../decisoes/027-turnos.md) deixa esses pontos em aberto.

Para um produto empresarial, planos elegíveis podem incluir [créditos mensais da plataforma](https://support.claude.com/en/articles/17154008-monthly-api-credits-for-max-ultra-and-team-plans). Essa alternativa requer organização vinculada e chave de API. Saldos pagos, recarga ou faturamento por contrato podem cobrir excedentes. Manter fora da opção de uso exclusivo por assinatura.

## Google Antigravity

A [seção 6 dos termos do Google](https://antigravity.google/terms/) admite usar o cliente original via ACP, em modo não interativo ou como subagente de outro executor. Veda transformar esse cliente em intermediário de inferência bruta, extrair credenciais para outro programa ou compartilhar benefícios individuais. A seção 5 trata da utilização e retenção de conteúdo. Avaliar esses requisitos antes de enviar dados empresariais.

O [login do cliente](https://antigravity.google/docs/install/) pode usar conta Google pessoal, projeto de nuvem com faturamento por consumo ou outras credenciais. A [configuração de créditos](https://antigravity.google/docs/cli/credits/) permite desligar o uso de créditos após esgotar a franquia. Isso não identifica por si só a modalidade ativa. No [modo não interativo](https://antigravity.google/docs/cli/headless/), a seleção automática pode permitir comandos e acesso a arquivos sem nova aprovação. O cliente pode terminar com código zero mesmo após recusar uma ferramenta.

**Recomendação.** Investigar a execução como subagente oficial com tarefa delimitada. Antes de liberar, comprovar conta e modelo, uso de créditos adicionais desligado, política efetiva de ferramentas e tratamento de recusas. Uma resposta bem-sucedida de `agy usage` é insuficiente para isso.

## Aplicação ao WOLF

Em cada delegação, validar o agente de destino, a permissão de receber o contexto e a conexão efetiva antes do envio. Se a rota aprovada estiver indisponível, interromper e explicar o motivo. Trocar de conta, provedor ou modalidade de cobrança requer nova escolha do operador. Um teto de turnos limita despachos locais. O fornecedor determina o consumo efetivo de franquia.
