# Recuperar um projeto WOLF local

Uma cópia guarda uma organização e um projeto. Ela preserva a fila, as entradas sintéticas, as aprovações, os resultados, as reservas, os prazos, os recibos dos provedores simulados, as equipes e os treinos já criados. Os CSV originais, as exportações, as travas e os outros projetos ficam de fora. Os valores e IDs importados continuam no banco do projeto.

**Guarde a cópia em uma pasta local de acesso restrito.** Use somente cópias próprias de procedência conhecida. A pasta de trabalho, os CSV e as pastas temporárias usam dados em claro. A remoção de temporários não garante apagamento seguro. Se houver interrupção, verifique se ficou alguma área temporária de recuperação.

## Atualizar da 0.21 para a 0.22

Espere o fim dos turnos, salve uma cópia e feche a versão anterior. Restaure em pasta vazia com a mesma organização e projeto. A atualização mantém o formato dos bancos e os recibos existentes. A [trilha por comando](guia-local.md#conferir-um-comando-interrompido) vale para novas operações em projetos protegidos. Uma operação antiga sem desfecho continua exigindo a consulta da rodada.

Depois de uma queda em **Processar**, compare o número do comando nos registros de reserva, parecer e consolidação. Confira também a rodada atual, pois uma segunda pessoa pode já ter retomado o trabalho com outro número. Com dois pareceres salvos e consolidação pendente, selecione **Processar** para concluir somente a consolidação. Com uma reserva incerta, confira a tentativa com a supervisão antes de agir.

## Atualizar da 0.20 para a 0.21

Feche os turnos e salve uma cópia antes de atualizar. Restaure em pasta vazia com a mesma organização e o mesmo projeto. O índice e os recibos preservam o formato. Uma reserva antiga continua consumida, mesmo se houver suspeita de que o servidor falhou durante o início. A nova regra de [preparação do Hermes](guia-laboratorio.md#continuar-uma-rodada-sem-o-canal-do-hermes) vale para os próximos turnos no laboratório atualizado. Equipes já publicadas mantêm as próprias alternativas.

Se a operação cair, confira **Revisões → Abrir rodada → Tentativas**. Com o parecer confirmado, prossiga para a etapa restante. A auditoria geral pode mostrar somente o início da operação se o controlador encerrou logo depois de confirmar o parecer. Uma tentativa **Incerta** exige conferência da supervisão. A ausência de uma nova reserva mantém o saldo da etapa. Consulte os [testes de interrupção](pesquisa/disputa-preparo.md).

## Atualizar da 0.19 para a 0.20

Crie uma cópia separada com o aplicativo anterior e restaure na versão nova em uma pasta vazia. Confira a organização e o projeto. A 0.20 mantém o formato do índice. Ela consegue aproveitar a cota já confirmada nos exemplos antigos. Só novas leituras na central geram o [recibo da resposta validada](guia-local.md#retomar-por-recibo). Uma observação isolada em uma importação antiga continua sem recuperação direta. Conclua com a versão atual a recuperação de qualquer missão interrompida.

**Antes de repetir uma consulta**, selecione a missão e abra **Coleta**. Se a última tentativa oferecer **Recuperar leitura**, confira o item e o desfecho. Quando a cota estiver pendente, essa ação confirma também a reserva. Na ausência de recibo, use **Reconciliar cota** somente se a fila oferecer essa opção. Em arquivo importado, a missão usa a versão que já está no banco. Não substitua o arquivo esperando mudar os dados da missão.

## Atualizar da 0.18 para a 0.19

Feche todas as instâncias e guarde uma cópia antes de atualizar. Restaure em outra pasta vazia, na mesma organização e no mesmo projeto. A recuperação de leitura usa os registros existentes e dispensa conversão de formato. Se o processo caiu antes da cópia e a 0.18 recusar arquivos auxiliares, preserve a pasta inteira. Com as instâncias fechadas, use a 0.19 para criar a cópia. O SQLite verifica os bancos associados. Não apague, renomeie ou separe arquivos `-journal` do banco original. Se a cópia continuar bloqueada, preserve o conjunto para diagnóstico.

Depois de restaurar, abra **Coleta** antes de processar. Verifique a última tentativa. Se houver uma [leitura recuperável](guia-local.md#recuperar-uma-leitura-sem-repetir-a-consulta), confira item, resposta e tentativa antes de confirmar. Reabra o painel após uma queda durante a recuperação. Uma confirmação já gravada não deve levar a outra consulta. Uma cota pendente requer reconciliação. O [ensaio com cópias](pesquisa/avaliacao-recuperacao.md) cobre os limites dessa opção.

## Atualizar da 0.16 ou 0.17 para a 0.18

Feche as janelas e salve uma cópia com a versão anterior. Restaure-a em pasta vazia na mesma organização e no mesmo projeto. Consultar a revisão não muda o formato. Confira o saldo, as perguntas e os recibos antes de [escolher outro provedor](guia-local.md#continuar-a-revisão-com-outro-provedor). A primeira escolha confirmada exige a versão 0.18 ou posterior para o projeto inteiro. Os formatos são 29 e 30 sem treino e 31 e 32 com treino, respectivamente para projeto aberto e protegido. Para voltar à versão antiga, restaure a cópia de antes da troca em outra pasta. Alterações posteriores ficam de fora.

Se a janela fechar durante a confirmação, consulte de novo a rodada e a trilha. Uma ação iniciada sem conclusão pode ter sido interrompida antes da gravação. Confira se a troca aparece no histórico. Se aparecer, o operador pode seguir com a etapa pendente. Se não aparecer, o supervisor deve rever o pedido atual, o provedor e a alternativa antes de confirmar. Uma reserva sem recibo exige resolver a incerteza antes de continuar. Não reenvie o pedido antigo. Os [seis cortes](pesquisa/cortes-rotas.md) detalham os estados observados.

## Atualizar da 0.15.0 para a 0.16.0

Guarde uma cópia antes de trocar de versão. Encerre os turnos e feche todas as janelas antigas. Restaure em uma pasta local nova com os mesmos identificadores de organização e projeto. O formato do índice e a identificação 0.13.0 dos especialistas permanecem os mesmos.

**Queda durante uma inclusão em lote.** Reabra **Revisões → Cobertura** na rodada escolhida e confira **Manuais nesta rodada** e o histórico. Na [prova de recuperação](pesquisa/cortes-cobertura.md), o mesmo volume preservou zero ou cem inclusões da seleção, conforme o instante da queda. Uma conclusão de auditoria cobre o lote confirmado. As inclusões ficam sem marca até a conferência humana. Se os itens já estiverem na rodada, não os reenvie. Se nenhum tiver entrado, confira a validade e o pedido atual antes de selecionar de novo. Se houver apenas parte dos itens esperados, pare e confira o histórico de alterações e a cópia. A prova não cobre dano físico ao volume.

## Atualizar da 0.14.0 para a 0.15.0

Espere o fim de todos os turnos, salve uma cópia, feche as janelas anteriores e restaure na 0.15.0 em uma pasta nova. A nova consulta de rodadas usa o formato existente. O executor dos pareceres continua identificado como 0.13.0. Para preservar a correção da auditoria, tome as próximas decisões com a versão 0.15.0.

**Interrupção ao incluir, marcar ou aprovar.** Na 0.14.0, pode haver apenas uma linha de início na auditoria geral, mesmo quando a rodada já recebeu a decisão. A atualização preserva os registros existentes. Não deduza que a operação falhou por faltar a conclusão na auditoria. Reabra a mesma pasta, confira o par de relatórios, a rodada e o histórico. Se a decisão ainda faltar, confirme que o acesso e o prazo permitem agir e use o pedido vigente. Um pedido antigo será recusado após a gravação.

Na [prova de cortes](pesquisa/cortes-rodadas.md), a versão 0.15 gravou a conclusão da auditoria e a decisão de supervisão sobre a revisão na mesma transação. O registro inicial continua separado. Após a queda, confira a situação da rodada antes de retomar. A correção não altera os bancos separados da missão e da cota.

## Atualizar da 0.13.0 para a 0.14.0

Espere o fim das etapas e dos turnos, salve a cópia, feche a versão antiga e restaure em uma pasta nova. Confira os pedidos, as tentativas de coleta e os recibos da equipe. A aplicação 0.14 mantém o executor de especialistas 0.13.0 e o formato de armazenamento da 0.13. O [ensaio de compatibilidade](pesquisa/compatibilidade-lote.md) identifica o caminho verificado.

Depois de uma queda em **Processar seleção**, reabra a mesma pasta, organização e projeto. Confira **Coleta** em cada missão. Se houver reserva incerta, aguarde a intervenção de supervisão indicada pela fila. Se houver uma pausa, use **Retomar**. Em seguida selecione de novo apenas as missões disponíveis. A escolha e o limite de espera valem por execução. Os [prazos e tentativas](pesquisa/cortes-lote.md) pertencem às missões e sobrevivem ao encerramento.

## Atualizar da 0.12.0 para a 0.13.0

Aguarde o fim dos turnos, faça uma cópia com a versão antiga e feche todas as janelas dessa versão. Restaure com a 0.13.0 em uma raiz local vazia. Confira a organização, o projeto, as rodadas pendentes, os recibos e o saldo. Abrir o projeto, ler o histórico e conferir um recibo preservam o formato do índice. A tabela indica o formato mínimo após cada operação.

| Operação na 0.13.0 | Projeto aberto | Projeto protegido |
| --- | --- | --- |
| [Primeira reserva de equipe](../ensaios/migracao_execucao.py) sem treino, inclusive ao retomar uma rodada antiga | 25 | 26 |
| Primeira reserva de equipe com treino ou primeiro treino após uma reserva na 0.13 | 27 | 28 |
| [Criar treino](pesquisa/painel-treino.md) com equipe publicada antes de qualquer reserva na 0.13 | 21 | 22 |
| Criar treino antes de publicar qualquer equipe | 23 | 24 |
| [Publicar uma equipe com Hermes](../packages/agents/times.py), inclusive como alternativa, no laboratório | 15 | 16 |
| [Primeira marca humana em rodada antiga](../ensaios/migracao_conferencia.py), com catálogo de equipes e sem nova reserva | 11 | 12 |
| Primeira marca humana sem catálogo de equipes | 13 | 14 |

Os formatos 25 a 28 exigem WOLF 0.13 ou posterior. Os formatos de 19 a 24 exigem WOLF 0.12 ou posterior. A publicação da primeira equipe muda o formato de 23 para 21 ou de 24 para 22, mantendo o treino. **Os formatos 17 e 18 exigem o WOLF 0.11.0 ou posterior.** Os formatos 15 e 16 exigem ao menos a 0.10.0. A marcação humana sozinha exige no mínimo a 0.9.0. Para voltar a uma versão antiga, restaure a cópia anterior em outra pasta. Confira as decisões e tentativas posteriores à cópia antes de prosseguir. Mantenha uma única raiz ativa.

**Reconciliação de cota interrompida.** Abra **Coleta** e procure **Cota pendente**. O primeiro registro de uma reconciliação fixa o prazo no banco da missão. A vaga só é liberada quando o banco da cota também recebe a decisão. Se o controle **Reconciliar cota** continuar disponível, a supervisão deve repetir a ação. A versão 0.13 mantém o primeiro prazo, inclusive se ele já passou. Não abra a mesma fila em um cliente antigo durante essa operação. Veja a [prova entre bancos](pesquisa/cortes-cota.md).

**Treino interrompido.** Consulte **Equipes** ou execute `treinos` na mesma pasta. Se não houver confirmação, repita **Criar treino** para a mesma rodada aprovada. O registro é único por par e rodada. A restauração valida os vínculos e refaz a agregação das prioridades humanas para conferir o treino salvo. Ela dispensa os CSV originais e o canal de IA.

## Recuperar uma rodada de equipe

1. Na mesma pasta local, abra **Revisões → Abrir rodada** com a 0.13.0. Use **Atualizar** e consulte **Tentativas**. Enquanto aparecer **Em execução**, o [turno](../packages/orchestration/turnos.py) mantém aquele par de relatórios ocupado. Outra janela pode trabalhar em outro par do projeto. O WOLF recusa o cancelamento e a resolução do par ocupado e impede a cópia de todo o projeto até a liberação de todos os pares.
2. Se houver uma queda durante a [gravação da reserva](../packages/agents/analise.py), confira o saldo. O índice e a reserva são gravados na mesma transação. Antes do commit, ambos conservam o estado anterior. Depois dele, a tentativa já consome saldo. Um parecer confirmado permanece registrado.
3. Se a rodada indicar **Incerta**, o turno já liberou o par sem registrar um recibo. Isso também pode ocorrer se a sessão expirar ou for revogada antes da entrega, ou se o WOLF não recuperar a trava do projeto em 10 segundos para registrar o resultado. O supervisor confere a tentativa e escolhe **Resolver reserva** ou **Cancelar revisão**. Resolver mantém o gasto. Confira o saldo e o estado da rodada antes de retomar.

As travas ficam fora da cópia. A existência de um arquivo de controle na pasta original, por si só, não indica um turno ativo. Preserve esses arquivos. Uma reserva incerta continua pendente após restaurar o projeto.

**Laboratório Hermes.** O atalho **Abrir laboratorio.cmd** abre uma sessão temporária em projeto separado, com dados sintéticos e inferência simulada. O ensaio não altera a pasta do kit comum. Uma cópia preserva as referências aos executores e os recibos, sem transportar o canal Hermes. O terminal comum permite consultar o histórico e não ativa o servidor. Consulte o [guia do laboratório](guia-laboratorio.md) para conferir os requisitos.

## Projetos de versões anteriores

**Atualização para a 0.10.0.** Uma reserva de equipe feita naquela versão ou uma publicação com Hermes já elevava o formato para 15 ou 16. Ao consultar esses projetos na 0.13.0, confira os recibos antigos antes de reservar outra tentativa.

**Atualização para a 0.9.0.** Nessa versão, a primeira reserva de equipe ou a primeira marcação humana impedia a abertura com versões anteriores. Se houver uma queda, consulte as pendências em **Conferência** antes de tentar novamente. Um lote inteiro pode ter sido gravado mesmo quando a janela não recebeu confirmação. Uma conta protegida precisa entrar de novo. A [decisão 012](decisoes/012-conferencia.md) documenta os cortes e os testes das cópias.

**Atualização para a 0.8.0.** Guarde uma cópia antes de publicar com triagem ou reservar uma nova tentativa de equipe. O primeiro desses eventos torna o índice incompatível com versões anteriores. A leitura de uma rodada iniciada na 0.7 preserva os códigos originais. Uma etapa posterior na 0.8 conserva os perfis da rodada, mesmo se uma equipe mais recente já estiver disponível. Não atribuímos prioridades a achados históricos sem classificação. Veja a [decisão 011](decisoes/011-triagem.md).

**Atualização para a 0.7.0.** Faça a cópia antes de processar uma equipe, mesmo ao retomar uma rodada antiga. A primeira reserva identificada atualiza o índice. Para voltar à versão anterior, restaure a cópia anterior em outra pasta. Ela refletirá o instante da cópia. Confira a [prova de migração](pesquisa/migracao-execucao.md) e, depois de restaurar, use [o terminal](uso-terminal.md#publicar-uma-equipe-de-revisão) para conferir uma reserva ou um recibo sem chamar o especialista.

## Arquivo cifrado da versão 0.4

Em Windows com CNG, **Cópias → Salvar cifrada** cria um arquivo `.wolf` com [cifra autenticada](pesquisa/cifra.md). A senha da cópia é independente das senhas das contas. Use uma senha exclusiva de teste, de pelo menos 15 caracteres e até 256 bytes em UTF-8. Guarde-a em separado. Não há como redefini-la. O conjunto em claro, com manifesto e nomes, pode ocupar até 64 MiB. Se a cifra falhar, não se publica uma cópia aberta.

Nos projetos [com controle de acesso](pesquisa/acesso.md), somente o gestor pode criar cópias e a cifra é obrigatória. A ativação preserva as cópias já existentes em seu formato original. Para recuperar o arquivo, abra a central com a mesma organização e projeto em uma raiz separada, use **Cópias → Restaurar cifrada** e escolha um destino vazio. O aplicativo exige nova entrada em projeto protegido. Confira as contas restauradas, as suspensões e as decisões posteriores ao momento da cópia. Restaure também as restrições de pasta do sistema operacional.

A partir da 0.5, ambos os formatos de cópia preservam todas as [versões das equipes](pesquisa/times.md) e as tentativas das revisões. Ao recuperar, confira **Equipes** e **Revisões → Consumo**. Uma rodada iniciada mantém a versão que selecionou e o saldo já comprometido. Uma tentativa incerta precisa de decisão da supervisão antes de outra execução. A primeira publicação de equipe atualiza o índice, inclusive em projeto aberto. Mantenha a cópia anterior à atualização separada.

Na 0.6, a primeira rodada com [consultas históricas](pesquisa/painel-consultas.md) atualiza o índice no mesmo commit que registra o pedido. Guarde uma cópia prévia caso ainda precise abrir o projeto na 0.5. A migração não modifica cópias guardadas em outras pastas. Ao restaurar, confira o código da base, a equipe, a versão e a aba **Consultas**. Um pedido pendente com a rodada pronta aguarda Variação. Se a rodada estiver incerta, confira primeiro as tentativas com o supervisor. A restauração não repõe saldo nem relê os arquivos CSV.

```powershell
python -I -B -S wolf.py --pasta estado --usuario gestor copiar-cifrada copia.wolf
python -I -B -S wolf.py --pasta recuperada restaurar-cifrada copia.wolf
python -I -B -S wolf.py --pasta recuperada --usuario gestor operadores
```

## Cópia em pasta para projetos sem controle de acesso

Essa opção conserva texto e bancos SQLite sem criptografia. Os resumos SHA-256 ajudam a detectar alterações e falhas de transferência. Quem puder substituir os arquivos e o manifesto poderá recalcular os resumos.

A versão 0.3 também conserva as [rodadas de revisão](pesquisa/mesa.md), com seus perfis, pareceres e decisões. Confira a lista em **Revisões** depois de restaurar. Para atualizar da 0.2, preserve uma cópia original da versão anterior e restaure com a 0.3 em uma raiz vazia. A 0.2 não conhece o formato das análises e pode recusar cópias que as incluam. Evite voltar a gravar na mesma raiz com a versão anterior.

Na janela do WOLF, abra as opções de cópia, escolha **Salvar cópia** e selecione uma pasta local. Para recuperar, selecione a mesma organização e projeto, escolha **Restaurar em pasta vazia**, indique a pasta que contém `manifesto.json` e `dados`, e depois um destino vazio.

Também é possível realizar o procedimento pelo [terminal](uso-terminal.md). O exemplo abaixo parte da pasta de dados `estado` e do projeto `alpha` da organização `local`. Ajuste os três nomes para corresponder ao projeto existente. Consulte a fila de origem antes de copiar, pois abrir uma pasta diferente pode criar uma fila vazia.

```powershell
python -I -B -S wolf.py --pasta estado --organizacao local --projeto alpha listar
python -I -B -S wolf.py --pasta estado --organizacao local --projeto alpha copiar copia-alpha
python -I -B -S wolf.py --pasta recuperada --organizacao local --projeto alpha restaurar copia-alpha
python -I -B -S wolf.py --pasta recuperada --organizacao local --projeto alpha listar
```

1. O destino da cópia deve ser novo e externo à pasta do projeto. Os diretórios pais devem existir. Copie a pasta inteira, sem renomear os arquivos internos. O manifesto conserva o escopo e um SHA-256 por banco.
2. Use uma raiz de recuperação nova ou vazia. A restauração confere os bancos em uma área temporária antes de disponibilizar o projeto. Arquivos extras, links, divergência de escopo, nomes inválidos ou conteúdo alterado impedem a recuperação.
3. Confira as contagens de missões, equipes e bancos. Compare também os itens confirmados, o responsável e o próximo instante de execução com o estado observado ao salvar. Se a validação falhar, mantenha a origem intacta e procure outra cópia íntegra.
4. Escolha uma única raiz para continuar o processamento. A fila restaurada reflete o momento da cópia. Ações posteriores não aparecem ali. Verifique eventuais decisões tomadas desde então antes de avançar. Prazos absolutos continuam valendo. Uma reserva incerta continua exigindo reconciliação.

## Como foi verificado

O [módulo de cópia](../packages/memory/copia.py) mantém a trava do projeto durante a captura com a API de backup do SQLite. Constrói o inventário pelo índice da fila e pelos identificadores das missões. Confere tabelas, relacionamentos e `PRAGMA quick_check`. Reabre os dados em uma pasta temporária com as verificações de identidade da [fila](../packages/orchestration/fila.py). Na restauração, os caminhos vêm da estrutura local reconhecida. O manifesto serve apenas para comparação. O procedimento não limpa nem sobrescreve o projeto de origem.

Em 12/12/2026, os oito [testes](../tests/test_copia.py) passaram em uma cópia temporária no Windows com Python 3.12.10, SQLite 3.49.1 e ambiente reduzido sem credenciais.

```powershell
python -E -s -B -S -m unittest -v tests.test_copia
```

| Cenário | Resultado observado |
| --- | --- |
| Duas missões, uma equipe e seis bancos | A transferência da etapa para o agente de reserva permaneceu válida. A outra missão retomou após o 429, com 11 leituras e dez registros. O gasto total do projeto ficou em 21 unidades. |
| Interrupção após a resposta do revisor | A recuperação encontrou o recibo, confirmou uma única chamada e manteve as dez leituras da coleta. |
| CSV sintético movido após a importação | O projeto restaurado preservou a diferença entre o valor zero e a ausência de dado. |
| Trava ocupada, pasta já usada, arquivo estranho ou vínculo físico | Operações recusadas. O ensaio de vínculo físico foi executado em ambiente que permite criá-lo. Em ambientes que o negam, esse subcaso aparece como ignorado. |
| Escopo incorreto, caminho inválido, SHA-256 divergente, tabela adicional ou banco de outra missão | A restauração foi recusada. A tabela adicional e a troca de banco foram testadas inclusive com resumos recalculados. |

O procedimento pressupõe que todos os escritores respeitam a trava local do WOLF. A prova não cobre cópias de origem desconhecida, alterações concorrentes por programas externos, armazenamento de rede, perda simultânea das duas pastas ou sincronização entre máquinas.
