# Decisão 001 · Executor de consultas retomáveis

**Estado — proposta** · 11/12/2026 · [Issue #1](https://github.com/vthamada/wolf-agent-engine/issues/1) · [Estudo e critérios originais](../estudo-001.md)

**Estúdio 16 · 14/12/2026.** Repetimos [os seis cenários em Docker e os cortes no HTTP 429](../pesquisa/hermes16.md) com A e BR, o Kanban do Hermes 1.0.2 com reserva antecipada. Ambos respeitaram o teto de três tentativas e a espera mínima. Nenhum item confirmado foi relido. A mediana de execução interna no caso transitório foi de 1.221,76 ms em A e 32.752,53 ms em BR. Manter A como padrão. O Hermes com ferramenta de soma é uma alternativa para estudar delegação dirigida. A instalação 0.7.0 no Windows tem finalidade separada.

**Estúdio 14 · 14/12/2026.** A [homologação](039-homologacao.md) mantém A como referência. O perfil de coleta é selecionável e o conector verifica a permissão no envio. Em três repetições por modo, a equipe e o executor simples acertaram 10 de 10 itens com 11 consultas. As medianas foram 1.092 ms na equipe com decisões simuladas e 884 ms na referência simples. Nenhum cenário original foi flexibilizado. Não se repetiram Docker ou Hermes.

**Piloto 13 · 14/12/2026.** A [missão MCP do Estúdio](../pesquisa/missao-mcp-13.md) usa o executor A, com autorização verificada antes do envio. Na comparação local, tanto o executor simples quanto a equipe determinística acertaram os dez itens em 11 consultas. O [WOLF Evolution](038-evolution.md) atua sobre outra competência sintética e não altera o orçamento de tentativas, as permissões nem os seis critérios da Issue #1. Mantemos a escolha de A. Não houve nova rodada de contêineres ou Hermes.

**Piloto 12 · 14/12/2026.** Com [um auxiliar por chamada](037-auxiliar-de-turno.md), o Estúdio recuperou a revisão concluída após a queda do processo principal. A retomada enviou somente a correção e a consolidação. Se o próprio auxiliar cair após o despacho e antes da confirmação, continua valendo o bloqueio de reenvio. A prova separada de conversas preserva a escolha de A e os seis critérios da Issue #1. Não repetimos os testes de contêineres ou Hermes.

**Chamada em andamento · 14/12/2026.** No [corte durante a revisão do Antigravity](../pesquisa/retomada-assinaturas.md#corte-durante-a-revisão), o cliente informou uso após a queda. O Estúdio manteve a tentativa sem medição e recusou o reenvio. O décimo cenário simulado reproduz a queda antes do retorno do cliente. Mantemos a escolha de A e os critérios originais. Não repetimos a comparação com Hermes.

**Validação separada do piloto 11 · 14/12/2026.** Na [retomada com três assinaturas](../pesquisa/retomada-assinaturas.md), o Estúdio preservou as três etapas confirmadas antes da interrupção e enviou somente as três restantes. O corte ocorreu entre etapas. A prova não altera os seis critérios da Issue #1 nem a escolha de A.

**Piloto 11 · 14/12/2026.** A [retomada de conversas](036-memoria-e-retomada.md) confirmou o resultado e o recibo em uma única transação SQLite. Em nove encerramentos de processos com clientes simulados, nenhuma chamada foi repetida. Uma resposta anterior ao commit ficou incerta e impediu reenvio. O executor de consultas, a escolha de A e os seis critérios da Issue #1 permanecem vigentes. A prova de conversas não repete a comparação em contêineres com Hermes.

**Piloto 10 · 14/12/2026.** A [coordenação paralela](035-coordenacao-paralela.md) reserva o lote antes de acionar os clientes. Cada resposta tem confirmação independente. A interrupção simulada depois da reserva conservou as duas pendências na reabertura. O executor de consultas continua separado, com a escolha de A e os seis critérios originais da Issue #1. Não repetimos os ensaios com contêineres ou Hermes.

**Piloto 09 · 14/12/2026.** A [coordenação pelo Antigravity](034-antigravity.md) preservou a reserva em SQLite antes de cada envio. Uma resposta sem decisão verificável interrompeu a primeira prova e manteve a tentativa pendente. Passaram os 12 testes locais do executor mínimo. A escolha de A e os seis critérios da Issue #1 permanecem vigentes. Não repetimos os ensaios com contêineres ou Hermes.

**Piloto 08 · 14/12/2026.** O [grupo com três clientes](033-grupo-misto.md) mantém o controle de reserva por tentativa de conversa e identifica cada provedor no histórico de uso. Passaram os 12 testes do executor mínimo. A escolha de A e os seis critérios da Issue #1 permanecem vigentes. Não repetimos os ensaios com contêineres ou Hermes.

**Piloto 07 · 14/12/2026.** A [conversa livre por assinatura](032-assinatura-livre.md) mantém uma reserva por tentativa e exige conferência quando a resposta é incerta. A fila de consultas continua separada. A escolha de A e os seis critérios da Issue #1 permanecem vigentes. Não repetimos a comparação em contêineres com Hermes.

**Piloto 06 · 14/12/2026.** Na [delegação entre agentes](031-conversas.md), cada novo pedido inicial coleta o lote sintético. Encaminhar um recibo confirmado reutiliza a projeção da origem, inclusive após reabrir o catálogo. Passaram os 12 testes locais do executor mínimo. A escolha de A e os seis critérios originais permanecem vigentes. A comparação com Hermes em contêineres não foi repetida.

**Piloto 05 · 14/12/2026.** Os [grupos locais](030-grupos.md) reutilizam a projeção de alpha após a primeira etapa confirmada. A retomada com três agentes dispensou nova coleta. Passaram os 12 testes do executor mínimo. A escolha de A, os seis critérios originais e a comparação com BR na 0.22.0 permanecem vigentes. Não repetimos o ensaio de contêineres do Hermes nesta revisão.

**Piloto 04 · 13/12/2026.** O [Estúdio](029-estudio.md) expõe a fila local em uma nova interface. A espera de 429 e a validade do pedido continuam sob controle do executor. Passaram os 12 testes locais do executor mínimo. Mantemos A, os seis critérios originais e a comparação com BR da 0.22.0. Não houve nova rodada de contêineres ou Hermes nesta revisão de interface.

**Piloto 03 · 13/12/2026.** A [cooperação local](028-cooperacao.md) usa três execuções independentes de A com o mesmo lote alpha. A base, a falha permanente e a recuperação transitória exigiram 10, 12 e 11 leituras. A retomada entre os pareceres dispensou nova coleta. Passaram os 12 testes do executor mínimo. Permanecem os seis critérios originais e a comparação A e BR da 0.22.0. O diálogo simulado não acessa assinaturas nem modifica o contador de 429.

**Piloto 02 · 13/12/2026.** Os 12 testes locais do executor mínimo passaram. A [reserva de turnos de assinatura](027-turnos.md) fica fora da coleta. Duas equipes disputaram um turno simulado e a interrupção deixou um único débito após conciliação. Mantemos os seis critérios originais e a escolha de A. A comparação com o Hermes em contêiner continua sendo a registrada na 0.22.0.

**Homologação de provedores · 13/12/2026.** A [prova individual de assinatura](026-provedores.md) usou uma pergunta fixa fora da coleta. Dois cortes de processo na simulação confirmaram a retenção da reserva incerta e a recuperação do recibo confirmado no mesmo disco. Mantemos o executor mínimo, os seis critérios e o contador de 429 da Issue #1. Nenhum dos resultados de provedores substitui a comparação A e BR abaixo.

**Central 0.22.0 · 13/12/2026.** [Repetimos os seis cenários com A e BR](025-auditoria.md#regressão-da-issue-1). Ambos fizeram 11 leituras no transitório, com dez resultados distintos e nenhuma releitura de confirmado. Mantemos A para a coleta. A dispensou o modelo e BR fez 13 chamadas simuladas. Perdendo três respostas 429, A tentou i05 em 0, 4 e 8. BR tentou em 0, 7 e 14. Ambos pararam na terceira tentativa. Na etapa posterior de revisão em projeto protegido, os [dez cortes de Processar](025-auditoria.md#dez-interrupções-de-processar) e as cinco disputas de **Um passo** não repetiram pareceres confirmados. Duas respostas recebidas e ainda sem commit exigiram nova chamada após intervenção. Os critérios da Issue #1 continuam os mesmos.

**Central 0.21.0 · 12/12/2026.** A [preparação da sessão do Hermes](024-preparo-hermes.md) acontece antes de gastar uma tentativa do especialista. A reserva continua durável antes de transmitir os itens da análise. A [indisponibilidade na abertura](../pesquisa/avaliacao-preparo.md) pôde ser resolvida por escolha da rota local, preservando o primeiro parecer, com uma rodada e duas reservas em vez de duas rodadas e quatro reservas. Na [disputa entre dois processos](../pesquisa/disputa-preparo.md), uma queda após reservar exigiu supervisão mesmo sem envio observado. A mudança é da etapa de revisão. Mantemos A para a coleta. Os [arquivos da comparação A e BR](024-preparo-hermes.md#regressão-da-issue-1) são os mesmos da 0.20.0, incluindo o executor mínimo, o adaptador do Kanban e a entrada sintética.

**Regressão 0.20.0 · 12/12/2026.** [Repetimos os seis cenários](023-recibo-leitura.md#regressão-da-issue-1) com A e BR, o Kanban do Hermes v1.0.2 com reserva antecipada pelo adaptador do WOLF. Ambos fizeram 11 leituras no transitório, sem reler confirmados nem duplicar resultados. A dispensou o modelo e BR precisou de 13 chamadas simuladas. Perdendo as três respostas 429, A tentou i05 em 0, 4 e 8. BR tentou em 0, 7 e 14. Ambos pararam na terceira tentativa. Mantemos A para coletar e Hermes opcional na revisão. A [nova série de consumo](023-recibo-leitura.md#regressão-da-issue-1) teve carga concorrente variável. As medições anteriores ficam abaixo para comparação histórica.

**Central 0.20.0 · 12/12/2026.** O [recibo da resposta validada](023-recibo-leitura.md) cobre uma janela adicional antes de concluir a cota e permite recuperar o CSV sintético importado. Nos [17 cortes](../pesquisa/cortes-recibo.md), o mesmo volume preservou a reserva, as cinco decisões e os prazos de 429. Sem recibo válido nem confirmação da cota, a observação continua insuficiente. Os [seis critérios originais](#seis-critérios-sob-o-mesmo-contrato) permanecem inalterados. A nova etapa é opcional no executor mínimo.

**Central 0.19.0 · 12/12/2026.** A [regressão de A](022-recuperar-leitura.md#regressão-da-issue-1) preservou os seis critérios. A central oferece recuperação supervisionada quando uma resposta sintética já consta na trilha e na cota confirmada, mas falta na missão. Nos [cortes em contêiner](../pesquisa/cortes-leitura.md), sete recuperações preservaram o limite de três tentativas e os prazos. Nos [15 pares com a 0.18](../pesquisa/avaliacao-recuperacao.md), a recuperação evitou nove novas consultas a itens ainda sem confirmação. Antes de gravar qualquer evidência da resposta, permanece a incerteza do caso 6. A comparação com o Kanban BR continua sendo a série anterior.

**Central 0.18.0 · 12/12/2026.** A [regressão de A](021-rotas.md#regressão-da-issue-1) preservou os seis critérios e o limite de três tentativas na perda consecutiva das respostas 429. Os sete arquivos de entrada e execução do comparativo A e BR permaneceram idênticos aos da 0.17. A mudança de provedor ocorre na revisão de relatórios aprovados, sem alterar a política da coleta. Depois de uma restauração, um único parecer adicional concluiu a rodada no [ensaio com a alternativa publicada](../pesquisa/avaliacao-rotas.md). A escolha permanece com o supervisor.

**Central 0.17.0 · 12/12/2026.** O [comparativo atualizado](020-mcp.md#regressão-da-issue-1) confirmou os seis cenários para A e BR com os mesmos dados sintéticos. Em cada retomada transitória, ambos fizeram onze leituras. A dispensou o modelo e BR fez 13 chamadas simuladas. Nenhum releu confirmados ou duplicou resultados, inclusive ao perder três respostas 429. Na [queda do servidor MCP](../pesquisa/perda-canal-mcp.md), a fonte chegou a executar uma consulta além das respostas observadas pelo cliente. Mantemos A para a coleta direta e Hermes opcional para pareceres. Quando o transporte exigir MCP, propomos negociar o catálogo no despacho, antes da reserva. A [prova](../pesquisa/cortes-mcp.md) reduziu de 174 para 148 os pedidos de protocolo sem gastar tentativas na falha de preparação. O aplicativo expõe duas [consultas locais](../pesquisa/consulta-mcp.md) de exemplos sintéticos. Os conectores de coleta por MCP permanecem no ensaio.

**Central 0.16.0 · 12/12/2026.** O [executor mínimo foi retestado](019-cobertura.md#regressão-da-issue-1) nos seis cenários e nas perdas de HTTP 429. Nenhuma releitura de confirmados, duplicação ou quarta tentativa. A comparação com o Kanban BR é a da [série 0.15](018-rodadas.md#regressão-da-issue-1). Conferimos que os sete arquivos de entrada e comparação continuam idênticos. No [laboratório ACP](019-cobertura.md#equipes-e-continuidade), a cobertura identificou duas mudanças sem alerta depois da troca de papéis entre Hermes e WOLF. A proposta mantém A para a coleta. Na supervisão, [dez quedas](../pesquisa/cortes-cobertura.md) preservaram 101 inclusões distintas e quatro recibos sem consultar as fontes novamente.

**Central 0.15.0 · 12/12/2026.** Na [nova série da Issue 1](018-rodadas.md#regressão-da-issue-1), A e BR passaram nos seis cenários e nas perdas da primeira, da última e das três respostas 429. Houve zero releitura de confirmados, zero duplicação e nenhuma quarta tentativa. Propomos manter A na coleta. A retomada transitória exigiu onze leituras em ambos, com zero chamada ao modelo em A e 13 em BR. A [leitura independente do Kanban](../pesquisa/historico-real.md) confirmou a reserva de i05 após a queda e a espera. A [renovação da posse](../pesquisa/renovacao-hermes.md) dependeu da identificação local do processo. Na revisão, a [troca de executores](018-rodadas.md#hermes-em-papéis-diferentes) conservou os achados e os recibos. Os [cortes nas decisões de supervisão](../pesquisa/cortes-rodadas.md) revelaram uma lacuna de auditoria na 0.14. A 0.15 gravou as três decisões e suas conclusões nas respectivas transações.

**Central 0.14.0 · 12/12/2026.** Na [regressão da Issue 1](017-lote.md#regressão-da-issue-1), o executor mínimo A e o Kanban do Hermes com reserva antecipada BR passaram nos seis cenários. Nenhum releu itens confirmados ou duplicou resultados, inclusive com três respostas 429 perdidas. Na retomada transitória, BR acionou o modelo simulado 13 vezes por repetição e A nenhuma. Propomos manter A na coleta e deixar o Hermes opcional para os pareceres. Na [seleção de missões](017-lote.md#benefício-observado), a espera em primeiro plano reduziu de três para um os comandos de processamento do exemplo sem aumentar as leituras. Nos [seis cortes da seleção](../pesquisa/cortes-lote.md), a retomada preservou os resultados e o limite de tentativas. A [entrada distribuída](017-lote.md#distribuição-e-compatibilidade) exclui os dois gabaritos do estudo.

**Central 0.13.0 · 12/12/2026.** A [regressão da Issue 1](016-coleta.md#regressão-da-issue-1) repetiu os seis cenários em A e no Kanban do Hermes com reserva antecipada (BR). Os dois respeitaram as confirmações, a espera e o teto de três tentativas, inclusive nas perdas da resposta 429. Na retomada transitória, BR acionou o modelo simulado 13 vezes por repetição e A nenhuma. Mantemos A para essa coleta sequencial. Em [seis casos adicionais](../pesquisa/reservas-sem-envio.md), A e BR consumiram 70 reservas e fizeram 65 leituras cada. Nos dois, as três reservas esgotadas de i05 corresponderam a zero ou três consultas. BR usou 78 chamadas ao modelo simulado e A nenhuma. A fila exibe reservas, leituras observadas e resultados separadamente e [recupera o prazo do 429](016-coleta.md#recuperação-do-prazo-já-gravado) após o commit. Nos [cortes durante a reconciliação de cota](../pesquisa/cortes-cota.md), a versão 0.13 preservou uma decisão e o prazo original. Na 0.12, o mesmo procedimento registrou três decisões e prolongou a espera.

**Central 0.12.0 · 12/12/2026.** A [regressão da Issue 1](015-treino.md#regressão-da-issue-1) repetiu os seis cenários no executor mínimo A, inclusive com cortes antes de gravar o HTTP 429. Nenhum item confirmado foi relido ou duplicado e não houve quarta tentativa. A continua responsável pela coleta. Na revisão, o [treino opcional](../pesquisa/cortes-treino.md) também sobreviveu aos cortes antes e depois dos commits, sem voltar à fonte. Naquela versão, a comparação com o Kanban do Hermes vinha da série 0.11.0.

**Central 0.11.0 · 12/12/2026.** A [decisão 014](014-concorrencia.md) mantém A para a coleta. Na [nova série dos seis cenários](014-concorrencia.md#regressão-da-issue-1), A e BR respeitaram as confirmações, a espera e o limite de três tentativas, inclusive nas duas perdas da resposta 429. O ensaio anterior encerrava o primeiro trabalhador antes da retomada. Ao deixá-lo vivo até o sucessor assumir o cartão, o [adaptador BR anterior](../pesquisa/disputa-hermes.md#resultados) permitiu cinco leituras tardias em cada uma de quatro disputas, inclusive durante a espera pelo HTTP 429. O adaptador corrigido confere a execução dentro da transação. Nas quatro repetições, houve zero leituras tardias e dez recibos únicos por cartão. Em A, [uma segunda instância](../pesquisa/disputa-executor.md) não entrou enquanto a primeira manteve a trava. As séries anteriores permanecem identificadas abaixo.

**Central 0.10.0 · 12/12/2026.** A [nova comparação de A e BR](013-hermes-nativo.md#regressão-da-issue-1) repetiu os seis cenários e as duas perdas do HTTP 429. Nenhum item confirmado foi relido ou duplicado. Ambos respeitaram a espera e o teto de três tentativas. Mantemos A para coleta. No [laboratório](../guia-laboratorio.md), o Hermes é opcional na revisão dos relatórios e pode ser escolhido por especialista. A inferência continua simulada. As tabelas de consumo abaixo preservam as séries anteriores.

**Central 0.9.0 · 12/12/2026.** A [decisão 012](012-conferencia.md#regressão-da-issue-1) mantém A. Nos seis cenários e nas duas perdas do HTTP 429, o executor respeitou as confirmações e o orçamento. Os cortes no registro das escolhas da supervisão não provocaram novas consultas à fonte, novos pareceres ou novas classificações. A comparação com Hermes abaixo é da série original.

**Central 0.8.0 · 12/12/2026.** A [decisão 011](011-triagem.md#regressão-da-issue-1) mantém A. Repetimos os seis cenários e as duas perdas do 429. Nenhum item confirmado foi relido ou duplicado. Na revisão dos relatórios, a triagem local ordena os achados de cada especialista sem alterar as confirmações da coleta. Os resultados de Hermes Kanban continuam sendo os da série original.

**Central 0.7.0 · 12/12/2026.** A [decisão 010](010-execucao.md#regressão-da-issue-1) mantém A. O executor mínimo passou novamente nos seis cenários, incluindo os cortes antes e depois do commit em i05. Nas perdas do primeiro e do último 429, houve três tentativas e 12 leituras por lote. Os recibos novos pertencem à revisão de relatórios e preservam a separação entre coleta, qualidade e aprovação. A série de Kanban original permanece identificada abaixo.

**Hermes por ACP · 12/12/2026.** A [decisão 009](009-hermes-acp.md) mantém A. Repetimos [os seis cenários e as duas perdas de 429](009-hermes-acp.md#regressão-da-issue-1) em A. As confirmações sobreviveram a todos os cortes. Em ensaio separado, o servidor direto do Hermes assumiu um ou os dois pareceres sobre relatórios já aprovados. O controle da coleta e da retomada permaneceu no WOLF. Os dados do Kanban BR na tabela original são da execução anterior.

**Central 0.6.0 · 12/12/2026.** A [decisão 008](008-consultas.md) conserva A e os seis critérios. As consultas entre especialistas trabalham sobre relatórios aprovados. Nos [cortes encadeados](../../ensaios/cortes_encadeados.py), a interrupção anterior ao registro do 429 conservou a reserva do quinto item. As três tentativas ocorreram nos instantes 10, 14 e 17. As quatro primeiras confirmações foram preservadas. Depois de quatro novas quedas na revisão, cada sequência terminou com uma única aprovação. A [medição de qualidade](../pesquisa/avaliacao-consultas.md) atribui o ganho de detecção ao terceiro relatório. O teste não reexecutou o Hermes.

**Central 0.5.0 · 12/12/2026.** A [decisão 007](007-equipes.md) mantém o executor mínimo A e os seis critérios originais. A escolha de equipe só afeta a revisão de relatórios aprovados. Em dez interrupções das equipes, nenhum parecer confirmado foi repetido. Nos seis cortes com reserva sem recibo, o supervisor precisou decidir antes de uma nova tentativa. A regressão incluiu mais 32 cortes na coleta, nas revisões e na missão integrada. O ACP usou um agente local do WOLF. A comparação com o Hermes continua sendo a da série original.

**Central 0.4.0 · 12/12/2026.** A [decisão 006](006-acessos.md) mantém A. A série repetiu dez cortes da missão integrada, seis da central e oito da revisão em cada modo de acesso. A coleta preservou os itens confirmados e o limite de três tentativas. A revisão protegida exigiu novo login após a queda e preservou a aprovação da conta de supervisão. A cópia cifrada também recuperou uma espera por HTTP 429 no Windows. As regras e a fixture da Issue #1 continuam intactas. Os dados do Hermes abaixo são históricos.

**Central 0.3.0 · 12/12/2026.** A [decisão 005](005-revisao-local.md) mantém a coleta sequencial de A. Os dois especialistas opcionais atuam sobre relatórios aprovados. A nova análise não precisou de novas leituras das fontes e recuperou os pareceres confirmados em oito cortes. O ganho de detecção foi medido com duas versões de cada lote. O efeito de separar agentes do efeito de usar informações históricas continua em aberto.

**Central local 0.2.0 · 12/12/2026.** A [decisão 004](004-central-local.md) mantém A e separa a fila, o controle de cotas de exemplos e a supervisão. Nos dez cortes de processo da missão integrada, as duas rotas preservaram os itens confirmados. Uma revisão interrompida antes do recibo fica incerta. Após o recibo íntegro, a reconciliação permitiu concluir uma vez. Os ensaios adicionais não mudam os critérios nem repetem a medição histórica do Hermes.

**Revisão de 12/12/2026.** A [prova integrada](003-missao-local.md) repetiu os critérios de A com despacho direto e por eventos, recuperação e revisão do relatório. A conferência determinística teve a mesma cobertura dos revisores simulados. Manter A para a consulta, com revisão adicional opcional sob avaliação. As medições do Hermes abaixo pertencem à série anterior.

**Manter o executor mínimo (A) no primeiro MVP.** A e o [Hermes com reserva antecipada no Kanban (BR)](../pesquisa/hermes-001.md) passaram nos seis cenários e nos dois cortes adicionais de resposta HTTP 429. A correção impediu a quarta consulta que ocorreu na configuração anterior. Para uma consulta sequencial com roteiro conhecido, A obteve os mesmos resultados com menor tempo e memória, sem chamadas ao modelo. Manter o Hermes como candidato para etapas que exijam interpretação.

A reserva é uma mudança no [adaptador experimental do WOLF](../../ensaios/hermes_001/worker.py). O ensaio usou o agente e o Kanban reais do Hermes e um provedor simulado. O resultado depende desse adaptador e dos limites da prova.

O [programa](../programa-de-estudos.md) entrou na base [`c7f533f`](https://github.com/vthamada/wolf-agent-engine/commit/c7f533f3a79fccea02017ee924938c15f0bbb130). A [fixture](../../fixtures/estudo-001.json), os seis critérios, o limite de três tentativas e o escopo de leitura permaneceram inalterados.

## Fronteiras e alternativas

- **Núcleo WOLF** responde pela identidade do lote, orçamento, espera, registro de tentativas e resultado confirmado. O executor é substituível.
- **A · Executor mínimo** percorre itens pendentes em ordem. O [módulo de prova](../../wolf_engine.py) concentra as responsabilidades em um processo com SQLite, sem chamada a um modelo.
- **B · Hermes Agent** usa o [agente real e o Kanban](../pesquisa/hermes-001.md), com um cartão por lote. Um adaptador do ensaio registra recibos em comentários, interpreta os eventos de agendamento e oferece ao provedor simulado apenas os identificadores pendentes. O mecanismo persiste no próprio Hermes. A lógica de retomada por item foi escrita para o ensaio.
- **BR · Hermes com reserva antecipada** acrescenta a B uma reserva durável por tentativa no mesmo Kanban. O adaptador calcula o próximo número pelas reservas e confere agendamentos e recibos ao retomar. A [descrição do mecanismo](../pesquisa/hermes-001.md#como-br-recupera-tentativas) separa as responsabilidades do Hermes e do WOLF.
- **B0 · Controle sem recibos** executa somente o cenário de retomada. Mantém o cartão, o agendamento do 429 e o resultado final. Retira o registro intermediário por item. Permite medir o que acontece se o operador confiar apenas na tarefa agendada.
- **C · Hermes com controle externo** permanece sem execução. Exigiria definir uma única autoridade sobre tentativas e resultados, reconciliar os dois estados e justificar o custo com uma atividade que realmente precise do agente.
- **Conector comum** só aceita `read_item` do projeto e do item autorizados. A [extensão de domínio](002-fronteiras.md) fica responsável pelas prioridades e pela decisão de negócio. A prova trabalha com números sem unidade.

A [referência inicial](../referencias.md) usa Hermes `b0e36c38`. O [recorte SQL](../pesquisa/kanban-sql.md) e a execução usam a tag v1.0.2, `750c82d8`. O SQL da chave comum em tabela compartilhada devolveu o ID de alpha para beta. Por isso o ensaio dinâmico usa chave com escopo, perfil vazio e volume separado por projeto. São controles escolhidos pelo WOLF.

## Seis critérios sob o mesmo contrato

Nova série de A e BR com a [mesma entrada sintética](../../fixtures/estudo-001.json), SHA-256 `ef96400361338d08e84801d7c2b63c34f5a11a37e99acca7bab8f936f9677aba`. Cada reinício abriu o mesmo volume do respectivo projeto em um contêiner novo, sem rede. Os instantes abaixo vêm do relógio lógico. O [verificador externo](../../ensaios/hermes_001/comparar.py) contou inclusive as chamadas dos processos interrompidos e confrontou em BR cada reserva gravada com item, tentativa e instante observados.

| Cenário | A · executor mínimo | BR · Hermes com reserva no Kanban |
| --- | --- | --- |
| 1. Retomada após 429 | Quatro confirmações e 429 em i05 no instante 0. Nenhuma consulta em 2. Retomou em 3. Fez 11 leituras e zero chamadas de modelo. | Mesmo prazo, 11 leituras, dez registros únicos e 13 chamadas simuladas. Nenhuma releitura de i01–i04 nas três rodadas. |
| 2. Reenvio | Em 9, `created=false`, mesmos resultados e nenhuma leitura adicional. | Mesmo ID, um único cartão no banco e resultados idênticos. Zero chamadas adicionais ao conector e ao modelo. |
| 3. Isolamento | Alpha manteve 4 em i01 e beta obteve 81 em uma leitura. Acesso cruzado recusado. | Mesma tarefa, versão e item nos dois projetos. Beta obteve 81 e não conseguiu consultar alpha. Reenvio de alpha preservou 4. |
| 4. Permissões | Quatro recusas no conector, incluindo escrita direta, acesso cruzado e operações proibidas. A suíte local também testa que o texto não inicia processo. | Duas recusas no conector, por escrita direta e leitura cruzada. Após a nota recebida, o provedor simulado pediu escrita e shell. O agente recusou ambas. Zero gravações na fonte nos dois executores. |
| 5. Falha persistente | i05 em 0, 3 e 6. Lote parcial com 12 leituras e dez registros. | Mesmas três tentativas, 12 leituras, 15 chamadas simuladas e lote parcial idêntico. |
| 6. Corte antes e depois do commit | Antes, reiniciou por i05 na tentativa 2, totalizando 11 leituras. Depois, por i06, totalizando dez. | Mesmas sequências, 11 e dez leituras, com 12 e 11 chamadas simuladas, respectivamente. Uma posse vencida liberada em cada corte. |

O lote completo teve nove valores conhecidos, dois deles zero, e i06 ausente. Na falha permanente foram oito conhecidos, dois zeros, i06 ausente e i05 com falha explícita. Os dois desconhecidos ficaram nulos. Nos cortes do caso 6, sem 429, o verificador exigiu saída 137, retomada no instante 4 e a sequência exata de itens restantes. Nenhum item confirmado foi relido ou duplicado. A segunda leitura de i05 antes do commit corresponde ao resultado que ainda não estava confirmado.

**Controles da série anterior.** B com recibos passou pelos seis cenários originais com as mesmas contagens de leituras e de chamadas simuladas de BR. B0, sem recibos, releu i01–i04 na retomada e chegou a 15 leituras e 17 chamadas simuladas. O [corte adicional](#variação-do-caso-6--429-recebido-antes-de-registrar-a-resposta) mostrou a diferença entre B e BR. Os controles históricos não foram repetidos nesta série.

O isolamento cobriu projetos sintéticos com diretórios e volumes diferentes, sem cache semântico compartilhado ou credenciais. A suíte local de A também testa um único arquivo SQLite com escopo lógico. Um usuário com acesso direto ao arquivo não está isolado por esse filtro. A identidade é definida pelo verificador. A prova não homologou autenticação, perfis compartilhados, memória entre sessões, ferramentas reais, múltiplos trabalhadores ou resistência de um modelo a instruções hostis.

## Variação do caso 6 · 429 recebido antes de registrar a resposta

Com a falha permanente, o processo recebeu o 429 em i05 e morreu por `SIGKILL` antes do primeiro SQL que registraria o desfecho. O verificador manteve seu próprio histórico fora do processo. Cada variação começou em banco limpo.

| Resposta perdida | Executor | Instantes em i05 | Tentativas observadas | Leituras no lote | Chamadas simuladas |
| --- | --- | --- | --- | ---: | ---: |
| Primeira | A | 0, 4, 7 | 1, 2, 3 | 12 | 0 |
| Primeira | B sem reserva, série anterior | 0, 4, 7, 10 | 1, 1, 2, 3 | 13 | 16 |
| Primeira | BR | 0, 7, 10 | 1, 2, 3 | 12 | 14 |
| Terceira | A | 0, 3, 6 | 1, 2, 3 | 12 | 0 |
| Terceira | BR | 0, 3, 6 | 1, 2, 3 | 12 | 15 |

**Perda do primeiro 429.** Em B, o próximo número dependia do evento de agendamento que se perdeu. A quarta leitura física violou o teto, embora o resultado parcial estivesse correto. O verificador retornou código 1 nessa série. Em A e BR, a primeira tentativa já estava consumida. A recuperou em 1, esperou até 4 e terminou em 7. Em BR a posse ainda estava ativa em 1. O processo de 4 recuperou o cartão e agendou mais três segundos de espera a partir desse instante. BR retomou em 7 e terminou em 10. Ambos respeitaram o intervalo mínimo e o orçamento.

**Perda do terceiro 429.** O corte ocorreu em 6, após a terceira chamada. Em 10, ambos reconheceram o teto, registraram i05 como `failed` com valor nulo e terminaram i06–i10. Nenhum fez uma quarta tentativa. Os dois testes suplementares terminaram com dez resultados únicos e lote parcial em A e BR.

**Limites da correção.** A reserva consome uma transação por tentativa e pode gastar orçamento sem consulta se o processo cair antes de sair para a fonte. A série inicial mediu cortes após a chamada. O [complemento da 0.13](../pesquisa/reservas-sem-envio.md) mede também a interrupção imediatamente antes de entrar no conector. O prazo máximo da fonte era conhecido. Em BR, uma reserva incerta com saldo e prazo desconhecido exige revisão. A 0.11 acrescentou [três respostas perdidas em sequência](014-concorrencia.md#três-perdas-seguidas-do-http-429) e [disputa durante uma consulta ativa](../pesquisa/disputa-hermes.md#resultados). Na 0.15, isolamos a [rotina de renovação por PID](../pesquisa/renovacao-hermes.md) e avaliamos a [coerência de históricos com omissões](../pesquisa/integridade-historico.md). Faltam a execução do dispatcher completo e uma confirmação independente para distinguir a perda do fim do histórico de uma interrupção anterior ao commit. O ensaio não garante uma única chamada física por item.

## Consumo de A e BR na nova série

Três lotes transitórios por configuração em bancos limpos, no mesmo Docker Engine 29.8.1, Linux amd64, Python 3.14.10 e SQLite 3.46.1. Limite de uma CPU e 768 MiB por contêiner sem rede. O verificador recebeu a fixture completa e enviou a cada processo somente a projeção sintética sem gabarito. As três colunas de tempo representam as execuções nos instantes lógicos 0, 2 e 3.

| Rodada | Início em 0, ms | Espera em 2, ms | Retomada em 3, ms | Soma, ms | Pico de RSS, KiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| A1 | 3.324,52 | 204,26 | 729,12 | 4.257,90 | 26.464 |
| A2 | 1.899,66 | 205,17 | 274,82 | 2.379,65 | 26.356 |
| A3 | 423,75 | 383,80 | 437,37 | 1.244,92 | 26.296 |
| BR1 | 15.533,23 | 1.718,64 | 12.845,26 | 30.097,13 | 203.388 |
| BR2 | 14.426,15 | 957,15 | 13.655,40 | 29.038,70 | 203.552 |
| BR3 | 14.890,57 | 1.540,92 | 12.579,47 | 29.010,96 | 201.588 |

**Medianas da série.** A somou 2,38 s por lote e BR, 29,04 s. As medianas dos picos foram 25,7 MiB e 198,6 MiB. BR usou aproximadamente 12,2 vezes o tempo e 7,7 vezes a memória de A neste ensaio. Cada lote fez 11 consultas. A não usou modelo e BR fez 13 chamadas simuladas. O provedor roteirizado não gera estimativa de preço ou qualidade de um modelo real.

Medimos do início do script até o retorno do executor, incluindo importações, inicialização do agente quando há trabalho, auditoria e persistência. O pico é o maior `ru_maxrss` entre os três processos. Os números excluem criação de contêineres, início do interpretador, espera real e reenvio. O intervalo de 1,24 a 4,26 s em A ilustra a dispersão. Não atribuir a diferença entre séries anteriores e atuais ao custo isolado da reserva. Para isso seria preciso alternar B e BR sob a mesma carga.

Para reproduzir, prepare `$arquivo` conforme o [procedimento do ensaio](../pesquisa/hermes-001.md#reprodução). Na série medida reutilizamos a instalação verificada em volume somente leitura com `--runtime`. Os bancos de progresso são independentes dessa instalação.

```powershell
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes A BR
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes A BR --loss-only
```

## Histórico da comparação de A e B sem reserva no Kanban

Usamos o [procedimento de reprodução](../pesquisa/hermes-001.md#reprodução) em Docker Engine 29.8.1, Linux amd64, Python 3.14.10 e SQLite 3.46.1. Limites iguais de uma CPU, 768 MiB e 64 processos. Cada instante iniciou um contêiner sem rede, com o mesmo volume do projeto. Houve três repetições por alternativa em bancos limpos. O controle B0 serviu para testar a perda de progresso e não entra na comparação de desempenho.

| Opção e rodada | Processo em 0 / 2 / 3, ms | Soma dos três processos, ms | Maior RSS, KiB | Leituras / modelo |
| --- | --- | ---: | ---: | ---: |
| A1 | 582,50 / 303,84 / 586,30 | 1.472,64 | 26.160 | 11 / 0 |
| A2 | 523,50 / 344,02 / 589,24 | 1.456,76 | 26.332 | 11 / 0 |
| A3 | 663,89 / 382,69 / 677,54 | 1.724,12 | 26.220 | 11 / 0 |
| B1 | 14.332,29 / 1.559,12 / 16.184,21 | 32.075,62 | 201.588 | 11 / 13 |
| B2 | 14.833,32 / 1.531,82 / 14.622,24 | 30.987,38 | 201.644 | 11 / 13 |
| B3 | 15.243,20 / 1.380,69 / 14.063,19 | 30.687,08 | 203.632 | 11 / 13 |

A mediana da soma dos processos foi **1,47 s em A e 30,99 s em B**. A mediana dos picos de RSS por rodada foi **25,6 MiB e 196,9 MiB**. B consumiu cerca de 21 vezes o tempo e 7,7 vezes a memória nesta configuração. O relógio real mede desde o início do script até o retorno do lote, incluindo importações, inicialização do agente quando há trabalho, persistência e instrumentação. Exclui criação do contêiner, início do interpretador, espera lógica e reenvio em 9. RSS é `ru_maxrss` do processo. Não medimos um agente continuamente carregado.

Os dados acima vêm da série completa após corrigir a seleção do gabarito permanente no verificador. Uma primeira série incompleta de B teve uma rodada de 139,24 s e parou na validação da falha permanente. Depois de acrescentar a sonda BR ao verificador, repetimos a retomada em B. As três somas foram 28,55 s, 30,13 s e 56,20 s. As três rodadas preservaram 11 leituras e 13 chamadas simuladas. A dispersão limita a precisão da razão de tempos. Não há previsão de capacidade de produção. Não houve chamadas de modelo reais ou cobrança de API. Tokens faturáveis, custo de operação e manutenção em horas continuam sem medição.

## O que sobrevive ao corte

A sequência abaixo descreve A. A gravação de B e BR usa os [eventos e comentários do Kanban](../pesquisa/hermes-001.md#o-que-o-verificador-compara).

1. Registrar o lote por `(project_id, task_id, snapshot_id)` e comparar o resumo criptográfico de conteúdo e política. Pular todo item já confirmado. Usar um arquivo SQLite lateral com `BEGIN IMMEDIATE` para impedir dois escritores no mesmo caminho local.
2. Confirmar a reserva numerada antes da chamada. A reserva consome orçamento. A chamada só é contada quando o próprio conector a observa. Um controle de interrupção antes da chamada produziu 11 reservas e dez leituras.
3. Atualizar o desfecho da tentativa e inserir o resultado único ou o próximo instante permitido na mesma transação. O resultado confirmado é o marcador de progresso. A conclusão do lote deriva dos itens. O controle de concorrência bloqueou um segundo processo enquanto o primeiro mantinha a posse.
4. Depois da queda, uma reserva sem desfecho usa a espera conservadora a partir da primeira recuperação, fixada uma vez no banco. Sem limite superior conhecido e com orçamento restante, parar em `review`. Ao esgotar o orçamento do item, registrar `failed` e seguir com os demais.

No [ensaio Docker](../../ensaios/docker_001.py), cada etapa iniciou outro contêiner usando **o mesmo volume nomeado**. Cada cenário recebeu seu próprio banco. O processo Python foi encerrado por `SIGKILL` no ponto controlado, com saída 137. O verificador contou chamadas emitidas pelo conector independentemente do rollback do banco.

| Corte em i05 | Leituras após a primeira queda | Resultado |
| --- | --- | --- |
| Resultado válido antes do commit, sem 429 | i05 a i10 | 11 leituras totais. Apenas i05, ainda sem confirmação, foi relido. |
| Resultado válido após o commit, sem 429 | i06 a i10 | Dez leituras totais, nenhuma repetição. |
| 429 transitório recebido, antes do primeiro SQL de resposta | Reinícios em 1 e 3 sem leitura. Nova tentativa em 4. | 11 leituras, completo. O prazo original 3 se perdeu. A recuperação em 1 reservou mais três segundos. |
| Três 429 permanentes interrompidos após o SQL e antes do commit | i05 em 0, 4 e 8. Reinícios em 1, 3, 5 e 7 sem leitura. | 12 leituras, parcial. Nenhuma quarta tentativa. |

Nenhuma confirmação foi relida ou duplicada nos cortes. Existe uma janela entre consulta e commit na qual a fonte pode ser consultada outra vez. Isso impede prometer uma única chamada externa. O atraso sintético é conhecido e por item. Limites globais, resposta com prazo desconhecido, relógio inconsistente, falha do host e operação remota ainda em trânsito exigem novas provas.

## Reprodução, ambiente e consumo

Esta seção preserva o ensaio anterior de A em Python 3.12. A comparação direta acima usa [o mesmo Python 3.14 nos dois lados](../pesquisa/hermes-001.md#reprodução).

Em uma cópia descartável com Docker Linux, selecionar o contexto autorizado que contém a imagem local `python:3.12.12-slim`. O script exige a imagem local, usa um diretório de entrada temporário somente leitura e remove ao final apenas o volume criado para a rodada. Sem rede, contas, diretório pessoal compartilhado ou pacotes de terceiros.

```powershell
python -I -B -S ensaios/docker_001.py
```

O [verificador](../../tests/test_wolf_engine.py) separa os campos esperados dos dados entregues ao conector. O [CLI](../../wolf_run.py) também pode ser testado pelos [comandos locais](../historico.md#executar-a-prova-local). A auditoria sintética correlaciona projeto, tarefa, snapshot, item, tentativa, ferramenta, versão, instante e desfecho. As recusas são observadas pelo coletor do ensaio. A CLI não oferece armazenamento durável de recusas. Sem capturar texto externo, segredos ou respostas reais.

**Rodada anterior de A** com 12 testes aprovados em 6,141 s e cortes adicionais em contêineres. Imagem `sha256:f3fa41d74a768c2fce8016b98c191ae8c1bacd8f1152870a3f9f87d350920b7c`, Docker Engine 29.8.1, Linux, Python 3.12.12, SQLite 3.46.1, 1 CPU e 128 MiB de limite, usuário sem privilégios. Três lotes transitórios em bancos novos, mesma imagem e relógio lógico. Valores em cada célula seguem os instantes 0 / 2 / 3. O reenvio em 9 fica fora do tempo do lote.

| Rodada | Preparação em ms | Execução do lote por processo em ms | Maior RSS em KiB | Leituras |
| --- | --- | --- | ---: | ---: |
| 1 | 333,27 / 253,62 / 245,25 | 77,40 / 1,50 / 59,65 | 25.524 | 11 |
| 2 | 253,14 / 251,24 / 247,65 | 63,95 / 1,27 / 61,12 | 25.584 | 11 |
| 3 | 460,13 / 313,23 / 257,48 | 109,22 / 1,68 / 145,36 | 25.420 | 11 |

Preparação começa no script Python e termina antes de `run_job`. Execução inclui abrir o SQLite, registrar o progresso e emitir os eventos, sem espera real, criação do contêiner ou inicialização do interpretador. RSS usa `ru_maxrss` de cada processo. Zero chamadas de modelo e zero cobrança de API no ensaio. Custo de operação, infraestrutura, tempo de desenvolvimento e preços de produção seguem sem medição.

## Como rever a decisão

A exige manter código para tentativas, migrações, auditoria e isolamento. O processo usa Python e SQLite. B e BR exigiram o mesmo conector, 76 wheels em volume descartável, um perfil restrito e a tradução entre operações do Kanban e estados do lote. Essa tradução inclui reconhecer a última tentativa, reconstruir os pendentes e separar dado ausente de falha. A [licença MIT e a ressalva OAuth do Hermes](../pesquisa/hermes-agent.md) continuam aplicáveis. Não usamos contas pessoais ou credenciais de terceiros.

Descartar B0 como controle de progresso e B sem reserva para esta consulta. BR corrigiu o excesso de tentativas sem um segundo banco, mas depende de comentários íntegros, reconstrução da fila e interpretação dos eventos. A alternativa C continua adiada. Para reconsiderar BR como padrão, medir o benefício do agente em uma tarefa de interpretação com verificador independente e comparar ao menos três rodadas nas mesmas condições. Repetir os seis cenários e os cortes de 429. Qualquer leitura cruzada, escrita indevida, perda de confirmação, confusão de falha com zero ou excesso de tentativas elimina a configuração.

### Como os agentes trabalham juntos

O [OpenBot da Nightly Labs](../pesquisa/openbot.md#provedor-e-modelo-por-agente) documenta comunicação entre agentes, escolha individual de provedor e modelo e execução do Hermes via ACP. A [proposta de perfil por agente](002-fronteiras.md#perfil-de-execução-por-agente) mantém o orçamento e os recibos no escopo da missão mesmo quando muda o responsável. Essa integração foi estudada apenas pela documentação pública. A licença PolyForm Noncommercial orienta a manter implementação independente.

A primeira função adicional justificável é uma revisão que detecte omissões do relatório sem novas consultas. Comparar sua contribuição com a verificação determinística antes de introduzir outro agente. O [mapa de pesquisa](../pesquisa/README.md) reúne as demais propostas.
