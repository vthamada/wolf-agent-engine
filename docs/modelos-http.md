# Modelos HTTP nas conversas do WOLF Desktop

Escolha o provedor de cada agente e confira o modelo e os participantes antes do envio. Uma conversa com agentes locais e remotos pode transmitir mensagens, histórico e resultados aos provedores remotos. Para manter o processamento no computador, use apenas agentes locais com servidores e modelos de confiança e restrinja a saída de rede desses servidores.

As assinaturas pessoais continuam nos clientes oficiais. Não cole cookies ou tokens desses clientes no formulário de API. O WOLF não troca de modalidade após uma falha.

## Assinaturas

Instale o cliente oficial e entre na sua conta individual antes de abrir o WOLF. Escolha Codex com ChatGPT, Claude Code com assinatura ou Antigravity com conta Google pessoal. Confira a modalidade, as cotas e a ausência de uso extra ou de cobrança por projeto antes de confirmar. Não compartilhe contas entre instalações. As credenciais ficam sob a gestão do cliente oficial. A disponibilidade depende do plano e dos diagnósticos do cliente.

No Desktop, edite cada agente de assinatura, clique em **Ver modelos**, confira o vínculo e clique em **Salvar agente**. Faça isso também para agentes criados em versões anteriores. O WOLF guarda uma referência por cliente e perfil do Windows, derivada por HMAC com chave protegida por DPAPI. A identificação é conferida novamente antes do envio. A referência não comprova saldo ou modalidade de cobrança. Confira esses limites no serviço.

A troca de conta exige confirmar o novo vínculo. O agente deixa de receber automaticamente as lembranças do vínculo anterior. O histórico continua acessível ao usuário do Windows. Mantenha a conta original até concluir tarefas pausadas. Rodadas antigas sem identificação da conta podem ser lidas, mas ficam impedidas de enviar novas consultas pela assinatura.

No Desktop, **Provedores → Ver modelos** e a confirmação da conversa exibem a franquia livre na consulta quando o cliente a fornece. O Codex informa uma ou duas janelas. O Antigravity informa cinco horas e semana. O Claude Code não forneceu percentuais na verificação de 16/12/2026. A consulta não reserva franquia. Confira outra vez no cliente antes de uma missão longa.

## Servidores locais

Inicie o servidor no próprio computador, disponível somente em `127.0.0.1`. Carregue um modelo de conversa com saída estruturada. A porta pode ser alterada. O transporte local usa HTTP sem chave. Não habilite acesso pela LAN.

