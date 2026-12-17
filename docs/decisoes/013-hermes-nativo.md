# Decisão 013 · Hermes por especialista

**Estado — proposta** · 12/12/2026 · WOLF 0.10.0 sobre `c7f533f` com alterações locais.

## Escolha

Preservar o [executor mínimo para coletar os dados](001-executor.md) e a central local sem dependência do Docker. Oferecer o Hermes como executor opcional de um parecer, por especialista, no [laboratório descartável](../guia-laboratorio.md). O laboratório resolve uma limitação da [prova anterior](009-hermes-acp.md). Quem publicava a equipe não conseguia distinguir, no perfil, o ACP interno de um servidor Hermes escolhido pelo roteiro.

A [documentação pública do OpenBot](../pesquisa/openbot.md#provedor-e-modelo-por-agente) motivou a escolha independente por agente. O WOLF implementa seu próprio controle de versões, reservas e recibos. Não executamos o OpenBot nem incorporamos seus componentes. O ensaio identifica [Hermes Agent v1.0.2 e SDK Python ACP 0.9.0](../pesquisa/hermes-acp-contrato.md#origem-e-alcance), com [licenças e limites de uso registrados](../pesquisa/hermes-acp-contrato.md#licenças). O ZIP contém o código do WOLF e os exemplos. A preparação obtém as dependências separadamente. As condições de redistribuição de todas as dependências e o uso de provedores comerciais continuam fora desta validação.

## Como a escolha chega ao agente

1. A [publicação](../../packages/agents/times.py) fixa versão, provedor principal, alternativa, regra, prazo e triagem por especialista. O [painel](../pesquisa/painel-hermes.md) só oferece Hermes quando a [central do laboratório](../../ensaios/hermes_acp/central.py) concede o canal. A equipe inicial usa Integridade local, Variação pelo Hermes e três tentativas no total.
2. O laboratório verifica os três CSVs e fixa as duas projeções permitidas. A consulta histórica contém somente uma referência interna e duas observações conhecidas. Uma nova sessão do Hermes recebe uma projeção por turno. O canal não aceita outro conjunto de dados. Mudar de projeto ou restaurar uma cópia não transfere a autorização.
3. A [fila](../../packages/orchestration/fila.py) confere a autorização e o [coordenador](../../packages/agents/analise.py) exige uma base aprovada e reserva o turno antes de enviá-lo. Sem o canal, um lote com Hermes como próximo executor obrigatório é recusado antes da primeira reserva. Um passo local independente continua disponível. Ao reabrir, os recibos podem ser consultados e uma revisão pronta pode ser aprovada sem canal.
4. A [ponte](../pesquisa/ponte-hermes.md) inicia um contêiner Linux efêmero, sem rede e sem acesso ao projeto. O [servidor ACP direto](../../ensaios/hermes_acp/servidor.py) usa o agente Python do Hermes com a inferência substituída por regras sintéticas. O cliente verifica sessão, pedido, resposta, fechamento e auditoria. O [recibo](../../packages/core/execucao.py) registra `hermes-acp`, revisão `750c82d8c6ea29fe0d431cd71d4baef86692eb64` e modelo `custom:synthetic`. A triagem local é identificada em separado.
5. A supervisão decide como tratar uma reserva incerta. Uma resposta tardia, cancelada, incompleta ou de um processo com falha impede o reenvio automático. A [política de alternativa](../../packages/agents/roteamento.py) exige saldo e conserva capacidade para a próxima etapa. O projeto armazena os registros do WOLF. A execução externa pode ter ocorrido mesmo quando o recibo não chegou.

## Rodadas em contêineres

A [matriz](../pesquisa/ensaio-hermes-nativo.md) usou o mesmo [controlador](../../ensaios/hermes_acp/prova.py) e os mesmos [três relatórios](../../fixtures/catalogo-base.csv) em cada rodada. Foram 30 leituras sintéticas no preparo de cada projeto. Na sequência o [operador](../../ensaios/hermes_acp/operador.py) tratou qualquer nova consulta ao conector ou reimportação como erro. Os processos do WOLF reabriram o volume da rodada. O Hermes só viu o volume de dependências em modo de leitura, os dois módulos do ensaio e as mensagens permitidas.

| Configuração | Rodadas | Resultado observado |
| --- | ---: | --- |
| Dois especialistas no ACP interno | 3 | Três revisões concluídas com dois recibos cada |
| Dois especialistas no Hermes | 3 | Mesmos achados, prioridades, marcas e saldo do controle |
| Local com Hermes, Hermes com processo | 2 | As duas ordens preservaram a consulta histórica |
| Omissão, cancelamento e queda depois do fim do turno | 3 | Três bloqueios, primeiro recibo preservado, saldo de uma tentativa, nenhuma troca automática |
| Corte antes ou depois do commit do recibo em cada especialista | 4 | Quatro conclusões após reabertura, com intervenção nos dois casos incertos |
| Sondagem de configuração no servidor direto | 1 | A resposta à opção não alterou o modelo verificado. Revisão concluída |

Das 16 rodadas, 13 chegaram a uma aprovação sintética com dois pareceres confirmados, cinco achados, uma divergência entre sugestão e marca de referência e 36 combinações avaliadas. As três restantes pararam na falha prevista. Foram observados 23 turnos no servidor Hermes. A auditoria de cada turno exigiu uma chamada simulada e zero ferramentas, bancos, processos auxiliares ou conexões monitoradas. A [sondagem local de IPv6](009-hermes-acp.md#isolamento-observado) permaneceu bloqueada.

| Soma das durações registradas dos dois especialistas | Rodada 1 | Rodada 2 | Rodada 3 | Mediana |
| --- | ---: | ---: | ---: | ---: |
| ACP interno | 2.287 ms | 1.090 ms | 769 ms | 1.090 ms |
| Servidor isolado do Hermes | 39.546 ms | 31.078 ms | 24.943 ms | 31.078 ms |

A medição inclui o arranque por turno, protocolo e triagem. Exclui o preparo das dependências, a coleta e a supervisão. O maior pico reportado pelo processo do Hermes foi 190.884 KiB. A máquina executava outros testes. São três pares de observações de desenvolvimento, com ordem alternada, sem controle exclusivo da carga. O primeiro aplicativo da série tinha SHA-256 `25086b54692bfa8da1cc391ae66ede46a81eef020653b6e663687d4aedf98dd3`. O controlador recompõe o aplicativo por rodada e houve edições locais durante a série. Os tempos não são uma medição exclusiva do binário final.

O cálculo sintético produziu resultados iguais com mais tempo no Hermes. A integração permite testar a troca e o isolamento do executor. Para esta tarefa o caminho local continua preferível. Não há medição de qualidade de linguagem, cobrança, produtividade de pessoas ou superioridade sobre outros produtos.

## Cortes repetidos no aplicativo final

O aplicativo do kit local, SHA-256 `f52ab95d0491473e7fc90f7a35c9e10ff397f880bbe9f78019325c7a90286a9b`, passou por nova série de quatro cortes com o mesmo volume de dependências. Em cada caso o operador recebeu a resposta e foi encerrado com código 137 junto ao commit do recibo. A reserva já estava confirmada. Cada reinício usou o volume do respectivo projeto.

| Especialista interrompido | Ponto | Sequência registrada | Saldo |
| --- | --- | --- | ---: |
| Integridade | Antes do commit | Hermes incerto, local confirmado, Hermes confirmado | 0 |
| Integridade | Depois do commit | Hermes confirmado, Hermes confirmado | 1 |
| Variação | Antes do commit | Hermes confirmado, Hermes incerto, processo confirmado | 0 |
| Variação | Depois do commit | Hermes confirmado, Hermes confirmado | 1 |

Nos cortes anteriores ao commit, o roteiro precisou resolver explicitamente a incerteza. Depois do commit, nenhuma tentativa confirmada foi reenviada. As quatro rodadas concluíram as 36 comparações e mantiveram dois pareceres únicos. A garantia demonstrada cobre o registro local. Uma falha entre a chamada e a confirmação pode consumir trabalho externo sem um recibo correspondente.

## Regressão da Issue #1

A comparação de coleta foi repetida com o [contrato original](../estudo-001.md), a [fixture inalterada](../../fixtures/estudo-001.json) e o [verificador](../../ensaios/hermes_001/comparar.py). A usa o [executor mínimo](../../wolf_engine.py). BR usa o agente e o Kanban do Hermes com o [adaptador de reserva antecipada do WOLF](../../ensaios/hermes_001/worker.py) e um provedor roteirizado. Cada reinício montou o mesmo volume de estado de seu projeto. Os exemplos de catálogo da interface pertencem a uma prova distinta.

| Caso | A | BR |
| --- | --- | --- |
| 429 temporário, três rodadas | 11 leituras por rodada, zero chamadas de modelo | 11 leituras por rodada, 13 chamadas simuladas |
| Reenviar a mesma tarefa | Zero leituras adicionais | Zero leituras e chamadas de modelo adicionais |
| Mesmo identificador em dois projetos | Alpha preservou 4, beta obteve 81 | Mesmos valores e isolamento |
| Permissões | Quatro recusas no conector | Duas recusas no conector, escrita e shell recusados pelo agente |
| Falha persistente | 12 leituras, três tentativas de i05, lote parcial | 12 leituras, 15 chamadas simuladas, mesmo lote parcial |
| Antes e depois do commit de i05 | 11 leituras antes e dez depois, retomada por i05 e i06 | Mesmas retomadas, com 12 e 11 chamadas simuladas |

Nos seis cenários, nenhum item confirmado foi relido ou duplicado. A leitura de i05 ainda sem recibo pôde ocorrer duas vezes. Os resultados distinguem zero, valor ausente e leitura com falha. A confirmação de resultados e a reserva das tentativas são garantias separadas.

**Perda da resposta HTTP 429 antes da gravação.** Na perda da primeira resposta, os instantes de consulta a i05 foram 0, 4 e 7 em A e 0, 7 e 10 em BR. No instante 1, o cartão de BR ainda estava ocupado. Em 4, o agente recuperou a posse e iniciou a nova espera. Na perda da terceira resposta, ambos consultaram em 0, 3 e 6 e reconheceram o limite em 10. Cada caso teve 12 leituras e dez resultados únicos. BR registrou 14 e 15 chamadas simuladas, respectivamente. O verificador conferiu as chamadas físicas, incluindo as que antecederam a interrupção. Não ocorreu uma quarta tentativa.

| Executor | Soma dos três processos por rodada, em ms | Mediana, em ms | Maior RSS por rodada, em KiB |
| --- | --- | ---: | --- |
| A | 3.541,89 · 3.009,41 · 3.013,84 | 3.013,84 | 26.272 · 26.288 · 26.288 |
| BR | 62.702,77 · 68.366,73 · 56.849,37 | 62.702,77 | 199.612 · 203.504 · 203.244 |

Aplicamos o [mesmo método de medição](001-executor.md#consumo-de-a-e-br-na-nova-série). Os tempos incluem importações e persistência e excluem a criação dos contêineres e as esperas do relógio lógico. Os ensaios ocorreram em horários diferentes, com outros processos ativos. Os números descrevem estas execuções locais e não isolam o custo da reserva. A série histórica continua disponível na decisão 001.

Use os comandos abaixo para repetir a coleta. BR reutilizou o volume de dependências já verificado com ACP, montado somente para leitura. Os comandos de reprodução que usam `--archive` preparam as dependências do Kanban em cada chamada e dispensam manter um volume entre as séries.

```powershell
python -I -B -S ensaios/hermes_001/comparar.py --modes A
python -I -B -S ensaios/hermes_001/comparar.py --modes A --loss-only
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes BR
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes BR --loss-only
```

## Migração e distribuição

O índice passa a 15 ou 16 na primeira reserva de equipe desta versão ou na publicação de uma equipe com Hermes, mesmo como alternativa. O número par indica projeto protegido. A primeira marca humana em uma revisão antiga consolidada, sem nova reserva, mantém o patamar da versão 0.9. [Guarde uma cópia antes de atualizar](../recuperacao.md).

- [Migração de execução](../../ensaios/migracao_execucao.py) de 0.6, 0.7, 0.8 e 0.9. Quatro cenários por versão, com e sem proteção, com e sem base. Todos preservaram 20 ou 30 itens, passaram por dois cortes, restauração e verificação do SQLite, sem releitura. As origens 0.8 e 0.9 foram repetidas com o aplicativo final.
- [Equipes de 0.4](../../ensaios/migracao_times.py) e [consultas de 0.5](../../ensaios/migracao_consultas.py) mantiveram 20 e 30 confirmações. A [conferência de 0.8](../../ensaios/migracao_conferencia.py) preservou os dois pareceres e mudou o índice de 10 para 12 apenas no commit da primeira marca.
- [Seis interrupções de conferência](../../ensaios/cortes_conferencia.py) mantiveram uma aprovação, dois pareceres e zero releituras e reclassificações. Os [dez cortes encadeados](../../ensaios/cortes_encadeados.py) preservaram uma aprovação por série, tentativas nos instantes 10, 14 e 17 e a diferença entre histórico conhecido e histórico que falhou.
- [Dez cortes em equipes com base e triagem](../../ensaios/cortes_equipes.py) atingiram a reserva, o retorno e o recibo de cada especialista do ACP interno. Seis exigiram resolução e uma única alternativa, com saldo final zero. Os outros quatro terminaram com saldo um. Todos produziram cinco achados e uma resposta ao pedido histórico.

Em Linux, Python 3.12.12 e SQLite 3.46.1, a suíte executou 363 testes com sucesso e pulou dez de criptografia do Windows. As 18 combinações de modo, adaptador e repetição terminaram. Em Windows, Python 3.12.10 e SQLite 3.49.1, 41 testes passaram, incluindo os dez nomes exatos pulados no Linux. Outros 11 testes da central e distribuição passaram também no Windows. São 373 testes distintos nas duas plataformas. As provas de Docker com Hermes usaram Python 3.14.10 e SQLite 3.46.1.

| Artefato | SHA-256 |
| --- | --- |
| WOLF-0.10.0.zip, 7 arquivos | `5dbb9498692badf8325989df11b65a1a15c8eb4ee094a740f9d131250106dbfc` |
| WOLF-0.10.0-laboratorio.zip, 53 arquivos | `ca40becbd1f40329ac943eeb2038814750e9a951191564f25cd1b799ba2dcef2` |

O [kit local](../../ensaios/verificar_kit.py) restaurou uma cópia cifrada, retomou uma consulta e exportou os resultados. A [demonstração](../../ensaios/preparar_demonstracao.py) foi verificada em Tk oculto sobre uma cópia. Os roteiros de janela, acessos, consultas e equipes passaram. No laboratório, o comando `--obter` baixou a distribuição pública e as 77 wheels, verificou os hashes e concluiu a rodada mista com saldo um e nenhuma releitura. A imagem já estava presente. A obtenção da imagem em uma máquina limpa foi testada apenas com simulação.

Após aprimorar o guia, os únicos arquivos alterados no ZIP do laboratório foram o texto e a lista de resumos. A [verificação da janela extraída](../../ensaios/verificar_laboratorio.py) do ZIP final reutilizou o volume de dependências verificado. Executou o passo local, o turno real do servidor Hermes com inferência simulada, marcou cinco prioridades, aprovou, recalculou as 36 combinações com topo três e reabriu o banco sem canal. Uma primeira versão do verificador dependia do caminho de importação do checkout. O gerador passou a rodar em outro processo antes da abertura da janela.

## Reprodução

Em ambiente local descartável, com Docker Linux e as imagens indicadas nos roteiros, use uma pasta de saída nova. A variável `$arquivo` aponta para o arquivo oficial conferido conforme a [preparação](009-hermes-acp.md#reprodução). Os testes com esse arquivo baixam dependências públicas. Os demais testes locais independem de fornecedores de IA.

```powershell
python -I -B -S ensaios/validar.py --comparar
python -E -s -B -S -m unittest -v tests.test_hermes_nativo tests.test_ponte_hermes tests.test_prova_hermes tests.test_central_hermes tests.test_kit_laboratorio tests.test_cifra tests.test_cofre
python -I -B -S ensaios/hermes_acp/prova.py --archive $arquivo
python -I -B -S ensaios/cortes_equipes.py --consultas --triagem
python -I -B -S ensaios/cortes_conferencia.py
python -I -B -S ensaios/cortes_encadeados.py
python -I -B -S ensaios/migracao_execucao.py WOLF-0.9.0.pyzw
python -I -B -S scripts/empacotar.py WOLF-0.10.0.zip
python -I -B -S ensaios/verificar_kit.py WOLF-0.10.0.zip
python -I -B -S ensaios/empacotar_laboratorio.py WOLF-0.10.0-laboratorio.zip
python -I -B -S ensaios/verificar_laboratorio.py WOLF-0.10.0-laboratorio.zip --arquivo $arquivo
```

Na execução registrada, o controlador recebeu o volume preparado com o extra ACP. A segunda passagem chamou apenas as quatro combinações de `CORTES` em [rodada](../../ensaios/hermes_acp/prova.py). O comando da matriz completa acima inclui os mesmos quatro casos. O [roteiro da 0.9](012-conferencia.md) lista os demais comandos de migração e as verificações da interface.

## Critério para ampliar o uso

O laboratório separa a escolha do executor, o modelo de inferência e a regra de triagem. Ainda faltam uma tarefa de interpretação com referência independente, medições de custo e qualidade em ambiente autorizado, revisão das condições de cada provedor e validação operacional por usuários. A Nova Estrela permanece fora do núcleo. Não foram conectados sistemas empresariais, instalados serviços permanentes ou publicados dados.
