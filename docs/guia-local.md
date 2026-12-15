# WOLF Agent Engine 0.22.0 · Guia de uso local

## Abrir a central

Extraia o ZIP inteiro em uma pasta. No Windows com Python 3.12 e Tk instalados, abra **Iniciar WOLF.cmd**. Se preferir usar o terminal, execute `python -I -B -S WOLF.pyzw`. No repositório, abra `WOLF.pyw` ou use `python -I -B -S wolf.py --janela`.

O aplicativo funciona sem instalar pacotes ou iniciar um servidor. No Windows, a janela usa a pasta WolfAgentEngine nos dados locais do usuário. Para escolher outra raiz, use `python -I -B -S WOLF.pyzw --janela --pasta "DADOS"`. A pasta pertence ao usuário do sistema operacional. O projeto inicial é alpha na organização local. O seletor do topo permite abrir outro projeto com seu próprio nome e organização. Anote ambos para reabri-lo.

**O laboratório Hermes é opcional e distribuído separadamente.** No pacote do laboratório, **Abrir laboratorio.cmd** pede autorização para baixar as dependências e usa o Docker. Ele cria um projeto temporário com dados sintéticos e inferência simulada, sem alterar a fila deste kit. Ao fechar normalmente o laboratório, os dados da sessão são descartados. A janela e o terminal do kit comum funcionam sem Docker e não ativam o Hermes.

## Atualizar um projeto da 0.21 ou anterior

1. Antes de atualizar, aguarde o fim dos turnos, feche as outras janelas e salve uma cópia com a versão antiga. Guarde-a separadamente. Feche a versão antiga e restaure com a 0.22.0 em pasta vazia, na mesma organização e projeto.
2. Confira as missões, as revisões, os recibos e o saldo. Abrir o projeto e consultar uma rodada preservam o formato do índice. Decisões anteriores à ativação da proteção permanecem sem identificação de conta.
3. **Após a primeira reserva de equipe feita pelo WOLF 0.13.0, use essa versão ou posterior para reabrir o projeto.** Isso vale para qualquer provedor, inclusive ao usar **Um passo** ou **Processar** em uma rodada antiga. Quando ainda não há treino, o índice passa ao formato 25 em projeto aberto ou 26 em protegido. Com treino, passa a 27 ou 28, respectivamente. Só publicar uma equipe com Hermes no laboratório exige no mínimo a 0.10.0, com formatos 15 e 16, respectivamente. Criar o primeiro treino também exige a 0.12. Guarde uma cópia antes dessa operação.
4. Se a rodada antiga já tiver os pareceres e faltar apenas conferir os achados, a primeira marcação humana mantém a exigência mínima da 0.9. Uma marcação nunca reduz a versão exigida pelo projeto. Continue com uma única pasta ativa. Para voltar à versão antiga, restaure a cópia anterior em outra pasta.

5. **Guarde a cópia anterior antes de usar a primeira alternativa por decisão da supervisão.** Confirmar a troca exige WOLF 0.18.0 ou posterior para abrir e restaurar o projeto. Sem treino, o formato passa a 29 em projeto aberto e 30 em protegido. Com treino, os formatos são 31 e 32. Consultar as opções ou desistir da confirmação preserva o formato.

A versão 0.13.0 indicada em **Tentativas** identifica o componente que executa o parecer. A escolha do provedor exige pelo menos o aplicativo 0.18.0. Os recibos da 0.20 preservam o formato do índice. Instale a versão atual antes de iniciar a leitura. Ela não recria um recibo ausente de uma importação antiga.

## Escolher como trabalhar

Um projeto novo começa aberto para facilitar o primeiro ensaio. A sequência dos catálogos abaixo funciona nesse modo. Para testar a separação de responsabilidades, use um projeto novo ou faça uma cópia do existente antes de ativar a proteção. Feche janelas de versões antigas.

1. Confira a organização e o projeto. Em **Acessos → Ativar proteção**, crie o primeiro gestor. **A ativação é irreversível pela central** e impede versões anteriores de abrirem aquele índice. Crie um nome fictício curto, com letras minúsculas sem acento, números e hífen. Inicie com letra ou número. Use uma senha exclusiva de teste, com pelo menos 15 caracteres e até 256 bytes em UTF-8.
2. Como gestor, use **Criar acesso** para cadastrar um operador e um supervisor distintos. É possível criar um auditor para consultar a trilha do projeto e outro gestor para recuperar acessos. A perda das senhas de todos os gestores impede recuperar a administração.
3. Para trocar de conta, abra **Acessos → Encerrar sessão** e depois **Entrar**. A sessão expira em 15 minutos. Após cinco erros de senha consecutivos, espere 60 segundos. Cada conta pode trocar sua própria senha. Uma suspensão ou troca de senha invalida as sessões anteriores.
4. O **operador** importa os lotes e cria as missões. O **supervisor** autoriza a leitura. O operador processa e o supervisor confere e aprova. O operador cria e executa as revisões. Cabe ao supervisor incluir ou retirar achados manuais, renovar a decisão vencida, cancelar, reconciliar ou aprovar. Ambos podem exportar relatórios aprovados. O gestor e o auditor consultam o histórico em **Trilha do projeto**.

## Continuar a revisão com outro provedor

