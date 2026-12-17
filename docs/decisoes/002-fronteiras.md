# Decisão 002 · Fronteiras de uma missão empresarial

**Estado — proposta** · Revisada em 12/12/2026 · A [decisão 001](001-executor.md) compara os executores. A [decisão 003](003-missao-local.md) registra quais partes dos contratos foram exercitadas com dois adaptadores simulados. A [prova do Hermes em contêiner](../pesquisa/hermes-001.md) exercita o agente com respostas roteirizadas. A integração de provedores reais e a execução distribuída ficam pendentes.

## Decisão

Começar com um processo e quatro responsabilidades. O núcleo decide se uma ação cabe no projeto e no orçamento, e confirma o progresso. O executor recebe uma unidade autorizada e devolve um resultado estruturado. O conector verifica novamente a permissão no ponto de acesso. A extensão interpreta o resultado segundo as regras da organização. Reutilizar SQLite enquanto houver um único escritor local e nenhuma necessidade comprovada de agendamento distribuído.

```mermaid
flowchart LR
    X["Extensão de domínio"] -->|missão| N["Núcleo e política"]
    N -->|reserva| D[("Registro por projeto")]
    N -->|passo autorizado| E["Executor substituível"]
    E -->|pedido de ferramenta| N
    N -->|operação limitada| C["Conector do projeto"]
    C -->|resposta tipada| N
    N -->|confirmação| D
    N -->|evidência| X
    E -.->|opcional| M["Adaptador de modelo"]
```

No [ensaio A](../../wolf_engine.py), as funções estão juntas, a fixture contém os valores sintéticos e `run_job` cria o conector. A primeira extração deve passar só os identificadores ao executor. O conector fica com a fonte e a capacidade de consulta. Um gateway recebe pedidos e apresenta estados quando houver mais de um canal. O [OpenClaw](../pesquisa/openclaw.md) ajuda a definir esse limite e os riscos de compartilhar um processo entre organizações.

## Contratos propostos v1

| Contrato | Dados mínimos | Regra verificável |
| --- | --- | --- |
| Missão | versão, organização, projeto, identificador de tarefa, revisão da fonte, referências de itens, prazo, política e orçamento | Resolver organização e projeto pelo contexto autenticado. Rejeitar divergência no corpo. Preservar a identidade entre reinícios e bloquear conteúdo diferente sob a mesma revisão. |
| Passo | missão, identificador do passo, responsável, revisão de posse, capacidades permitidas, versão do esquema e prazo | Só o responsável vigente pode concluir. O passo pode ser determinístico ou usar um adaptador. Nenhuma credencial viaja na mensagem. |
| Pedido de ferramenta | passo, item, tentativa reservada, nome, versão, parâmetros tipados e referência de autorização | Resolver conector e credencial no projeto. Checar operação, alvo e validade antes da saída. A autorização pode ser menor que o catálogo descoberto. |
| Resultado | identidade completa, item, qualidade, valor tipado ou nulo, instante, versão da fonte e referência de evidência | Validar esquema e escopo antes de confirmar. Um valor zero é conhecido. Ausência válida e falha final permanecem distintas. |
| Evento | sequência local, identidade, responsável, tentativa, ferramenta e versão, desfecho, instante e prazo de nova tentativa | Armazenar o mínimo para explicar a transição. Proibir prompts, respostas brutas, tokens de acesso e campos livres do conector nos eventos. |
| Proposta de negócio | referências aos resultados, versão da regra, decisão sugerida, justificativa e revisão necessária | Pertence à extensão. Uma recomendação não tem permissão de produzir um efeito externo. |

No ensaio, o identificador de projeto é global dentro do banco. Para múltiplas organizações, resolver uma partição por organização e projeto antes de abrir qualquer arquivo. Usar o mesmo escopo em chaves de cache, filas, memória, credenciais, contadores e trilhas. Uma organização nunca seleciona livremente o banco de outra. O teste de alpha e beta não comprova essa separação física.

## Execução e reconciliação

A reserva durável precede a saída e reduz o saldo de tentativas. Um recibo confirma resultado ou espera. O executor só recebe o trabalho pendente. O registro do conector permite distinguir uma reserva órfã de uma chamada observada. Uma simples chave de criação pode colidir sem escopo, como mostrou o [ensaio SQL](../pesquisa/kanban-sql.md).

