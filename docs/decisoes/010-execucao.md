# Decisão 010 · Reservas, executores e recibos por tentativa

**Estado — proposta** · 12/12/2026 · WOLF 0.7.0 sobre `c7f533f` com alterações locais.

## Decisão de arquitetura

Manter o [executor mínimo A](001-executor.md) na coleta e o controle da revisão no WOLF. Identificar o executor antes do despacho de cada especialista de uma equipe publicada. O responsável pela coordenação reserva orçamento, entrega apenas os campos permitidos e valida o resultado. O transporte leva a mensagem. A escolha de modelo de IA, quando houver, precisa de confirmação independente do transporte.

A [prova anterior](009-hermes-acp.md) deixou duas perguntas sem resposta dentro do projeto. Quem executou cada turno registrado como `acp`? Uma resposta rejeitada significava omissão, cancelamento ou perda da conexão? Essas diferenças influenciam a decisão de repetir trabalho e interpretar a medição de consumo.

- A [publicação de equipe](007-equipes.md) continua fixando os modos, as regras, as alternativas, os prazos e o teto. O campo histórico `modelo` representa uma regra como Cobertura ou Robusto.
- O [coordenador](../../packages/agents/analise.py) grava o executor escolhido, sua revisão e `modelo_ia` na reserva. Os executores do kit são `wolf-local`, `wolf-processo` e `wolf-acp`. Aplicam regras determinísticas com modelo de IA nulo. A opção ACP simulado roda um processo local do WOLF.
- Apenas o [operador do laboratório](../../ensaios/hermes_acp/operador.py) associa `acp` ao servidor direto do Hermes e ao modelo simulado `custom:synthetic`. A [lista de identidades aceitas](../../packages/core/execucao.py) permite conferir o histórico. Nenhum dado vindo do SQLite ou de um agente seleciona um binário, habilita uma integração ou concede acesso.
- As tentativas anteriores preservam o conteúdo original. A ausência de identidade fica visível no [painel](../pesquisa/painel-execucao.md). O [consumo](../../packages/agents/roteamento.py) separa identidade, etapa, regra, modo e versão da equipe. Uma duração ausente continua desconhecida. O custo observado é expresso em reservas e tempo, sem estimativa de cobrança comercial.

## O que uma conferência prova

A reserva e o recibo têm códigos SHA-256 distintos. O primeiro elo inclui organização, projeto e os metadados da revisão, que vinculam o par, a rodada, a equipe e a base histórica quando usada. O cálculo inclui os eventos anteriores à atualização. A partir da primeira reserva identificada, cada evento inclui o resumo do elo anterior no cálculo. O identificador da reserva permanece mesmo se o processo for encerrado antes de enviar o pedido.

