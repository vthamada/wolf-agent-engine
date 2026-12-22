# WOLF Desktop para Windows x64

Na revisão 048, vincule cada assinatura ou conexão de API em **Agentes → Ver modelos → Salvar agente** antes de enviar. Confira o perfil conectado no cliente oficial. Em um grupo misto, o parecer local pode seguir para a nuvem na revisão. Para manter toda a conversa no computador, use apenas servidores locais de confiança sem saída externa.

## Primeira instalação

1. Use uma conta individual em uma estação Windows x64 com Microsoft Edge ou Google Chrome em Arquivos de Programas. Não precisa de Python, terminal de desenvolvimento, Docker nem administrador.
2. Receba o ZIP e o SHA-256 esperado por um canal confiável. Compare com a saída de `Get-FileHash .\WOLF-Desktop-056.1.zip -Algorithm SHA256` antes de abrir. Pare se faltar o valor de referência, se ele divergir ou se o sistema bloquear a execução. O pacote do WOLF ainda não tem assinatura de distribuição.
3. Extraia todo o conteúdo em uma pasta local nova e curta, fora de sincronização. Abra **Instalar ou atualizar.cmd** e aguarde a confirmação. Guarde o ZIP para manutenção.
4. Abra **WOLF Desktop** pelo menu Iniciar. Se o atalho estiver indisponível, abra **%LOCALAPPDATA%\Programs\WOLF-Desktop\WOLF Desktop.cmd**. Mantenha a janela do terminal aberta enquanto usa o programa.
5. Abra **Provedores** e configure seu próprio provedor antes de conversar. Para modelos locais, execute seu servidor no mesmo computador e carregue um modelo. Para assinatura, instale o cliente oficial e entre na sua conta. APIs exigem chave pessoal e podem cobrar por uso. Verifique o modelo e o destino antes de enviar conteúdo.

6. Em **Agentes**, defina o nome, as instruções e o modelo preferido. Nas conversas, selecione o agente, confira o destino e autorize os limites antes de enviar. Para coordenação paralela, crie um grupo com pelo menos três agentes com as permissões de enviar e receber.
7. Se uma chamada ficar incerta, confira o histórico e o consumo no provedor antes de decidir se envia um novo pedido. Nunca mande chaves, arquivos de histórico ou conversas para suporte. Informe a versão, o provedor, a etapa e a mensagem de erro sem conteúdo privado.

Consulte o arquivo **PROVEDORES.txt** na raiz do pacote. O catálogo tem teto de 1.000 tentativas acumuladas. A estimativa de saída e o limite de chamadas de API não garantem um teto monetário. Use o controle de gastos da conta do provedor.

Nenhum modelo, cliente de assinatura, conta ou histórico acompanha a instalação. O aplicativo usa o navegador em janela própria e um servidor local temporário. Não exponha sua porta na rede. Use somente provedores e dados autorizados.

Na atualização de agentes anteriores com API, use **Ver modelos** e salve o vínculo. Uma mudança da conexão exige nova confirmação. Antes de atualizar, termine as rodadas pagas em andamento. As versões anteriores não aplicam os limites por período. Suspenda envios pagos se precisar voltar de versão.

## Rotinas pessoais, estudos, desenvolvimento e trabalho

Em **Rotinas → Histórico**, consulte os horários previstos, os resultados, a duração e os tokens informados por agente. Verificações sem mudança também têm recibo. Uma ocorrência incerta só entra na lista após a conferência. Conciliar encerra a ocorrência sem nova consulta e não comprova o custo no provedor. Registros antigos preservam o resumo original. Abrir o histórico não aciona o executor nem os modelos.

No Desktop 053, abra **Rotinas** mesmo sem configurar um modelo. Escolha um lembrete, o acompanhamento de uma página pública estática HTTPS ou uma pasta local com repositório Git. A primeira consulta cria uma referência. O painel registra mudanças e falhas. Não use segredos ou endereços privados. O navegador usa uma cópia filtrada sem sessão, estilos remotos ou scripts da página. O Git acompanha a revisão HEAD, sem buscar alterações remotas.