No ZIP portátil, abra **Abrir provedores.cmd**. Esse exemplo usa somente dados fictícios e dois executores locais, um deles com ACP simulado. O primeiro especialista já deixou um parecer e uma pergunta para o segundo.

1. No projeto **rotas**, abra **Revisões**, selecione a rodada 1 de **exemplo** e **revisao** e clique em **Abrir rodada**. Confira em **Tentativas** o primeiro recibo e uma tentativa disponível.
2. Confira a etapa **Variação**. Clique em **Usar alternativa** e confirme a mudança de ACP simulado para o executor local. Em projeto protegido, o supervisor toma essa decisão. O botão só aparece quando a etapa atual admite a troca. A escolha é definitiva para essa etapa da rodada. Ela mantém a regra, a triagem e o prazo publicados.
3. Feche e reabra a rodada para conferir a escolha e o saldo. O primeiro recibo e a pergunta continuam disponíveis. A troca, por si só, não inicia uma execução.
4. Clique em **Processar**. Em projeto protegido, essa é a tarefa do operador. Confira a resposta, dois recibos, saldo zero e cinco achados, quatro de prioridade alta. O supervisor ainda precisa conferir o resultado antes de aprovar.

Apenas a alternativa publicada na equipe pode ser escolhida, uma vez e antes da primeira reserva da etapa. Se já houver uma tentativa incerta, siga a orientação de retomada. Se o destino escolhido exceder o prazo, a rodada pode ficar bloqueada. O sistema não volta automaticamente ao primeiro provedor. Publicar uma nova equipe não muda a rodada em curso.

## Experimentar com os dois catálogos do pacote

1. Clique em **Importar CSV** e selecione `catalogo-exemplo.csv`. Mantenha as opções sugeridas e confirme. A janela guarda a versão importada.
2. Selecione o lote na fila e clique em **Autorizar leitura**. Clique em **Processar**. A execução para antes da aprovação. **Um passo** permite inspecionar uma etapa de cada vez.
3. Confira as dez evidências. Há dois valores zero e um valor ausente. Clique em **Aprovar relatório**. A aprovação libera as propostas e a exportação. O arquivo de origem permanece intacto.
4. Repita a sequência com `catalogo-revisao.csv`, usando outro código. Deixe selecionado o segundo relatório aprovado e escolha **Comparar**. Selecione o lote inicial como anterior. O conjunto dos dois lotes contém 11 IDs, quatro iguais e sete alterações. O traço indica valor desconhecido ou item fora daquele lote. A coluna de alteração distingue os casos.
5. Clique em **Exportar CSV** para criar um arquivo novo. Ele inclui item, valor, qualidade, prioridade e motivo. Nomes existentes são recusados.

## Revisar dois catálogos com especialistas locais

1. Na janela **Comparar**, escolha o lote anterior e clique em **Analisar em equipe**. Confira a ordem indicada pela seta. Use o mesmo tipo de dado e a mesma unidade nos dois relatórios.
2. Mantenha as opções sugeridas para o primeiro teste e clique em **Criar revisão**. Clique em **Um passo**. O especialista de integridade encontra um valor ausente e um item que saiu do catálogo. Ele só recebe referências e a qualidade dos registros.
3. Feche a mesa e clique em **Revisões** na barra do topo. Selecione o par e clique em **Abrir rodada**. Clique em **Processar**. O especialista de variação recebe os pares de números conhecidos e identifica uma mudança para zero e uma queda de 7 para 3. A consolidação reúne os quatro achados sem consultar a fonte.
4. Antes de aprovar, confira também **Outras mudanças**. O perfil padrão deixa três das sete mudanças do exemplo nessa aba. Selecione uma delas e use **Incluir nos achados** para registrá-la como decisão da supervisão. Você pode **Desfazer inclusão** em uma linha manual enquanto a rodada estiver aberta. Os especialistas podem deixar passar mudanças importantes, sobretudo em lotes com comportamentos diferentes entre si.
5. Selecione **Aprovar revisão**. O prazo é de cinco minutos. Se expirar, atualize e use **Renovar** antes de decidir. **Exportar CSV** cria uma lista dos achados aprovados com qualidade e valor antes e depois. A coluna etapa diferencia as inclusões do supervisor dos alertas automáticos.
6. Use **Nova rodada** para experimentar outra regra. **Cadastro** inclui IDs novos com valor conhecido. **Limiar** indica mudanças envolvendo zero, mudança de sinal e variações de pelo menos 50%. **Robusto** usa a mediana e o desvio absoluto mediano do grupo, com o limiar de 50% quando há menos de cinco pares de mesmo sinal e valores diferentes de zero. O botão **Revisões** permite exportar uma rodada aprovada mesmo depois de iniciar outra.

Ambos os especialistas executam regras e cálculos locais. **Processo separado** usa um processo temporário com limite de tempo. Ele roda com as permissões do usuário do computador. Uma variação sinalizada pode ter uma explicação legítima. O programa não realiza ajustes automáticos.

## Usar uma equipe em várias revisões

**Equipes** permite salvar as configurações dos dois especialistas por projeto. É opcional. A primeira publicação passa a exigir uma equipe nas novas rodadas e a versão 0.5 ou posterior para abrir o projeto. As revisões existentes conservam seus perfis. Não há reversão do catálogo pela janela. Experimente primeiro em um projeto descartável.

