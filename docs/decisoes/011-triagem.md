# Decisão 011 · Triagem por especialista

**Estado — proposta** · 12/12/2026 · WOLF 0.8.0 · árvore local sobre `c7f533f`

## Escolha para a central

Manter o [executor mínimo A](001-executor.md) na coleta e oferecer **triagem opcional por especialista** na revisão. Se a equipe já conhece a definição de impacto usada nesta prova, a regra explícita foi a melhor escolha. Bayes e vizinhos mais próximos ficam disponíveis para ensaiar outras hipóteses. A configuração inicial continua desligada. A política de prioridade não pertence ao núcleo de recuperação.

A pergunta prática era quantos casos críticos o supervisor encontraria se começasse pelos dez primeiros achados. A [avaliação independente](../pesquisa/avaliacao-triagem.md) fixou 15 críticos em 30 achados sintéticos e mudou a ordem quatro vezes. É a mesma população em todas as permutações.

| Integridade e Variação | Críticos entre os dez primeiros, em média | Críticos marcados entre os 15 | Normais marcados como altos |
| --- | ---: | ---: | ---: |
| Sem triagem | 4,5 | Sem classificação | Sem classificação |
| Bayes padrão e três vizinhos | 9 | 15 | 3 |
| Bayes padrão e cinco vizinhos | 10 | 11 | 0 |
| Regra de impacto nas duas etapas | 10 | 15 | 0 |

A regra foi acrescentada como controle depois das 25 combinações originais. Ela reproduz o critério do gabarito, o que explica o resultado. Aumentar de três para cinco vizinhos fez quatro críticos receberem prioridade normal, apesar da melhora no topo. Até na melhor ordenação, cinco críticos ficaram fora dos dez primeiros. Por isso a mesa mantém todos os achados, as outras mudanças e a aprovação humana. O ensaio não mediu tempo poupado, custo monetário ou qualidade em dados empresariais.

## Execução e recuperação