Por padrão não há uso de IA. Para receber uma sugestão de próximo passo em cada aviso bem-sucedido, configure um modelo local de confiança e informe o objetivo. O servidor recebe o objetivo e a descrição do evento. O WOLF não inicia o servidor. Cada rotina aceita até 100 execuções ou até 20 com IA. O prazo termina 24 horas após o último horário previsto, mesmo em pausa. Um resultado incerto exige conferência e não é reenviado. **Pausar tudo** interrompe o trabalho futuro, mas não desfaz uma consulta já iniciada.

**Rotinas → Navegar** abre uma sessão de leitura de dez minutos. Confirme o endereço de cada página. A sessão permite até 12 consultas e mostra até 32 links do mesmo site por página. Voltar, pesquisar ou reabrir uma cópia usa a memória da sessão. **Assumir controle** interrompe a leitura e bloqueia novas consultas até você retomar. Encerre se precisar entrar em uma conta. O WOLF não recebe senhas, não preenche formulários e não assume o navegador pessoal. **Criar rotina com esta página** prepara o endereço e o termo para revisão. Salvar autoriza outra leitura, independente da sessão.

**Rotinas → Nova rotina → Onde receber avisos?** permite escolher o painel, um agente personalizado ou um grupo. Para entrega na conversa, habilite **Receber** nos perfis e confirme o vínculo no formulário. Só avisos funciona com qualquer provedor sem chamar o modelo. A conversa mostra os 20 avisos mais recentes dessa configuração. O histórico enviado aos modelos não inclui esses avisos. Confira o painel para ver ocorrências anteriores ou incertas.

Para análise automática, escolha modelos locais nos perfis. Habilite **Enviar** em quem repassa o parecer. Cada participante recebe suas instruções, o objetivo, o resumo do evento e os pareceres anteriores na ordem cadastrada. O último consolida. Autorize até 20 chamadas por rotina, contando todos os membros e execuções. Mudanças no grupo, perfil ou conexão podem exigir nova autorização. Não há uso automático de assinatura ou API paga.

**Frequência → Evento local** aguarda um único sinal por até 24 horas. O cartão mostra o ID da rotina. Um script da mesma conta Windows pode emitir o sinal sem abrir a janela. Na pasta da versão instalada, use `python.exe -I -B -S WOLF-Estudio.pyz rotinas evento ID_DA_ROTINA UUID_DO_EVENTO`. No checkout, use `python -I -B -S estudio.py rotinas evento ID_DA_ROTINA UUID_DO_EVENTO`. Substitua os dois identificadores por UUIDs v4 em minúsculas. Gere o segundo uma única vez no emissor e reutilize-o se perder a confirmação. O aceite confirma que o sinal foi persistido. Consulte o recibo para saber o desfecho. Qualquer processo dessa conta com o ID pode disparar a rotina. Não use contas compartilhadas.

O supervisor encerra o próprio executor após quatro minutos sem sinal de progresso e tenta recuperar o trabalho pendente até três vezes. Uma chamada em andamento pode continuar no servidor local, mesmo após o encerramento do executor. Confira o estado antes de agir. A análise pode continuar do último parecer confirmado. Em caso de falha do próprio supervisor, confira o estado em **Rotinas** e use **Iniciar executor**. Antes de voltar à versão 049, revogue as rotinas por evento e as vinculadas. A versão anterior não as exibe entre as pendentes e elas poderão voltar a executar ao reinstalar a 050 se ainda autorizadas.

O executor continua com a janela fechada, no mesmo computador ligado e com a sessão ativa. Por padrão, após reiniciar, abra o Desktop para retomar as rotinas autorizadas. Para retomada opcional ao entrar no Windows, pause as rotinas, feche o WOLF, abra **Ativar rotinas ao entrar.cmd** no pacote instalado e confirme. Reabra o Desktop para retomar as rotinas desejadas. A opção cria uma entrada de inicialização no perfil atual, sem iniciar atividades novas. Use **Desativar rotinas ao entrar.cmd** para removê-la. A troca de versão exige nova ativação. A retomada no login depende da política da estação e ainda precisa de homologação após um reinício real.

## Computador

Crie um agente e abra **Computador**. A escolha do perfil separa as sessões. Os comandos são seus e não são acionados pelo modelo. **Pausar tudo** também pausa as rotinas, cancela ações pendentes no rascunho e pede a interrupção de análises. Encerre cada janela para descartar o conteúdo.