**Guarde uma cópia antes de publicar uma equipe, processar uma revisão ou marcar prioridades pela primeira vez.** Publicar com triagem exige ao menos a versão 0.8. Reservar uma tentativa de equipe na versão 0.13.0 passa a exigir essa versão ou posterior.

1. Em **Equipes → Nova equipe**, escolha um nome como `dupla`. Em projeto protegido só o gestor publica. Os demais papéis consultam as configurações.
2. Para o primeiro exemplo, configure Integridade com **ACP simulado**, regra **Cobertura** e alternativa **No aplicativo**. Configure Variação com **Processo separado**, regra **Robusto** e alternativa **No aplicativo**. Use 15 segundos para cada tentativa e limite de três tentativas na rodada. Clique em **Salvar equipe**.
3. Como operador, use **Comparar → Analisar em equipe** nos dois relatórios aprovados. Escolha `dupla` e confira a versão. Clique em **Criar revisão**. Se já existir uma revisão encerrada, clique em **Nova rodada**. Cada publicação posterior vale para novas rodadas. O operador pode retomar uma revisão antiga sem trocar suas regras.
4. Clique em **Processar**. Nos exemplos, uma rodada sem falhas usa duas tentativas, produz quatro achados e deixa uma tentativa disponível. Confira a aba **Tentativas** e peça a decisão do supervisor. **Revisões → Consumo** agrupa os resultados de todas as equipes e versões do projeto por especialista, execução e regra.

As três opções usam cálculos determinísticos. **No aplicativo** executa no próprio WOLF. **Processo separado** cria um processo temporário. **ACP simulado** inicia um agente de teste do próprio WOLF e negocia a regra por um recorte do Agent Client Protocol. Nenhuma dessas opções usa contas externas, API paga ou modelo generativo.

### Usar as prioridades aprovadas pelo projeto

1. Abra **Revisões** e selecione uma rodada aprovada com todas as prioridades marcadas. Clique em **Criar treino**. Confira a origem e confirme. Em projeto protegido, esta ação cabe ao gestor. Criar o primeiro treino exige a versão 0.12 ou posterior.
2. Em **Equipes → Editar**, escolha **Bayes** ou **Vizinhos** em **Triagem local**. Selecione a amostra em **Treino local** para cada especialista. Pode combinar os exemplos de projeto de um especialista com os exemplos padrão de outro. A regra de impacto não utiliza exemplos.
3. Cada especialista precisa de pelo menos uma marca alta e uma normal na sua etapa. Para três ou cinco vizinhos também precisa de pelo menos três ou cinco exemplos. Inclusões manuais ficam fora do treino. Se faltarem exemplos, mantenha o padrão ou escolha outra rodada.
4. Salve uma nova versão da equipe. Inicie uma revisão de **outros relatórios**. O WOLF recusa o mesmo par, qualquer relatório em comum e o mesmo conteúdo reimportado sob outro código. A restrição inclui a base histórica e as origens de treinos anteriores que participaram da revisão usada para criar a amostra. Confira as tentativas para identificar o treino escolhido.
5. Após a conferência e a aprovação, use **Avaliar métodos**. Compare a linha **Gravada** com as 36 combinações padrão. Verifique os falsos positivos e negativos, especialmente se a política de prioridade mudou. Nenhuma sugestão aprova a revisão.

Cada treino fica na pasta de um único projeto. O WOLF preserva as contagens por grupo de características e a referência à rodada aprovada. Ele não altera uma equipe por conta própria. Para deixar de usar uma amostra, publique outra versão usando os exemplos padrão. As rodadas anteriores conservam a escolha original.

### Escolher prioridades por especialista

Em **Equipes → Nova equipe** ou **Editar**, escolha um método na faixa **Triagem local** de cada especialista. A opção começa desativada. A escolha fica vinculada à versão publicada. O método continua o mesmo se o executor mudar. A primeira publicação com triagem solicita confirmação porque atualiza o formato do projeto.

- **Regra de impacto** destaca falha atual, perda de valor conhecido, passagem a zero, inversão de sinal ou queda de pelo menos 70%. Escolha esta opção quando o critério corresponder ao que deseja revisar primeiro.
- **Bayes** estima a classe a partir das frequências em exemplos sintéticos. **Cauteloso** exige mais evidência para sugerir prioridade alta do que **Padrão**.
- **Vizinhos** compara o achado com três ou cinco exemplos próximos, ponderando empates. A demonstração usa Bayes padrão em Integridade e três vizinhos em Variação.

No projeto de treino, abra **Revisões → Abrir rodada** na rodada 2 e clique em **Processar**. Em **Triagem**, confira os cinco achados, com as prioridades altas no início. O SKU-006 passou de 8 na base para 2 no relatório atual. O classificador de Variação sugere prioridade alta. A aba **Achados** conserva a ordem do parecer. Inclusões manuais ficam sem classificação.

A triagem acontece localmente, dentro do prazo restante da tentativa. Um erro ou atraso deixa a prioridade em branco e preserva o parecer válido. Confira os itens sem triagem e as sugestões normais antes de aprovar. A prioridade não autoriza nenhuma operação. Bayes e Vizinhos usam os exemplos padrão até que o gestor selecione explicitamente um treino aprovado para o especialista.