O comando [`conferir-tentativa`](../uso-terminal.md#publicar-uma-equipe-de-revisão) exige acesso ao projeto, o par na ordem correta, a rodada e os 64 caracteres do código. A [consulta](../../packages/orchestration/fila.py) verifica a sequência de rodadas do par e devolve o executor, a regra, o desfecho e a presença do recibo. O mesmo histórico é validado na listagem, na exportação e antes de outro despacho. Os [testes de consistência](../../tests/test_execucao.py) incluem a falta de uma rodada anterior, um evento futuro, a troca de recibos e a edição com recálculo somente do resumo externo. O custo dessa validação cresce com o histórico do par. Não houve teste de escala com filas empresariais.

**Limite de confiança.** A identificação é a declaração do coordenador local. A reserva comprova a decisão de tentar, sem garantir que o agente iniciou. Um recibo de falha confirma o desfecho registrado. Esses códigos são verificações de consistência, sem assinatura digital, atestado remoto ou prova de execução única. Quem controla o armazenamento pode recalcular a cadeia, remover todo um histórico ou repor uma cópia antiga.

## Custo do histórico

O [ensaio de leitura](../../ensaios/medir_historico.py) abriu os aplicativos 0.6.0 e 0.7.0 em pastas temporárias distintas no Windows. Cada um importou os mesmos três CSV de dez itens e aprovou 30 revisões do mesmo par com base, Cobertura e Robusto em execução local. Cada revisão conservou os cinco achados e uma tentativa de saldo. A leitura da primeira rodada e a conferência do primeiro recibo foram medidas após um aquecimento, com cinco repetições por operação. O ensaio proíbe novos despachos e releituras da fonte durante a medição.

| Rodadas | JSON 0.6 em bytes | JSON 0.7 em bytes | Abrir rodada 1 na 0.6 em ms | Abrir rodada 1 na 0.7 em ms | Conferir recibo na 0.7 em ms |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1260 | 1885 | 151,85 | 168,94 | 143,63 |
| 10 | 12594 | 18851 | 148,62 | 138,61 | 116,22 |
| 30 | 37795 | 56572 | 138,74 | 144,27 | 167,83 |

Os tempos são medianas de relógio de parede com a máquina compartilhada. A 0.6 carregava só a rodada indicada. A 0.7 valida a sequência do par. Os tempos variaram entre consultas e a amostra não estabelece ganho de velocidade. A soma dos bytes de `analises.dados` aumentou 18.777 bytes em 30 rodadas, cerca de 49,7%. A medição exclui o restante do SQLite, índices e cópias. Durações gravadas podem alterar alguns bytes entre execuções. A conferência por código surgiu na 0.7. Para repetir, execute `python -I -B -S ensaios/medir_historico.py WOLF-0.6.0.pyzw` com o [aplicativo anterior verificado](../pesquisa/migracao-execucao.md#versões-verificadas).

## Como tratar uma interrupção

| Observação | Registro | Próxima ação |
| --- | --- | --- |
| Prazo esgotado aguardando resposta | `tempo` com recibo | Usar a alternativa publicada somente se o teto permitir e houver saldo para a etapa seguinte. |
| Confirmação de cancelamento e encerramento limpo do turno | `turno_cancelado` | Bloquear e apresentar ao supervisor. |
| Perda do canal ou encerramento anormal após resposta | `interrompida` | Bloquear. Um travamento ao fechar após sinal de cancelamento não libera a alternativa. |
| Resposta vinculada com parte esperada ausente | `omitida` | Bloquear sem aceitar parecer parcial. |
| Outra resposta recusada | `rejeitada` | Bloquear. Não persistir o texto bruto do erro. |
| Queda do WOLF após a reserva e antes do commit do recibo | Rodada `incerta`, tentativa `reservada` | Conferir a reserva. O supervisor resolve ou cancela. A tentativa continua debitada e sem recibo. |
| Recibo confirmado antes da queda | `confirmada` | Retomar a próxima etapa sem reenviar a anterior. |

Nos quatro bloqueios por falha conhecida, o supervisor pode cancelar a rodada. A ação de resolver fica reservada à incerteza. O [vigia do processo](../../packages/providers/processo.py) e o [cliente ACP](../../packages/providers/acp.py) distinguem o prazo sem resposta de um erro já observado. Os ensaios de [processo](../../tests/test_processo.py) e [ACP](../../tests/test_acp.py) cobrem essa distinção.

## Regressão da Issue #1

A [fixture original](../../fixtures/estudo-001.json) manteve o SHA-256 `ef96400361338d08e84801d7c2b63c34f5a11a37e99acca7bab8f936f9677aba`. Reexecutamos o [comparador](../../ensaios/hermes_001/comparar.py) no modo A, Python 3.14.10 e SQLite 3.46.1, sem chamadas de modelo. A série de Kanban BR permanece a da [decisão 001](001-executor.md). O ensaio ACP usa os relatórios de revisão e mede outra tarefa.

| Cenário | Resultado de A |
| --- | --- |
| Retomada | Três rodadas de 11 leituras, cada uma com dez resultados únicos, nove conhecidos, dois zeros e um ausente. Nenhuma releitura do prefixo confirmado. |
| Reenvio | Zero novas leituras. |
| Isolamento | Mesmo ID com valores 4 e 81 nos dois projetos, acesso cruzado negado. |
| Permissões | Quatro recusas pelo próprio conector. Nenhuma gravação aceita. |
| Falha persistente | 12 leituras, três tentativas no quinto item, uma falha e uma ausência. Lote parcial. |
| Commit interrompido | Antes do commit, retomada em i05 com 11 leituras totais. Depois, retomada em i06 com dez. Sem duplicação de confirmados. |

Com perda do primeiro 429 antes do SQLite, os instantes lógicos das tentativas de i05 foram 0, 4 e 7. Com perda do último, foram 0, 3 e 6. Em ambos os casos houve 12 leituras e nenhuma quarta tentativa. A espera de três segundos é conhecida no contrato sintético. Um prazo dinâmico perdido exigiria outra fonte confiável para recuperação.

## Quedas na revisão e na missão integrada

O aplicativo distribuído passou por 30 encerramentos com código 137 no Docker Linux. Os três roteiros imprimiram o mesmo SHA-256 do programa disponível no ZIP. Cada reinício usou o volume do respectivo cenário.

- [Equipes](../../ensaios/cortes_equipes.py) com e sem base histórica somaram 20 cortes. Para cada especialista interrompemos antes e depois do commit da reserva, após o retorno e antes e depois do commit do recibo. Houve 12 reservas sem recibo. A fila exigiu decisão da supervisão e manteve o débito. No reinício, apenas a etapa incerta usou a alternativa autorizada. Nas outras oito retomadas não houve troca de executor. Os dez casos com base tiveram cinco achados e os dez sem base tiveram quatro. As confirmações e seus códigos foram preservados.
- [Duas sequências de cinco cortes](../../ensaios/cortes_encadeados.py) começaram na perda do 429 e terminaram na aprovação. Nos dois casos, i05 foi tentado nos instantes lógicos 10, 14 e 17. O mesmo histórico de revisão terminou com uma confirmação ACP, uma reserva ACP incerta e uma confirmação por processo. Uma base conhecida gerou uma resposta sem alerta. Uma base com falha não sustentou resposta. Nos dois casos, uma só aprovação, nenhuma releitura e recusa dos códigos pelo outro projeto.
- Na primeira execução do segundo roteiro, o próprio teste substituiu a variável do relógio por uma tentativa. Corrigimos o nome e repetimos a série completa. Os números acima vêm da repetição bem-sucedida.

## Servidor Hermes com inferência simulada

Usamos o [controlador de laboratório](../../ensaios/hermes_acp/prova.py), o [cliente restrito](../../ensaios/hermes_acp/cliente.py) e o [servidor](../../ensaios/hermes_acp/servidor.py) com os mesmos três relatórios e cinco resultados esperados da [decisão 009](009-hermes-acp.md). O Hermes Agent v1.0.2 foi fixado em `750c82d8c6ea29fe0d431cd71d4baef86692eb64`. A [preparação e as licenças](009-hermes-acp.md#reprodução) permanecem as mesmas. O SDK ACP é o 0.9.0. O volume de dependências foi montado em leitura, e cada rodada usou um volume de estado próprio, preservado nas retomadas. Cada contêiner de execução tinha 1 CPU, 768 MiB e rede desabilitada. A fábrica de teste substituiu a inferência. A auditoria exigiu um vínculo, um turno e uma chamada simulada por inicialização do Hermes, sem ferramenta, processo filho, acesso de rede ou banco pelo agente.

**Série com o aplicativo do ZIP.** Conferimos o SHA-256 `14598e2fdd4572bf7645e423fa905da7e0a873144495899220d0d169d468d31a` nas duas partes da série. Foram 16 rodadas, 23 inicializações do servidor Hermes e um pico observado de 194.504 KiB em um desses servidores. As 13 conclusões apresentaram os cinco achados e uma única resposta histórica. Os três bloqueios esperados preservaram o primeiro parecer e uma tentativa de saldo. Além da reabertura do projeto, o operador conferiu os códigos das tentativas na fila.

| Situação | Rodadas | Evidência observada |
| --- | ---: | --- |
| Dois agentes WOLF por ACP local | 3 | Duas confirmações de `wolf-acp` por rodada. |
| Dois turnos no servidor Hermes | 3 | Duas confirmações de `hermes-acp` por rodada, com revisão e modelo identificados. |
| Combinações entre executores | 2 | `wolf-local` seguido de `hermes-acp` e `hermes-acp` seguido de `wolf-processo`. |
| Omissão, cancelamento e processo morto após escrever o fim do turno | 3 | Respectivamente `omitida`, `turno_cancelado` e `interrompida`. Nenhuma alternativa enviada. |
| Morte do WOLF antes do commit do recibo | 2 | Uma por especialista. A reserva ficou incerta. Após resolução, somente a etapa afetada usou a alternativa. Saldo final zero. |
| Morte do WOLF depois do commit do recibo | 2 | Nenhum parecer confirmado foi solicitado de novo. Saldo final um. |
| Opção de modelo no servidor direto | 1 | A chamada a `session/set_config_option` recebeu sucesso com lista vazia. A fábrica continuou usando `custom:synthetic`. |

Nas três rodadas normais por configuração, a soma das durações dos dois despachos foi 791, 858 e 1.887 ms no ACP interno e 20.776, 22.693 e 32.377 ms no servidor Hermes, em ordem crescente. O tempo inclui a partida dos processos e, no segundo caso, dos contêineres de agente. O host era compartilhado. Os tempos quantificam esta montagem local, sem medir latência de inferência comercial ou a qualidade relativa dos produtos.

Uma execução preliminar parou ao tentar ler uma resposta na segunda combinação mista. A causa ficou indeterminada e a série incompleta foi excluída. Uma compilação de desenvolvimento com SHA-256 `533c42e169ae7f61b6bd90e8a56a5d772476d288cde3d7d44f88aa87d4314155` completou o protocolo com os mesmos prazos. Após corrigir a conferência entre rodadas e o tratamento do encerramento do processo, repetimos todos os casos com o aplicativo do ZIP. Somente a última série entra nos números da tabela.

O teste de opção de modelo cobre o servidor direto. A possibilidade de [configuração independente no OpenBot](../pesquisa/openbot.md#provedor-e-modelo-por-agente) continua uma referência documental. O kit não executa OpenBot nem o gateway Hermes. A proposta exige comprovar qual modelo foi usado em cada turno e medir a qualidade em tarefa com gabarito antes de habilitar um provedor real. Futuros adaptadores também terão de conferir o conteúdo completo de respostas sem consulta, como fazem os transportes internos. A validação estrutural na reabertura não recalcula o parecer.

## Distribuição e atualização

O [empacotador](../../scripts/empacotar.py) produziu dois ZIPs idênticos na mesma máquina. O manifesto interno foi conferido para os seis arquivos de conteúdo. O programa e o guia correspondem às fontes locais.

| Arquivo | Bytes | SHA-256 |
| --- | ---: | --- |
| WOLF.pyzw | 103648 | `14598e2fdd4572bf7645e423fa905da7e0a873144495899220d0d169d468d31a` |
| WOLF-0.7.0.zip | 109192 | `432526fdb20af52350b4c5d4b16b4427c77e2245440b74c6d9857c7a877e6072` |

Antes de processar uma equipe, [guarde uma cópia](../recuperacao.md). A primeira reserva da 0.7 promove os formatos 3 e 5 a 7, ou 4 e 6 a 8 quando há controle de acesso. A reserva e a mudança de formato compartilham o mesmo commit. A [migração](../pesquisa/migracao-execucao.md) preserva tentativas antigas sem atribuir a elas o executor atual. A demonstração e o kit são para uso local com dados sintéticos. O ZIP não inclui o servidor Hermes, dependências do Hermes, credenciais, bases de dados ou modelos comerciais.

O [verificador do ZIP](../../ensaios/verificar_kit.py) conferiu o mesmo recibo de Integridade antes e depois da restauração cifrada no Windows. Ele retomou a consulta pendente, exportou cinco achados e confirmou uma tentativa disponível. A [demonstração](../../ensaios/preparar_demonstracao.py) usa o executável acima e começa com 30 itens, a primeira rodada aprovada em simulação e a segunda à espera de uma resposta para o SKU-006. A opção `--verificar-janela` abriu uma cópia descartável da demonstração, concluiu a consulta com saldo um e exibiu duas confirmações de cada executor no consumo das duas rodadas. A pasta de treino original permaneceu inalterada.

## Verificações locais e reprodução

A [suíte isolada](../../ensaios/validar.py) incluiu 278 testes distintos. No contêiner Linux com Python 3.12.12 e SQLite 3.46.1, passaram 268. Os dez testes específicos de CNG, ignorados no Linux, passaram no Windows com Python 3.12.10. A seleção de 49 testes no Windows inclui esses dez e 39 também executados no Linux. A comparação da missão integrada executou 18 combinações de modo, adaptador e repetição com o provedor simulado. São cenários diferentes do ensaio ACP e da coleta da Issue #1.

Para reproduzir em uma cópia local sem credenciais, use as [imagens e dependências fixadas](009-hermes-acp.md#reprodução). O arquivo `$arquivo` é o pacote oficial do Hermes v1.0.2 conferido naquele roteiro. A série registrada reutilizou um volume de dependências verificado para Hermes e A. Usamos `--runtime` no comparador. Para o ZIP, chamamos `rodada` em dois lotes independentes de sete e nove rodadas, com sobreposição parcial no tempo. O primeiro reuniu um controle, as três falhas, a sondagem, a ordem Hermes → Processo WOLF e uma execução normal. O segundo reuniu os quatro cortes, a ordem WOLF local → Hermes, duas execuções normais e dois controles. A função `prova` do roteiro abaixo executa os mesmos casos em sequência. Ao fim removemos os volumes e o arquivo de instalação temporário. O download dos wheels durante a preparação requer rede. As chamadas de teste ficaram sem rede.

```powershell
python -I -B -S ensaios/validar.py --comparar
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes A
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes A --loss-only
python -I -B -S ensaios/hermes_acp/prova.py --archive $arquivo
python -I -B -S ensaios/cortes_encadeados.py
python -I -B -S ensaios/cortes_equipes.py --consultas
python -I -B -S ensaios/cortes_equipes.py
```

No Windows com Python 3.12 e Tk, executar no checkout isolado. Para o ensaio de compatibilidade, usar os [três aplicativos originais](../pesquisa/migracao-execucao.md#como-reproduzir). Para a central atual, usar uma pasta local nova. O exemplo conserva o ZIP e a demonstração para uso manual.

```powershell
$area = Join-Path ([IO.Path]::GetTempPath()) ("wolf-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $area
$kit = Join-Path $area "WOLF-0.7.0.zip"
python -E -s -B -S -m unittest -v tests.test_execucao tests.test_cifra tests.test_cofre tests.test_acp tests.test_processo
python -I -B -S scripts/empacotar.py $kit
python -I -B -S ensaios/verificar_kit.py $kit
python -I -B -S ensaios/preparar_demonstracao.py (Join-Path $area "treino") --verificar-janela
python -I -B -S ensaios/verificar_consultas.py
python -I -B -S ensaios/verificar_times.py
python -I -B -S ensaios/verificar_acessos.py
python -I -B -S ensaios/verificar_janela.py
```

Os testes não usam autenticação de aplicativos, saldo de APIs, dados pessoais, sistemas da Nova Estrela ou publicação de serviços. Uma comparação de qualidade com provedores reais ainda depende de autorização, condições de uso, custos, gabarito e métricas por missão.
