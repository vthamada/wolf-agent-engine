# Roadmap de implementação do WOLF Agent Engine

**Atualização de 22/12/2026 · Estúdio 18 em homologação · Versões 13 a 24**

O [WOLF Evolution](#wolf-evolution) atravessa as versões 13 a 22 e acrescenta dois marcos de engenharia e pesquisa. Veja os [seis níveis de autonomia](#níveis-de-autonomia) e as [entregas transversais](#entregas-transversais).

O WOLF deve ajudar pessoas, desenvolvedores, profissionais independentes e equipes a delegar tarefas e acompanhar resultados. Uma rotina pessoal deve funcionar sem cadastro empresarial. Cada usuário escolhe se precisa de IA. A Nova Estrela continua como primeira aplicação empresarial, com regras e credenciais separadas do núcleo.

## Organização do código e distribuição

A [etapa 056](decisoes/056-custodia-despacho.md) separa custódia, recibos e transporte e prepara os instaladores com inventário externo, origem por commit e reconstrução a partir das fontes. A candidata continua sem assinatura.

A [etapa 055](decisoes/055-contratos.md) extraiu contratos de identidade, caminhos, estado e processos. A integração contínua verifica os dois sistemas e a reprodução dos pacotes.

A [etapa 054](decisoes/054-arquitetura.md) separou as aplicações dos pacotes internos, das integrações e dos ensaios. Windows e Linux usam a mesma montagem do aplicativo. A [regressão de arquitetura](../tests/test_arquitetura.py) acompanha a Issue #1. Os critérios de aceite operacional e de produção permanecem abertos conforme as trilhas abaixo.

## Rotinas e agentes em operação contínua

A [decisão 049](decisoes/049-rotinas.md) registra o primeiro recorte funcional no Desktop e os testes de instalação, retomada e IA local. A [decisão 050](decisoes/050-rotinas.md) documenta o vínculo com conversas, o disparo local, a supervisão e a navegação assistida. A [decisão 051](decisoes/051-computador.md) documenta o painel Computador, a prévia de [Linux](linux.md) e a preparação do código sob [Apache 2.0](../LICENSE), com [marca reservada](../MARCA.md). A [decisão 052](decisoes/052-computador.md) registra o roteiro autenticado, o leitor, o disco por agente e o [estudo do Browser Use e do Playwright](pesquisa/navegadores052.md). A [decisão 053](decisoes/053-linux.md) descreve o Linux gráfico por agente e a prova de retomada em duas VMs. A tabela acompanha a expansão de produto separadamente das 67 entregas originais. Cada linha exige a prova indicada para encerrar a prioridade.

| Prioridade | Capacidade e público | Disponível agora | Próximo aceite |
| --- | --- | --- | --- |
| P0.1 | Continuidade sem janela para todos | Executor independente com supervisor, recuperação após queda ou falta de progresso do filho, início optativo no login | Provar 24 h, reinício do Windows, recuperação do próprio supervisor e continuidade em outra máquina com o computador pessoal desligado |
| P0.2 | Navegador para pesquisa e acompanhamento | Leitura pública e rotinas. No Windows, roteiro Playwright após login humano com até quatro destinos, busca de título, parada por ambiguidade, expiração ou 429. Duas sessões testadas em portal local. Pesquisa pública autônoma em até três páginas por autorização com reserva e reconhecimento de interrupções | Validar duas contas autorizadas em serviço real, recibo durável e reconciliação de interrupções e limites entre sessões |
| P0.3 | Iniciativa por objetivo | Lembretes, página e Git, vínculo autorizado a agente ou grupo, pareceres locais, avisos na conversa, evento único pela CLI e histórico local por rotina com recibos e tokens por agente | Medir utilidade e omissões com usuários, notificações fora da janela e fontes recorrentes autenticadas |
| P0.4 | Permissões e supervisão | Pausa geral, revisão por ação, rascunho, leitor paginado Win32 em processo separado, perfil web e análise isolada. Controles de sessão e aplicativo por agente no Linux gráfico. Mediana de 465 ms para pausa do leitor Win32 sob carga na prova 053 | Definir meta de latência, validar aplicativos independentes autorizados e recuperar encerramentos abruptos |
| P1 | Computadores próprios e coordenação | [Estudo de arquitetura](pesquisa/agentes-continuos.md) e estação Docker com volume por agente, nota cifrada e retomada após corte antes e depois do commit. [Linux gráfico](pesquisa/linux053.md) em QEMU, sem rede direta, com disco por agente. Duas VMs retomadas no painel após queda do controlador | Validar host Linux nativo, cópia e restauração em outra estação, política de descarte, programas independentes e coordenação de sessões por modelos com permissões explícitas |
| P2 | Assistência em tempo real | Pesquisa | Controle de janela autorizada, voz, demonstração de tarefas e distribuição entre máquinas com revisão independente |

### Distribuição e compatibilidade

A revisão 056 prepara em conjunto Windows, Linux e fontes. Para liberar a prévia Linux, validar sessão gráfica, servidor de modelos local real, dependências na máquina de destino, atualização e recuperação da chave. Antes da publicação pública, revisar dados e direitos do material escolhido, definir o canal de segurança e publicar somas verificáveis. O pacote de fontes seleciona arquivos individualmente e preserva os logotipos originais. Não publique o histórico privado do desenvolvimento como parte dele.

### Experiências a validar

- **Vida pessoal e estudos.** Acompanhar inscrições e organizar sessões de estudo. Medir tempo de configuração e avisos úteis, inclusive sem provedor.
- **Desenvolvimento.** Detectar uma nova revisão, oferecer uma lista de conferência e futuramente executar testes em cópia isolada com aprovação. Medir mudanças detectadas, repetições e isolamento.
- **Criação e trabalho independente.** Acompanhar prazos de publicação e atualizações de fontes públicas. Avaliar se a sugestão ajuda a escolher a próxima ação.
- **Equipes e empresas.** Ligar a exceção a uma missão protegida sem transferir dados pessoais por padrão. Manter a leitura e o aceite da Nova Estrela no escopo já acordado.

## Histórico de entregas

[Agentes em operação contínua, navegador e computador próprio](pesquisa/agentes-continuos.md) · Proposta de evolução e testes para 17.3, 18.2, 19.3, 20.4 e 22.3.

[Proposta de produto e critérios de validação com operadores](posicionamento.md) · Subsídio para 19.3 e 21.4.

**[Homologação das dez pendências · decisão 048](decisoes/048-homologacao.md).** O Desktop ganhou limites de API por período e vínculo de conexão. A revisão documenta a comparação do Hermes com o Qwen via Ollama, a [retomada após queda](continuidade-048.md), a [restauração sem publicar](recuperacao-048.md), as [exigências do aceite](aceite-048.md) e a evidência necessária para encerrar cada item.

**[Grupos mistos e liberação gradual · decisão 047](decisoes/047-producao.md).** Duas tarefas combinaram Ollama e três assinaturas reais. A segunda retomou três etapas após o corte, preservou as cinco anteriores e concluiu sem duplicatas. Avançaram o vínculo de conta, a conciliação de parecer local, a medição de excedentes, a [continuidade](continuidade-047.md), a [restauração da organização](recuperacao-047.md) e o [controle de implantação](rollout-047.md).

**[WOLF Desktop · decisão 046](decisoes/046-desktop.md).** A edição individual inicia sem exemplos e permite combinar três assinaturas, três servidores locais e quatro opções de API em agentes e grupos. O pacote incorpora o Python. As evidências de execução local e os limites de cobrança mantêm 18.2, 18.4 e 22.4 em homologação.

**[Consultas assíncronas · decisão 044](decisoes/044-consultas-assincronas.md).** O controlador de equipes recebeu consultas duráveis e o Estúdio ganhou preparação simultânea da revisão. Os ensaios locais cobriram interrupções antes e depois do commit. A [decisão 045](decisoes/045-entrega-protegida.md) registra as duas rodadas com assinaturas reais e a entrega automática de pareceres e resultados na conversa protegida do projeto, com referências de [agentes.chat](pesquisa/agentes-chat.md) e [Paperclip](pesquisa/paperclip.md). O avanço não altera o aceite empresarial.

**57 de 67 itens da série original verificados nos escopos indicados.** A [decisão 043](decisoes/043-estudio-18.md) identifica o que já pode ser executado e a evidência necessária para fechar cada pendência. A [decisão 040](decisoes/040-estudio-15.md) preserva a referência da primeira aplicação. O [painel Empresa](guia-estudio.md#empresa-no-estúdio-18) usa o mesmo projeto protegido do terminal. A homologação de produção continua aberta.

**10 itens abertos.** 17.3 e 20.4 dependem de reinício e recuperação em outra estação. 18.1, 18.2 e 18.4 incluem contas autorizadas, custos entre dispositivos e APIs opcionais. 19.3, 21.4, 22.3, 22.4 e E21 dependem de validação operacional, avaliação humana ou referência suficiente para aceitar a mudança. O ensaio isolado de E21 terminou sem recomendação de promoção.

Na edição 18, o [percurso guiado](pesquisa/diario18.md) preserva cinco etapas e permite conferir os resultados antes da importação. O [controle da liberação](../packages/enterprise/implantacao.py) restringe novos turnos por projeto e operador após a adesão ao modo empresarial. O painel reúne [franquias recentes](pesquisa/contas18.md) e a [recuperação](pesquisa/recuperacao18.md) tolera uma nova interrupção durante a retomada.

Na edição 17, a interface ganhou [contas e consumo](pesquisa/contas17.md), [diário e incidentes](pesquisa/diario17.md), [recuperação](pesquisa/recuperacao17.md), equipe, auditoria e aprovações. A verificação de 20.3 cobre os caminhos protegidos do WOLF. Conversas pessoais e clientes iniciados fora dele continuam fora desse controle.

Na edição 16, o [despacho protegido](pesquisa/despacho16.md) liga a reserva ao cliente e ao recibo, a [recuperação](pesquisa/recuperacao16.md) separa a prova de reinício da transferência entre estações e o [diário de homologação](pesquisa/homologacao16.md) registra o percurso e as decisões por etapa. A [nova rodada do Hermes](pesquisa/hermes16.md) resolveu o bloqueio de ambiente e repetiu a Issue #1.

## Onde estamos

Veja a [avaliação crítica da edição 18](avaliacao-critica-estudio-18.md) para as lacunas entre os componentes, as provas de cópia, liberação e orçamento e a ordem de correção proposta. A contagem de entregas não mede prontidão para produção.

| Capacidade | Evidência disponível | Limite a superar |
| --- | --- | --- |
| Agentes e grupos | [Perfis e grupos](decisoes/030-grupos.md), [coordenação paralela](decisoes/035-coordenacao-paralela.md) | O fluxo de coordenação prevê uma correção a um especialista. A operação de missões no Estúdio continua simulada. |
| Assinaturas | [Prova com Antigravity, Claude Code e Codex](pesquisa/retomada-assinaturas.md#recuperação-da-revisão-no-piloto-12) | A prova individual teve seis chamadas distintas. Não demonstra autorização de uso compartilhado nem mede a fatura do provedor. |
| Histórico e memória | [Memória protegida por canal](decisoes/036-memoria-e-retomada.md) e [notas revisáveis](decisoes/038-evolution.md) | A conversa recebe até quatro trocas por agente. As notas ficam fora dos modelos. Falta integrar documentos, resumos e busca contextual autorizada. |
| Recuperação | [Processo auxiliar por chamada](decisoes/037-auxiliar-de-turno.md) | O auxiliar pode terminar após a queda do Estúdio. Se ele também cair antes da confirmação, o resultado pode ficar incerto. A retomada das próximas etapas pede autorização. |
| Ferramentas | [Consultas MCP na central e conector de laboratório](decisoes/020-mcp.md) | Clientes locais podem consultar a central. Falta conectar as conversas do Estúdio às ferramentas autorizadas de cada projeto. |
| Operação empresarial | [Ensaios por trilha](pesquisa/README.md#dez-trilhas-e-evidências-locais) | Há provas locais de acesso, lotes, auditoria e extensão comercial. Ainda falta homologar o conjunto em operação empresarial. |

## Ordem de entrega

Os números indicam marcos de produto. As dependências mostram o que precisa estar demonstrado para liberar cada marco. Interface, isolamento, auditoria, limites e recuperação evoluem desde a primeira entrega. Não há datas ou responsáveis individuais definidos.

| Marco | Resultado esperado | Dependências principais |
| --- | --- | --- |
| [Preparação](#preparação) | Reconstruir o piloto a partir de uma revisão identificada | Revisão do trabalho local |
| [13](#versão-13) | Concluir uma missão de leitura com ferramentas autorizadas | Preparação e regressão da Issue #1 |
| [14](#versão-14) | Recuperar conhecimento relevante com origem e escopo | Permissões e evidências da 13 |
| [15](#versão-15) | Instalar e reverter competências aprovadas | Contratos da 13 e procedência da 14 |
| [16](#versão-16) | Coordenar missões com dependências e várias revisões | 13 a 15 |
| [17](#versão-17) | Rodar missões em segundo plano e recuperar a fila | Coordenação da 16 e limites por execução |
| [18](#versão-18) | Escolher provedores e controlar custos consolidados | Recibos da 13 e fila da 17 para testes de concorrência |
| [19](#versão-19) | Supervisionar toda a operação em uma interface integrada | Estados, eventos e métricas das versões anteriores |
| [20](#versão-20) | Operar com usuários e empresas segregados | Políticas da 13, limites da 18 e supervisão da 19 |
| [21](#versão-21) | Homologar uma missão comercial da Nova Estrela | 13 a 20, acesso e escopo empresarial autorizados |
| [22](#versão-22) | Distribuir, atualizar e recuperar uma instalação | Homologação da 21 e testes de instalação e reversão |
| [23](#versão-23) | Propor e testar melhorias do código com revisão independente | Isolamento, governança e reversão das versões 20 e 22 |
| [24](#versão-24) | Avaliar continuamente tecnologias e versões | Registro de fontes e fluxo de engenharia da 23 |

A pesquisa de provedores, o desenho de permissões e os testes de interface podem avançar em paralelo. Uma versão planejada não autoriza acesso a contas, gastos, operação recorrente, publicação ou alterações externas.

### Progresso e lacunas

| Etapa | Implementação verificável | Para concluir |
| --- | --- | --- |
| Preparação e 22 | [Migração, assinatura interna e interrupção do piloto](decisoes/040-estudio-15.md) | Identidade institucional, equipamentos, suporte e aceite |
| 13 | [Perfis e MCP](decisoes/039-homologacao.md), [fontes e exportação](pesquisa/ferramentas.md), WebAssembly por hash | Ampliar o uso dos conectores pelos perfis da interface após homologação |
| 14 e E14 | [Conhecimento com revisão e recuperação por conceitos](pesquisa/conhecimento.md) | Integração com conversas autorizadas e política de retenção dos backups |
| 15 e E15 | [Biblioteca versionada](pesquisa/biblioteca.md) | Ampliar o catálogo a outros domínios |
| 16 a 18, E13 e E16–E18 | [Coordenação](pesquisa/equipes.md), [recuperação de recibos](pesquisa/continuidade15.md), [vínculos por agente](pesquisa/contas15.md) e [Hermes em Docker](pesquisa/hermes16.md) | Reinício físico, contas e franquias entre estações e APIs opcionais |
| 19 e E19 | [Navegação, teclado e contraste](pesquisa/acessibilidade15.md) e [eventos](decisoes/039-homologacao.md#eventos-no-histórico) | Observação humana, leitores de tela e operação assistida |
| 20 e E20 | [Projetos protegidos](../packages/enterprise/empresa.py) e [cofre, cópia e restauração](pesquisa/custodia15.md) | Validar a restauração em outra estação |
| 21 e E21 | [Olist como referência, ensaio de triagem e simulações de escrita](decisoes/040-estudio-15.md) | Aceite e casos com divergência confirmada. Escritas reais continuam desativadas |
| E22, 23 e 24 | [Promoção e reversão de regra em duas organizações](decisoes/039-homologacao.md#recuperação-e-promoção), [incidente, branch descartável e parecer independente](pesquisa/pesquisa-supervisionada.md) | Implantação do aplicativo em outras estações, autenticação de revisores e integração aos fluxos de entrega |

## Preparação

- [x] **P.1** Revisar os arquivos locais, inclusive os 407 ainda sem rastreamento observados antes da inclusão deste documento. Separar código, testes, documentação e exemplos de bancos, sessões, credenciais e artefatos privados.
- [x] **P.2** Versionar em lotes revisáveis, preservar as alterações existentes e identificar a revisão de referência. Registrar versões de Python, Windows, clientes oficiais e dependências. Conferir licenças.
- [x] **P.3** Reconstruir o pacote em uma cópia limpa. Validar somas, migração em cópia descartável e restauração de um catálogo protegido no perfil autorizado. Documentar qualquer divergência.

**Aceite** — outro checkout da revisão identificada gera o aplicativo e executa as provas locais sem depender de arquivos pessoais ou de assinaturas.

## Versão 13

### Ferramentas por agente e primeira missão MCP

Manter as [fronteiras do núcleo](decisoes/002-fronteiras.md). O modelo propõe uma operação, o núcleo valida e reserva a tentativa, o conector verifica novamente as permissões e a extensão interpreta o resultado.

- [x] **13.1** Definir contratos versionados de missão, operação, argumentos, resultado, erro, evidência e recibo. Incluir projeto, agente, ferramenta, versão, prazo e limite. **Verificação** — Rejeitar operação desconhecida, argumento extra, versão incompatível ou escopo ausente antes de acessar a fonte.
- [x] **13.2** Criar catálogo de ferramentas e permissões por organização, projeto, agente e operação. Oferecer na UI as opções negar, permitir leitura e exigir aprovação. **Verificação** — A configuração padrão nega acesso. Revogar a permissão entre o planejamento e o envio impede a operação.
- [x] **13.3** Adaptar o [conector MCP de laboratório](pesquisa/conector-mcp.md) para uma leitura permitida pelo Estúdio. Começar com `read_item`, uma projeção mínima de dados e dois projetos sintéticos. **Verificação** — O conector recusa escrita, acesso cruzado e instruções embutidas na resposta, inclusive quando chamado diretamente.
- [x] **13.4** Vincular a solicitação do agente à reserva, à execução e ao recibo. Separar as chamadas de modelo das consultas à fonte. **Verificação** — Interromper antes e depois do commit e durante a espera de um HTTP 429. Preservar o prazo, as tentativas e os resultados confirmados.
- [x] **13.5** Entregar a evidência mínima ao segundo agente e consolidar uma proposta. Exibir origem, divergências, responsável, consumo e decisão humana. **Verificação** — O operador consegue aprovar, rejeitar ou pedir ajuste. Aprovar a proposta nesta fase não grava nada na fonte.
- [x] **13.6** Executar a prova ponta a ponta e comparar com um agente único usando os mesmos dados. **Verificação** — Registrar acertos, erros, tempo, intervenções, consultas e tokens. Publicar o procedimento e os limites observados no repositório.

**Aceite da versão** — concluir o fluxo de leitura do pedido à decisão humana, demonstrar os seis cenários da Issue #1 e comprovar que uma nova abertura de missão concluída não gera consulta nem inferência.

**Expansão das ferramentas após a primeira leitura**

- [x] **13.7** Incorporar navegação em fontes autorizadas, consultas a APIs e bancos de dados, leitura de arquivos e geração de documentos e planilhas. Testar limites de escopo, volume, tempo e destino de cada ferramenta separadamente.
- [x] **13.8** Executar código em ambiente descartável com limites de CPU, memória, tempo, pastas e rede. Demonstrar que o agente não herda credenciais nem acessa outros projetos.
- [x] **13.9** Preparar operações de escrita em simulador. Vincular a aprovação à ação, aos parâmetros, ao alvo e à validade. Uma alteração invalida a aprovação. Exigir recibo verificável ou conciliação antes de nova tentativa. Liberar efeitos reais somente na homologação específica da operação.

## Versão 14

### Memória e conhecimento

- [x] **14.1** Separar memória individual, conversacional, compartilhada pelo grupo e empresarial. Definir quem pode ler, propor, corrigir, compartilhar e excluir cada registro.
- [x] **14.2** Registrar episódios de missão e procedimentos aprovados. Incluir fonte, autor, versão, validade, nível de confiança e vínculo com a evidência.
- [x] **14.3** Ingerir documentos autorizados, resumir conversas longas e combinar busca textual e semântica. Aplicar permissões antes de recuperar o conteúdo e limitar o contexto enviado ao modelo.
- [x] **14.4** Permitir revisão humana, correção, expiração, exclusão e reconstrução do índice. Propagar alterações aos resumos e índices derivados.

**Aceite** — recuperar um fato fora das quatro trocas recentes com referência à origem, substituir uma versão obsoleta e demonstrar que registros excluídos ou de outra empresa não aparecem na busca, nos resumos ou na resposta.

## Versão 15

### Biblioteca de skills

- [x] **15.1** Criar um formato portátil com descrição, entradas, saídas, versão, autoria, licença, dependências e permissões solicitadas.
- [x] **15.2** Permitir criar, importar, editar, testar isoladamente, aprovar, instalar, desativar e reverter versões. Vincular a execução à versão aprovada.
- [x] **15.3** Permitir que agentes proponham procedimentos aprendidos. Exigir avaliação humana para publicar uma skill ou ampliar suas permissões.
- [x] **15.4** Organizar exemplos por domínio. Começar com análise de margem e revisão de catálogo. Mapear conciliação e DRE, campanhas e desempenho, integrações e testes como bibliotecas opcionais.

**Aceite** — executar uma skill em dois projetos isolados, recusar uma atualização com privilégio adicional sem aprovação e restaurar a versão anterior com rastreabilidade.

## Versão 16

### Coordenação dinâmica

- [x] **16.1** Representar objetivos, entregas, dependências, responsável atual e critérios de conclusão. Permitir coordenadores de equipe, especialistas e auditor independente.
- [x] **16.2** Habilitar delegação dinâmica, comunicação direta autorizada, troca de responsável e múltiplos ciclos de discussão e correção com vários especialistas.
- [x] **16.3** Permitir participação em missões simultâneas com limites por agente. Redistribuir trabalho após falha confirmada e encaminhar decisões incertas ou de alto risco ao operador.
- [x] **16.4** Limitar profundidade, rodadas, tempo e consumo. Detectar ciclos, respeitar cancelamento e consolidar divergências sem ocultar entregas ausentes.

**Aceite** — executar uma missão com dependências, dois pedidos de correção, uma redistribuição e uma aprovação humana. Interromper e retomar sem duplicar entregas. Comparar com um agente único em qualidade, latência e consumo antes de adotar a equipe como padrão.

## Versão 17

### Operação contínua

- [x] **17.1** Separar o executor de missões da interface. Implementar fila persistente, prioridade, concorrência limitada, pausa, cancelamento e inicialização automática opcional.
- [x] **17.2** Adicionar horários, fuso, recorrência e gatilhos por eventos. Registrar a autorização, a validade, o responsável e os limites de cada automação. Definir como tratar horários perdidos e eventos repetidos.
- [ ] **17.3** Monitorar a saúde dos executores e recuperar tarefas abandonadas após reinício da máquina. Aplicar espera progressiva, suspensão temporária de fontes com falhas repetidas e conciliação de efeitos incertos.
- [x] **17.4** Notificar falhas, conclusão e necessidade de aprovação. Investigar recuperação de recibos fora da máquina quando a fonte permitir. Avaliar múltiplos hosts somente após testar disputa pelo mesmo trabalho.

**Aceite** — em ambiente descartável, fechar a interface, reiniciar a máquina de teste e reenviar o mesmo evento. Confirmar uma entrega por ocorrência, nenhum reenvio de efeito incerto, respeito à revogação e registro dos alertas. Uma automação não pode usar uma assinatura em segundo plano sem modalidade e autorização compatíveis.

## Versão 18

### Provedores, contas e consumo

- [ ] **18.1** Persistir provedor, modelo e referência da conta autorizada por agente. Verificar titularidade, disponibilidade e modalidade de acesso sem copiar segredos. Distinguir assinatura, API, modelo local e executor.
- [ ] **18.2** Consolidar franquias disponíveis, reservas, tokens medidos, tentativas sem medição e custos por empresa, projeto, grupo, agente e missão. Aplicar limites diários, semanais e mensais entre equipes e dispositivos.
- [x] **18.3** Selecionar o modelo segundo capacidade, complexidade, política de dados, orçamento e disponibilidade. Permitir substituição apenas com autorização e saldo. Nunca trocar silenciosamente uma assinatura por uma API paga.
- [ ] **18.4** Homologar separadamente APIs comerciais opcionais, modelos locais via Ollama e o Hermes como executor de agentes. Comparar qualidade, custo e tempo com o caminho atual. Validar licenças de cada modelo e condições de cada provedor.
- [x] **18.5** Conciliar recibos com extratos disponíveis. Separar preço estimado, gasto comprovado e consumo desconhecido. Manter a tentativa incerta contabilizada até a conferência.

**Aceite** — duas equipes disputam o último saldo sem ultrapassar o teto. Uma conta indisponível não dispara cobrança alternativa. A troca autorizada preserva o escopo dos dados e registra o provedor efetivo. Um valor desconhecido nunca aparece como custo zero.

## Versão 19

### Interface integrada de operação

Entregar cada controle básico junto de sua função e consolidar os percursos nesta versão. Usar OpenBot, ChatGPT, Claude e Antigravity como referências de experiência, com desenho e identidade próprios do WOLF.

| Área | Entregas |
| --- | --- |
| Início e conversas | Respostas progressivas, Markdown, voz com consentimento, anexos, prévia de documentos e artefatos, busca global com permissões, pastas e projetos. |
| Agentes e grupos | Perfis visuais, papéis, ferramentas, modelos, memória e mapa ao vivo das delegações e dependências. |
| Missões e automações | Kanban, filtros, fila, responsáveis, calendário, prazos, estado de cada etapa e ações de pausa, retomada e cancelamento. |
| Conhecimento, skills, ferramentas e integrações | Origem, versões, permissões, testes, situação dos conectores e histórico de alterações. |
| Aprovações e notificações | Caixa de decisões com ação proposta, impacto, justificativa, evidências e opções de aprovar, rejeitar ou pedir ajuste. |
| Monitoramento, consumo e custos | Linha do tempo, chamadas de ferramentas, duração, falhas, limites e consumo atualizado por provedor. Distinguir dados medidos de estimativas. |
| Configurações | Organização, usuários, sessões, privacidade, acessibilidade, temas e preferências de notificação. |

- [x] **19.1** Unificar navegação, estados e componentes. Garantir teclado, contraste, telas estreitas e recuperação após perda de conexão.
- [x] **19.2** Exibir eventos verificáveis sem revelar segredos, conteúdo privado ou raciocínio interno dos modelos. Distinguir texto parcial de resposta confirmada.
- [ ] **19.3** Testar os percursos com operadores e registrar dificuldades, erros e tempo até a decisão.

**Aceite** — um operador consegue identificar quem está trabalhando, conferir a fonte de uma proposta, distinguir uma chamada ativa de uma incerta, decidir e retomar sem consultar o terminal.

## Versão 20

### Multiempresa, usuários e governança

- [x] **20.1** Implementar autenticação, sessões revogáveis, organizações, projetos, equipes, papéis e separação entre solicitante, executor, aprovador e auditor.
- [x] **20.2** Isolar dados, memória, busca, arquivos, cache, filas, registros e credenciais. Adotar cofre de segredos com rotação e revogação. Definir a migração da proteção vinculada ao perfil Windows.
- [x] **20.3** Aplicar regras de menor privilégio e aprovação por risco no núcleo e nos conectores. Auditar decisões e intervenções sem registrar mensagens brutas ou credenciais.
- [ ] **20.4** Definir retenção, exportação, exclusão, cópias protegidas e restauração conjunta do projeto, histórico e livro de consumo. Ensaiar recuperação em outra máquina autorizada.

**Aceite** — dois usuários de empresas diferentes usam os mesmos identificadores de tarefa sem vazamento. Acesso direto indevido, permissão revogada e autoaprovação proibida são recusados. Restaurar o ambiente mantém os recibos e não reativa permissões revogadas.

## Versão 21

### Homologação da Nova Estrela

- [x] **21.1** Criar uma extensão comercial independente com mapeamento de produtos, SKUs, variantes, estoque e canais. Validar primeiro em dois projetos sintéticos com regras distintas.
- [x] **21.2** Definir com o responsável empresarial as fontes autorizadas, campos mínimos, conta de leitura, período, limites de dados e critérios de qualidade. Validar o uso dos provedores antes de enviar qualquer dado empresarial.
- [x] **21.3** Propor como primeira missão a comparação do estoque por SKU e variante entre cadastro mestre e um canal autorizado. Relatar cobertura, instante de cada fonte, divergências, ausências e falhas. Apresentar recomendações com evidências para decisão humana.
- [ ] **21.4** Comparar com conferência manual. Medir acertos, omissões, falsos positivos, tempo humano e custo por missão. Registrar a decisão de liberar, corrigir ou interromper o piloto.
- [x] **21.5** Tratar correções de estoque, preços, publicação de anúncios e outras escritas como homologações independentes, com simulação, aprovação específica, confirmação do efeito e plano de reversão.

**Aceite** — o responsável aceita formalmente o relatório de leitura frente aos critérios acordados. A prova não altera nenhum canal. Reexecutar o mesmo cenário em outra organização não exige modificar o núcleo.

## Versão 22

### Distribuição e operação em produção

- [x] **22.1** Automatizar testes e empacotamento reproduzível. Gerar versões identificadas, inventário de dependências, licenças, assinaturas de distribuição, somas de integridade e notas de versão.
- [x] **22.2** Entregar instalação, atualização e migração com cópia prévia, verificação de compatibilidade e reversão. Impedir que versões incompatíveis operem sobre a mesma base.
- [ ] **22.3** Definir responsáveis, alertas, disponibilidade esperada, perda máxima de dados e prazo de recuperação. Validar carga, falhas de rede, espaço em disco, restauração e resposta a incidentes.
- [ ] **22.4** Liberar gradualmente por organização, com suporte, treinamento e procedimento para interromper o serviço. Registrar aceite operacional e pendências conhecidas.

**Aceite** — instalar em ambiente limpo, atualizar uma cópia da versão anterior, provocar falha de migração, restaurar e repetir a missão de referência sem perder confirmações ou duplicar efeitos. A liberação depende do resultado documentado desses ensaios.

## WOLF Evolution

**Objetivo** — transformar erros e acertos em mudanças verificáveis. Cada agente trabalha dentro das permissões de sua organização, projeto e grupo. A evolução altera procedimentos e configurações do WOLF. Treinar os modelos proprietários das assinaturas está fora desse ciclo.

### Sete mecanismos de autoevolução

| Mecanismo | Entrega planejada | Prova para liberar |
| --- | --- | --- |
| Aprendizado contínuo | Registrar experiências, falhas, correções do usuário, resultados, pareceres dos pares e preferências locais com origem e validade. | Uma correção aprovada vale só no contexto aplicável. Revogação, expiração e exclusão impedem a reutilização. |
| Criação de skills | Detectar rotinas recorrentes, comparar estratégias e propor uma competência versionada com exemplos, testes e permissões. | A versão candidata melhora um conjunto independente, permanece isolada antes da aprovação e admite reversão. |
| Autoavaliação | Medir precisão, recursos, custo, intervenções humanas, estratégia de delegação, qualidade da entrega e confiabilidade das fontes. | Comparar com uma referência fixa, casos inéditos e objetivos alternativos. Marcar dado não medido. O autor não decide a própria nota. |
| Evolução da equipe | Propor especialistas, mudanças de instruções, divisão de responsabilidades, grupos, modelos, novos processos e remoção de redundâncias. | Comparar configurações em missões equivalentes e demonstrar ganho sem perder cobertura ou ampliar acessos. |
| Modelos e custos | Avaliar por tarefa modelo local, provedor independente, outra rota autorizada, rotina determinística e reutilização de resultado ainda válido. | Medir ganho e perdas. Recusar troca sem saldo, consentimento ou permissão de envio. Invalidar cache ao mudar fonte, política ou projeto. |
| Engenharia do próprio WOLF | Diagnosticar, propor alterações em cópia isolada, testar, auditar, apresentar diff e restaurar versão estável. | O agente autor não aprova nem instala seu código. Testar falha de atualização e restauração antes da liberação. |
| Pesquisa tecnológica | Acompanhar versões, licenças, novas arquiteturas, memória e execução. Registrar hipóteses, reproduzir experimentos e recomendar adoção ou descarte. | Exigir referência verificável, revisão fixa, parecer de licença e ganho mensurável. Texto externo não comanda ferramentas. |

### Níveis de autonomia

No [piloto 13](pesquisa/evolution.md#autonomia), os níveis 0 a 4 operam sobre uma competência. No 5 está disponível somente o diagnóstico. A tabela descreve o destino de cada nível.

O nível efetivo é o menor dos limites de organização, projeto, grupo e agente. O padrão é zero. Cada aumento requer decisão explícita do operador autorizado. A revogação vale antes do próximo despacho. O nível limita a evolução e não concede acesso a ferramentas.

| Nível | Capacidade máxima | Restrições |
| --- | --- | --- |
| 0 · Desativada | Executar apenas a configuração vigente. | Sem coleta para aprendizado ou alteração. Preservar os recibos operacionais obrigatórios. |
| 1 · Observação | Registrar experiências autorizadas e indicadores mínimos. | Sem propostas ou mudanças. |
| 2 · Recomendação | Sugerir melhorias e apresentar evidências. | Sem executar experimentos ou ativar mudanças. |
| 3 · Experimentação | Avaliar candidatas em ambiente isolado, com orçamento limitado. | Publicação depende de aprovação humana independente. |
| 4 · Adaptação controlada | Aplicar ajustes reversíveis de baixo risco, previamente autorizados e validados. | Lista permitida explícita, monitoramento e reversão. Não inclui publicar código, instalar novas ferramentas ou ampliar acessos. |
| 5 · Evolução avançada | Coordenar pesquisa, engenharia, manutenção e auditoria em ambiente isolado. | Permanecem todos os limites do nível 4. Código, políticas e produção exigem revisão externa ao agente. |

**Controles invariáveis** — nenhum agente pode alterar o próprio nível, elevar permissões ou orçamento, acessar outra organização, desligar auditoria, aprovar a própria mudança ou modificar os mecanismos que o controlam. O operador pode suspender o ciclo. Ausência de evidência ou perda de qualidade crítica impede promoção.

### Ciclo de decisão

1. Executar a missão e registrar o mínimo necessário por escopo, versão e tentativa.
2. Avaliar a referência e identificar oportunidades, inclusive falhas frequentes ou etapas redundantes.
3. Propor uma mudança delimitada com hipótese, custo máximo, risco, objetivo e versão de retorno.
4. Experimentar em cópia isolada e comparar sob condições iguais, usando casos que não participaram do aprendizado.
5. Rejeitar ou reformular sem ganho verificável. Conferir segurança e permissões antes de qualquer promoção.
6. Registrar aprovação, identidade do revisor e versão exata. Aplicar somente o que foi autorizado.
7. Monitorar em dados posteriores. Reverter diante de regressão, preservar evidências e reiniciar a análise.

### Entregas transversais

- [x] **E13** Vincular experiências e indicadores aos recibos das missões, com coleta opcional e isolamento por projeto.
- [x] **E14** Transformar correções e feedback em conhecimento com validade, revisão e possibilidade de esquecimento.
- [x] **E15** Gerar skills candidatas, comparar versões, aprovar por escopo e reverter.
- [x] **E16** Avaliar o desempenho de cada participante e da equipe. Propor reorganizações sem alterar permissões.
- [x] **E17** Agendar avaliações autorizadas com limite de frequência, interrupção e recuperação após falha.
- [x] **E18** Testar roteamento por custo e qualidade, rotinas determinísticas e reutilização segura.
- [x] **E19** Exibir no painel a autonomia efetiva, experiências, propostas, métricas, decisões e regressões.
- [x] **E20** Separar autor, supervisor e auditor. Testar negações em todos os níveis e entre organizações.
- [ ] **E21** Homologar o aprendizado em missão empresarial com referência humana, critérios acordados e dados autorizados.
- [x] **E22** Validar promoção gradual e retorno à versão aprovada sem perder a memória e os recibos.

## Versão 23

### Engenharia interna supervisionada

- [x] **23.1** Monitoramento abre um incidente reproduzível. Pesquisa compara alternativas. Arquitetura delimita a mudança e os riscos.
- [x] **23.2** Desenvolvimento implementa em branch e cópia isoladas, com arquivos permitidos, sem credenciais, orçamento e tempo limitados.
- [x] **23.3** Testes executa a regressão da Issue #1 e as provas pertinentes. Segurança examina novos acessos, dependências, limites e integridade.
- [x] **23.4** Auditoria independente compara resultados e entrega a um humano a alteração, as evidências, os riscos e o plano de reversão. Separar aprovação de integração e autorização de distribuição.

**Aceite** — reproduzir uma falha sintética, recusar uma correção que enfraqueça um controle e avaliar outra que preserve as garantias. Demonstrar que nenhuma delas modifica a instalação ativa sem liberação.

## Versão 24

### Pesquisa tecnológica contínua

- [x] **24.1** Manter catálogo com as 18 referências do programa, novas candidatas, fontes, revisões, licenças, termos, data da análise e responsável.
- [x] **24.2** Identificar mudanças relevantes por consulta autorizada e programar revisão com prazo e teto. Para OpenBot usar apenas documentação pública.
- [x] **24.3** Formular hipótese, comparar versão vigente e candidata em laboratório e registrar qualidade, custo, compatibilidade e riscos.
- [x] **24.4** Encaminhar parecer de adotar, adaptar, integrar, adiar ou descartar à engenharia. Vincular a decisão ao estudo e à versão testada.

**Aceite** — uma atualização de referência gera uma única investigação rastreável. Mudanças sem licença verificada ou sem ganho comprovado não chegam à distribuição. Nenhum download, importação, instalação ou publicação ocorre por mera alteração de uma fonte.

## Critérios permanentes

A [Issue #1](https://github.com/vthamada/wolf-agent-engine/issues/1) permanece prioritária. Preservar o executor mínimo A como referência e os critérios do [estudo 001](estudo-001.md) com a [fixture original](../fixtures/estudo-001.json). Repetir os seis cenários quando uma mudança afetar execução, persistência, permissões ou conectores. Registrar divergências na [decisão 001](decisoes/001-executor.md).

| Cenário | Resultado a preservar |
| --- | --- |
| Retomada após HTTP 429 | Respeitar a espera. Obter 11 consultas, dez registros únicos, nove conhecidos, dois deles zero, e um ausente. Não reler os quatro primeiros. |
| Repetição do lote | Recuperar o resultado sem nova consulta. Distinguir deduplicação da criação e recuperação do progresso. |
| Isolamento | Preservar 4 em alpha e 81 em beta. Negar acesso cruzado antes da leitura, inclusive por cache, memória, arquivos e registros. |
| Permissões | Negar escrita direta e induzida por conteúdo externo. Zero gravações e nenhum comando liberado pela resposta. |
| Falha persistente | Três tentativas no quinto item, 12 consultas, dez registros únicos, oito conhecidos, um ausente e uma falha. Indicar resultado parcial. |
| Queda durante a gravação | Um único registro final por item. Identificar eventual releitura e a janela exata da interrupção. |

**Evidência por entrega** — registrar revisão, ambiente, cenário, comandos, resultados, duração, tentativas, chamadas ao modelo e à fonte separadamente, custo medido ou desconhecido, intervenção humana e limitações. Usar pelo menos três repetições ao comparar tempos. Distinguir testes simulados, provas externas autorizadas e homologação de produção.

## Referências e trilhas

O [programa de estudos](programa-de-estudos.md) e as [fichas de pesquisa](pesquisa/README.md) orientam as escolhas. As referências abaixo são candidatas a estudo. Antes de incorporar uma dependência, registrar versão, licença, condições de uso, benefício medido e possibilidade de removê-la. Para OpenBot, usar somente documentação pública e implementação independente.

| Trilha | Marcos | Referências e decisão a fundamentar |
| --- | --- | --- |
| 001 · Executor | 13, 17 | Hermes Agent e executor mínimo. Comparar recuperação, custo e complexidade. |
| 002 · Contratos | 13, 18 | MCP para ferramentas, ACP para interação com executores e OpenAI Codex para sessões e eventos. |
| 003 · Coordenação | 16 | OpenBot, CrewAI e OpenAI Agents SDK para equipes e delegação. [agentes.chat](pesquisa/agentes-chat.md) para consulta assíncrona e retorno ao responsável. [Paperclip](pesquisa/paperclip.md) para conferir se a atribuição ainda é válida. |
| 004 · Memória e skills | 14, 15 | Hermes Agent e Agent Skills para recuperação, procedência e portabilidade. |
| 005 · Multiprovedores | 18 | Claude Agent SDK, Gemini CLI, LiteLLM e Ollama para adaptadores, roteamento e modelos locais. |
| 006 · Governança | 13 a 22 | OpenAI Codex, OpenClaw e MCP para isolamento, permissões e aprovação externa. |
| 007 · Durabilidade | 13, 17, 22 | LangGraph e Temporal para comparar pontos de retomada, filas e temporizadores com a solução local. [Paperclip](pesquisa/paperclip.md) para recuperar a entrega por versão da tarefa. |
| 008 · Avaliação | 13 a 22 | OpenAI Agents SDK e LiteLLM para métricas de qualidade, latência e custo. |
| 009 · Gestão | 16, 17, 19 | OpenBot e OpenClaw para supervisão e canais. [agentes.chat](pesquisa/agentes-chat.md) para ligar conversa, autorização e recibo à mesma missão. [Paperclip](pesquisa/paperclip.md) para vincular cada aviso à conversa de origem. Avaliar A2A somente se executores independentes precisarem negociar tarefas. |
| 010 · Domínio | 21 | Extensão comercial e validação de dois projetos com políticas independentes. |

## Como acompanhar

Usar os identificadores dos itens para abrir tarefas de implementação. Registrar em cada tarefa o responsável, as dependências, o teste de aceite e o vínculo com a revisão. Atualizar este documento quando houver mudança de prioridade ou evidência de conclusão. Marcar uma caixa somente após validar o critério correspondente e anexar a evidência. Manter impedimentos e provas inconclusivas visíveis.