Nas rodadas com triagem, a exportação aprovada acrescenta `prioridade_triagem`, `modelo_triagem` e `estado_triagem`. As colunas distinguem prioridade normal de falha, prazo esgotado ou ausência de classificação. Se a equipe utiliza treinos do projeto, as colunas `treino` e `resumo_treino` identificam a amostra de cada etapa.

### Conferir as prioridades e comparar métodos

Esta etapa é opcional e funciona também sem equipe publicada. Faça uma cópia antes da primeira marcação. Em um projeto protegido, apenas o supervisor pode marcar ou corrigir.

1. Depois de consolidar uma revisão, abra **Conferência**. Cada achado tem uma sugestão, quando disponível, e uma coluna separada para a supervisão. Confira o valor anterior, o atual e a base histórica quando houver.
2. Selecione um ou mais achados com **Ctrl** ou **Shift** e marque **Alta** ou **Normal**. Confira a quantidade antes de confirmar. **Ao aceitar a primeira marcação, todos os achados da rodada passam a exigir uma decisão para a aprovação.** Você pode corrigir a prioridade ou usar **Desmarcar** para deixá-la pendente.
3. Use **Próximo pendente** para continuar. Se o prazo expirar, **Renovar** preserva as marcações. Antes de retirar uma inclusão manual já classificada, desmarque-a. O último item conferido libera a aprovação, que continua sendo uma ação separada. O CSV de uma rodada conferida e aprovada acrescenta `prioridade_humana`.
4. Volte a **Revisões**, selecione uma rodada aprovada com conferência e clique em **Avaliar métodos**. Na demonstração, a rodada 1 já tem quatro prioridades de exemplo. A rodada 2 fica disponível para sua própria revisão.
5. Ajuste **Tamanho do topo** e clique em **Recalcular**. Compare quantas prioridades humanas altas aparecem nas primeiras posições, quantas o método deixou como normais e quantas ficaram sem sugestão. Um achado manual fica sem sugestão em todos os métodos.

A linha **Original** usa a ordem dos achados. **Gravada** usa as sugestões que chegaram com os pareceres. As outras 36 linhas mostram o que teria acontecido com cada dupla de métodos, incluindo a opção desativada. Essa comparação é retrospectiva. Uma amostra pequena ou já conhecida não prevê o desempenho em novas missões. Avaliar preserva a equipe, os pareceres, as decisões e o saldo da rodada.

### Comparar rodadas de revisão

Em **Revisões**, selecione uma rodada já consolidada que tenha outra anterior aprovada sobre o mesmo par de relatórios. Clique em **Comparar rodadas**. A referência inicial é a última aprovada antes da candidata. O seletor permite usar uma mais antiga. O painel usa os pareceres gravados sem chamar os agentes ou a fonte novamente.

- Em **Só divergências**, confira se o item apareceu em uma única rodada ou se mudou o motivo, a base do achado ou a classificação. Uma marca humana em branco significa que ainda não há voto. A sugestão de um agente e a prioridade definida pela supervisão aparecem separadas.
- Em **Altas ausentes**, confira os itens marcados como alta pela supervisão da referência que ficaram sem achado na candidata. Uma referência também pode estar errada. As duas rodadas podem ter deixado uma mudança de fora. Verifique **Outras mudanças** na mesa.
- Em **Equipes e consumo**, confira regra, provedor escolhido e provedor que entregou o parecer, tentativas, tempo medido e saldo. Com bases históricas diferentes, a informação disponível também mudou.
- Para recuperar um item ausente, confira os valores e confirme a inclusão individual na candidata ainda em revisão. A supervisão registra uma inclusão manual e pode definir a prioridade na mesa. A aprovação permanece separada. Se outra janela mudou o pedido, volte à lista. Se a validade acabou, abra a rodada e use **Renovar**.

Na edição portátil, abra **Abrir rodadas.cmd**. Em **Revisões**, abra a rodada 3 e clique em **Processar** para consolidar os pareceres. Volte a **Revisões**, selecione a rodada 3, clique em **Comparar rodadas** e escolha a referência 1. A referência 2 serve para conferir o efeito da troca de regras sem trocar os provedores. No primeiro exemplo, duas prioridades altas estão ausentes. Considere que i04 entrou de forma programada e que i03 precisa de conferência.

A partir da 0.15, em projeto protegido, a decisão de supervisão sobre uma revisão e o registro de conclusão na auditoria são gravados na mesma transação. Se uma versão anterior caiu com uma ação iniciada, confira o histórico e o pedido da rodada antes de decidir se a ação ainda precisa ser feita.

### Conferir um comando interrompido

Em projeto protegido, entre como gestor ou auditor e abra **Acessos → Trilha do projeto**. A lista mostra os últimos 100 eventos, do mais recente ao mais antigo. Selecione uma linha para ler o registro completo. Desde a 0.22, o número depois de **@** identifica o comando no projeto. A letra **R** identifica a rodada nos registros de cada etapa. Duas janelas podem emitir comandos distintos no mesmo segundo.

