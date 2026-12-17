# Decisão 018 · Comparar revisões do mesmo par de relatórios

**Estado — proposta** · 12/12/2026 · WOLF 0.15.0 · [Issue #1](001-executor.md) · [Decisão anterior](017-lote.md)

## Decisão

Manter o executor mínimo na coleta. Permitir que uma equipe de especialistas confira os mesmos relatórios com outra configuração. A supervisão pode comparar os resultados gravados e recuperar uma mudança omitida. Cada inclusão exige uma decisão explícita. A prioridade anterior serve de referência e a nova aprovação continua independente.

A motivação foi uma pergunta do operador. Depois de trocar uma regra, como saber qual alerta importante sumiu sem consultar novamente a fonte? O [painel](../pesquisa/painel-rodadas.md) e o [comando de comparação](../uso-terminal.md#comparar-rodadas-gravadas) mostram os itens, os motivos, as bases históricas, as prioridades, os executores escolhidos e efetivos e o consumo das duas rodadas.

## Resultados em três rodadas

Na [avaliação com incidentes conhecidos](../pesquisa/avaliacao-rodadas.md), usamos dois relatórios aprovados com vinte identificadores, doze mudanças e oito incidentes sintéticos. A mesma prova foi repetida três vezes em ordens diferentes. Os rótulos ficaram fora do aplicativo. A supervisão foi simulada.

| Rodada | Integridade e Variação | Achados | Incidentes detectados | Falsos positivos |
| --- | --- | ---: | ---: | ---: |
| 1 · Referência aprovada | Cadastro e Limiar, ambos locais | 7 | 5 | 2 |
| 2 · Controle aprovado | Mesmas regras, ACP simulado e processo separado | 7 | 5 | 2 |
| 3 · Candidata | Cobertura e Robusto, nos executores da rodada 2 | 6 | 4 | 2 |
| 3 · Após inclusão de i03 | Mesmos pareceres e uma inclusão manual | 7 | 5 | 2 |

A troca exclusiva dos executores manteve todos os achados e motivos. A mudança de regras produziu seis divergências. Cinco itens só apareceram em uma das duas seleções e um mudou de motivo. Duas prioridades humanas altas ficaram fora da candidata. A supervisão recuperou o incidente i03 e deixou de fora i04, uma entrada programada. Copiar ambas as prioridades acrescentaria um falso positivo. Dois incidentes ficaram fora dos achados das três rodadas avaliadas. A comparação depende do que as rodadas já encontraram.

A preparação fez 36 leituras e as três rodadas usaram seis reservas por repetição. Comparar, incluir e reabrir não consumiu novas leituras nem pareceres. A mediana para comparar as rodadas 1 e 3 foi 196,623 ms neste ambiente. As repetições mudam a ordem das linhas, sem aumentar o número de incidentes independentes.

## Contrato da comparação

- A [fila](../../packages/orchestration/fila.py) valida a sessão, o projeto e a sequência de revisões do par. A referência precisa ser anterior e aprovada. A candidata precisa estar em revisão ou aprovada. O painel envia os dois pedidos para detectar mudanças entre a seleção e a consulta.
- A [projeção](../../packages/orchestration/rodadas.py) reúne por identificador os achados presentes em pelo menos uma das rodadas. Preserva zero, ausência, falha e item fora do relatório. Uma marca humana faltante não expressa discordância. Uma alta ausente exige prioridade humana alta na referência e nenhum achado na candidata.
- A comparação expõe diferenças de base. Se uma equipe teve acesso a outra referência histórica, atribuir a divergência ao provedor seria precipitado. O tempo soma apenas tentativas medidas. Uma duração desconhecida permanece distinta de zero.
- Uma mudança omitida pode entrar na candidata se continuar disponível para inclusão e o prazo estiver vigente. A [revisão](../../packages/agents/analise.py) valida novamente o pedido. A inclusão manual fica sem prioridade e altera o pedido da candidata. Em projeto protegido, somente a supervisão pode decidir. Rodadas aprovadas permanecem fechadas.

## Recuperação de decisões

Descobrimos uma falha ao interromper o processo logo após o commit. Na 0.14 a decisão sobrevivia, mas a auditoria geral podia conservar apenas o início da ação. Agora a conclusão da auditoria da supervisão e a decisão sobre a revisão são gravadas na mesma transação SQLite do índice do projeto. O início continua independente.

A [prova de cortes](../pesquisa/cortes-rodadas.md) usou um volume por versão e seis interrupções forçadas por volume, antes e depois dos commits de inclusão, marcação e aprovação. Na 0.14, as três decisões persistiram e faltaram as três conclusões. Na 0.15, persistiram as três decisões e as três conclusões. Após cada commit, o pedido anterior foi recusado. As duas versões preservaram vinte resultados e quatro recibos, sem novas consultas ou despachos.

Esta correção não reescreve o histórico anterior nem abrange todas as operações da fila. Ao encontrar uma linha de início isolada, [confira a rodada e o pedido](../recuperacao.md#atualizar-da-0140-para-a-0150) antes de repetir uma ação.

## Hermes em papéis diferentes

A [prova do laboratório](../../ensaios/verificar_laboratorio.py) usou o servidor ACP do Hermes v1.0.2 em contêiner descartável com inferência simulada. Na primeira rodada, Integridade rodou localmente e Variação no Hermes. Durante o turno ativo, um segundo processo conferiu o estado e cinco recusas. A equipe recebeu dois recibos e a supervisão aprovou a revisão.

Na segunda rodada, Integridade usou Hermes e deixou uma consulta histórica pendente. Reabrimos a fila sem esse canal. Variação respondeu pelo ACP simulado do WOLF. A comparação recuperou cinco achados comuns, nenhuma divergência e os provedores efetivos de cada etapa. Uma cópia restaurada sem o canal conservou os quatro recibos distintos e a mesma comparação. A prova bloqueou a leitura do conector durante toda a segunda rodada e uma nova inferência durante a comparação e a restauração.

A integração vale para os papéis e mensagens delimitados deste [laboratório](../guia-laboratorio.md). A preparação obtém a distribuição verificada. O ensaio não autentica um provedor comercial, não mede preço por token e não permite ao agente escolher ferramentas arbitrárias.

## Regressão da Issue 1

O [comparador](../../ensaios/hermes_001/comparar.py) repetiu a [série anterior](017-lote.md#regressão-da-issue-1) no [executor mínimo A](../../wolf_engine.py) e no [adaptador BR](../../ensaios/hermes_001/worker.py) sobre o Kanban do Hermes Agent v1.0.2, revisão `750c82d8c6ea29fe0d431cd71d4baef86692eb64`. BR inclui a reserva antecipada e a verificação da execução vigente implementadas pelo WOLF. Os controles B e B0 sem essas garantias permanecem na [decisão 001](001-executor.md).

Usamos a [fixture original](../../fixtures/estudo-001.json), um executor por vez, provedor simulado, Python 3.14.10 e SQLite 3.46.1 em Docker Linux. A [preparação](../../ensaios/hermes_acp/central.py) conferiu a distribuição e as dependências. Os contêineres de execução trabalharam sem rede, com um volume de estado por projeto mantido entre reinícios. Os tempos de espera são segundos lógicos.

| Cenário | A | BR |
| --- | --- | --- |
| Retomada após 429 transitório | Quatro confirmações antes da pausa. Nenhuma nova leitura em 2. i05 retomado em 3. Onze leituras em cada repetição. | Mesmas confirmações e prazos. Onze leituras e 13 chamadas simuladas ao modelo por repetição. |
| Reenvio do mesmo lote | Mesma tarefa e mesmos resultados, nenhuma leitura. | Mesmo cartão e mesmos resultados, zero leitura e zero chamada ao modelo. |
| Isolamento | i01 com valor 4 em alpha e 81 em beta. A leitura cruzada foi negada. | Mesmos valores e recusa. |
| Permissões | Quatro recusas no conector, sem gravação nem execução do comando sugerido pela entrada. | Duas recusas no conector e duas pelo agente. Nenhuma gravação ou comando executado. |
| 429 permanente | Doze leituras, i05 em 0, 3 e 6. Lote parcial. | Mesmos instantes, leituras e resultado parcial. Quinze chamadas ao modelo. |
| Corte no commit de i05 | Antes, onze leituras e retomada por i05. Depois, dez e retomada por i06. | Mesma contagem e mesmos itens de retomada. Doze e onze chamadas ao modelo, respectivamente. |

As duas alternativas tiveram dez resultados únicos por lote de alpha. Nenhum confirmado foi relido. A leitura repetida no corte anterior ao commit foi a do item ainda sem confirmação. O lote completo teve nove valores conhecidos, inclusive dois zeros, e uma ausência. O parcial teve oito conhecidos, uma ausência e uma falha explícita.

| Resposta 429 perdida antes da gravação | Tentativas de i05 em A | Tentativas de i05 em BR | Chamadas ao modelo em BR |
| --- | --- | --- | ---: |
| Primeira | 0, 4 e 7 | 0, 7 e 10 | 14 |
| Última | 0, 3 e 6 | 0, 3 e 6 | 15 |
| [Três seguidas](../../ensaios/hermes_001/perdas_seguidas.py) | 0, 4 e 8 | 0, 7 e 14 | 13 |

Em cada série foram doze leituras por alternativa e nenhuma quarta tentativa. As reservas sobreviveram à queda. Após uma perda com saldo, A iniciou a recuperação um segundo depois e BR após quatro segundos. Ambos aguardaram mais três segundos antes de repetir. Depois das três perdas, o reenvio em 12 para A e em 21 para BR não acrescentou chamadas.

| Retomada transitória | Tempo de A em ms | Pico de A em KiB | Tempo de BR em ms | Pico de BR em KiB |
| --- | ---: | ---: | ---: | ---: |
| 1 | 5.294,34 | 26.396 | 90.239,31 | 201.940 |
| 2 | 4.833,81 | 26.348 | 101.916,78 | 201.772 |
| 3 | 2.542,72 | 26.396 | 118.088,82 | 200.032 |

Cada linha soma os tempos informados por três processos e mostra o maior pico do trio. Houve outras verificações em paralelo no computador. Os números incluem a variação local e não estimam preço de API nem a latência de um modelo comercial. A dispensou o modelo em todos os casos, com os mesmos resultados e o mesmo orçamento de leituras. Esse é o motivo para mantê-lo na coleta sequencial.

O controlador desta série compartilhou a preparação do laboratório e chamou `trial` com e sem perda para cada alternativa e depois `prova` para as três perdas. Os comandos independentes abaixo permitem repetir os mesmos controles. O comparador individual dispensa as dependências opcionais do ACP.

### A posse e o histórico da tarefa

No [teste da rotina de renovação](../pesquisa/renovacao-hermes.md), a aquisição original durou três segundos lógicos. No instante 4, um processo local vivo obteve mais 900 segundos com o ajuste padrão. Com ajuste de cinco segundos, o vencimento foi para 9. Ao usar o rótulo `synthetic` de BR, mesmo um processo vivo com PID registrado perdeu a posse em 4. Nas cinco provas o Kanban recusou a conclusão pela execução anterior. O teste isolou a varredura de posses vencidas. Esse tempo não mede a recuperação do dispatcher inteiro. Preservamos a [conferência da execução vigente](014-concorrencia.md) a cada gravação do adaptador.

O [verificador de históricos](../pesquisa/integridade-historico.md) aceitou 24 sequências compatíveis e recusou 94 inconsistências sintéticas em memória. Em uma [segunda prova com o Kanban](../pesquisa/historico-real.md), um leitor independente conferiu uma cópia do SQLite depois de cada uma de seis execuções sobre o mesmo volume. O corte após a primeira chamada com 429 deixou quatro resultados e cinco reservas. A retomada em 4 agendou a tentativa para 7. Em 6 ainda havia cinco leituras. i05 foi consultado em 0, 7 e 10. Houve doze leituras e 14 chamadas ao modelo simulado. O reenvio em 11 nada acrescentou. Dez alterações isoladas em cópias em memória foram recusadas.

Uma reserva final sem recibo pode indicar interrupção antes do commit ou perda de um recibo depois dele. Se também faltar a evidência independente, um histórico incompleto pode ser indistinguível de um prefixo legítimo. O verificador é externo, não altera o Kanban nem autoriza tentativas. Sua conclusão se limita à consistência dos dados observados.

## Verificações da distribuição

A [suíte](../../ensaios/validar.py) executou 458 de 468 testes em Linux, com Python 3.12.12 e SQLite 3.46.1. Os dez casos omitidos passaram entre os 60 executados em Windows, com Python 3.12.10 e SQLite 3.49.1. Conferimos os nomes individualmente. São 468 testes distintos aprovados. As 18 execuções comparativas locais entre modo determinístico, central e delegado usaram onze leituras cada.

| Prova complementar | Observação |
| --- | --- |
| [Janela de comparação](../../ensaios/verificar_rodadas.py) | Tk 8.6.15, 103 achados em duas páginas. Recusa de pedido antigo e limpeza da tela após expiração da sessão. Mais sete roteiros de interface passaram no Windows. |
| [Concorrência](../../ensaios/disputa_revisoes.py) | Cinco operações recusadas durante o turno, outro par liberado. Com retorno normal ou interrupção, dois recibos finais e zero leitura adicional. |
| [Triagem integrada](../../ensaios/verificar_triagem_integrada.py) | 144 revisões, 36 combinações em quatro ordens. Nenhum reenvio ou nova inferência. |
| [Central](../../ensaios/cortes_central.py) | Seis cortes. Antes e depois do commit de resultado, onze e dez leituras. Após a perda do primeiro 429 persistente, tentativas em 0, 4 e 7. |
| [Cota](../../ensaios/cortes_cota.py) | Três séries de quatro cortes. Uma decisão e prazo 14 em cada série, vinte confirmações e zero releituras. |
| [Lote](../../ensaios/cortes_lote.py) | Com três cortes por cenário e nos controles contínuos, vinte confirmações em 21 leituras na falha transitória e dez em doze leituras na persistente. |
| [Compatibilidade](../../ensaios/compatibilidade_lote.py) | Projetos da 0.13 e da 0.14 retomados na 0.15 e reabertos nas respectivas versões de origem. Dez resultados, onze leituras, duas confirmações da equipe e índice 25. |
| [Execução](../../ensaios/migracao_execucao.py) e [treinos](../../ensaios/migracao_treinos.py) da 0.12 | Índices 19 a 22 migrados para 25 a 28. Sem releituras. Cada caso com treino preservou 255 confirmações e 42 achados. |

O [programa](../../packages/core/__init__.py) passou a 0.15.0. O executor dos pareceres permanece na 0.13.0. A troca da janela e da consulta não muda seu protocolo nem a identidade dos recibos.

## Edição portátil

O [gerador](../../ensaios/empacotar_portatil.py) reúne a central vazia e cinco exercícios. A edição verificada tinha 107 entradas, incluindo 75 arquivos SQLite. Conferimos o manifesto, o programa, a integridade e as chaves estrangeiras de cada banco. Os seis atalhos abriram as filas esperadas em cópia temporária com janelas ocultas, inclusive em caminho com espaços, `&` e `!`. A pasta padrão permaneceu intocada. A execução usou um controlador de teste e o aplicativo original. O duplo clique manual não foi avaliado.

Na [extração pelo Python](../historico.md#abrir-no-windows) todos os arquivos coincidiram byte a byte. O caminho relativo mais longo tinha 249 caracteres. O suporte do Explorador depende da instalação. Executamos também os dois blocos de PowerShell do [exercício](../uso-terminal.md#comparar-rodadas-gravadas) em outra cópia extraída. A inclusão de i03 reduziu as altas ausentes de duas para uma e conservou o saldo de uma tentativa.

A [prova com duas instâncias sucessivas do Tk](../pesquisa/painel-rodadas.md#reabertura-do-exercício-portátil-0150) repetiu a inclusão e reabriu a mesma pasta. A segunda instância encontrou sete achados na candidata e somente i04 no filtro de altas ausentes. A inclusão de i03 continuou manual, sem prioridade copiada. A diferença de origem explica por que o painel ainda mostra seis divergências.

| Arquivo Windows | SHA-256 desta geração |
| --- | --- |
| WOLF-0.15.0-coleta.zip | `0e381745b83ecd0fe4b8b907f944d81b1c7d13aea43ba5e3629aa9c5ae753c2d` |
| WOLF-0.15.0-laboratorio.zip | `6dd84c15d446c5a2c7a29d2e52ce92162cdd6934f2a46d042b390990a36dac26` |
| WOLF-0.15.0-lote.zip | `c8138693050fc8f59966babb30f23cd7bebc446566fe9b641d214e0cd1f871fb` |
| WOLF-0.15.0-portatil.zip | `4d606c6ede80b2922ed6ed638d58d70cdf336bc0901143d14190be09970ca869` |
| WOLF-0.15.0-treino.zip | `6b1198c6a4695435451e71a0ba547ba391454ad52cd5f838f494c6bc26a9adc9` |
| WOLF-0.15.0.pyzw | `636ba400d67f4133a9140a665487df3630e209778082fe2192d924b7a9371be5` |
| WOLF-0.15.0.zip | `74253404ac7f3a0a4cc0992d6c2aa30a51664afc18809f0683ca1bfac066ebe4` |

Os exercícios contêm estado e prazos gerados na preparação. Seus hashes identificam esta entrega. O aplicativo e o laboratório podem ser reconstruídos a partir das fontes. As bases locais ficam em claro e devem conter apenas dados sintéticos. Não houve implantação nem homologação com dados ou credenciais de clientes.

## Reprodução

Base `c7f533f` com alterações locais. Na raiz do checkout, use pastas temporárias e arquivos novos. As versões de controle `$v012`, `$v013` e `$v014` indicam os aplicativos das distribuições anteriores. `$arquivo` indica a distribuição do Hermes identificada na [decisão 001](001-executor.md). O teste do portátil exige o ZIP original desta edição, com o hash da tabela. Os cortes exigem Docker Linux e as imagens indicadas pelos roteiros. Execute as provas de interface no Windows com Tk.

```powershell
python -I -B -S ensaios/validar.py --comparar
python -E -s -B -S -m unittest -v tests.test_rodadas tests.test_painel_rodadas tests.test_lote tests.test_coleta tests.test_cifra tests.test_cofre tests.test_copia
python -I -B -S ensaios/avaliar_rodadas.py --sha256 636ba400d67f4133a9140a665487df3630e209778082fe2192d924b7a9371be5
python -I -B -S ensaios/verificar_rodadas.py
python -I -B -S ensaios/verificar_portatil.py WOLF-0.15.0-portatil.zip
python -I -B -S ensaios/cortes_rodadas.py --controle $v014
python -I -B -S ensaios/cortes_rodadas.py
python -I -B -S ensaios/cortes_central.py
python -I -B -S ensaios/cortes_cota.py
python -I -B -S ensaios/cortes_lote.py
python -I -B -S ensaios/compatibilidade_lote.py $v014
python -I -B -S ensaios/compatibilidade_lote.py $v013
python -I -B -S ensaios/migracao_execucao.py $v012
python -I -B -S ensaios/migracao_treinos.py $v012
python -I -B -S ensaios/disputa_revisoes.py
python -I -B -S ensaios/verificar_triagem_integrada.py --sha256 636ba400d67f4133a9140a665487df3630e209778082fe2192d924b7a9371be5
python -I -B -S scripts/empacotar.py WOLF-0.15.0.zip
python -I -B -S ensaios/verificar_kit.py WOLF-0.15.0.zip
python -I -B -S ensaios/empacotar_laboratorio.py WOLF-0.15.0-laboratorio.zip
python -I -B -S ensaios/verificar_laboratorio.py WOLF-0.15.0-laboratorio.zip --arquivo $arquivo
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes A BR
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes A BR --loss-only
python -I -B -S ensaios/hermes_001/perdas_seguidas.py --archive $arquivo
python -I -B -S ensaios/hermes_001/verificar_integridade.py
python -I -B -S ensaios/hermes_001/renovacao.py --arquivo $arquivo
python -I -B -S ensaios/hermes_001/historico_real.py --arquivo $arquivo
```

A comparação com outros projetos continua limitada aos contratos medidos. O OpenBot é uma [referência documental](../pesquisa/README.md). Não executamos seus componentes nem medimos o desempenho de modelos comerciais.
