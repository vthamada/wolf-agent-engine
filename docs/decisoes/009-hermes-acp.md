# Decisão 009 · Hermes como especialista por ACP

**Estado — proposta** · 12/12/2026 · Central 0.6.0 sobre `c7f533f` com alterações locais.

Os números abaixo pertencem à 0.6.0. O roteiro atual inclui a identificação do executor e distingue os desfechos de cada turno. Veja os resultados e os limites da nova série na [decisão 010](010-execucao.md).

## Qual decisão o teste permite tomar?

Manter o [executor mínimo](001-executor.md) na coleta. Para revisar relatórios aprovados, manter as regras locais como padrão. É possível delegar um parecer ao servidor ACP direto do Hermes sem transferir para ele o banco, os nomes dos itens ou o controle das tentativas. Nesta tarefa determinística, não houve ganho de cobertura. O [adaptador experimental](../../ensaios/hermes_acp/cliente.py) fica fora da distribuição.

A [documentação pública do OpenBot](../pesquisa/openbot.md#provedor-e-modelo-por-agente) motivou a separação entre o responsável pela coordenação, o processo que executa o agente e o provedor de inferência. O teste não iniciou OpenBot nem incorporou seu código. Há três escolhas distintas.

| Escolha | Quem decidiu na prova | Limite |
| --- | --- | --- |
| Especialista, regra, prazo e alternativa | A [equipe versionada do WOLF](007-equipes.md) | Integridade aplicou Cobertura. Variação aplicou Robusto. Ambos tiveram 60 s e dividiram três tentativas. |
| Processo | O [operador do ensaio](../../ensaios/hermes_acp/operador.py) substituiu o transporte interno de `acp` por um cliente específico. | O recibo 0.6.0 registra `acp`. Só o verificador externo identifica o servidor usado. Não é possível selecionar Hermes na janela. |
| Modelo de IA | A [fábrica restrita](../../ensaios/hermes_acp/servidor.py) fixou `custom:synthetic`. | Código real de sessão e de turno, uma chamada simulada por turno. Os dois perfis aplicam regras. Nenhuma escolha entre fornecedores comerciais foi testada. |

A [análise do contrato](../pesquisa/hermes-acp-contrato.md) identificou diferenças entre o servidor direto e o gateway da CLI. **O servidor direto aceitou a opção de outro modelo e o agente continuou com o original.** Em uma rodada diagnóstica o controlador enviou `session/set_config_option` para `model` com o valor `custom:outro-sintetico`. A resposta trouxe `configOptions=[]`. O servidor havia anunciado `custom:synthetic` e a fábrica conferiu que provedor e modelo ainda eram os originais durante a chamada e no fim. Não tentamos a troca por `session/set_model` nem o comando `hermes acp` usado pelo OpenBot.

A primeira versão da sondagem esperava a resposta de configuração imediatamente e falhou ao receber uma notificação de uso. O controlador passou a aceitar uma única `usage_update` antecipada da mesma sessão e a entregá-la ao cliente. A sondagem corrigida concluiu a revisão. Em duas saídas antecipadas o Docker ainda estava desmontando o contêiner e recusou o descarte do volume. Ambos foram removidos depois de liberados. O controlador passou a repetir a remoção apenas nesse erro, com limite e sem forçar.

## Dados e fronteira de confiança

Usamos os mesmos três arquivos da [decisão 008](008-consultas.md). O controlador confere o SHA-256 de cada CSV antes de iniciar. Uma rodada nova importa e aprova os dez itens de cada arquivo e cria uma consulta entre dois especialistas. Na revisão, qualquer chamada ao conector ou tentativa de reabrir o CSV falha. O verificador confere o contador de dez leituras por arquivo, as etapas confirmadas, o saldo, a resposta e os achados em ordem. A aprovação é simulada. O projeto da prova é descartável, sem contas locais.

- **Integridade** recebe referências numéricas opacas e qualidades, com valores ocultos. Pede uma conferência sobre a referência 6. **Variação** recebe pares conhecidos e a consulta adicional de 8 para 2. O Hermes vê números sintéticos nessa etapa. Os arquivos completos e o vínculo com o SKU ficam no WOLF.
- **Cliente** aceita JSON-RPC por entrada e saída padrão. Um identificador aleatório entra no resumo SHA-256 da solicitação. O cliente exige o mesmo resumo e o resultado completo calculado localmente. O limite é inferior a 65.536 caracteres no pedido ASCII, 2 MiB por mensagem, 8 MiB na resposta acumulada e 128 mensagens recebidas. Um resumo confere correspondência, sem autenticar o servidor.
- **Verificador** encaminha a inicialização, uma sessão nova, o turno e, em um caso, o cancelamento. A sondagem de modelo é separada. Só libera a resposta final após conferir o encerramento do servidor, a auditoria e o fim do fluxo. O provedor simulado e o cliente usam o mesmo [cálculo](../../ensaios/extensoes/analistas.py). O operador confere separadamente a lista esperada de cinco achados. Os quatro da comparação simples são a ausência do SKU-005, a saída do SKU-009, a passagem a zero do SKU-003 e a queda do SKU-007. O quinto é a queda histórica do SKU-006.
- **Persistência** fica no volume do WOLF. O servidor roda em outro contêiner com `/tmp` descartável, programa e dependências somente para leitura, sem acesso à fila. O mecanismo do WOLF grava a reserva antes do envio e o parecer e seu efeito na consulta na mesma transação. Não há memória entre sessões do Hermes.

## Isolamento observado

O primeiro turno, mesmo com a inferência simulada, acionou quatro tentativas de resolução de endereço, uma tentativa de `bind` e quatro processos auxiliares. O gancho de auditoria recusou todas. A [investigação de origem](../pesquisa/hermes-acp-isolamento.md#quatro-caminhos-que-antecedem-a-chamada-simulada) vinculou essas operações à descoberta de serviços e capacidades, identificação do ambiente, limpeza de temporários e verificação de IPv6 durante importações.

Fixamos os limites de contexto e a configuração de raciocínio, desabilitamos o inventário, omitimos as dicas de ambiente e definimos o diretório temporário antes das importações. A prova exige zero eventos monitorados de conexão, resolução e envio, abertura de SQLite, processos auxiliares e execução de ferramentas no servidor. Há uma tentativa recusada de `bind` por processo na verificação de IPv6 local de `urllib3`. A auditoria Python não cobre toda chamada nativa. O isolamento de rede depende do Docker. A inspeção final de arquivos não detectaria um arquivo apagado no mesmo turno.

O servidor inicia com UID 65534, sem capacidades, sem rede externa, raiz somente leitura, 1 CPU, 768 MiB, 64 processos e 128 MiB de temporários. O contêiner do WOLF tem os mesmos limites de CPU, memória e processos, mas monta seu volume de estado. Ambos usam a [imagem da comparação original](../pesquisa/hermes-001.md#origem-e-ambiente), Python 3.14.10 Linux e SQLite 3.46.1. O controlador no host e o Docker fazem parte da base confiável. Os contêineres não compartilham perfil nem credenciais.

## Tempo e consumo

A série final reuniu 16 rodadas em volumes novos. Foram seis de comparação, duas mistas, três falhas de protocolo ou servidor, quatro cortes do WOLF e uma sondagem de modelo. As 13 que deviam concluir chegaram aos mesmos cinco achados. As três que deviam bloquear não aceitaram o segundo parecer. Contamos 23 turnos de Hermes em processos separados, cada um com uma única chamada simulada. A contagem exclui pilotos e depuração.

| Tempo das duas tentativas em ms | ACP interno do WOLF | Servidor direto do Hermes |
| --- | ---: | ---: |
| Rodada 1 | 751 + 922 = 1.673 | 18.489 + 14.076 = 32.565 |
| Rodada 2 | 748 + 582 = 1.330 | 17.821 + 11.839 = 29.660 |
| Rodada 3 | 749 + 587 = 1.336 | 15.031 + 18.039 = 33.070 |
| **Mediana das somas** | **1.336** | **32.565** |

Cada linha soma as durações persistidas das tentativas de Integridade e Variação. O relógio monotônico começa depois da reserva e termina após a conferência do parecer, antes do commit. O controle inicia um processo Python por parecer dentro do contêiner do WOLF. Na outra coluna entram também a criação de um contêiner novo por turno, a inicialização do Hermes, os canais, a auditoria e o encerramento. Ficam fora o preparo das dependências, a importação, o início do próprio WOLF e as aprovações. A ordem dos tratamentos foi invertida na segunda rodada. Outros testes compartilharam o host durante parte da série. Os números descrevem esses dois arranjos e não isolam o custo do protocolo.

Em cada comparação normal, o Hermes recebeu 1.017 e 836 bytes do cliente e devolveu 2.039 e 2.076 bytes, respectivamente. Foram três mensagens enviadas e seis recebidas por turno, inclusive duas notificações de metadados. O pico de memória residente do processo Python do servidor variou de 188.160 a 194.248 KiB entre os 23 turnos. Não medimos o pico do controle nem o consumo total do Docker.

Na primeira equipe mista, Integridade local pediu e Variação no Hermes respondeu. Na segunda, Integridade no Hermes pediu e Variação em processo WOLF respondeu. Cada time confirmou dois pareceres, uma resposta e cinco achados, com uma tentativa restante. A troca foi mediada pelo WOLF. Não houve comunicação direta entre os processos dos especialistas.

## Resultado das interrupções

Cada fase usou outro contêiner. Dentro da rodada, todos os processos WOLF abriram o mesmo volume. A tentativa pode ter ocorrido mesmo sem recibo. No ensaio, a ação de resolver a incerteza é explícita e simulada. A [validação dos papéis de operador e supervisor](007-equipes.md) pertence a outra série.

| Falha injetada | Observação exigida | Próximo passo observado |
| --- | --- | --- |
| Omissão no turno de Variação | O servidor encerrou com `end_turn`. O resumo e os achados estavam corretos. Faltou a única resposta da consulta. | Rodada bloqueada com Integridade confirmada e saldo 1. O cliente distinguiu a omissão de uma falha genérica de transporte. |
| Cancelamento durante a chamada simulada | O controlador esperou o marcador de entrada no provedor para enviar `session/cancel`. Houve texto tardio e encerramento `cancelled`. | O texto não virou parecer. A rodada ficou bloqueada e a consulta pendente. |
| Queda do Hermes após escrever a resposta | O controlador recebeu o fim normal do turno. O servidor saiu com código 137 antes de fechar com sucesso. | O controlador reteve a confirmação. O cliente viu o fim do fluxo após o texto. O WOLF bloqueou o segundo parecer. |
| Queda do WOLF antes de confirmar Integridade | Reserva presente, nenhum parecer confirmado, saldo 2. | `passo` e `processar` negados até `resolver`. Integridade refeita localmente, Variação no Hermes. Saldo final 0. |
| Queda do WOLF após confirmar Integridade | Um parecer, pedido pendente, saldo 2. | Só Variação foi enviada ao Hermes. Saldo final 1. |
| Queda do WOLF antes de confirmar Variação | Um parecer, reserva incerta, consulta pendente e saldo 1. | Após resolução explícita, Variação refeita em processo local com o mesmo par histórico. Saldo final 0. |
| Queda do WOLF após confirmar Variação | Dois pareceres e uma resposta persistidos. | Apenas consolidação e aprovação, sem outro despacho. Saldo final 1. |

Os quatro cortes do WOLF foram `SIGKILL` nas fronteiras do commit do **recibo**, depois da reserva e do retorno do servidor. A saída 137 é exigida em cada corte. As quatro rodadas terminaram com dois pareceres confirmados, uma única resposta histórica, cinco achados e aprovação. Nenhuma confirmação foi reenviada. Nos dois cortes antes do commit houve recomputação de trabalho já executado, sem restituição de saldo.

Os três testes de falha no servidor ou no protocolo consumiram duas reservas cada um. Nenhum disparou a alternativa. A prova diferencia os motivos por telemetria restrita. A central 0.6.0 registra os três como `rejeitada`. O cancelamento ACP de um turno difere da ação de cancelar a rodada inteira. A prova não demonstra recuperação de sessões remotas ou semântica de execução única.

## Regressão da Issue #1

A revisão usa três CSV. A coleta de referência teve ensaio separado com a [fixture original](../../fixtures/estudo-001.json), o [verificador A/BR](../../ensaios/hermes_001/comparar.py) e os mesmos seis critérios. Repetimos **A** nesta série. O volume do runtime foi verificado pelo controlador e não foi montado em A. Os dados de BR permanecem os da [tabela original](001-executor.md).

| Critério | Executor mínimo nesta execução |
| --- | --- |
| Retomada | Três rodadas com 11 leituras, dez resultados únicos, nove conhecidos, dois zeros, um ausente, sem reler o prefixo confirmado. |
| Repetição | Reenvio com zero novas leituras. |
| Isolamento | Mesmo identificador, 4 em alpha e 81 em beta. A consulta cruzada foi negada. |
| Permissões | Quatro recusas no conector, incluindo a tentativa direta e a induzida. Nenhuma gravação aceita. |
| Falha persistente | 12 leituras, três tentativas em i05, lote parcial, uma ausência e uma falha. |
| Interrupção durante a gravação | Antes do commit, reinício em i05 e 11 leituras. Depois, reinício em i06 e dez leituras. Sem duplicação de confirmados. |

Perdendo o 429 de i05 antes da primeira gravação da resposta, as tentativas ocorreram em 0, 4 e 7. O reinício em 1 conservou a reserva e adiou a próxima leitura até 4. O segundo 429 em 4 adiou a terceira leitura até 7. Perdendo o último 429, os instantes foram 0, 3 e 6. Nos dois casos, 12 leituras, resultado parcial e nenhuma quarta tentativa. São instantes lógicos, com espera de três segundos conhecida pelo conector sintético.

## Reprodução

Usar a [preparação fixada da Issue #1](../pesquisa/hermes-001.md#reprodução) com o mesmo arquivo do Hermes Agent v1.0.2, commit `750c82d8c6ea29fe0d431cd71d4baef86692eb64` e SHA-256 `59492b2b1db24563ed8597791d257ff09f4eb88da4789284d1061c919efed119`. O [preparador](../../ensaios/hermes_001/preparar.py) só inclui o extra `acp` nesta modalidade. São 77 wheels em vez dos 76 da comparação de Kanban. O [SDK Python 0.9.0](https://pypi.org/project/agent-client-protocol/0.9.0/) corresponde ao SHA-256 `06911500b51d8cb69112544e2be01fc5e7db39ef88fecbc3848c5c6f194798ee` do lock. A licença do SDK é Apache-2.0. A [licença do Hermes](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/LICENSE) é MIT. Não distribuímos esses arquivos. Rever as licenças transitivas e condições de acesso e cobrança antes de qualquer adoção.

Com Python 3.12 ou posterior no host e as duas imagens Linux locais indicadas nos scripts, executar em ambiente descartável a partir da raiz do checkout. Só a obtenção do arquivo público e dos wheels requer rede. A instalação ocorre offline. O controlador preserva o arquivo de entrada e remove os volumes criados na execução normal.

```powershell
$arquivo = Join-Path ([IO.Path]::GetTempPath()) ("hermes-" + [guid]::NewGuid().ToString("N") + ".tar.gz")
Invoke-WebRequest -Uri 'https://codeload.github.com/NousResearch/hermes-agent/tar.gz/refs/tags/v1.0.2' -OutFile $arquivo
python -I -B -S ensaios/hermes_acp/prova.py --archive $arquivo
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes A
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes A --loss-only
python -I -B -S ensaios/validar.py --comparar
```

Na execução registrada, separamos as fases `verificar`, `baixar` e `instalar` com `--acp` em um único volume descartável. O [controlador](../../ensaios/hermes_acp/prova.py) recebeu esse volume em `prova(runtime)`. Para as duas séries de A, usamos `--runtime` em lugar de `--archive` para evitar novo download. As únicas entradas no Hermes foram o runtime verificado, o programa do servidor, as regras de análise e as mensagens do turno. O aplicativo foi gerado com o [empacotador local](../../ensaios/empacotar.py).

A série de quinze rodadas e a sondagem foram executadas em duas chamadas do controlador com o mesmo volume de dependências. O comando acima reúne as duas. O volume do runtime e os volumes de estado foram descartados. O SHA-256 do aplicativo WOLF testado é `70970ca262a623d0067e54d761ac97d2b2bdd70e42cadc3980f6f49686536c78`. O [teste do ZIP no Windows](../../ensaios/verificar_kit.py) restaurou a cópia cifrada com uma consulta pendente e exportou os cinco achados.

A suíte de 257 casos teve 247 aprovações no Linux e dez casos específicos de CNG ignorados nessa plataforma. Os dez passaram no Windows nas suítes de [cifra](../../tests/test_cifra.py) e [cópia protegida](../../tests/test_cofre.py). Os [11 testes do cliente](../../tests/test_cliente_hermes.py) e os [três testes do controlador](../../tests/test_prova_hermes.py) passaram nos dois sistemas. São contagens sobrepostas. Os testes unitários usam mensagens em memória. A série de 16 rodadas em Docker é adicional.

## Condições para rever a proposta

Para incorporar outro executor, exigir um identificador de runtime e revisão vinculado ao recibo, distinguir cancelamento confirmado de resposta inválida e de perda de conexão, medir uma tarefa de interpretação com gabarito independente e testar o efeito de interrupções com o provedor pretendido em ambiente autorizado. Um executor externo só se justifica por ganho observado em acertos, tempo ou trabalho de revisão. Este teste não compara qualidade de IA, tokens faturados, contas, capacidades do gateway nem o produto completo de terceiros.