| O que aparece para o mesmo comando | Como continuar |
| --- | --- |
| **Sem desfecho** | Atualize a trilha. A execução pode estar em curso ou ter parado. Abra **Revisões → Abrir rodada → Tentativas** para conferir o estado atual. |
| **Reservada** sem parecer | A tentativa já consumiu saldo. Aguarde se estiver executando. Se estiver incerta, peça a conferência da supervisão antes de continuar. |
| **Registrado** em um parecer | O parecer foi salvo. Ao retomar, o operador deve usar o pedido atual. O WOLF preserva o parecer e segue com o que falta. |
| **Falhou** em um parecer | Veja o motivo em **Tentativas**. Verifique se houve uma nova reserva para a alternativa publicada ou se a rodada ficou bloqueada. |
| **Finalizado** em **Um passo** ou **Processar** | O comando terminou. Confira o estado da rodada. Mesmo após a consolidação ainda cabe à supervisão aprovar ou cancelar. |

O WOLF mantém os registros antigos como foram gravados. Uma linha antiga sem número pode mostrar somente o início, mesmo se o parecer estiver salvo.

### Encontrar mudanças sem alerta

Em **Revisões**, escolha uma rodada em revisão ou aprovada e clique em **Cobertura**. Mesmo na primeira rodada, o painel confere as diferenças entre os dois relatórios aprovados. Ele considera apenas a rodada escolhida e as aprovadas anteriores do mesmo par. Itens estáveis ficam fora da tabela mesmo que o especialista tenha apontado uma ausência de valor nos dois relatórios.

- **Sem alerta em nenhuma rodada** reúne mudanças que nenhum agente ou supervisor incluiu nas rodadas consideradas.
- **Só em rodadas anteriores** mostra o que a rodada escolhida deixou de fora. Selecione um item e consulte **Histórico do item** para conferir os motivos e as prioridades anteriores.
- **Manuais nesta rodada** e **Dos agentes nesta rodada** mostram o que já foi incluído, separado por origem.
- **Todas as mudanças** permite conferir a lista completa. A diferença é o valor atual menos o anterior. Um travessão indica que o cálculo não está disponível, por exemplo após uma falha. A ordem mostra as mudanças de qualidade primeiro em cada grupo, seguidas pelas diferenças numéricas de maior magnitude.

Na edição portátil, use **Abrir rodadas.cmd**. Abra a rodada 3 e clique em **Processar**. Volte às revisões e abra a **Cobertura** da rodada 3. Há doze mudanças em vinte itens. No primeiro filtro, i08 caiu de 1.000 para 910, i09 voltou a ter valor e i12 aumentou de 100 para 102. Neste exercício, a queda e a recuperação merecem análise. Selecione i08 e i09 com **Ctrl**, clique em **Incluir seleção** e confira a confirmação. Só i12 ficará no filtro inicial. Este exercício é independente da inclusão de i03 descrita acima.

A seleção vale apenas para a página corrente e admite de uma a cem mudanças disponíveis. Trocar de página ou filtro limpa a seleção. Se uma linha estiver indisponível, a rodada tiver mudado ou o prazo vencer, a inclusão inteira será recusada. Após interrupção, reabra a rodada e confira as inclusões antes de repetir. A consulta não consome tentativas nem ativa os agentes. As inclusões são manuais, sem prioridade copiada. A revisão continua aberta. Somente a supervisão pode incluir em projeto protegido.

### Identificar o executor

Abra **Revisões → Abrir rodada → Tentativas**. Selecione uma linha para conferir o programa, a versão e os identificadores abreviados da reserva e do recibo. **Não registrado** indica que a tentativa é anterior à identificação do executor. Um recibo também pode registrar falha. A coluna Resultado informa se houve confirmação.

Para conferir um código completo pelo terminal, consulte a rodada com `analise` e use o campo `reserva` ou `recibo` em `conferir-tentativa`. A conferência usa o banco do projeto e não exige nova chamada ao especialista. Em **Revisões → Consumo**, selecione o executor para conferir a quantidade de cada desfecho.

### Conferir valores que voltaram depois de uma ausência ou falha

O que aconteceu com o SKU-006? No primeiro exemplo ele estava sem valor. Na revisão aparece com 2. Um terceiro catálogo mais antigo pode esclarecer o tamanho da mudança.

1. Importe `catalogo-base.csv` com o código `base`. Autorize a leitura, processe, confira e aprove. Mantenha os dois catálogos do exemplo como anterior e atual. A ordem de importação não indica a data dos dados.
2. Abra a comparação e escolha **Analisar em equipe**. Se já houver uma rodada, encerre-a após conferir e escolha **Nova rodada**. Selecione a equipe `dupla` e a base `base`. Sem equipe publicada, a opção de base não aparece.
3. Confira se os três relatórios usam os mesmos identificadores e unidade, na ordem histórica **base → exemplo → revisão**. A criação com base exige ao menos a versão 0.6. A escolha da base é opcional nas equipes do kit comum. No laboratório, uma equipe com Hermes exige uma base aprovada, mesmo se Hermes for apenas a alternativa.
4. Clique em **Um passo**. Em **Consultas**, Integridade pediu a Variação que confira o SKU-006. A consulta fica pendente. Feche a mesa e use **Revisões → Abrir rodada** para verificar que o pedido continua lá.
5. Clique em **Processar**. A resposta indica queda de 8 para 2, calculada sobre a base histórica. O valor anterior permanece ausente. Com as regras Cobertura e Robusto, há cinco achados em vez dos quatro da rodada sem base. O total continua em duas tentativas se não houver falha.
6. Confira as respostas e **Outras mudanças** antes de aprovar. **Sem referência** significa que não havia número na base. **Sem alerta** significa que havia dois números e a regra não destacou a mudança. Uma resposta pode ser inadequada se a base estiver desatualizada. A exportação de achados de uma rodada com histórico acrescenta as colunas `base` e `valor_base` e as preenche nos alertas calculados com essa referência.