- **Navegador** abre uma janela temporária por agente por até dez minutos. Digite somente um endereço público HTTPS simples de confiança. Se necessário, faça o login diretamente na janela. O WOLF não solicita senhas ou códigos e não lê a página. A assistência permite maximizar a janela selecionada. **Assumir controle** bloqueia a assistência. A janela continua navegável pela pessoa. O proxy restringe o túnel ao domínio escolhido. Sites com recursos ou login de terceiros podem falhar. O perfil separado não protege o computador de todas as ações do site. Evite arquivos, links externos, segredos e contas sensíveis. Um encerramento abrupto pode deixar resíduos temporários.
- **Rascunho do Windows** controla uma janela própria com texto temporário. Revise antes de confirmar cada alteração. Não há controle global do teclado ou de outros aplicativos.
- **Ambiente Linux** analisa a estrutura de Python sem executar o trecho. Exige o Docker Desktop Windows 29.8.1 com o cliente verificado e a imagem local Linux amd64 `python@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604`. Não há download automático. O Docker é opcional para o restante do aplicativo. Se houver indicação de estado incerto, confira os contêineres pelo Docker Desktop antes de repetir.

### Máquina virtual Linux por agente · experimental

O painel funciona sem a VM. Para habilitá-la localmente, use o Docker e a imagem do analisador acima, os fontes 053 e Python 3.12.10 x64. Não use um diretório sincronizado. Com os fontes, crie `.private` na raiz se necessário. Siga [a preparação e a conferência do Linux](pesquisa/linux053.md) nessa pasta de projeto. A montagem local exige os pacotes Debian exatos. Se as somas divergirem, interrompa a instalação. Os ZIPs do produto não contêm a imagem nem o emulador.

- **A partir do código-fonte**, com os três arquivos conferidos em `.private`, execute `python -IBS estudio.py --desktop`.
- **No Desktop instalado**, feche o WOLF e, na raiz dos fontes, execute `python -IBS ensaios/desktop/instalar_vm053.py --instalar`. O utilitário verifica os arquivos e instala apenas a imagem e o emulador em `%LOCALAPPDATA%\WOLF\Desktop\vm053`. Não substitui uma instalação existente. Não requer elevação, não liga serviços e não inicia a VM.

Em **Computador**, escolha o agente e clique em **Iniciar máquina virtual**. Aguarde a tela de 800 × 480. A emulação por software pode levar mais de um minuto. Cada sessão usa até 1,5 GiB de memória no contêiner e dura até 20 minutos após a primeira tela. Há espaço para duas simultâneas por processo. Trocar de agente oculta a tela e mantém a sessão anterior até desligar, pausar tudo ou atingir o prazo.

Use os controles abaixo da imagem. **Notas** salva até 500 caracteres e aceita uma nota vazia. **Calculadora** aceita dois números e uma operação. Em **Navegador**, autorize somente uma página pública HTTPS de confiança. O computador local pode consultar até três páginas estáticas do mesmo domínio por busca. O termo é comparado localmente. Use somente conteúdo de teste sem contas. O roteiro autenticado abaixo é separado. Se uma leitura for interrompida, verifique o serviço antes de reconhecer a interrupção. O reconhecimento não refaz a visita.

Para retomar, inicie novamente a máquina do mesmo agente. O WOLF reconstrói o último estado confirmado. Rascunhos não enviados, processos e memória RAM são descartados. Preserve o perfil, o diário protegido em `WOLF/Desktop/linux053`, a identidade em `WOLF/Desktop/estacoes052` e o volume Docker `wolf-vm053-*` correspondente. Desligar e desinstalar preservam esses dados. Não remova volumes em lote. A recuperação em outro computador continua em estudo.

### Roteiro de leitura no Windows