| Evento | Ação do núcleo |
| --- | --- |
| 429 de limite temporário | Respeitar o instante informado. Para a fixture o limite é por item. Se um provedor compartilhar cotas, guardar também o prazo do escopo de cota e aplicar o mais restritivo. |
| 429 sem classificação ou teto financeiro | Suspender para revisão até conhecer causa e limite autorizado. Impedir troca automática para uma conta ou modelo mais caro. |
| Queda entre reserva e confirmação | Contar a reserva. Se a leitura é segura e o atraso máximo conhecido, recuperar conservadoramente. Se faltar garantia, reconciliar ou pedir revisão. Não reenviar uma futura operação com efeito incerto. |
| Retorno inválido, streaming interrompido, fim de turno com erro | Descartar como resultado final, registrar classe do erro e contabilizar consumo conhecido. Cobrança desconhecida continua pendente. |
| Reenvio de evento ou resposta após reatribuição | Identificar duplicata pela chave de entrega e verificar a revisão de posse. Preservar recibos anteriores e impedir outra conclusão. |
| Cancelamento | Interromper novos despachos, propagar aos dependentes e reconciliar os que já saíram. Distinguir pedido de cancelamento de confirmação do cancelamento. |

Se erros repetidos atingirem vários itens de um mesmo recurso, avaliar um bloqueio temporário por conector e escopo de cota. Comparar chamadas desperdiçadas e tempo de recuperação. A falha de i05 no estudo 001 continua permitindo i06–i10. [LangGraph](../pesquisa/langgraph.md) e [Temporal](../pesquisa/temporal.md) sugerem testes de retomada por etapa e efeito. A prova atual não requer dois registros de progresso.

## Runtimes, modelos e protocolos

A seleção deve partir da capacidade exigida, modalidade de acesso aprovada, destino dos dados, prazo restante e custo máximo autorizado. O mesmo esquema de saída vale para uma função local, um runtime e uma chamada de modelo. Recusar versão incompatível ou capacidade ausente antes de despachar. O identificador de sessão é metadado opcional.

| Alternativa | Papel e risco | Ensaio antes de integrar |
| --- | --- | --- |
| [Codex](../pesquisa/codex.md) e [ACP](../pesquisa/acp.md) | Adaptar eventos de cliente e agente. O histórico reproduzido pode conter uma ação já concluída. | Reconectar durante espera e entregar o mesmo evento duas vezes. Exigir os mesmos resultados e contagens de A. |
| [Hermes](../pesquisa/hermes-agent.md) e [Claude Agent SDK](../pesquisa/claude-agent-sdk.md) | Runtime com sessões, ambiente e ferramentas próprias. Exigir imagem revisada, diretório novo, credenciais específicas e sem fallback pessoal. | Simular fim com erro, variáveis indevidas e tentativa interna extra. Observar a saída real no conector. |
| [Gemini CLI](../pesquisa/gemini-cli.md) | Acesso, permissões e cobrança variam por modalidade. | Rever disponibilidade e contrato antes de testar uma interface oficial. Recusar login pessoal e operações não autorizadas. |
| [LiteLLM](../pesquisa/litellm.md) | Roteador opcional quando houver dois provedores habilitados. Pode somar repetição e fallback. | Comparar roteador e integração direta com cota compartilhada, falha de rede e custo desconhecido. |
| [Ollama](../pesquisa/ollama.md) | Inferência local sujeita a capacidade, licença dos pesos e erros durante o fluxo. | Medir fila, memória, energia, latência e qualidade. Verificar ausência de tráfego externo. |
| [MCP](../pesquisa/mcp.md) | Descoberta e invocação de ferramentas ou recursos. | Fixar revisão, operação e hash do esquema. Negar catálogo modificado, escrita direta, acesso cruzado e instrução embutida. |

Na trilha 002, os [dois adaptadores simulados](../../packages/missions/adaptadores.py) recebem referências de um passo. Um devolve o pedido diretamente, o outro emite início, progresso e fim, repete o último evento e perde a sessão a cada avanço. Os [testes](../../tests/test_missao.py) conferem resultado por item, consultas, prazo e isolamento. O protocolo é interno ao ensaio. A conformidade com MCP, ACP e App Server permanece pendente.