| Provedor | Base padrão | Como conferir |
| --- | --- | --- |
| Ollama | `http://127.0.0.1:11434` | Inicie o servidor com [nuvem desativada](https://docs.ollama.com/faq) e confira os modelos com `ollama list`. O WOLF consulta [tags](https://docs.ollama.com/api/tags), verifica o modelo e usa [chat](https://docs.ollama.com/api/chat) com JSON Schema. |
| LM Studio | `http://127.0.0.1:1234/v1` | No painel Developer, carregue o modelo e inicie o servidor local. Confira o suporte a [saída estruturada](https://lmstudio.ai/docs/developer/openai-compat/structured-output). |
| llama.cpp | `http://127.0.0.1:8080/v1` | Inicie [llama-server](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) com um modelo de chat e um alias curto usando `--alias`. Confira o catálogo em `/v1/models`. |

O WOLF não baixa modelos. No Ollama, selecione o nome completo exibido no catálogo. O cliente exclui referências de nuvem e acrescenta o [sufixo de origem local](https://github.com/ollama/ollama/blob/main/internal/modelref/modelref.go) na consulta de detalhes e na inferência. Servidores antigos que não reconheçam esse sufixo precisam de atualização. Um endereço local, sozinho, não garante que um servidor de terceiros processe os dados sem sair da máquina.

## APIs com chave própria

| Conexão | Base | Geração |
| --- | --- | --- |
| OpenAI | `https://api.openai.com/v1` | [Chat Completions](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create) com `store=false` e `max_completion_tokens` |
| Anthropic | `https://api.anthropic.com/v1` | [Messages com saídas estruturadas](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) |
| Google Gemini | `https://generativelanguage.googleapis.com/v1beta` | [generateContent](https://ai.google.dev/api/generate-content) com `responseJsonSchema`. Informe o modelo sem o prefixo `models/`. |
| Compatível | Base HTTPS do fornecedor, incluindo o caminho de versão | Exige autenticação Bearer, `/chat/completions`, `max_tokens` e `response_format` do tipo `json_schema`. |

Use uma chave exclusiva do destino escolhido. Configure o limite cumulativo de tentativas e o máximo de tokens de saída por chamada. Cada etapa do grupo pode consumir uma tentativa. A reserva acontece antes da geração e não há reembolso automático se a resposta se perder. Remover uma conexão não zera o consumo. Controle também o orçamento no provedor, pois preço, entrada, cache e raciocínio variam por modelo. Se a medição vier incompleta, o resultado fica sem medição.

No Desktop, vincule a configuração ao agente em **Ver modelos → Salvar agente**. A referência identifica a versão da conexão local. Ela não prova quem é o titular da chave. Ao editar a conexão, confirme o vínculo de novo. Uma rodada anterior com vínculo diferente não poderá fazer novos envios. O histórico permanece disponível.

Cada conexão de API oferece limites opcionais de chamadas por dia, semana e mês, além do teto acumulado. As janelas começam à meia-noite UTC, na segunda-feira para a semana e no dia 1 para o mês. Um campo vazio deixa o período sem limite adicional. Zero impede novas reservas. Vale o menor saldo. Reservas de versões anteriores sem data contam em todas as janelas. O relógio anterior à última reserva também impede novos débitos. As verificações valem no perfil Windows atual. Instalações em máquinas distintas não compartilham esses tetos.

Antes de iniciar uma coordenação paralela, o Desktop verifica se há saldo para o plano, a preparação opcional, os pareceres, a revisão, uma possível correção e a conclusão. O consumo é debitado por envio. Uma atividade concorrente ainda pode ocupar o saldo previsto. O provedor controla o preço e a cobrança.

Deixe a lista de modelos em branco para consultar o catálogo. A descoberta considera a primeira página, limitada a mil IDs, e pode incluir modelos sem suporte ao formato exigido. Uma lista explícita restringe o catálogo local e substitui a descoberta remota. Nesse último caso, só o envio confirma se a chave permite usar aquele modelo. Os IDs aceitam até 100 caracteres. Para a conexão compatível, use um domínio público HTTPS sem credenciais na URL, parâmetros ou fragmentos. O cliente não segue redirecionamentos nem usa proxies.

## Chaves e autorizações

A tela **Provedores** permite configurar, testar o catálogo e remover a conexão. Ao editar, deixe a chave em branco para conservar a anterior no mesmo endereço. Trocar o endereço requer outra chave. Cada alteração gera uma nova revisão. Rodadas antigas não podem enviar novas etapas por essa conexão alterada. Remover uma conexão não devolve as chamadas já reservadas. O limite por API é acumulado para esse perfil Windows e independe do teto menor da conversa. A conta pode ter gastos em outros aplicativos ou computadores.

Os pedidos e as respostas ficam protegidos pela DPAPI do Windows. Chaves são protegidas separadamente. Nomes, instruções de agentes, modelos e metadados de uso ficam no disco local. Use uma conta Windows individual e evite dados sensíveis nesses campos. O histórico não é um backup entre computadores.

## Limites e evidência

A integração aceita somente texto com os campos `texto` e `proximo`. Não oferece ferramentas ao modelo. Respostas truncadas, chamadas de ferramentas ou formato inválido deixam o turno sem confirmação. Confira a cobrança antes de conciliar. O cliente limita o corpo a 4 MiB, o catálogo e a consulta de detalhes a 12 segundos cada e a geração remota a 180 segundos e a local a 420 segundos. Interromper o cliente não garante cancelamento no servidor.

Se apenas o parecer de um especialista local falhar e o auxiliar já tiver encerrado, confira o servidor em **Conferir tentativa**. Depois de confirmar a falha, é possível reservar um turno adicional no mesmo modelo local uma vez por especialista nessa rodada. A tentativa anterior é mantida sem medição. A reserva não aciona provedores. Em **Histórico local**, confira as etapas e autorize a retomada. Esta opção não vale para assinaturas ou APIs.

Em 16/12/2026, o Qwen3 4B Instruct respondeu pelo Ollama, pelo llama.cpp b13378 e pelo [daemon oficial do LM Studio](https://lmstudio.ai/docs/developer/core/headless) llmster 0.1.5-1. O histórico recuperou cada resposta ao reabrir o WOLF, com uma tentativa em cada perfil descartável. Cada prova fez uma pergunta técnica diferente. Os números de tokens não servem como comparação de desempenho.

Em 16/12/2026, a descoberta real no Ollama 0.40.22 retornou `qwen3:4b-instruct`. A consulta de detalhes com origem local confirmou um modelo GGUF com geração de texto. Consultas HTTPS aos catálogos oficiais sem credenciais retornaram HTTP 401 na OpenAI e na Anthropic e HTTP 403 no Gemini. Esses testes de transporte não validam credenciais, inferência nem cobrança. Cada combinação de servidor, modelo e conta exige uma conversa real para homologação.
