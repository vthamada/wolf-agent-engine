# WOLF Agent Engine

**[Desktop 053](docs/decisoes/053-linux.md)** · Cada agente pode ter uma máquina virtual Linux com tela gráfica, notas, calculadora e pesquisa pública limitada. A opção experimental requer [preparação local](docs/instalacao-desktop.md). A retomada foi testada com dois agentes após interrupção do controlador. O painel recupera o estado salvo ao reabrir a máquina. O sistema convidado inicia novamente.

**[Recursos da versão 052.1](docs/decisoes/052-computador.md)** · No [Windows](docs/instalacao-desktop.md), abra **Computador** para autorizar uma sequência de leituras após o login manual, controlar o leitor de texto e recuperar uma nota cifrada por agente com Docker. O [estudo do Browser Use e do Playwright](docs/pesquisa/navegadores052.md) explica as escolhas. O [Linux](docs/linux.md) segue em prévia.

**[Desktop 051.1 e painel Computador](docs/decisoes/051-computador.md)** · No [Windows](docs/instalacao-desktop.md), abra uma sessão temporária por agente e confirme ações em uma janela de rascunho. A análise de Python usa um contêiner opcional. A [prévia Linux x86_64](docs/linux.md) permite testar conversas e rotinas. Consulte os limites antes de conectar uma conta.

O código próprio do núcleo e do Desktop usa a [licença Apache 2.0](LICENSE). A [marca e os logotipos](MARCA.md) permanecem reservados e acompanham as distribuições oficiais. Veja [atribuição](NOTICE), [terceiros](TERCEIROS.md), [contribuições](CONTRIBUTING.md) e [segurança](SECURITY.md).

**[Rotinas no Desktop 050](docs/decisoes/050-rotinas.md)** · Escolha um agente ou grupo para receber avisos e, se quiser, analisar eventos com modelos locais. Em **Rotinas → Navegar**, confira links públicos e crie um acompanhamento a partir da página. Scripts podem sinalizar uma rotina pelo terminal.