### Trabalhar em duas revisões no mesmo projeto

Enquanto uma equipe publicada aguarda um especialista, outra janela pode processar um par diferente de relatórios. Abra o WOLF 0.22.0 novamente no mesmo computador, com a mesma pasta local, organização e projeto. Em projeto protegido, entre com uma conta autorizada. Mantenha uma única pasta ativa, sem sincronização entre máquinas.

Em **Revisões → Abrir rodada**, use **Atualizar**. **Preparando** indica que o servidor ainda abre a sessão e a rodada mantém o saldo da etapa. **Em execução** indica que o especialista já tem uma reserva. Em ambos os casos, o par de relatórios está ocupado. Você pode consultar a rodada. Aguarde a liberação do par para avançar, cancelar ou resolver a reserva. Para salvar uma cópia do projeto, aguarde o fim de todos os turnos. Se a janela original cair, atualize a rodada e confira **Tentativas** antes de agir.

### Quando uma tentativa falha

O WOLF reserva uma tentativa antes de chamar o especialista. Uma reserva pode existir sem que a chamada tenha ocorrido. O limite de duas a quatro tentativas vale para a rodada inteira, com até duas por especialista. A central guarda saldo para o especialista seguinte. A coluna Tempo soma apenas durações conhecidas. Um traço indica ausência de medição.

- **Falha na abertura da sessão do Hermes** preserva saldo e pareceres anteriores. Atualize a rodada. Tente outra vez ou use a alternativa publicada. A escolha cabe à supervisão. No laboratório da 0.21, a sessão precisa aceitar o modelo sintético antes da reserva. A reserva fica gravada antes de enviar o pedido. Depois dela, uma perda de comunicação ou de prazo impede a troca automática.
- **Prazo excedido** antes de uma resposta nos executores internos pode permitir a troca automática para a alternativa cadastrada com a mesma regra, se houver saldo. Em **Um passo**, confira o resultado e avance novamente. Se já escolheu a alternativa, não há uma segunda troca.
- **Incerta** indica uma reserva sem recibo depois que o turno terminou ou foi interrompido. Isso pode ocorrer se a sessão expirar ou for revogada antes da entrega do parecer, ou se o WOLF esperar 10 segundos sem recuperar o acesso exclusivo ao projeto para gravá-lo. O supervisor deve conferir **Tentativas** e escolher **Resolver reserva** ou **Cancelar revisão**. Resolver conserva o custo. Se o orçamento permitir, o operador poderá processar de novo com a alternativa cadastrada ou com o mesmo modo quando não houver alternativa. Nenhum parecer já confirmado precisa ser repetido.
- **Bloqueada** exige conferir o motivo. Uma resposta omitida, um turno cancelado pelo executor ou um fluxo interrompido impedem a troca automática. O mesmo ocorre com uma resposta recusada, falta de alternativa após um prazo ou esgotamento do limite. Cancelar o turno do agente não encerra a rodada. O supervisor pode cancelá-la e o operador iniciar outra com orçamento próprio.

Os limites das equipes não alteram a espera ou o número de consultas permitidas à fonte original.

## Guardar uma cópia cifrada

No Windows com CNG, abra **Cópias → Salvar cifrada**, escolha uma pasta local e confirme uma senha exclusiva da cópia, com o mesmo comprimento exigido para contas. Guarde a senha separadamente. O arquivo `.wolf` não tem recuperação de senha. O limite é de 64 MiB para o conjunto de bancos, manifesto e nomes antes da cifra. Em projetos protegidos, só o gestor pode criar cópias e a cifra é obrigatória. Se o recurso estiver indisponível, o aplicativo recusa a cópia.

Para recuperar, abra a central em uma raiz separada, selecione os mesmos nomes de organização e projeto e use **Cópias → Restaurar cifrada**. Selecione o arquivo, forneça a senha da cópia e escolha outra pasta vazia. O projeto protegido pede novo login. Use as contas válidas no momento da cópia. Confira suspensões, trocas de senha, prazos e decisões posteriores antes de continuar. Use apenas uma raiz ativa por projeto.

## Formato de entrada

Use texto CSV UTF-8 com cabeçalho `item;valor` ou `item,valor`, até 1 MB e de 1 a 5.000 linhas de dados. Use identificadores únicos de até 64 caracteres, começando por letra sem acento ou número. Também são aceitos ponto, hífen e sublinhado depois do primeiro caractere. Preserve zeros à esquerda tratando a coluna de IDs como texto em planilhas.

