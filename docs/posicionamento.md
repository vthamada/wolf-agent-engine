# Onde o WOLF pode fazer diferença

Avaliação de produto de 16/12/2026, com base na [revisão 048](decisoes/048-homologacao.md). Proposta para validação com operadores. Os critérios do [roadmap](roadmap.md) e da [Issue #1](estudo-001.md) permanecem em vigor.

**O WOLF acompanha as tarefas que você delegou e mostra o que mudou, o que precisa da sua atenção e o que já foi concluído.** A hipótese é que isso economize mais tempo de operação do que acrescentar outro modelo ao chat.

**Próxima direção.** Atribuir ao agente uma responsabilidade contínua, com ambiente próprio, intervenção humana e avisos por exceção. A [comparação de Dots, Duet, Grok Bot, Muse e Skydive](pesquisa/agentes-continuos.md) separa o trabalho autônomo do controle assistido em tempo real.

## Uso pessoal, desenvolvimento e trabalho

A [primeira versão das rotinas](decisoes/049-rotinas.md) atende quem quer acompanhar inscrições, organizar estudos, monitorar publicações ou detectar mudanças em um projeto Git. A pessoa pode começar sem conta empresarial e sem IA. A sugestão de próximo passo é opcional. Para cada público, o [roadmap](roadmap.md#experiências-a-validar) indica o resultado que precisamos medir.

## Primeira aplicação empresarial

O primeiro piloto empresarial envolve uma equipe de comércio eletrônico que confere estoques entre sistemas. O operador quer saber quais variantes merecem atenção, qual fonte foi consultada e quando, e quem pode resolver cada pendência. O gestor quer saber se o lote inteiro foi coberto e quanto esforço restou para a equipe.

No [piloto da Nova Estrela](decisoes/040-estudio-15.md), em 14/12, a seleção incluiu 100 anúncios ativos do Mercado Livre. A primeira passagem teve 30 falhas de leitura. A consulta sequencial só das pendências recuperou as 30 respostas. O saldo digital disponível da Olist era a referência autorizada para esse cliente. As leituras ocorreram em horários diferentes e a correspondência de variantes teve limitações. Recuperar as respostas não valida todos os vínculos nem equivale a auditar o catálogo. A prova foi de leitura, sem enviar dados empresariais a modelos ou alterar os canais.

## O que já podemos demonstrar

| Capacidade | Evidência e limite |
| --- | --- |
| Equipe configurável | O [Desktop para Windows](decisoes/046-desktop.md) permite escolher identidade, instruções e modelo por agente, conversar individualmente ou reunir de 2 a 8 integrantes. O coordenador pode dividir tarefas em paralelo, reunir pareceres, solicitar uma correção e consolidar a resposta. |
| Continuidade entre provedores | Em [uma tarefa com Ollama, Codex, Claude Code e Antigravity](decisoes/047-producao.md), o processo parou após cinco confirmações. Restaram revisão, correção e consolidação. Foram oito tentativas para oito etapas e zero novos envios ao reabrir a tarefa concluída. Outra tarefa teve uma tentativa local sem medição. Os registros do WOLF não comprovam a cobrança externa. |
| Memória e execução | O [guia do Estúdio](guia-estudio.md) descreve histórico protegido, memória por canal, processo auxiliar e retomada. Se o envio for incerto, a equipe precisa verificar o efeito antes de repetir. A prova de reinício do Windows continua aberta. |
| Acesso e consumo | [Modelos locais e APIs](modelos-http.md) incluem Ollama, LM Studio, llama.cpp e conectores de API. Há limites por período no perfil local. Ainda faltam comprovar uso pago autorizado e conciliação entre estações. Um grupo misto pode transmitir conteúdo a serviços externos. |
| Operação protegida | O Estúdio separa projetos e papéis, admite [consultas assíncronas](decisoes/044-consultas-assincronas.md) e [entrega resultados em conversas protegidas](decisoes/045-entrega-protegida.md). O recibo de entrega não demonstra que alguém leu ou aprovou o resultado. |
| Evolution | O [ensaio de triagem](decisoes/040-estudio-15.md) comparou uma regra candidata com a referência em ambiente separado. Só havia uma classe e não houve ganho. A regra ativa foi preservada. A promoção exige avaliação independente. |

## Por que escolher esse foco

A comparação é documental, consultada em 16/12/2026. As páginas públicas podem mudar. As fichas locais registram o recorte estudado e as revisões disponíveis. Não medimos o desempenho relativo dos produtos.

- [OpenBot](https://github.com/openbot-hub/openbot) já combina provedores, comunicação e delegação entre agentes. A [ficha do projeto](pesquisa/openbot.md) também registra pausa e retomada de filas.
- [Hermes Agent](https://github.com/NousResearch/hermes-agent) trabalha com memória e habilidades reutilizáveis. No WOLF, o [teste do Hermes](decisoes/048-homologacao.md) com Qwen local é uma comparação limitada.
- [agentes.chat](https://agentes.chat/pt) apresenta permissões por ferramenta e aprovação. [Paperclip](https://github.com/paperclipai/paperclip) apresenta orçamento, revisão e auditoria. Ver [estudo de permissões](pesquisa/agentes-chat.md) e [estudo de governança](pesquisa/paperclip.md).
- [LangGraph](https://docs.langchain.com/oss/python/langgraph/persistence) documenta persistência e recuperação por etapas. O [estudo de execução](pesquisa/langgraph.md) ajuda a separar esse mecanismo da confirmação de efeitos externos.

A vantagem a provar é operacional. Quanto trabalho um operador consegue encerrar corretamente com as evidências que o WOLF entrega? A parte que vale acumular ao longo do tempo é o conjunto de missões reutilizáveis, critérios de conferência e casos de falha testados em campo. As regras da Olist e do Mercado Livre ficam nos adaptadores da missão.

## Próxima experiência proposta

A ligação geral entre uma conversa do Desktop e uma missão protegida ainda precisa ser construída. Eu priorizaria uma única jornada de leitura.

1. **Preparar.** Na conversa, o operador escolhe uma missão disponível. Antes de executar, revisa projeto, contas, campos, limite, destino e permissões. Só os campos aprovados atravessam a fronteira do projeto. O histórico pessoal fica de fora.
2. **Conferir.** O sistema mostra o total previsto, as leituras confirmadas e as pendências. Cada variante traz fonte, horário e recibo. Zero, ausência, falha de leitura e vínculo duvidoso permanecem distintos.
3. **Retomar.** Após uma interrupção, o operador vê o que foi preservado e o que o WOLF pretende consultar. Uma falha de leitura pode voltar à fila dentro do limite. Uma chamada de efeito incerto exige conciliação.
4. **Decidir.** O operador examina exceções e identifica o responsável. O resumo registra cobertura, decisão e custo conhecido, separando tentativas sem medição. Corrigir canais exige outra autorização e outro ensaio.

## Como decidir se vale ampliar

Comparar a conferência manual e a assistida sobre a mesma fotografia autorizada, alternando a ordem entre lotes comparáveis. Registrar o resultado humano independente antes de exibir a sugestão. Acordar a meta de ganho com o responsável antes do teste.

- **Tempo e custo.** Medir minutos ativos por 100 variantes e custo medido por decisão aceita. Informar separadamente tentativas sem medição e consumo de franquia.
- **Qualidade.** Medir cobertura, omissões, falsos positivos e vínculos inconclusivos. Rejeitar ganho de velocidade que piore a qualidade acordada.
- **Recuperação.** Exigir zero repetições de etapas confirmadas e zero reenvios automáticos de efeitos incertos nos cortes testados. Conferir recibos antes e depois e reconciliar o extrato quando disponível.

Validar uma segunda rotina de leitura com outro conector antes de generalizar a solução. O aceite de produção depende também de restauração em outra estação, continuidade, medição, suporte e liberação gradual previstos no roadmap.