### Perfil de execução por agente

O [OpenBot da Nightly Labs](../pesquisa/openbot.md#provedor-e-modelo-por-agente) documenta sessões independentes e seleção de Hermes por ACP. Para o WOLF, propor uma configuração versionada por organização, projeto e agente. Distinguir quatro decisões.

| Campo do perfil | Quem define e como verificar |
| --- | --- |
| Papel e identidade | A extensão declara a função. O núcleo resolve identidade e escopo antes de avaliar o pedido. |
| Runtime e protocolo | O projeto aceita adaptadores e versões específicos. Um agente pode usar Hermes via ACP, outro pode usar Codex via App Server, e a coleta determinística pode dispensar modelo. |
| Provedor de modelo, modelo e conta | Selecionar no catálogo permitido do runtime. Usar referência de credencial isolada por projeto, com limite de gasto e destino de dados aprovados. Nenhum segredo no perfil. |
| Alternativas e autorização | Manter a troca automática desligada por padrão. Aplicar a interseção entre permissões da missão, do agente e do conector. Uma mudança de modelo não reinicia orçamento, prazo ou contador de tentativas. |

**Teste sintético executado.** O coordenador entrega ao revisor apenas identificadores de evidência. A troca de coletor durante a espera conservou o prazo da fonte. A troca de responsável pela revisão invalidou o pedido anterior. A [prova dos dois provedores](../pesquisa/prova-005.md) também descartou uma resposta tardia sem duplicar a consolidação. As alternativas dependem de permissão explícita e saldo. A prova cobre o 429 por item da fixture. Uma cota compartilhada por várias missões ainda exige controle próprio.

## Coordenação, memória e supervisão

O padrão inicial é uma sequência determinística. [OpenBot](../pesquisa/openbot.md) fundamenta perguntas diretas, canais, delegação e transferência. [Agents SDK](../pesquisa/openai-agents-sdk.md) distingue consulta e entrega da conversa. [CrewAI](../pesquisa/crewai.md) ajuda a decidir quando um gerente dinâmico justifica custo. Manter um responsável por revisão. Um revisor só recebe evidências autorizadas. O pai consolida divergências e responde pela decisão. Se houver mensagens assíncronas, confirmar a intenção de entrega com o resultado e aceitar respostas idempotentes. [A2A](../pesquisa/a2a.md) interessa quando existirem executores com administrações independentes.

A fila de supervisão deve responder quem é o responsável, o que foi confirmado, qual dependência falta, quando é seguro tentar de novo e o que precisa de aprovação. A aprovação fica fora do modelo, com escopo, validade e resumo do pedido. Correção do pedido invalida a aprovação. Uma instrução recebida em texto é dado externo.

Separar registro da missão, memória de trabalho descartável e conhecimento aprovado. Cada memória persistente precisa de origem, escopo, finalidade, prazo de retenção e versão. Comprimir ou apagar contexto nunca altera recibos. Seguir o formato de [Agent Skills](../pesquisa/agent-skills.md) só após revisão de procedência, licença, conteúdo, permissões e hash. Fixar a versão na missão e testar reversão. Uma sugestão do modelo não publica uma skill.

## Primeira aplicação empresarial

A Nova Estrela será a primeira extensão. A validação proposta para a trilha 010 usa catálogo fictício, nenhuma conexão real. A extensão recebe registros de evidência e cria uma fila de propostas ordenada por critérios próprios. Uma regra sintética pode encaminhar um valor ausente para revisão de cadastro e uma falha para revisão técnica, preservando zero como observação válida. Trocar a regra ou usar outro catálogo deve manter o mesmo núcleo. Repetir com dois projetos de IDs coincidentes e prioridades opostas. O núcleo não importa modelos de catálogo, regras de estoque, fornecedores, preços ou sistemas do primeiro cliente.

**Condição de avanço.** Usar a [matriz de investigação](../pesquisa/README.md) para decidir a próxima prova. Qualquer nova dependência deve resolver uma falha reproduzida ou melhorar uma métrica escolhida, mantendo as seis condições da Issue #1.
