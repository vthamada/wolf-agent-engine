# Ollama

P1 · Trilhas 004, 005, 006 e 008 · Revisão [1d3e7b7cc6b7](https://github.com/ollama/ollama/commit/1d3e7b7cc6b70af7816cf832f30f6901d66a06bb) · Consulta em 11/12/2026.

**Pergunta.** Uma tarefa de análise pode atingir a qualidade necessária sem enviar conteúdo a um provedor remoto, dentro do hardware e do prazo disponíveis?

**Decisão proposta — adiar o serviço local.** O [estudo 001](../estudo-001.md) já define quais consultas fazer e como interpretar cada valor. Reservar uma futura comparação para classificação de texto sintético com resultado esperado verificável. Manter inferência, autorização de ferramentas e gravação de progresso em componentes distintos.

## Modelo de execução e isolamento

- **Código.** Em [ChatRequest](https://github.com/ollama/ollama/blob/1d3e7b7cc6b70af7816cf832f30f6901d66a06bb/api/types.go#L139-L172), o cliente fornece mensagens, modelo, formato e ferramentas. `keep_alive` controla a permanência do modelo na memória. O WOLF deve montar o contexto mínimo a cada solicitação e guardar evidências e histórico por projeto em armazenamento próprio. Um modelo carregado não permite concluir que a missão anterior terminou.
- **Documentação.** O [ciclo de ferramentas](https://docs.ollama.com/capabilities/tool-calling) deixa a execução a cargo do cliente. Tratar uma chamada gerada como uma proposta. Validar operação, identidade e argumentos no conector. Verificar no cliente o [esquema de saída](https://docs.ollama.com/capabilities/structured-outputs) e a semântica do resultado. Rejeitar uma saída válida em JSON que transforme um item ausente em zero.
- **Documentação e código.** A [API local](https://github.com/ollama/ollama/blob/1d3e7b7cc6b70af7816cf832f30f6901d66a06bb/docs/api/authentication.mdx) dispensa autenticação. A [configuração local](https://github.com/ollama/ollama/blob/1d3e7b7cc6b70af7816cf832f30f6901d66a06bb/docs/faq.mdx#L186-L211) documenta `OLLAMA_NO_CLOUD=1` e escuta padrão em loopback. Em eventual ensaio, limitar a rede ao executor da prova, bloquear saída externa e impedir acesso de outros projetos ao processo. Confirmar antecipadamente o modelo local autorizado. Os campos [RemoteHost e RemoteModel](https://github.com/ollama/ollama/blob/1d3e7b7cc6b70af7816cf832f30f6901d66a06bb/api/types.go#L646-L666) ajudam a detectar desvio depois da resposta, quando os dados já poderiam ter saído.

## Fila, recuperação e custo

O [agendador](https://github.com/ollama/ollama/blob/1d3e7b7cc6b70af7816cf832f30f6901d66a06bb/server/sched.go#L234-L267) tenta obter um executor carregado ou colocar o pedido na fila limitada. A [documentação de capacidade](https://github.com/ollama/ollama/blob/1d3e7b7cc6b70af7816cf832f30f6901d66a06bb/docs/faq.mdx#L361-L388) associa saturação a HTTP 503 e explica que o paralelismo aumenta a memória de contexto. Limitar a concorrência, aplicar prazo por tentativa e evitar uma segunda fila sem limite. O [erro durante o fluxo](https://docs.ollama.com/api/errors) pode vir em um objeto NDJSON após o início de uma resposta HTTP bem-sucedida. Descartar resultados parciais sem confirmação terminal, preservar o progresso já confirmado pelo conector e registrar apenas a classe da falha.

Medir separadamente carregamento a frio e execução com modelo residente, tempo de espera, pico de RAM e VRAM e qualidade por classe. As [métricas da resposta](https://github.com/ollama/ollama/blob/1d3e7b7cc6b70af7816cf832f30f6901d66a06bb/api/types.go#L683-L693) incluem tempo de carga e contagem de tokens de entrada e saída. Para comparar com uma API, dividir energia, uso amortizado de hardware e operação pelos resultados aceitos, incluindo tentativas descartadas.

## Licença e condições de revisão

A [licença MIT do runtime](https://github.com/ollama/ollama/blob/1d3e7b7cc6b70af7816cf832f30f6901d66a06bb/LICENSE) pede preservação de avisos. Conferir os [termos de serviço](https://ollama.com/terms) e, separadamente, cada licença dos pesos, modelo base e adaptações. Inventariar versão e hash do artefato, confrontar os [metadados de licença, capacidades e manifestos](https://github.com/ollama/ollama/blob/1d3e7b7cc6b70af7816cf832f30f6901d66a06bb/api/types.go#L926-L961) com as fontes originais e suspender adoção se faltar autorização para o uso previsto.

**Teste pendente.** Simular saturação, fluxo interrompido, pedido de escrita e tentativa de recuperar contexto de outro projeto. Exigir zero efeito indevido. Rever a opção local somente após verificar licença do modelo, ausência de tráfego externo, desempenho e custo por resultado aceito em ao menos três rodadas comparáveis. Nenhum peso foi baixado, servidor iniciado ou consumo medido.