1. Use o [Node.js](https://nodejs.org/) instalado em Arquivos de Programas. Testado com Node 25.9.0 e Edge. O instalador do WOLF inclui o Playwright Core 1.66.0 original e verifica sua integridade. Sem Node, as demais ferramentas continuam disponíveis.
2. Em **Computador → Roteiro de leitura**, escolha o agente e abra o endereço inicial de um portal HTTPS confiável. Use apenas uma conta autorizada e respeite os termos do site. Entre diretamente na nova janela. Nenhuma credencial deve ir no endereço, plano ou conversa.
3. Após o login, confira a conta ativa e o domínio. Indique de um a quatro caminhos do mesmo site, um por linha, por exemplo `/relatorios` e `/relatorios/resumo`. Em cada página precisa haver um único link visível para a próxima, com caminho absoluto ou URL completa. Informe o título esperado na página final e autorize a consulta uma vez.
4. O painel informa o avanço e se encontrou o título. Cada destino recebe uma leitura GET sem parâmetros ou redirecionamentos. O navegador não executa scripts nas páginas devolvidas pelo roteiro. O site pode tratar até uma leitura como ação. Use exclusivamente caminhos de consulta. Login por outro domínio, pop-ups e páginas dependentes de JavaScript após o login podem não funcionar.
5. A janela dura até dez minutos e fecha ao fim da consulta, que tem até 55 segundos. Em caso de pausa durante a leitura, queda, sessão expirada ou HTTP 429, confira o portal e seus limites antes de abrir outra sessão. Não há reenvio automático. O resultado é temporário. O perfil de login não é armazenado na estação Docker. Uma queda abrupta pode deixar pastas temporárias no sistema.

### Leitor e estação

O **Leitor do Windows** exibe texto simples em uma janela própria por até dez minutos. Clique em avançar, voltar, ampliar ou reduzir para autorizar essa operação. O WOLF verifica a janela, o processo e o recibo da página. A pausa suspende o controle e fechar descarta o texto.

Em **Estação do agente**, abrir cria ou recupera um volume local do Docker. A nota de até 1.000 bytes fica cifrada, com versão e recibo. Cada operação usa um contêiner sem rede e sem diretórios do computador montados. Após interrupção, reabra a estação para verificar a versão antes de salvar outra vez. Fechar, desinstalar o programa ou excluir um agente não destrói o volume. Mantenha o identificador local em `WOLF/Desktop/estacoes052` e o perfil que protege a chave. Não remova volumes `wolf-estacao-*` sem confirmar titularidade e cópia dos dados. O volume não é uma máquina virtual com sistema gráfico.

## Atualização e remoção

Em **Rotinas**, use **Pausar tudo** e aguarde a parada do executor antes de fechar o aplicativo. Aguarde o fim das chamadas. Antes de atualizar, preserve uma cópia offline dos dados com acesso restrito. Dados individuais ficam em **%LOCALAPPDATA%\WOLF\Desktop** e as conexões em **%LOCALAPPDATA%\WOLF\Conexoes**. A proteção depende do usuário Windows. Copiar essas pastas para outra estação não garante recuperação.

- **Verificar instalacao.cmd** confere os arquivos da versão ativa e carrega o programa sem iniciar uma conversa.
- **Instalar ou atualizar.cmd** de um novo ZIP validado prepara a versão ao lado da anterior e troca o lançador depois da verificação. O programa continua na pasta Programs e conserva o perfil.
- **Restaurar anterior.cmd** exige uma atualização já concluída. Volta ao programa anterior, sem reverter bancos ou conexões. Use apenas entre versões compatíveis com os mesmos dados.
- **Remover WOLF.cmd** na pasta extraída remove as versões gerenciadas e o atalho. Preserva conversas, conexões e credenciais locais. Desconecte as contas e revogue as chaves no provedor antes de repassar uma máquina.

A conferência por SHA-256 detecta mudanças em relação ao manifesto. A confiança inicial depende da origem do ZIP e da verificação independente do seu hash.

## Montagem

Para montar o instalador, crie `.private` na raiz e obtenha a distribuição oficial com `npm pack playwright-core@1.66.0 --pack-destination .private --ignore-scripts`. O gerador confere o SHA-512 fixado. Não há download de navegadores via npm.

Na raiz do projeto, execute `python -I -B -S scripts/desktop/empacotar.py WOLF-Desktop.zip`. O destino precisa ser novo. O gerador usa o [Python 3.14.11 incorporável x64](https://www.python.org/downloads/release/python-31411/) da Python Software Foundation, confere o SHA-256 fixado e inclui os arquivos originais com a licença em **programa\LICENSE.txt**. Para montar offline, coloque o arquivo oficial **python-3.14.11-embed-amd64.zip** em **.private** na raiz. O WOLF usa a lista explícita de módulos e recursos do Estúdio. O modo Desktop não inicializa o piloto de demonstração.

Para testar duas revisões confiáveis em perfil temporário, rode `python -I -B -S ensaios/desktop/verificar.py WOLF-Desktop-anterior.zip WOLF-Desktop.zip`.