Use números sem separador de milhar. Com ponto e vírgula entre as colunas, a casa decimal pode ser separada por vírgula. Deixe a célula vazia para ausência. Zero é uma observação válida. A importação recusa inteiros fora do intervalo de 64 bits com sinal e frações que perderiam dígitos na conversão de ida e volta para texto. Este formato não se destina a conciliação monetária com precisão contábil.

O perfil **qualidade** destaca ausências primeiro. O perfil **disponibilidade** destaca zeros. São sugestões locais. O aplicativo não grava em lojas ou sistemas de estoque.

## Retomar e supervisionar

- **Rodar fila** executa uma etapa autorizada por missão elegível em ordem de prioridade. Uma missão dependente aguarda aprovação da anterior. O código identifica uma entrada imutável. Para corrigir uma entrada, use outro código.
- **Processar** exibe o progresso no rodapé durante a coleta. **Pausar após este item** guarda o último resultado antes de interromper a coleta em andamento. Retome com o mesmo projeto e a mesma pasta. O fechamento da janela não mantém tarefas em segundo plano.
- A aprovação vale por até cinco minutos. Se expirar, clique em **Renovar**, confira a nova revisão e aprove. Uma missão nova tem prazo padrão de sete dias. Cancelamentos encerram o fluxo.
- **Cópias** permite salvar o projeto e restaurá-lo em outra pasta vazia. A cópia contém os dados do projeto. Guarde-a em local privado. Depois de restaurar, reabra a nova raiz com `--pasta` e o mesmo projeto. Uma restauração não substitui a pasta original.
- Um estado incompleto exige verificação. Se um banco for perdido ou danificado, preserve a pasta e restaure uma cópia íntegra em outro local.

## Processar várias missões

1. Na fila, clique em **Processar seleção**. Use **Ctrl** ou **Shift** para escolher de uma a cem missões disponíveis no projeto. A seleção começa vazia. Cada leitura precisa de autorização prévia. No projeto protegido, o operador processa e o supervisor decide.
2. Informe de 0 a 300 segundos de espera total. Com zero, o WOLF avança as etapas disponíveis e devolve o controle quando só restarem esperas. O trabalho em outras missões pode ocupar parte do intervalo de uma nova tentativa. A execução das etapas fica fora do limite de espera.
3. Clique em **Iniciar seleção**, confira o projeto, as missões e o limite e confirme. Mantenha a janela aberta. Na demonstração **Abrir lote**, selecione `batch-01` e `catalogo` e use 15 segundos. Deixe `pendente` sem autorização. Confira os dois relatórios antes de decidir sobre cada um.
4. **Parar** permite concluir o item em curso. Se necessário, volte à fila e use **Retomar** na missão pausada. Para continuar após fechar o programa, confira **Coleta**, resolva pendências e refaça a seleção. Uma mudança em outra janela pode exigir **Atualizar lista**. Os resultados já gravados são preservados.

## Retomar por recibo

No portátil, abra **Abrir recibos.cmd** e confira **Processar seleção**. As duas missões pedem conferência. Feche o painel para inspecionar cada uma.

1. Em **reserva → Coleta**, selecione **i05**. O conector já devolveu HTTP 429. O recibo ficou salvo antes da confirmação da cota. Clique em **Recuperar leitura** e confirme. A decisão preserva a tentativa e o prazo original. Feche o painel.
2. Em **arquivo → Coleta**, selecione **i00002**. Confirme **Recuperar leitura**. O WOLF recupera o valor zero da versão importada. O CSV original não precisa estar presente.
3. Feche o aplicativo. Volte pelo mesmo atalho e escolha **Processar seleção**. Selecione as duas missões com **Ctrl**, informe 15 segundos e confirme. Os dois relatórios ficam à espera de aprovação. Confira 11 leituras em **reserva** e dez em **arquivo**. No segundo, SKU-002 vale zero e SKU-006 tem dado ausente.

Os exemplos usam dados fictícios. O recibo registra um resumo da resposta validada no banco da missão. Ele só permite recuperação com a mesma entrada, tentativa e revisão. Uma simples observação na trilha é insuficiente.

## Recuperar uma leitura sem repetir a consulta

Use o atalho **Abrir recuperacao.cmd** na raiz da edição portátil. As três missões do projeto **leituras** usam uma fonte sintética. Em cada uma, a fonte respondeu e o controle de cota confirmou o desfecho, mas a gravação da tentativa na missão foi interrompida.

1. Selecione **zero** e abra **Coleta**. Há uma confirmação e duas leituras. Na lista de tentativas, selecione **i02** e clique em **Recuperar leitura**. Em um projeto protegido, somente o supervisor pode confirmar. É possível desistir sem alterar a missão.
2. Confirme e veja duas confirmações nas mesmas duas leituras. Feche o painel e use **Processar**. No projeto protegido, entre como operador para esse passo. Verifique no relatório o valor zero de **i02** e dez leituras ao todo. A aprovação continua separada.
3. Repita com **ausente** e a tentativa de **i06**. Verifique o resultado ausente. A recuperação não preenche o valor.
4. Em **limite**, recupere **i05**. O HTTP 429 conta como uma tentativa. O prazo de três segundos da fonte já passou nesse exemplo. Depois de processar, confira duas tentativas de **i05** e onze leituras no total.