1. O [catálogo de equipes](../../packages/agents/times.py) fixa regra de análise, executor, alternativa, prazo e método opcional por especialista. Publicar outra versão não muda a rodada em curso. A escolha do método independe da troca de executor.
2. A [revisão](../../packages/agents/analise.py) valida o parecer antes de classificar. Cada [método](../../extensions/local/triagem.py) recebe cópias das evidências autorizadas para a etapa e referências opacas. Os dois estimadores usam treino sintético fixo. A regra de impacto usa comparações explícitas. O classificador roda localmente, inclusive quando o parecer veio por ACP simulado.
3. A [validação da triagem](../../packages/orchestration/prioridades.py) exige uma resposta por referência, na ordem esperada, sem campos livres. Exceção, saída incompleta ou demora preservam o parecer válido sem atribuir prioridade. A tentativa registra `falha` ou `tempo`. O prazo é conferido na entrada e na saída. Uma chamada local em andamento pode consumir mais tempo até retornar. Não há nova tentativa só por falha dessa classificação.
4. O [recibo](../../packages/core/execucao.py) vincula o método e o resultado ao parecer. Na classificação confirmada, o registro inclui total e referências altas. As normais são reconstruídas por diferença. A reabertura verifica o recibo sem consultar o modelo. Uma reserva sem recibo continua consumindo orçamento e requer intervenção do supervisor antes da retomada.
5. A [mesa](../pesquisa/painel-triagem.md) e o [terminal](../uso-terminal.md#publicar-uma-equipe-de-revisão) mostram as prioridades altas primeiro e preservam a ordem entre empates. Achados manuais ficam sem classificação. A [exportação](../../packages/core/arquivos.py) de rodadas aprovadas com triagem acrescenta prioridade, método e estado. A [contagem de consumo](../../packages/agents/roteamento.py) separa os resultados da tentativa e da classificação. `modelo_ia` identifica o estimador selecionado, quando houver. A regra explícita não preenche esse campo.

A [prova integrada](../../ensaios/verificar_triagem_integrada.py) usou o aplicativo empacotado, uma fila mínima e SQLite em memória. As 36 combinações, incluindo regra e opção desligada, passaram nas quatro ordens. As 144 revisões preservaram os 30 achados e coincidiram com as prioridades e a ordenação do avaliador. Após copiar cada banco para uma nova conexão, houve zero reenvios e zero novas classificações. A prova rejeitou um resumo SHA-256 incorreto.

Nos [cortes de equipes](../../ensaios/cortes_equipes.py), executamos dez interrupções com base histórica e dez sem base. Para cada especialista, encerramos o processo antes e depois da reserva, após o retorno e antes e depois do recibo. Usamos o mesmo volume na retomada de cada caso. Em 12 situações de reserva sem recibo, o supervisor resolveu a incerteza e a alternativa consumiu a última tentativa. Nenhum parecer confirmado foi repetido ou reclassificado. Cada revisão recuperou cinco achados com base e quatro sem base. Uma execução que caiu antes do commit pode ter de refazer trabalho ainda sem confirmação.

Os [cortes encadeados](../../ensaios/cortes_encadeados.py) complementaram a série com duas sequências de cinco quedas, desde o 429 até a aprovação. Com base conhecida houve resposta sem alerta. Com base falha o resultado foi `sem_base`. Nas duas sequências houve uma aprovação, zero releituras e três tentativas nos instantes 10, 14 e 17. Ao todo foram 30 encerramentos de código 137, em três séries com descarte dos volumes ao final.

## Regressão da Issue #1

O [comparador](../../ensaios/hermes_001/comparar.py) agora permite testar A sem preparar as dependências do Hermes. Repetimos os [seis critérios](001-executor.md#seis-critérios-sob-o-mesmo-contrato) e as duas perdas do 429 em contêineres sem rede, Python 3.14.10 e SQLite 3.46.1. A [entrada original](../../fixtures/estudo-001.json) manteve SHA-256 `ef96400361338d08e84801d7c2b63c34f5a11a37e99acca7bab8f936f9677aba`.

| Cenário | Resultado observado em A |
| --- | --- |
| Retomar após 429 | Três repetições com 11 leituras cada, dez itens distintos, dois zeros e um ausente. Nenhuma releitura do prefixo nem chamada de modelo. |
| Reenviar | Zero novas leituras. |
| Isolar projetos | O mesmo ID manteve 4 em alpha e 81 em beta. |
| Negar operações | Quatro recusas no conector e nenhuma escrita na fonte. |
| Falha persistente | 12 leituras. O lote ficou parcial e a falha permaneceu distinta da ausência. |
| Interromper em i05 | Antes do commit, a retomada começou por i05 ainda sem confirmação, somando 11 leituras. Depois do commit começou por i06, somando dez. Nenhum confirmado relido ou duplicado. |

Perder o primeiro 429 antes do SQLite produziu tentativas nos instantes 0, 4 e 7. Na perda do último, 0, 3 e 6. Cada lote terminou parcial com 12 leituras, sem quarta tentativa. O [comparativo de Kanban](001-executor.md#seis-critérios-sob-o-mesmo-contrato) e o [ensaio do Hermes por ACP](010-execucao.md) permanecem históricos. Esta série não mediu Hermes nem OpenBot. Não há evidência de superioridade geral.

## Atualização, kit e reprodução

**Faça uma [cópia](../recuperacao.md) antes de publicar uma equipe com triagem ou processar uma equipe na 0.8.** A primeira publicação com método ou a primeira reserva da versão atual promove o projeto para o formato 9, ou 10 com controle de acesso, na mesma transação. Isso inclui a reserva de uma revisão antiga sem triagem. Para voltar à versão anterior é necessário usar a cópia anterior em pasta separada. As operações posteriores à cópia ficam de fora.

| Origem | Confirmações sintéticas preservadas | Resultado |
| --- | ---: | --- |
| [0.4.0](../../ensaios/migracao_times.py) | 20 | Duas rodadas, quatro achados iguais, configuração publicada preservada. |
| [0.5.0](../../ensaios/migracao_consultas.py) | 30 | Um corte antes do commit conservou o índice 4. A versão antiga recusou o índice 10. |
| [0.6.0](../../ensaios/migracao_execucao.py) | 100 | Formatos 3 e 5 para 9, 4 e 6 para 10. |
| [0.7.0](../../ensaios/migracao_execucao.py) | 100 | Formatos 7 e 8 para 9 e 10, com e sem base. |

A bateria no Windows preservou as 250 confirmações sem releituras. Nas duas últimas origens foram quatro cenários por versão, dois encerramentos abruptos por cenário e oito restaurações no total. As verificações do SQLite passaram. Essas contagens são de ensaios independentes e não indicam 250 produtos diferentes.

O [empacotador](../../scripts/empacotar.py) gerou dois ZIPs idênticos. Foram verificados os sete arquivos do kit, as somas internas e a igualdade do guia com o [documento de uso](../guia-local.md). O kit exige Python 3.12 com Tk no Windows. A prova de cópia cifrada usa CNG do Windows. O aplicativo não inclui o servidor Hermes, credenciais, assinaturas ou modelos generativos.

| Arquivo | Bytes | SHA-256 |
| --- | ---: | --- |
| WOLF.pyzw | 110991 | `319365dde61df74b68a5a7c431176ac8040890bc90b1de9423dbaa5896c151e3` |
| WOLF-0.8.0.zip | 117121 | `caa9a1dbb8000800a7c084b475ad7f870cac1d1bb07e4d6ef59152dd327d8c59` |

O [teste do kit](../../ensaios/verificar_kit.py) recuperou a consulta pendente, conferiu o recibo original e exportou cinco achados após restaurar a cópia cifrada. A queda histórica de 8 para 2 em SKU-006 saiu com prioridade alta, método `vizinhos:k3` e triagem confirmada. A [demonstração](../../ensaios/preparar_demonstracao.py) conserva 30 itens, a primeira rodada com aprovação simulada e uma consulta pendente na segunda. A verificação em janela oculta de uma cópia concluiu essa rodada com cinco achados, uma tentativa de saldo e zero reenvios. Os roteiros de Tk também passaram para a mesa, equipes, acessos e janela principal.

A [suíte](../../ensaios/validar.py) reuniu 313 testes distintos. Passaram 303 no Linux com Python 3.12.12 e SQLite 3.46.1. Os dez específicos do Windows, ignorados no Linux, passaram entre os 29 da seleção Windows com Python 3.12.10 e SQLite 3.49.1. A [comparação da missão integrada](../../ensaios/sistema.py) executou 18 combinações de modo, adaptador e repetição. Durante o desenvolvimento corrigimos a dependência de triagem nos processos reduzidos e o uso de dois relógios diferentes no mesmo teste da CLI. O bloqueio por regressão do relógio permanece ativo.

Para reproduzir em uma cópia descartável sem credenciais e com imagens locais do Docker disponíveis, use os comandos abaixo. As séries de coleta e cortes executam sem rede. A verificação da triagem integrada exige o resumo do programa desta distribuição.

```powershell
python -I -B -S ensaios/validar.py --comparar
python -I -B -S ensaios/hermes_001/comparar.py --modes A
python -I -B -S ensaios/hermes_001/comparar.py --modes A --loss-only
python -I -B -S ensaios/cortes_equipes.py --consultas --triagem
python -I -B -S ensaios/cortes_equipes.py --triagem
python -I -B -S ensaios/cortes_encadeados.py
python -I -B -S ensaios/avaliar_triagem.py
python -I -B -S ensaios/verificar_triagem_integrada.py --sha256 319365dde61df74b68a5a7c431176ac8040890bc90b1de9423dbaa5896c151e3
```

No Windows, use os aplicativos originais anteriores nos argumentos dos testes de migração. Os roteiros verificam os respectivos resumos. A geração abaixo conserva a pasta de treino para uso manual.

```powershell
python -E -s -B -S -m unittest -v tests.test_processo.ProcessoTest.test_worker_em_zipapp_sem_checkout tests.test_acp.AgenteACPTest.test_zipapp_isolado_sem_checkout tests.test_prioridades tests.test_cifra tests.test_cofre
python -I -B -S ensaios/migracao_times.py WOLF-0.4.0.pyzw
python -I -B -S ensaios/migracao_consultas.py WOLF-0.5.0.pyzw
python -I -B -S ensaios/migracao_execucao.py WOLF-0.6.0.pyzw
python -I -B -S ensaios/migracao_execucao.py WOLF-0.7.0.pyzw
python -I -B -S ensaios/verificar_consultas.py
python -I -B -S ensaios/verificar_times.py
python -I -B -S ensaios/verificar_acessos.py
python -I -B -S ensaios/verificar_janela.py
$area = Join-Path ([IO.Path]::GetTempPath()) ("wolf-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $area
$kit = Join-Path $area "WOLF-0.8.0.zip"
python -I -B -S scripts/empacotar.py $kit
python -I -B -S ensaios/verificar_kit.py $kit
python -I -B -S ensaios/preparar_demonstracao.py (Join-Path $area "treino") --verificar-janela
```

O escopo validado é local e sintético. A prioridade de uma operação real depende do critério adotado pela organização. Provedores externos exigem avaliação separada de acesso, custos, tratamento de dados e licença. Nenhuma integração empresarial foi ativada.
