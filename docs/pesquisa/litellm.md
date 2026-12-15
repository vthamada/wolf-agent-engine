# LiteLLM

P1 · Trilhas 005, 007 e 008 · Revisão [f456d8d5f964](https://github.com/BerriAI/litellm/commit/f456d8d5f964a3cd2009ca7faa8c4c537dd55648) · Consulta em 11/12/2026.

**Pergunta.** Quando compensa centralizar a escolha de modelos sem perder o controle de tentativas, custos e destinos permitidos?

**Decisão proposta — adiar a dependência.** O [estudo 001](../estudo-001.md) usa um único provedor simulado. Se dois provedores forem homologados, comparar adaptadores diretos com o roteador em processo. Considerar o gateway somente quando vários consumidores precisarem de administração central e a economia de manutenção pagar a operação de outro serviço.

## Mecanismos e consequências

- **Documentação.** O [SDK e o gateway](https://github.com/BerriAI/litellm/blob/f456d8d5f964a3cd2009ca7faa8c4c537dd55648/README.md#L507-L517) oferecem pontos distintos de integração. O SDK mantém a chamada na aplicação. O gateway concentra autenticação, autorização e controle de gastos. A [política de contingência](https://docs.litellm.ai/docs/proxy/reliability) prevê novas tentativas antes de trocar de grupo de modelos. Se o WOLF permitir três envios e cada envio disparar uma chamada mais duas repetições, serão até nove solicitações ao modelo antes de qualquer troca de grupo. É um exemplo aritmético, sem medição.
- **Código e documentação interna.** [Router](https://github.com/BerriAI/litellm/blob/f456d8d5f964a3cd2009ca7faa8c4c537dd55648/litellm/router.py#L79-L129) configura tempo limite, novas tentativas, pausa de destinos com falhas e grupos de roteamento. A [descrição do caminho assíncrono](https://github.com/BerriAI/litellm/blob/f456d8d5f964a3cd2009ca7faa8c4c537dd55648/litellm/router.py#L155-L176) oferece verificações opcionais de acesso, orçamento e cota antes da troca de grupo. Ausentes essas verificações, não presumir revalidação automática pelo roteador. Exigir destinos previamente elegíveis para o projeto, região, classe de dados, ferramentas e esquema. Recusar troca por erro de permissão, política ou orçamento.
- **Código.** As [funções para recursos vinculados ao provedor](https://github.com/BerriAI/litellm/blob/f456d8d5f964a3cd2009ca7faa8c4c537dd55648/litellm/router_utils/fallback_event_handlers.py#L318-L364) identificam operações como criação incerta de arquivo ou lote e referências restritas a uma conta. Essa cobertura depende da operação. No WOLF, vincular identificadores externos ao projeto, provedor e conta que os emitiram. Sem confirmação de envio ou conclusão, conciliar antes de reenviar. Uma sessão ou chamada de ferramenta em curso não deve mudar silenciosamente de destino.

## Contabilidade e falhas

O WOLF deve controlar cada tentativa do modelo separadamente das leituras do conector.

1. Reservar orçamento e prazo antes do envio. Desativar repetições internas e trocas implícitas nas camadas que permitirem isso. Se o total efetivo de envios não puder ser limitado ou observado, suspender a homologação.
2. Registrar modelo efetivo, versão da tarifa, tokens, duração, motivo de falha e identificador opaco. Evitar conteúdo bruto. A [calculadora](https://docs.litellm.ai/docs/completion/token_usage) pode depender de preços externos. Versionar a tabela aprovada e marcar preço desconhecido como pendente de conciliação.
3. Respeitar o prazo do 429 e o teto global. Tratar indisponibilidade temporária de um destino separadamente de recusa por limite financeiro. Antes de um novo envio, reconfirmar autorização e saldo e garantir que o trabalho anterior possa ser repetido com segurança.

## Licença e critério de revisão

A [licença raiz](https://github.com/BerriAI/litellm/blob/f456d8d5f964a3cd2009ca7faa8c4c537dd55648/LICENSE) aplica MIT fora da exceção para `litellm/enterprise/`, quando presente. O arquivo de licença específico apontado nessa exceção não foi localizado na revisão consultada. O [produto Enterprise](https://docs.litellm.ai/docs/enterprise) requer licença própria para capacidades adicionais. Delimitar módulos e artefatos, preservar avisos e verificar termos de cada provedor antes de distribuir. A análise não cobre a imagem completa nem suas dependências.

**Teste pendente.** Simular 429 seguido de destino proibido, indisponibilidade após resposta parcial e preço ausente. Comparar número físico de envios, qualidade válida, latência e custo por missão concluída. Só rever a escolha com ganho medido, sem vazamento e sem exceder prazo ou orçamento. Nenhum gateway, SDK ou modelo foi executado.