Quando a resposta recuperada é um HTTP 429, o WOLF mantém o horário original para tentar de novo, mesmo se o aplicativo ficar fechado nesse intervalo. Na terceira resposta 429, o item fica com falha e o bloqueio da fonte alcança a consulta seguinte. A recuperação não repõe tentativas.

**Processar seleção e Rodada** deixam de fora missões com leitura recuperável. Abra **Coleta** para conferir. Nos casos em que a cota já foi confirmada ou em arquivos importados, **Processar** e **Um passo** ainda permitem continuar individualmente após um aviso. Aceitar pode consumir outra tentativa. O terminal individual pode repetir o item se receber o pedido vigente. Se outra pessoa já decidiu, atualize a coleta.

O botão exige uma tentativa interrompida e uma resposta validada pelo WOLF. A cota confirmada também permite recuperar exemplos sintéticos da versão anterior. Sem recibo ou confirmação da cota, não há recuperação direta. Consultas sem envio, tarefas canceladas ou vencidas e itens já confirmados ficam de fora. Nunca apague um arquivo SQLite ou seus auxiliares para liberar a missão.

## Conferir a coleta

Selecione uma missão na fila e abra **Coleta**. Confira o total de resultados gravados, as reservas consumidas e as leituras observadas pelo conector. O botão **Atualizar coleta** consulta o histórico local. Ele não executa a missão.

1. Filtre por **HTTP 429** para ver em quais tentativas a fonte pediu espera. **Novas tentativas** mostra quando houve outra reserva para o mesmo item.
2. Em **Sem leitura registrada**, confira as linhas sem observação do conector. **Só cota** indica que no momento do corte ainda faltava a reserva no executor. Ausência de observação não comprova que a chamada deixou de sair.
3. Em **Cota pendente**, confira a referência. Quando a leitura já tiver recibo, a supervisão deve usar **Recuperar leitura**. Se a resposta não foi validada, feche o painel e use **Reconciliar cota** quando a missão oferecer essa ação. A decisão conserva o consumo da tentativa e fixa a espera. Outras missões da mesma fonte podem ficar bloqueadas até o acerto.
4. Na coluna de resultado, **Conhecido** inclui zero e **Ausente** é uma consulta válida sem valor. **Falha** significa que o limite acabou sem confirmação de um dado. Um traço indica que nenhum resultado final foi atribuído àquela tentativa.

O painel usa referências internas. Em lotes CSV, a primeira linha após o cabeçalho é `i00001`. O relatório da missão continua sendo o local para conferir os valores.

## Simular agentes e falhas

**Novo exemplo** cria uma missão sintética. O exemplo alpha pode simular uma pausa temporária ou falha permanente da fonte. Quando a espera terminar, avance outra vez. Um 429 pode suspender outras missões sintéticas do mesmo projeto. Reservas incertas exigem a ação indicada no painel.

Para exercitar os papéis, escolha **delegado**, configure os perfis de cada agente, autorize e processe até a aprovação. Depois de aprovar, abra **Equipe simulada**. Transfira uma análise para a reserva, conclua as revisões e consolide. Os perfis direto e eventos simulam respostas. Os modelos sim-a e sim-b não acessam serviços de IA. A equipe de teste opera apenas em exemplos.

## Consultar o lote por MCP

Na edição portátil, abra **Consultar lote por MCP.cmd** na raiz do ZIP extraído. O exemplo usa somente a missão `batch-01` no projeto local / alpha da pasta lote. Na primeira consulta aparecem quatro resultados confirmados, incluindo o valor zero de i02. O item i05 continua indisponível. Após processar o lote em **Abrir lote.cmd**, consulte de novo para ver os dez resultados, incluindo o dado ausente de i06.

A demonstração usa o comando `ver` para obter a revisão atual e abre um segundo processo local pelo tempo da consulta. O comando `ver` atualiza o relógio local. As ferramentas MCP apenas consultam resultados registrados. Elas recusam missões de CSV, projetos protegidos, pedidos antigos, tarefas canceladas ou fora do prazo. Se o estado mudar enquanto você consulta, execute o atalho de novo. Feche a janela ao terminar.

No kit sem os exercícios, use um cliente MCP compatível com a revisão 2026-07-28 e transporte stdio. Execute `python -I -B -S WOLF.pyzw --pasta DADOS --projeto alpha ver batch-01` para encontrar o campo `pedido` de um exemplo existente. Inicie o processo com os mesmos argumentos, trocando `ver batch-01` por `mcp batch-01 --pedido RESUMO` e substituindo RESUMO pelo valor do campo. O canal autoriza até 128 mensagens, com limite de 16 KiB por linha. O acesso aos dados vence em cinco minutos ou antes se o prazo da missão expirar.

## Limites desta versão

O fluxo local foi testado com dados sintéticos. Use apenas os exemplos e senhas descartáveis. Não forneça segredos reais, dados pessoais ou bases empresariais. O SQLite ativo, cópias em pasta, arquivos temporários e CSV ficam em claro. Restrinja o acesso às pastas pelo sistema operacional. Quem controla os arquivos ou o processo pode contornar as regras da central. As contas locais não comprovam a identidade das pessoas. Não há provedor de IA real, processamento distribuído ou publicação na internet.
