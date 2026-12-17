# Decisão 006 · Separar execução, aprovação e recuperação de projeto

**Estado — proposta** · 12/12/2026 · WOLF 0.4.0 · Base `c7f533f` com alterações locais.

## O que muda para quem usa a central

Na [versão anterior](005-revisao-local.md), o mesmo acesso ao aplicativo permitia criar a missão, liberar a leitura e aprovar o próprio relatório. Conhecer o pedido da revisão era suficiente para executar uma ação disponível. A proposta é ativar contas locais por projeto e conferir a permissão a cada operação da [fila](../../packages/orchestration/fila.py), mantendo o pedido como controle de versão. A separação segue os princípios de menor privilégio e [verificação da autorização a cada solicitação](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

Um projeto aberto continua aceitando os comandos antigos. O gestor inicial ativa o controle em **Acessos**. A criação das tabelas de contas e auditoria, o primeiro gestor e a mudança do índice para a versão 2 usam a mesma transação. Não há retorno ao formato aberto pela aplicação. O [guia local](../guia-local.md) explica a sequência de uso.

| Papel | Responsabilidade na central protegida |
| --- | --- |
| Operador | Criar, importar, processar, pausar, retomar, transferir, operar a equipe simulada e iniciar ou executar revisões. |
| Supervisor | Autorizar leitura, reconciliar, renovar, cancelar, encerrar por prazo, revisar inclusões e aprovar. |
| Gestor | Criar e manter contas, consultar a trilha e produzir a cópia cifrada. |
| Auditor | Consultar o estado e a trilha de operações do projeto. |

Todos leem os relatórios do próprio projeto e podem trocar a própria senha. Operador e supervisor podem exportar relatórios e revisões aprovados. A proibição de exportar na aplicação não impede a transcrição de dados legíveis. Os nomes das contas são identificadores de teste. Quem conhece duas senhas ou administra as contas pode exercer as duas funções. O controle separa contas e não comprova que duas pessoas diferentes decidiram.

## Garantias e limites

- A [autenticação](../pesquisa/acesso.md) vincula a sessão ao processo, ao índice, ao projeto, à revisão e ao sal da conta. Cinco erros consecutivos impõem 60 segundos de espera, inclusive ao reabrir. O vencimento absoluto é de 15 minutos. A conferência ocorre ao iniciar cada operação sob a trava do projeto. Uma operação já autorizada pode concluir. A janela consulta a identidade a cada três segundos quando ociosa e limpa a exibição se a sessão perder a validade. O controle também se aplica ao [terminal](../uso-terminal.md).
- Foi reproduzida uma falha em que tentar entrar durante a confirmação de um item apagava o usuário da ação em curso. A troca de sessão agora respeita a trava da instância. O [teste de concorrência](../../tests/test_acesso.py) tenta entrar e sair durante a coleta e verifica a autoria e as ações exibidas.
- A transição de missão e o evento com a conta que a solicitou compartilham a transação da [missão](../../packages/missions/fluxo.py). O histórico da [revisão](../../packages/agents/analise.py) inclui a conta no evento que compõe o pedido. Eventos de versões anteriores conservam sua autoria original, inclusive se desconhecida. A [trilha do projeto](../pesquisa/operadores.md) mostra até 100 eventos recentes. Registra recusas, entradas, operações iniciadas e seus desfechos, sem senhas, valores de itens ou respostas brutas.
- O índice, os bancos de missão e os arquivos exportados não constituem uma única transação. Se o processo cair depois de confirmar uma etapa e antes de fechar o registro da operação, pode sobrar uma ação iniciada na trilha. Confira o histórico, o pedido atual e o destino existente antes de agir. A trilha local admite alteração por quem controla os arquivos. Não há garantia de execução única de uma ação externa.
- A [cópia cifrada](../pesquisa/cifra.md) usa Windows CNG, AES-256-GCM e senha independente. O [leitor](../../packages/security/cofre.py) autentica o conteúdo, limita o tamanho a 64 MiB em claro e aceita apenas nomes de bancos previstos, sem duplicação. A [validação de recuperação](../../packages/memory/copia.py) confere manifesto, escopo, estrutura dos bancos, missões, equipes e revisões em diretório temporário. A publicação exige destino vazio. A restauração não inclui sessões.
- Projetos protegidos exigem cifra para criar cópias pelo WOLF. Em sistemas sem CNG essa opção fica indisponível. Os bancos ativos, o material temporário, os arquivos restaurados e os CSV continuam em claro. A restauração pode reativar uma conta suspensa depois da cópia. Confira o estado das contas e decisões antes de continuar. Proteja as pastas no sistema operacional e preserve uma cópia anterior à ativação.

## Retomada verificada

Cada série de cortes usou dados sintéticos, contêiner sem rede, processo sem privilégios e o mesmo volume entre interrupção por SIGKILL e reabertura. Os testes conferiram a saída 137. As esperas usam relógio simulado. A [decisão 001](001-executor.md) e os seis critérios da Issue #1 continuam valendo.

| Série | Evidência |
| --- | --- |
| [Missão integrada](../../ensaios/cortes_missao.py) | Dez cortes com despacho direto e por eventos. Antes do recibo do revisor, a missão ficou incerta e exigiu reconciliação. Após o recibo, preservou a única chamada e consolidou uma vez. |
| [Central empacotada](../../ensaios/cortes_central.py) | Seis cortes. Antes do commit do quinto item, quatro confirmados e onze leituras ao terminar. Depois, cinco confirmados e dez leituras. Nenhum confirmado foi relido. |
| HTTP 429 na mesma série | Resposta transitória perdida antes da gravação, novas tentativas em 0 e 4 segundos. Na falha permanente, tentativas em 0, 4 e 7 segundos antes de persistir a resposta ou 0, 3 e 6 depois. Três tentativas, doze leituras no lote e coleta parcial. |
| [Revisão](../../ensaios/cortes_analise.py) em projeto aberto | Oito cortes, antes e depois de cada parecer, consolidação e aprovação. Quatro achados por rodada, nenhuma releitura de fonte ou CSV. |
| Mesmos oito cortes com `--protegida` | A reabertura recusou leitura sem login. Só os especialistas sem resultado confirmado voltaram a executar. Ao final havia quatro eventos do operador e uma aprovação do supervisor. Nenhum pedido antigo repetiu a decisão. |
| [Cópia cifrada](../../tests/test_cofre.py) | No Windows, a recuperação preservou a espera do HTTP 429, quatro resultados, cinco leituras e a cota. Uma nova sessão de operador terminou com dez itens em onze leituras. Um supervisor aprovou. Senha incorreta, alteração do arquivo e escopo divergente foram recusados. |
| [Migração 0.2.0](../../ensaios/migracao_local.py) | Abertura direta e restauração da cópia preservaram a primeira decisão e o pedido pendente. O segundo lote foi concluído e a comparação gerou quatro achados. |
| [Migração 0.3.1](../../ensaios/migracao_acessos.py) | Os 20 resultados e históricos originais foram preservados. A versão antiga recusou leitura e execução depois da ativação. A nova concluiu a rodada executando somente o especialista de variação. Nenhuma chamada à fonte ou ao importador. |

## Reprodução

Em cópia descartável do repositório, com Python 3.12 e Docker Linux com a [imagem fixada](../../ensaios/validar.py) já disponível, execute cada comando separadamente. Os roteiros descartam somente seus volumes de teste.

```powershell
python -I -B -S ensaios/validar.py --comparar
python -I -B -S ensaios/cortes_missao.py
python -I -B -S ensaios/cortes_central.py
python -I -B -S ensaios/cortes_analise.py
python -I -B -S ensaios/cortes_analise.py --protegida
```

Docker Linux, Python 3.12.12 e SQLite 3.46.1. Dos 180 testes descobertos, 170 passaram e dez exigiram Windows CNG. O comparativo repetiu três vezes cada combinação de modo e adaptador, com onze leituras por rodada. No adaptador direto, as medianas foram 28,52 ms na rotina determinística, 31,37 ms na revisão central e 32,67 ms na delegada. As duas últimas usaram uma chamada simulada cada. Essa medição da missão isolada não inclui login nem representa latência de provedores reais.

Em ambiente temporário Windows com Python 3.12.10, SQLite 3.49.1 e Tk, use os comandos seguintes. Para migração, forneça os aplicativos antigos conferidos pelos respectivos scripts.

```powershell
python -E -s -B -S -m unittest
python -E -s -B -S -m unittest -v tests.test_acesso tests.test_operadores tests.test_governanca tests.test_cifra tests.test_cofre
python -I -B -S ensaios/verificar_acessos.py
python -I -B -S ensaios/verificar_janela.py
python -I -B -S ensaios/verificar_kit.py WOLF-0.4.0.zip
python -I -B -S ensaios/migracao_local.py WOLF-0.2.0.pyzw
python -I -B -S ensaios/migracao_acessos.py WOLF-0.3.1.pyzw
```

No Windows, a primeira execução completa em ambiente restrito omitiu um teste por falta de permissão para criar um vínculo físico. A execução final em cópia temporária com essa permissão passou nos **180 testes em 172,549 segundos**, sem omissões. O recorte de 35 testes de acesso, autorização, cifra e recuperação também passou separadamente, inclusive os dez específicos da plataforma.

Os dois roteiros gráficos carregaram a distribuição abaixo em pastas descartáveis. A [janela de acessos](../../ensaios/verificar_acessos.py) exigiu novo login após a recuperação e limpou a sessão vencida. A [central](../../ensaios/verificar_janela.py) importou, comparou, reviu, exportou, restaurou e reabriu a fila. Os testes acionaram controles reais, com seleção de arquivos e confirmações simuladas.

A [prova do terminal](../../tests/test_governanca.py) simulou o pedido de senha. O [teste do ZIP](../../ensaios/verificar_kit.py) conferiu o arquivo contra uma segunda compilação local, importou o catálogo e recusou a autoaprovação do operador. O gestor criou a cópia cifrada com uma entrega pendente. Após a restauração, o terminal recusou a listagem anônima. O supervisor aprovou o pedido anterior e o operador exportou os dez registros. A prova não encontrou as senhas efêmeras nas saídas do terminal.

O [empacotador](../../scripts/empacotar.py) gerou dois ZIPs idênticos. A distribuição contém o guia, os dois catálogos, o aplicativo, o iniciador do Windows e uma lista de resumos. Ela exige Python e Tk instalados e não tem assinatura de editor.

| Artefato | SHA-256 |
| --- | --- |
| WOLF-0.4.0.zip | `5056b57722216066c6b79c6beabdc8b85f8f5e24c2fde3299b0eae4333344205` |
| WOLF.pyzw | `80e776340820428f490eb4714ae3bd4ef541d01a21e98ba8385c22664c372ea3` |

## Decisões em aberto

A validação empresarial ainda requer isolamento do ambiente de execução, gestão de identidade e segredos, política de retenção, recuperação em máquina distinta e avaliação de cada provedor com limites e condições de uso. O ensaio não usou dados da Nova Estrela, credenciais reais ou integrações externas. Não se executou OpenBot nem se repetiram as medições históricas do Hermes. A comparação disponível permite escolher o executor desta tarefa. Uma conclusão sobre a plataforma inteira exigiria outras cargas de trabalho e critérios de qualidade.
