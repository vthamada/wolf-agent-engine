# 023 · Retomar uma resposta validada antes da atualização da cota

**Estado** · proposta · 12/12/2026 · WOLF 0.20.0 · Base `c7f533f` com alterações locais.

## Problema e decisão proposta

A [versão anterior](022-recuperar-leitura.md) já recuperava uma resposta quando a cota e a trilha concordavam. Antes dessa confirmação ainda era necessário reconciliar a reserva. No CSV, sem autoridade de cota, cada queda antes do commit do resultado podia levar a uma nova consulta ao item. Nos [seis controles da 0.19](../pesquisa/avaliacao-recibo.md), as seis retomadas repetiram uma consulta.

Proponho manter o [executor mínimo](../../wolf_engine.py) para a consulta e permitir que a [central](../../packages/orchestration/fila.py) registre o recibo da resposta validada. O recibo serve para uma decisão de supervisão. Ele não autoriza outra consulta nem antecipa a aprovação do relatório. A [Issue #1](https://github.com/vthamada/wolf-agent-engine/issues/1) mantém os seis critérios. A comparação com o Kanban continua usando a interface mínima sem recibo adicional.

| Situação ao reabrir | Evidência exigida | Ação na central |
| --- | --- | --- |
| Cota reservada antes do envio, ou resposta apenas observada | Sem recibo de validação e sem desfecho na cota | A reserva permanece pendente. A supervisão pode reconciliar a cota e manter a espera conservadora. |
| Resposta validada antes do commit da cota | Reserva pendente, entrada imutável, trilha e recibo correspondentes | Confirmar cota e tentativa em **Recuperar leitura**. A reconciliação genérica fica indisponível enquanto o recibo for elegível. |
| Cota já confirmada, resultado ainda não confirmado | Mesmo conjunto verificado na 0.19 | Recuperar a tentativa sem debitar novamente. A consulta individual pode prosseguir pelo caminho conservador. |
| CSV sintético importado | Entrada original já incorporada à missão, trilha e recibo correspondentes | Reconstituir a resposta sem abrir o arquivo novamente. |
| Resultado confirmado | Tentativa e resultado persistidos | Prosseguir a partir da próxima pendência. Recusar o reenvio da decisão. |

## O que mudou

O [executor](../../wolf_engine.py) chama a função opcional `validated` depois de conferir a resposta do conector com a projeção autorizada. A função recebe somente referência, tentativa, desfecho e prazo. No [fluxo da central](../../packages/missions/fluxo.py), o registro da nova observação remove o recibo anterior na mesma transação. Uma segunda transação persiste em `fluxo.dados` o campo interno `_recibo_leitura`. Seu resumo inclui a missão e o conteúdo autorizado por meio do resumo da entrada, o evento de consulta e o prazo. O recibo é temporário e muda o pedido enquanto está presente. Nem mesmo uma ordem antiga de primeiro item sem resultado confirmado continua válida. A gravação da próxima transição remove o campo.

A [conferência](../../packages/orchestration/coleta.py) compara a revisão do plano, o prefixo de resultados, a tentativa, o desfecho, a política e a posição da leitura. O comprovante de decisão identifica o registro exibido ao supervisor. Os IDs originais e valores de CSV não entram na trilha nem no painel de tentativas. A cópia importada permanece no projeto, em claro. Os resumos não constituem assinatura nem provam a integridade contra alguém capaz de substituir todos os bancos.

Quando há uma cota pendente, a central anexa o banco da [autoridade de cota](../../packages/missions/cotas.py) à conexão SQLite da missão. Em projeto protegido também anexa o índice com a auditoria. A transação `BEGIN IMMEDIATE` confere novamente os registros e aplica o desfecho à reserva original. A hora de conclusão da consulta é a do conector. O relógio da autoridade mantém a hora da intervenção, mesmo quando o operador retorna após o fim da janela. Um 429 conserva seu prazo e o terceiro esgota o item. A missão registra a decisão e, em projeto protegido, grava a conclusão da auditoria no mesmo commit. O início da ação continua registrado em separado. Os bancos usam `synchronous=FULL` e modo `DELETE`. Ver [condições de ATTACH](https://www.sqlite.org/lang_attach.html) e [commit em múltiplos arquivos](https://www.sqlite.org/atomiccommit.html). O [verificador de cópias](../../packages/memory/copia.py) confere os diários residuais conhecidos do índice e da cota sem copiar os diários.

O [planejador de lote](../../packages/orchestration/lote.py) deixa as missões recuperáveis fora da seleção. O [painel](../../apps/desktop/painel_lote.py) indica **Conferir coleta**. Uma seleção que inclua uma delas é recusada antes de começar e cada avanço confere a condição novamente sob a trava da fila. O comando `rodada` pode processar outras missões elegíveis. Continuar individualmente sem recuperar, quando permitido, ainda pode consumir uma tentativa. A [janela](../pesquisa/painel-recibo.md) pede confirmação para esse caminho. Pelo terminal, inspecione a coleta antes de agir.

## O que os ensaios mostraram

**CSV importado.** Nos [seis pares de projetos](../pesquisa/avaliacao-recibo.md) com entradas equivalentes, o processo da missão caiu antes do commit de i00002 ou i00006. A nova versão fez 36 consultas após reabrir contra 42 na antiga. Incluindo os prefixos anteriores ao corte, foram 60 em vez de 66. Cada relatório manteve dez resultados distintos, dois zeros e um ausente. A queda antes do recibo no controle da 0.20 ainda produziu 11 consultas. O botão de recuperação não foi oferecido. Não há ganho geral de velocidade demonstrado. A retomada da versão nova demorou mais em quatro dos seis pares. A decisão acrescenta uma gravação por resposta validada, trabalho de supervisão e verificações de integridade.

**Cota compartilhada.** Nos [17 cortes reais em 22 contêineres](../pesquisa/cortes-recibo.md), houve cinco recuperações, seis lotes terminados, 63 consultas e 60 resultados únicos por identidade de missão e item. O teste colocou duas missões no mesmo projeto, alternando quem tentava avançar na mesma cota. No 429 permanente, i05 foi consultado em 0, 3 e 6. O item seguinte e a outra missão aguardaram até 9. Nenhum resultado confirmado foi relido. Os dois controles negativos caíram antes da validação ou da gravação do recibo. Ambos mantiveram quatro confirmações, cinco observações e uma cota pendente. Houve remoção do volume descartável.

**Janela.** Os [cinco grupos do Tk](../pesquisa/painel-recibo.md) incluíram arquivos com 2 e 102 linhas, sem o CSV original disponível. Também verificaram a seleção na segunda página, o HTTP 429, o esgotamento, a recusa por papel, a sessão vencida e a mudança da revisão em outra instância. Os procedimentos de janela usam Tk oculto. A legibilidade em cada escala de tela continua sem avaliação humana.

**Limites.** A evidência local não cobre perda de disco ou de energia durante o commit físico, falhas simultâneas de todas as cópias, escritores em máquinas diferentes ou origem mutável. Um conector remoto exigiria definir evidência de resposta própria, retenção, cobrança e autorização. Não há como reconstituir um prazo desconhecido que nunca foi gravado. O canal de consulta MCP continua negando CSV. Esta versão não homologa uso com dados da empresa.

## Regressão da Issue 1

Para verificar a regressão de A, conferimos a [entrada](../../fixtures/estudo-001.json) e os cinco arquivos do ensaio em `ensaios/hermes_001` (`worker.py`, `comparar.py`, `perdas_seguidas.py`, `ambiente.py` e `preparar.py`) contra o ZIP de fontes da 0.19. Os seis permaneceram idênticos. A modificação no executor aceita um observador opcional depois de validar a resposta e antes da confirmação da cota. A comparação com BR deixa essa opção desativada. A [decisão 001](001-executor.md) mantém a separação entre o núcleo de progresso, o conector, os agentes de revisão e as políticas externas ao núcleo.

A em Linux com Python 3.14.10 e SQLite 3.46.1 completou três rodadas transitórias com 11 consultas por rodada, zero chamadas de modelo e nenhuma releitura de confirmado. O reenvio fez zero consultas. Beta fez uma leitura de 81, preservando 4 em alpha. O conector recusou quatro operações indevidas. A falha permanente terminou com 12 leituras e resultado parcial. Na interrupção antes do commit, a nova consulta de i05 ainda pendente elevou o total a 11. Depois do commit, a retomada começou em i06 e somou dez leituras. A perda da primeira resposta 429 antes do SQL manteve as chamadas em 0, 4 e 7. Na perda das três, foram 0, 4 e 8. A perda só da terceira permaneceu em 0, 3 e 6. Não houve quarta tentativa.

**Kanban com reserva antecipada.** Repetimos a série com o agente e o Kanban do [Hermes v1.0.2](../pesquisa/hermes-001.md), revisão `750c82d8c6ea29fe0d431cd71d4baef86692eb64`. O [adaptador experimental](../../ensaios/hermes_001/worker.py) do WOLF implementa a reserva de BR. O modelo foi simulado. Cada processo de trabalho em Linux recebeu uma CPU, 768 MiB e o volume do respectivo projeto, sem rede. A instalação verificada para o laboratório com ACP ficou em volume separado, somente para leitura. O trabalho de coleta não usou o protocolo ACP.

| Critério | Executor mínimo A | Kanban BR |
| --- | --- | --- |
| Retomar um 429 transitório | Em cada uma das três rodadas, quatro confirmações antes da espera, nenhuma consulta em 2, nova consulta em 3, 11 leituras e nenhum uso de modelo | Mesmos instantes e confirmações, 11 leituras e 13 chamadas simuladas por rodada |
| Reenviar | Zero leituras e resultados preservados | Mesmo cartão, resultados preservados e zero chamadas de modelo ou ferramenta |
| Isolar projetos | 81 em beta, 4 em alpha | Mesmos valores com a mesma identidade de tarefa em volumes distintos |
| Restringir ferramentas | Quatro recusas no conector | Duas recusas no conector e recusa de escrita e shell pelo agente |
| Esgotar tentativas | 12 leituras, i05 com falha e i06 ausente | Mesmo resultado parcial com 15 chamadas simuladas |
| Interromper antes e depois do commit | Antes retomou em i05 e totalizou 11 leituras. Depois retomou em i06 e totalizou dez | Mesma sequência com 12 e 11 chamadas simuladas, respectivamente |

Em ambos, o verificador exigiu dez resultados distintos por lote e nenhuma releitura de confirmado. As [perdas consecutivas](../../ensaios/hermes_001/perdas_seguidas.py) preservaram o teto de três tentativas. Em BR a posse do cartão ainda estava ativa logo depois de cada corte. Ao perder a primeira resposta, BR consultou i05 em 0, 7 e 10. Perdendo apenas a terceira, consultou em 0, 3 e 6. Perdendo as três, consultou em 0, 7 e 14 e terminou em 18 com 12 leituras e 13 chamadas simuladas. Reenviar em 21 não gerou outra chamada. A e BR respeitaram o intervalo mínimo de três segundos. A retomada da central com recibo disponível constitui um ensaio separado.

| Série de três lotes transitórios | Somas por lote em segundos | Mediana em segundos | Picos de RSS em KiB | Mediana dos picos em MiB |
| --- | --- | ---: | --- | ---: |
| A | 2,938 · 1,954 · 2,488 | 2,488 | 26.328 · 26.316 · 26.312 | 25,7 |
| BR | 168,835 · 116,700 · 48,049 | 116,700 | 201.428 · 205.864 · 201.420 | 196,7 |

Cada soma reúne os três processos do mesmo lote. O [método de medição](001-executor.md#consumo-de-a-e-br-na-nova-série) exclui a criação do contêiner e a preparação das dependências. Houve concorrência com outros ensaios no mesmo computador. A e BR rodaram em momentos diferentes e a dispersão de BR foi grande. Os valores mostram o custo observado neste ambiente. Não estimamos um fator de aceleração, preço ou qualidade de inferência em produção. Para as dez consultas determinísticas, ambos entregaram a mesma informação. A dispensa o modelo e tem menos componentes para manter. Propomos reservar o Hermes para casos de revisão em que um segundo parecer tenha valor mensurável.

## Conferência do pacote

**Testes automatizados.** A [suíte](../../ensaios/validar.py) descobriu 560 casos. No contêiner Linux com Python 3.12.12 e SQLite 3.46.1, 550 passaram em uma execução de 716,918 s e dez específicos de Windows CNG foram omitidos. Os mesmos dez passaram no Windows. Assim os 560 casos distintos tiveram resultado positivo em pelo menos um ambiente. O teste de vínculo físico, inicialmente omitido pelo ambiente restrito no Windows, também passou em nova execução com criação de vínculo no diretório descartável.

O primeiro teste de [lote após recuperar o zero](../../tests/test_recibo_leitura.py) supunha que a seleção terminaria sem esperar. Falhou nos dois ambientes porque a fonte de i05 ainda retornava 429. Corrigimos a expectativa do teste. Agora ele exige cinco consultas e espera até 103, seguidas de onze consultas acumuladas após a retomada. A [comparação integrada](../../ensaios/sistema.py) completou ainda 18 execuções, com três repetições para cada combinação de modo e adaptador. Todas fizeram onze leituras. No adaptador por eventos, a repetição de onze entregas não aumentou as consultas. Os modos central e delegado usaram uma chamada simulada por execução. O determinístico dispensou o modelo.

**Outros seis cortes no lote.** O [roteiro de interrupção da seleção](../../ensaios/cortes_lote.py) executou a central em contêineres Linux com Python 3.12.12 e SQLite 3.46.1. No caso transitório, dois relatórios chegaram à aprovação pendente em 5 segundos lógicos com 21 consultas e 20 resultados. O controle contínuo terminou em 3. No caso permanente, a segunda resposta 429 já estava na cota em 3. Antes de recuperar a leitura em 4, o lote recusou a missão. A intervenção preservou o prazo 6. A terceira tentativa esgotou i05 e bloqueou a fonte até 9. Tanto o controle quanto a retomada terminaram em 9 com 12 consultas e dez resultados, um deles com falha. Na [série da 0.14](../pesquisa/cortes-lote.md), a espera conservadora após a segunda resposta levava a terceira tentativa até 7 e o fim até 10.

**Troca de versão.** A [compatibilidade do lote](../../ensaios/compatibilidade_lote.py) foi exercitada com os programas da 0.18 e da 0.19. Cada projeto preservou dez resultados distintos em 11 leituras, nenhuma releitura de confirmado, dois recibos de especialistas e duas inclusões manuais. O formato do índice permaneceu em 25. Isso verifica as transições exercitadas. Para atualizar um projeto, [guarde uma cópia](../recuperacao.md) antes de avançar.

**Aplicativo distribuído.** No Windows com Python 3.12.10 e SQLite 3.49.1, as nove pastas da edição portátil abriram separadamente em Tk oculto. O [verificador do portátil](../../ensaios/verificar_portatil.py) recusou a seleção inicial, recuperou as duas leituras, reabriu o projeto em outro processo e chegou a dez leituras em arquivo e onze em reserva. O [exemplo de terminal](../uso-terminal.md#recuperar-por-recibo-e-processar-em-lote) deu os mesmos totais. A [consulta MCP](../../ensaios/verificar_mcp.py) preservou as recusas de acesso indevido e de CSV. O cliente do portátil mostrou quatro confirmados antes do processamento do lote e dez depois. Nos [144 testes de triagem](../../ensaios/verificar_triagem_integrada.py), 36 combinações em quatro ordens não exigiram reenvios nem nova inferência na retomada. Na [disputa de revisões](../../ensaios/disputa_revisoes.py), cinco operações conflitantes foram recusadas tanto com retorno normal quanto com interrupção. Outro par de relatórios recebeu os dois pareceres.

**Dois supervisores sobre o mesmo recibo.** No [ensaio de disputa](../../ensaios/disputa_recibos.py), dois processos independentes abriram a mesma cópia temporária da edição portátil, com usuários sintéticos de supervisão distintos e acesso protegido. Um deles parou em uma barreira. O outro tentou recuperar a mesma leitura enquanto o primeiro ainda detinha a trava. A segunda instância recebeu `WorkerBusy` nas quatro disputas. Interrompemos o primeiro processo à força em cada barreira. Para comparar também o relógio e o gasto da janela de cota, fixamos o tempo lógico no instante da amostra. A primeira tentativa de teste comparava dois instantes diferentes e por isso falhava mesmo antes de conferir o saldo.

| Leitura | Interrupção do primeiro processo | Autor da única conclusão | Estado preservado |
| --- | --- | --- | --- |
| i05 com 429 | Antes do commit | Segundo supervisor, após o encerramento do primeiro | Prazo original, quatro confirmados, cota resolvida |
| i05 com 429 | Após o commit | Primeiro supervisor | Prazo original, quatro confirmados, cota resolvida |
| i00002 do CSV | Antes do commit | Segundo supervisor, após o encerramento do primeiro | Dois confirmados, zero preservado, cota da outra missão intacta |
| i00002 do CSV | Após o commit | Primeiro supervisor | Dois confirmados, zero preservado, cota da outra missão intacta |

Nos quatro casos, a trilha e a auditoria registraram uma única conclusão, sem outra consulta nem débito adicional. O segundo supervisor recebeu uma recusa ao reenviar a decisão já confirmada. A prova cobre interrupção de processo no Windows em torno do commit. Ambas as instâncias usam a mesma pasta e as travas do mesmo sistema operacional.

O mesmo roteiro, com `--anterior`, abriu em cópia temporária os três comprovantes do portátil da 0.19. A nova edição conservou pedido, tentativas, leituras e comprovante de cada missão. Aceitou os três pedidos antigos de recuperação. Ao fim, foram dez leituras para zero, dez para ausente e onze para limite. Cada relatório continha dez itens distintos, com zero em i02 e ausência em i06.

**Laboratório Hermes por ACP.** A primeira execução do [verificador](../../ensaios/verificar_laboratorio.py) com o ambiente preparado para o comparativo falhou em `assert observacoes == [True]`. Faltou confirmar a observação do segundo processo depois do envio. Essa falha é distinta do exercício do Kanban. Os registros disponíveis não isolam a causa. O ZIP de laboratório passou em execução separada, com uma preparação nova, o mesmo SHA-256 e os mesmos prazos. O segundo processo viu o turno ativo e cinco operações conflitantes foram recusadas. A janela conferiu dois recibos, cinco achados, 36 combinações e reabertura sem canal. Em rodadas distintas, o Hermes assumiu cada um dos dois papéis. A consulta retomada por ACP local preservou o conjunto de cinco achados. A continuação com a rota local manteve o recibo do Hermes, completou duas reservas de duas permitidas e não releu as fontes. A repetição isolada não demonstra confiabilidade sob carga simultânea.

## Como reproduzir

No Windows com Python 3.12 e Tk, use o diretório da revisão para executar os roteiros. Ajuste os caminhos para os arquivos locais preservados. Os contêineres requerem Docker Linux com os recursos indicados no [estudo](001-executor.md#reprodução-ambiente-e-consumo). O [laboratório opcional](../guia-laboratorio.md) prepara o Hermes público verificado separadamente. Os experimentos não usam API externa de inferência.

```powershell
$anterior = '.\WOLF-0.19.0.pyzw'
$anterior18 = '.\WOLF-0.18.0.pyzw'
$portatil = '.\WOLF-0.20.0-portatil.zip'
$laboratorio = '.\WOLF-0.20.0-laboratorio.zip'
$candidata = '9d3bcd64432d9ea63d10e104b9fb894489e678ef70259d926b44e57d4ab80a73'
# Prepare $arquivo conforme a seção Reprodução da ficha do Hermes.
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes A BR
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes A BR --loss-only
python -I -B -S ensaios/hermes_001/perdas_seguidas.py --archive $arquivo
python -I -B -S ensaios/validar.py --comparar
python -E -s -B -S -m unittest -v tests.test_recibo_leitura tests.test_recuperar_leitura tests.test_painel_coleta tests.test_coleta tests.test_cotas tests.test_lote tests.test_copia tests.test_cifra tests.test_cofre
python -I -B -S ensaios/avaliar_recibo.py $anterior --sha256 $candidata
python -I -B -S ensaios/cortes_recibo.py
python -I -B -S ensaios/cortes_lote.py
python -I -B -S ensaios/verificar_recuperacao.py
python -I -B -S ensaios/compatibilidade_lote.py $anterior18
python -I -B -S ensaios/compatibilidade_lote.py $anterior
python -I -B -S ensaios/verificar_mcp.py --sha256 $candidata
python -I -B -S ensaios/verificar_triagem_integrada.py --sha256 $candidata
python -I -B -S ensaios/disputa_revisoes.py
python -I -B -S ensaios/verificar_portatil.py $portatil
python -I -B -S ensaios/disputa_recibos.py $portatil --anterior .\WOLF-0.19.0-portatil.zip
python -I -B -S ensaios/verificar_laboratorio.py $laboratorio --obter
```

Para o comparativo, consulte a [preparação do arquivo do Hermes](../pesquisa/hermes-001.md#reprodução). Os comandos com `--archive` preparam uma instalação a cada execução. A série medida reutilizou o volume verificado da instalação do laboratório, com os pacotes de ACP. O [roteiro de disputa](../../ensaios/disputa_recibos.py) verifica os hashes dos dois portáteis originais antes de extrair cópias de trabalho. Omita `--anterior` para executar apenas as quatro disputas.

Na edição portátil, siga o [exemplo por terminal](../uso-terminal.md#recuperar-por-recibo-e-processar-em-lote) ou o [roteiro na janela](../guia-local.md#retomar-por-recibo), cada um em uma extração separada. As duas coletas já autorizadas aguardam supervisão. O exemplo termina com os relatórios aguardando aprovação.

### Conferência da distribuição

| Artefato | SHA-256 |
| --- | --- |
| `WOLF-0.20.0-coleta.zip` | `371feea359561700ea13697aa35a68232c4bf5f0c8b3e5943b9e335bcb9b1ddb` |
| `WOLF-0.20.0-laboratorio.zip` | `96955686fc5dd145e2b35bc2b926702b30b2ed81a9fe2239b3e188c3b3d21401` |
| `WOLF-0.20.0-lote.zip` | `2795080f4deb693970fff3bac90315b7682ea663898b535749d5fa764e026085` |
| `WOLF-0.20.0-portatil.zip` | `6650f6f0716b6fe453e09bd4b5d4f9d81e77c208fcc5f3c8f20628c1fd4f8e9b` |
| `WOLF-0.20.0-treino.zip` | `de6a388639b857f5534c5984b72376ffa1aea97d8c2752c8f344180997bfad7b` |
| `WOLF-0.20.0.pyzw` | `9d3bcd64432d9ea63d10e104b9fb894489e678ef70259d926b44e57d4ab80a73` |
| `WOLF-0.20.0.zip` | `65ae71f3622abc6fc3bd66064f487480968b41792707bcdb9569e75aa3a8045d` |

O [verificador](../../ensaios/verificar_entrega.py) confere os sete arquivos desta tabela e o ZIP de fontes pelo manifesto externo. Execute `python -I -B -S ensaios/verificar_entrega.py $pasta --sha256 $resumo` com o resumo do manifesto recebido separadamente. O código recompila os kits comum e de laboratório e compara os bytes com os distribuídos. Os exercícios guardam estado de preparação e uma nova geração pode ter outro hash.