**[Primeiras rotinas no Desktop 049](docs/decisoes/049-rotinas.md)** · Programe lembretes, acompanhe uma página pública ou detecte mudanças na revisão local de um projeto Git. Funciona com a janela fechada e a sessão do Windows ativa. Sugestões por IA local são opcionais. Veja a [instalação](docs/instalacao-desktop.md) e as [próximas prioridades para pessoas, desenvolvedores e equipes](docs/roadmap.md#rotinas-e-agentes-em-operação-contínua).

[Capacidades atuais e proposta de diferenciação](docs/posicionamento.md) · O que já foi demonstrado e como medir o ganho para a equipe.

**[WOLF Desktop para Windows x64](docs/instalacao-desktop.md)** · Conversas individuais e grupos com [modelos locais, assinaturas e APIs](docs/modelos-http.md). Começa vazio. Para abrir a partir do código no Windows, execute `python -I -B -S estudio.py --desktop`. Veja a [decisão 046](docs/decisoes/046-desktop.md) para os limites de uso e a [decisão 047](docs/decisoes/047-producao.md) para a retomada de grupos reais com Ollama, Codex, Claude Code e Antigravity. A [revisão 048](docs/decisoes/048-homologacao.md) inclui limites de API por período, diagnóstico de implantação e ensaio de restauração. A liberação empresarial segue em homologação.

**[Entrega de resultados em conversas protegidas](docs/decisoes/045-entrega-protegida.md) · Homologação local.** Em **Empresa → Conversas protegidas**, o solicitante recebe cada parecer e o coordenador recebe o resultado aprovado. Duas provas com assinaturas reais retomaram as etapas restantes sem repetir os quatro envios anteriores ao corte. Veja o [guia](docs/guia-estudio.md#conversas-protegidas).

**[Consultas assíncronas entre agentes](docs/decisoes/044-consultas-assincronas.md) · Código em homologação local.** Na API de missões, consulte um especialista e acompanhe o retorno pelo mesmo identificador. Em [Conversas](docs/guia-estudio.md#coordenar-tarefas-em-paralelo), o coordenador pode preparar a revisão enquanto aguarda a equipe. A opção consome um turno adicional e começa desligada.

**[Estúdio 18 · Candidata à homologação](docs/decisoes/043-estudio-18.md)** · [Primeiro acesso e atualização das edições 13 a 17](docs/guia-estudio.md#empresa-no-estúdio-18). Em **Empresa**, consulte franquias, registre o percurso do operador e acompanhe a recuperação. Ao iniciar a avaliação empresarial, novos envios por assinatura ficam bloqueados no projeto até o aceite da etapa e a seleção dos operadores em **Operação**. O projeto protegido fica separado das conversas individuais. As alterações de estoque, preço e publicação usam uma cópia fictícia. Veja o [roadmap](docs/roadmap.md) e a [nova comparação com o Hermes em Docker](docs/pesquisa/hermes16.md).

**[Roadmap de implementação · versões 13 a 24](docs/roadmap.md)** — próximas entregas, dependências e critérios de aceite. O [WOLF Evolution](docs/roadmap.md#wolf-evolution) inclui sete mecanismos de evolução e seis níveis de autonomia supervisionada.

**Piloto 13 · [Experimentar o WOLF Evolution](docs/guia-estudio.md#experimentar-o-wolf-evolution).** No menu lateral, compare uma regra de priorização com uma candidata, aprove ou reverta a mudança e confira o efeito sobre variantes fictícias. Explore a missão MCP, a fila com correções e o conhecimento protegido. A [decisão 038](docs/decisoes/038-evolution.md) distingue os testes locais das entregas empresariais pendentes. O laboratório começa no nível zero e não consome assinaturas.

**Piloto 12 · [Recuperar respostas em andamento](docs/decisoes/037-auxiliar-de-turno.md).** Cada chamada por assinatura recebe um processo auxiliar. Se o Estúdio fechar, esse processo pode salvar a resposta. Na [prova com três assinaturas](docs/pesquisa/retomada-assinaturas.md#recuperação-da-revisão-no-piloto-12), a revisão terminou depois da queda e o Conselho retomou apenas a correção e a consolidação. Para continuar uma rodada, abra **Conversas → Histórico local → Retomar**.

**Piloto 11 · [Retomar uma conversa ou tarefa](docs/guia-estudio.md#retomar-uma-conversa-ou-tarefa).** Em Conversas, abra o Histórico local do agente ou grupo. Leia os resultados sem consultar provedores ou autorize somente as etapas restantes. O WOLF guarda a memória por canal e protege as mensagens com a conta do Windows. A [decisão 036](docs/decisoes/036-memoria-e-retomada.md) registra dez testes simulados e a migração do catálogo. Na [prova com assinaturas](docs/pesquisa/retomada-assinaturas.md#corte-durante-a-revisão), uma chamada terminou após a queda do WOLF. A rodada ficou incerta, sem reenvio automático.

**Piloto 10 · [Coordenação paralela](docs/guia-estudio.md#coordenar-tarefas-em-paralelo).** Em Conversas, escolha um grupo com pelo menos três agentes, ative a coordenação paralela nas assinaturas e selecione quem coordena. O coordenador distribui tarefas simultâneas, reúne os pareceres, pode solicitar uma correção e entrega a resposta final. A [decisão 035](docs/decisoes/035-coordenacao-paralela.md) registra a prova com Antigravity, Claude Code e Codex e a atualização dos recibos no SQLite.

**Piloto 09 · [Coordenar com o Antigravity](docs/guia-estudio.md#coordenar-com-o-antigravity).** Em Conversas, fale diretamente com Nina ou use `@Nina` no Conselho para começar pelo Antigravity. Na [prova real](docs/decisoes/034-antigravity.md), Nina delegou a Lia no Claude Code e Lia encaminhou a Caio no Codex. Os perfis de grupos anteriores conservam as instruções e permissões cadastradas.

**Piloto 08 · [Grupo com Claude Code, Codex e Antigravity](docs/guia-estudio.md#reunir-três-provedores-no-grupo-conselho).** Em Conversas, crie a equipe multiprovedores. Use Claude Code e Codex para propor e delegar. O Antigravity pode revisar a entrega final. O uso de assinaturas é individual e depende de autorização na janela. A [decisão 033](docs/decisoes/033-grupo-misto.md) registra o teste real dos três clientes, a medição de consumo e os limites do piloto.

**Piloto 07 · [Conversa livre pela assinatura ChatGPT](docs/guia-estudio.md#conversar-pela-assinatura-do-chatgpt).** Em Conversas, crie a dupla Lia e Caio ou escolha seus agentes Codex. Selecione os modelos pelo cliente oficial e autorize limites por agente, por envio e para o conjunto de conversas. A equipe pode delegar sem cliques intermediários. A simulação permanece como padrão. Consulte a [decisão 032](docs/decisoes/032-assinatura-livre.md) e a [análise de Claude Code e Antigravity](docs/pesquisa/assinaturas-grupos.md).

**Piloto 06 · [Conversar e delegar](docs/guia-estudio.md#conversar-e-delegar).** Abra **Conversas** para criar uma equipe de exemplo, mencionar um agente com `@` ou deixar o WOLF encaminhar uma análise. Delegue um parecer a outro participante do grupo e acompanhe os turnos compartilhados com as rodadas. O piloto aceita três pedidos locais sobre dados fictícios. Consulte a [decisão 031](docs/decisoes/031-conversas.md).

**Piloto 05 · [Agentes personalizados e grupos](docs/guia-estudio.md#criar-e-editar-agentes).** No Estúdio, configure a identidade, as instruções, o provedor simulado, o modelo local e os acessos de cada agente. Forme grupos de dois a oito participantes e acompanhe cada entrega sem perder o saldo entre rodadas. Veja o [contrato e os testes](docs/decisoes/030-grupos.md).

**Piloto 04 · [WOLF Estúdio](docs/guia-estudio.md).** Abra com `python -I -B -S estudio.py` no Windows. Acompanhe a passagem de trabalho entre especialistas, confira evidências e decida quando executar o próximo turno. A janela tem busca por Ctrl K, temas claro e escuro e painéis recolhíveis. Usa somente dados sintéticos e mantém uma pasta própria. Veja o [estudo das interfaces](docs/pesquisa/interfaces-agentes.md) e a [decisão 029](docs/decisoes/029-estudio.md).

**Piloto 03 · [Cooperação entre dois especialistas](docs/guia-provedores.md#experimentar-a-cooperação).** Integridade encaminha um item recuperado e Variação compara o valor com a base. A simulação usa os perfis de Claude Code e Antigravity, com respostas geradas por regras locais. Os [testes de interrupção](docs/decisoes/028-cooperacao.md) mostram quando o segundo especialista pode continuar sem refazer a primeira etapa.

**Piloto 02 · [Turnos reais](docs/guia-provedores.md#controlar-os-turnos-reais).** A simulação tem limite próprio. O projeto e cada agente precisam de saldo para iniciar uma prova individual. O painel consolida todas as equipes e mostra quantas tentativas ficaram sem medição. A [decisão 027](docs/decisoes/027-turnos.md) registra a migração, a disputa pelo último turno e a correção do diagnóstico do Antigravity. Claude e Google permanecem sem inferência.

**Homologação de provedores por agente.** O [piloto separado](docs/guia-provedores.md) permite configurar assinaturas e simular custos de API. Uma prova individual pelo Codex com ChatGPT confirmou a resposta sintética de Variação. A [decisão 026](docs/decisoes/026-provedores.md) detalha as duas tentativas sem confirmação, os limites e o que falta para uso compartilhado. O [estudo do OpenBot](docs/pesquisa/openbot-planos.md) compara executor, conta, modelo e cobrança.

**Depois de uma interrupção na revisão.** Em projeto protegido, abra **Acessos → Trilha do projeto** como gestor ou auditor. O [número do comando](docs/guia-local.md#conferir-um-comando-interrompido) liga cada reserva ao parecer e à consolidação. A [decisão 025](docs/decisoes/025-auditoria.md) explica como distinguir um passo concluído de um processamento que ainda tem etapas pendentes.

Projeto de um núcleo reutilizável para coordenar tarefas de agentes com acesso limitado a ferramentas, registro de decisões e retomada após falhas.

**WOLF 0.22.0 · Central de missões local.** O aplicativo mantém uma fila por organização e projeto, registra decisões e retoma a execução após fechar a janela. Dois especialistas revisam relatórios aprovados. Cada um pode usar uma regra explícita, Bayes ou vizinhos mais próximos para sugerir a ordem de conferência dos achados. A [triagem por especialista](docs/guia-local.md#escolher-prioridades-por-especialista) é opcional. A central funciona sem conta externa, serviço residente ou modelo generativo.

**Quando o Hermes não inicia.** No [laboratório](docs/guia-laboratorio.md), uma falha ao abrir a sessão preserva a tentativa do especialista. Em **Revisões**, escolha **Atualizar**. Confira o primeiro parecer e use **Usar alternativa** para continuar com o executor local, se a equipe permitir. Na [comparação com a 0.20](docs/decisoes/024-preparo-hermes.md) uma rodada e duas tentativas bastaram para concluir a revisão. O ensaio anterior exigia duas rodadas e quatro tentativas.

**Retomar uma importação ou um HTTP 429.** O [recibo da leitura](docs/guia-local.md#retomar-por-recibo) permite confirmar a resposta mesmo se o aplicativo parar antes de atualizar a cota. Também funciona no CSV sintético já importado. A [decisão 023](docs/decisoes/023-recibo-leitura.md) reúne os testes com dois lotes na mesma fonte, os controles sem recibo e as medições do CSV.

**Recuperar uma leitura interrompida.** Se a fonte sintética já respondeu e a cota e a trilha concordam, a supervisão pode [confirmar a leitura](docs/guia-local.md#recuperar-uma-leitura-sem-repetir-a-consulta) sem consultar o item de novo. Em [15 comparações](docs/pesquisa/avaliacao-recuperacao.md), foram necessárias 84 consultas após a reabertura, ante 93 na 0.18, na comparação com a 0.19. A [decisão 022](docs/decisoes/022-recuperar-leitura.md) mostra quando é preciso esperar, repetir ou parar.

**Retomar com outro provedor.** Se o segundo especialista estiver indisponível, a supervisão pode [escolher a alternativa publicada](docs/guia-local.md#continuar-a-revisão-com-outro-provedor) antes de reservar a etapa. Na [comparação com a 0.17](docs/pesquisa/avaliacao-rotas.md), um novo parecer bastou para terminar a revisão. A [decisão 021](docs/decisoes/021-rotas.md) registra os resultados, o tempo medido e os limites. **Antes da primeira troca, guarde uma cópia.** O projeto passa a exigir WOLF 0.18 ou posterior.

**Consulta por outro agente.** Abra **Consultar lote por MCP.cmd** no portátil para ver o estado do lote e os valores confirmados. O [exemplo de terminal](docs/uso-terminal.md#consultar-um-exemplo-por-mcp) mostra o que o cliente recebe. A [decisão 020](docs/decisoes/020-mcp.md) compara o custo do protocolo com a chamada direta e registra como evitar gastar tentativas se o processo de consulta não iniciar.

**O que passou sem alerta?** Em [Revisões → Cobertura](docs/pesquisa/painel-cobertura.md), confira todas as mudanças dos relatórios, mesmo quando nenhuma equipe as apontou. No [exercício](docs/pesquisa/avaliacao-cobertura.md), três mudanças ficaram sem alerta. A supervisão selecionou duas e recuperou dois incidentes sem repetir a coleta. A [decisão 019](docs/decisoes/019-cobertura.md) documenta os cortes no commit de cem inclusões e o teste com dez mil mudanças.

**Comparar rodadas.** Uma equipe deixou de sinalizar algo importante? Em [Revisões](docs/pesquisa/painel-rodadas.md), confronte a candidata com uma rodada anterior aprovada. Confira os achados, as prioridades humanas, os provedores configurados e efetivos e as tentativas. Na [prova sintética](docs/pesquisa/avaliacao-rodadas.md), duas prioridades altas ficaram de fora. Recuperar uma delas trouxe um incidente à revisão. A outra era um falso positivo. A [decisão 018](docs/decisoes/018-rodadas.md) também registra a correção da auditoria de decisões interrompidas.

**Processar várias missões.** Selecione até cem missões autorizadas e determine quanto tempo a central pode aguardar por novas tentativas. Na [demonstração](docs/pesquisa/demonstracao-lote.md), um comando levou duas missões até a aprovação pendente. Os [cortes de processo](docs/pesquisa/cortes-lote.md) verificam a retomada de cada missão com o mesmo volume. A [decisão 017](docs/decisoes/017-lote.md) explica o limite de espera e os controles de acesso.

**Coleta por tentativa.** Selecione a missão e clique em [Coleta](docs/pesquisa/painel-coleta.md). O WOLF mostra separadamente reservas, leituras observadas, esperas e resultados. A [decisão 016](docs/decisoes/016-coleta.md) documenta a correção de uma falha que contava a mesma intervenção três vezes após interrupções da reconciliação de cota.

**Treino por projeto.** Uma conferência aprovada pode orientar as próximas revisões. Em [Equipes](docs/pesquisa/painel-treino.md), escolha uma amostra para cada especialista. O WOLF preserva a origem das prioridades e impede que a equipe avalie os relatórios usados no próprio treino. Na [prova com dados sintéticos](docs/pesquisa/avaliacao-treino.md), Bayes treinado para destacar expansão acertou 84 de 84 prioridades. Com os mesmos resultados e uma mudança de critério para impacto, acertou 24. A [decisão 015](docs/decisoes/015-treino.md) explica quando vale a pena treinar.

**Duas janelas no mesmo projeto.** Enquanto um especialista trabalha, abra **Revisões → Abrir rodada → Tentativas** em outra instância. É possível [acompanhar o turno](docs/pesquisa/painel-disputa.md) e iniciar uma revisão de outro par de relatórios. Se o processo parar sem entregar o parecer, confira a tentativa antes de resolver a reserva. A [decisão 014](docs/decisoes/014-concorrencia.md) explica os bloqueios de edição e de cópia e documenta a correção no ensaio do Kanban.

**Conferência por achado.** Registre a prioridade de cada achado, retome a próxima pendência e compare os métodos com a rodada aprovada. O [painel de conferência](docs/pesquisa/painel-conferencia.md) separa as sugestões dos agentes e as escolhas humanas. A [decisão 012](docs/decisoes/012-conferencia.md) documenta como recuperar um lote interrompido e interpretar as 36 combinações.

**Antes de atualizar**, [guarde uma cópia](docs/recuperacao.md). A primeira reserva de equipe na versão 0.13 exige essa versão ou posterior. Criar um treino exige pelo menos a 0.12. Publicar uma equipe com Hermes sem ainda reservar uma tentativa requer pelo menos a 0.10. A primeira marca humana em uma revisão antiga já consolidada continua exigindo ao menos a 0.9. A aba [Tentativas](docs/pesquisa/painel-execucao.md) mostra qual programa foi escolhido, a versão e o resultado. A [decisão 010](docs/decisoes/010-execucao.md) explica como conferir o recibo e o que fazer quando só existe a reserva.

**Qual método escolher?** Entre 30 alertas sintéticos, a ordem original mostrou em média 4,5 casos críticos nos dez primeiros lugares. A dupla Bayes e três vizinhos mostrou nove. A regra de impacto mostrou dez e foi a escolha mais precisa para o critério conhecido. Veja a [avaliação independente](docs/pesquisa/avaliacao-triagem.md) e a [decisão 011](docs/decisoes/011-triagem.md).

**Consultas entre especialistas.** Quando um item volta a ter valor, Integridade pode pedir a Variação uma conferência com um [terceiro relatório](fixtures/catalogo-base.csv) aprovado. O [painel de consultas](docs/pesquisa/painel-consultas.md) mostra pedidos pendentes, respostas e casos sem referência. A [decisão 008](docs/decisoes/008-consultas.md) explica como a troca sobrevive a quedas e por que o histórico continua opcional.

Em **Equipes** é possível [publicar uma configuração por especialista](docs/pesquisa/painel-times.md), com regra, modo de execução, prazo e alternativa. Cada rodada conserva a versão escolhida. A opção [ACP simulado](docs/pesquisa/acp-local.md) conversa com um agente de teste do WOLF em outro processo. **Revisões → Consumo** mostra tentativas e resultados por agente. A [decisão 007](docs/decisoes/007-equipes.md) explica o que acontece se a execução cair antes ou depois de registrar um parecer.

Para separar quem prepara uma missão de quem a aprova, abra **Acessos** no projeto desejado. A [proteção opcional](docs/pesquisa/operadores.md) cria contas de gestor, operador, supervisor e auditor. Uma vez ativada, ela é obrigatória naquele projeto. O gestor pode guardar uma [cópia cifrada no Windows](docs/recuperacao.md). Os arquivos de trabalho continuam em claro. A [decisão 006](docs/decisoes/006-acessos.md) registra os testes de acesso e recuperação.

**Hermes por especialista.** No [laboratório separado](docs/guia-laboratorio.md), a janela abre uma equipe mista com Integridade local e Variação no servidor ACP do Hermes v1.0.2. É possível trocar os executores. A inferência é simulada e o projeto é descartado ao fechar. A [decisão 013](docs/decisoes/013-hermes-nativo.md) registra as 16 rodadas, as interrupções de contêineres e os limites. O kit comum funciona sem Docker.

## Abrir no Windows

**Edição portátil 0.22.0.** Requer Python 3.12 com Tk. Extraia o ZIP portátil inteiro em uma pasta local nova, gravável e sem sincronização. Na raiz, use **Abrir recibos.cmd** para retomar duas coletas ou **Iniciar WOLF.cmd** para abrir uma fila vazia. A central e os oito exercícios usam pastas separadas e o mesmo programa local. Os exemplos e o progresso ficam em claro. Use somente dados sintéticos.

| Atalho | O que conferir |
| --- | --- |
| Iniciar WOLF.cmd | Fila independente em `central/dados`. Três CSVs fictícios em `central`. |
| Abrir recibos.cmd | Abra **Coleta** em **reserva** e em **arquivo**. Use **Recuperar leitura** em cada uma. Reabra o aplicativo e processe as duas missões juntas. Confira dez leituras do CSV e onze da fonte com limite. |
| Abrir recuperacao.cmd | Abra **Coleta** na missão **zero**, selecione **i02** e use **Recuperar leitura**. Confirme, feche o painel e clique em **Processar**. Confira dez leituras e o zero preservado. |
| Abrir provedores.cmd | Abra a rodada 1 de **exemplo** e **revisao**. Escolha **Usar alternativa** para Variação e clique em **Processar**. O primeiro recibo continua na rodada. Confira cinco achados e uma consulta respondida. |
| Abrir rodadas.cmd | Em **Revisões**, abra a rodada 3 e clique em **Processar**. Volte a **Revisões**, selecione a rodada 3 e clique em **Cobertura**. Confira i08 e i09 e use **Incluir seleção**. Somente i12 ficará sem alerta. Para comparar duas equipes, use **Comparar rodadas** e escolha a referência 1. |
| Abrir lote.cmd | Em **Processar seleção**, escolha `batch-01` e `catalogo` com **Ctrl**, informe 15 segundos e confirme. Confira os dois relatórios antes de decidir. |
| Consultar lote por MCP.cmd | Leia os quatro primeiros resultados de batch-01. Repita a consulta depois de processar o lote. |
| Abrir coleta.cmd | Reconciliação de uma reserva pendente antes da retomada. |
| Abrir demonstracao.cmd | Em **Revisões**, retome a consulta de Integridade a Variação na rodada 2. |
| Abrir treino.cmd | Em **Revisões**, compare a ordem dos achados e das sugestões de cada especialista. |

Confira o [SHA-256 da distribuição](docs/decisoes/025-auditoria.md#conferência-da-distribuição) antes de abrir. A edição portátil gerada para este ensaio tem SHA-256 `c8cb4be422c4f36f37f67a30d55e665e7461922bcdb23e6af122a8390aa5ff45`. Para verificar o arquivo, use `Get-FileHash -Algorithm SHA256 -LiteralPath .\WOLF-0.22.0-portatil.zip`.

Alguns nomes internos de banco são longos. Se o Explorador do Windows não conseguir extrair, execute no PowerShell ao lado do ZIP. Escolha sempre uma pasta nova, inclusive para recomeçar.

```powershell
$destino = Join-Path $env:LOCALAPPDATA ("WOLF-" + [guid]::NewGuid().ToString("N"))
python -I -B -S -m zipfile -e .\WOLF-0.22.0-portatil.zip $destino
Write-Output $destino
```

Para gerar a [edição portátil](ensaios/empacotar_portatil.py) a partir desta revisão, execute na raiz do repositório. O destino deve ser um arquivo novo fora do checkout. O laboratório Hermes é um pacote opcional separado.

```powershell
$pacote = Join-Path ([IO.Path]::GetTempPath()) "WOLF-0.22.0-portatil.zip"
python -I -B -S ensaios/empacotar_portatil.py $pacote
```

### Gerar exercícios avulsos

Para testar a [seleção de missões](docs/pesquisa/painel-lote.md) com Python 3.12 e Tk, execute na raiz do repositório.

```powershell
$lote = Join-Path ([IO.Path]::GetTempPath()) ("wolf-lote-" + [guid]::NewGuid().ToString("N") + ".zip")
python -I -B -S ensaios/preparar_lote.py $lote
Write-Output $lote
```

Extraia o ZIP em uma pasta nova e abra **Abrir lote.cmd**. Clique em **Processar seleção**. Com **Ctrl**, escolha `batch-01` e `catalogo`, informe 15 segundos e clique em **Iniciar seleção**. Ao terminar, confira os dois relatórios. A missão `pendente` deve permanecer sem autorização. Cada cópia extraída guarda seu próprio progresso em claro. Para refazer o exercício, extraia o ZIP em outra pasta.

Para [retomar uma coleta interrompida](ensaios/preparar_coleta.py), use Python 3.12 com Tk na raiz do repositório. O gerador prepara três missões fictícias em um ZIP novo. Cada cópia extraída guarda o próprio progresso em claro.

```powershell
$arquivo = Join-Path ([IO.Path]::GetTempPath()) ("wolf-coleta-" + [guid]::NewGuid().ToString("N") + ".zip")
python -I -B -S ensaios/preparar_coleta.py $arquivo
Write-Output $arquivo
```

Extraia tudo em uma pasta nova e abra **Abrir coleta.cmd**. Selecione `retomada` e clique em **Coleta**. Há cinco reservas e quatro leituras. A missão `em-fila` aguarda a liberação da mesma cota. Feche o painel e use **Reconciliar cota** e **Processar** em `retomada`. Confira as 11 reservas, dez leituras e dez resultados. Em `historico`, filtre por **HTTP 429** para ver uma resposta que chegou a ser registrada.

Para [experimentar o treino](ensaios/preparar_treino.py) com Python 3.12 e Tk, execute na raiz do repositório. A demonstração cria nove relatórios sintéticos em uma pasta nova, com duas revisões aprovadas e uma em andamento.

```powershell
$treino = Join-Path ([IO.Path]::GetTempPath()) ("wolf-treino-" + [guid]::NewGuid().ToString("N"))
python -I -B -S ensaios/preparar_treino.py $treino
Write-Output $treino
```

Abra **Abrir treino.cmd** na pasta indicada. Em **Revisões**, selecione o par `prova-a-anterior` e `prova-a-atual` e clique em **Avaliar métodos**. Para retomar a revisão seguinte, selecione o par da prova B e use **Abrir rodada → Processar**. A conferência dos 42 achados fica para você.

Para criar um ZIP portátil do mesmo exercício, use `python -I -B -S ensaios/preparar_treino.py --zip "$treino.zip"`. Extraia tudo em uma pasta local nova e abra **Abrir treino.cmd**. A demonstração gera dados sintéticos em claro. Cada cópia extraída guarda o próprio progresso.

Para [experimentar uma consulta entre especialistas](ensaios/preparar_demonstracao.py) com 30 itens sintéticos e uma consulta já pendente, use Python 3.12 com Tk na raiz do repositório. O script exige um novo diretório local fora do checkout. Simula as aprovações dos três lotes e da primeira revisão. A demonstração guarda os dados de teste em claro na própria pasta.

```powershell
$demo = Join-Path ([IO.Path]::GetTempPath()) ("wolf-demo-" + [guid]::NewGuid().ToString("N"))
python -I -B -S ensaios/preparar_demonstracao.py $demo
Write-Output $demo
```

Abra **Abrir demonstracao.cmd** na pasta gerada. Em **Revisões**, selecione a rodada 1 e clique em **Avaliar métodos**. Ela já tem quatro marcas fictícias de supervisão. Volte, selecione a rodada 2 e clique em **Abrir rodada**. Selecione a primeira linha de **Tentativas** para ver o recibo de Integridade. Em **Consultas**, confira o pedido antes de clicar em **Processar**. A aba **Achados** mostra os cinco alertas, inclusive a queda do SKU-006. A aba **Triagem** exibe esses achados por prioridade. Use **Conferência** para registrar suas prioridades sem substituir as sugestões.

Para testar a janela antes de usar a pasta, adicione `--verificar-janela` ao comando de preparação. A verificação abre uma cópia temporária com a janela oculta, conclui a consulta e confere se o original permanece intacto.

### Começar com uma fila vazia

Com Python 3.12 e Tk, abra [WOLF.pyw](WOLF.pyw) ou execute na raiz do repositório

```powershell
python -I -B -S wolf.py --janela
```

Clique em **Importar CSV**, escolha o [primeiro exemplo](fixtures/catalogo-exemplo.csv), autorize a leitura, processe e confira o relatório antes de aprovar. Repita com o [segundo exemplo](fixtures/catalogo-revisao.csv). **Comparar** deve apontar sete mudanças em onze identificadores. O [guia da central](docs/guia-local.md) detalha pastas, pausa e supervisão. A [interface de terminal](docs/uso-terminal.md) usa a mesma fila se receber a mesma pasta, organização e projeto.

Para usar fora do checkout, gere um ZIP novo, extraia-o e abra **Iniciar WOLF.cmd**. A distribuição requer o Python instalado e não inclui o estado da fila. Para levar o estado a outra pasta, use uma [cópia do projeto](docs/recuperacao.md).

```powershell
$kit = Join-Path ([IO.Path]::GetTempPath()) ("wolf-" + [guid]::NewGuid().ToString("N") + ".zip")
python -I -B -S ensaios/empacotar.py $kit
Write-Output $kit
```

Em **Comparar**, escolha **Analisar em equipe**, crie uma rodada e clique em **Processar**. Nos exemplos acima, o perfil padrão destaca quatro ocorrências. O botão **Revisões** permite retomar uma rodada ou exportar decisões anteriores. Veja a [mesa de revisão](docs/pesquisa/mesa.md), os [testes da versão 0.3](docs/decisoes/005-revisao-local.md) e a [primeira série da central](docs/decisoes/004-central-local.md).

Para testar o histórico, siga o [roteiro com a equipe publicada](docs/guia-local.md#conferir-valores-que-voltaram-depois-de-uma-ausência-ou-falha). O SKU-006 passou de 8 na base para 2 no relatório atual após uma ausência. A comparação histórica acrescenta o quinto alerta. Guarde uma cópia antes da primeira rodada com base. A base exige pelo menos a versão 0.6. Depois de reservar uma tentativa na 0.13, continue com a 0.13 ou posterior.

## Experimentar o fluxo completo

Na raiz de uma cópia descartável, com Python 3.12 e sem credenciais, execute um dos comandos abaixo. O primeiro conclui a simulação sem interação. O segundo permite comandar a fila. O terceiro testa falha permanente e resposta tardia de um revisor.

```powershell
python -I -B -S ensaios/sistema.py
python -I -B -S ensaios/sistema.py --interativo --modo delegado --alternativa direto
python -I -B -S ensaios/sistema.py --adaptador eventos --modo delegado --fonte permanente --falha tardia --alternativa direto --omitir i05
```

Para explorar o histórico e os resultados de quatro missões em um painel offline, gere um novo HTML fora do repositório.

```powershell
$saida = Join-Path ([IO.Path]::GetTempPath()) ("wolf-" + [guid]::NewGuid().ToString("N") + ".html")
python -I -B -S ensaios/sistema.py --painel $saida
Write-Output $saida
```

O painel HTML é um relatório local. Esta demonstração de terminal remove o estado temporário ao sair. A [decisão 003](docs/decisoes/003-missao-local.md) registra medições, testes em contêineres e limites desta etapa.

## Primeira decisão

Vale a pena usar o Hermes Agent como executor, combinar o Hermes com um controle externo de progresso ou manter um executor mínimo próprio? A comparação começa com uma única tarefa de leitura, sem chamadas pagas. O OpenBot é a referência para [colaboração entre agentes](docs/decisoes/001-executor.md#como-os-agentes-trabalham-juntos), incluindo mensagens diretas, canais, delegação, transferência de responsabilidade e retomada.

## Por onde começar

1. Leia as [orientações para agentes](AGENTS.md).
2. Confira o [levantamento inicial e as versões analisadas](docs/referencias.md).
3. Siga o [roteiro de avaliação](docs/estudo-001.md) com os [casos sintéticos](fixtures/estudo-001.json).
4. Leia a [decisão 001](docs/decisoes/001-executor.md), com a comparação dos executores, resultados e limites. Uma capacidade documentada continua pendente de teste até haver evidência reproduzível.
5. Consulte o [mapa das 18 referências e dez trilhas](docs/pesquisa/README.md) e a [primeira arquitetura proposta](docs/decisoes/002-fronteiras.md).

## Limites do núcleo

| Componente | Responsabilidade |
| --- | --- |
| Núcleo | Identificar projeto e tarefa, aplicar limites, registrar progresso e expor o resultado. |
| Executor | Receber trabalho autorizado e devolver resultados estruturados. Deve ser substituível. |
| Conector | Aplicar permissões na origem, consultar a fonte e devolver dados com horário, versão e erros explícitos. |
| Módulo de projeto | Definir regras de negócio, dados, prioridades e critérios de revisão próprios. Deve ficar fora do núcleo compartilhado. |

A primeira entrega deve demonstrar que dois projetos podem usar o mesmo identificador de tarefa sem compartilhar resultados ou permissões. A necessidade de múltiplos agentes será avaliada com base no trabalho que uma segunda função conseguir melhorar.

## Limites da prova local

A prova local usa somente dados sintéticos e conectores simulados. A [homologação empresarial](docs/decisoes/039-homologacao.md) segue o escopo autorizado para cada organização. Mantenha credenciais, históricos, regras de clientes, exemplos reais e arquivos de execução fora deste repositório. Não há necessidade de configurar contas, instalar o OpenBot ou alterar serviços existentes para revisar a proposta.

## Executar a prova local

A prova foi executada com Python 3.12. Na raiz do repositório, use um arquivo novo no diretório temporário.

```powershell
$wolfState = Join-Path ([IO.Path]::GetTempPath()) ("wolf-" + [guid]::NewGuid().ToString("N") + ".sqlite")
python -B wolf_run.py fixtures/estudo-001.json --db $wolfState --now 0
python -B wolf_run.py fixtures/estudo-001.json --db $wolfState --now 2
python -B wolf_run.py fixtures/estudo-001.json --db $wolfState --now 3
python -B -m unittest -v
```

Os dois primeiros comandos retornam `waiting` com prazo no instante 3. O terceiro deve concluir o lote. Reenviar com o mesmo arquivo e a mesma fixture retorna os resultados confirmados. O arquivo `.runner.sqlite` associado é usado para exclusão de escritores.

Para reproduzir os cortes em contêineres sem rede, use `python -I -B -S ensaios/docker_001.py` com Docker Linux e a imagem local `python:3.12.12-slim`. O [procedimento e as medições](docs/decisoes/001-executor.md#reprodução-ambiente-e-consumo) distinguem chamadas observadas de tentativas reservadas.

## Comparar com o Hermes Agent

Para experimentar o servidor ACP do Hermes com o provedor simulado, prepare o Docker Linux e siga o [guia do laboratório](docs/guia-laboratorio.md). O comando abaixo baixa a distribuição e as dependências públicas e abre a janela temporária. A execução dos pareceres ocorre sem rede.

```powershell
python -I -B -S ensaios/hermes_acp/central.py --obter --janela
```

A [prova da Issue #1](docs/pesquisa/hermes-001.md) compara o executor mínimo (A) com o Hermes Agent e reserva antecipada de tentativas no Kanban (BR). O adaptador registra um recibo por item concluído. A [decisão 001](docs/decisoes/001-executor.md) também preserva a comparação com o Hermes sem reserva (B) e sem recibos intermediários (B0).

O [estudo do OpenBot](docs/pesquisa/openbot.md#provedor-e-modelo-por-agente) descreve como escolher um runtime por agente e como o OpenBot acessa o Hermes por ACP. A coleta da Issue #1 usa diretamente o agente Python no comparativo. A revisão de relatórios no laboratório usa o servidor ACP. Ambos usam um provedor simulado.

## Programa de estudos ampliado

O [programa de estudos técnicos](docs/programa-de-estudos.md) reúne 18 referências e dez trilhas de investigação para o núcleo reutilizável, incluindo Hermes Agent, OpenBot, OpenClaw, Codex e protocolos de interoperabilidade. A [ficha do agentes.chat](docs/pesquisa/agentes-chat.md) compara a consulta assíncrona entre especialistas, a memória da equipe e o controle de aprovações. A [ficha do Paperclip](docs/pesquisa/paperclip.md) examina como entregar um resultado já confirmado à conversa correta depois de uma interrupção. A Issue #1 continua como primeiro ensaio. As referências complementares não são dependências aprovadas.
