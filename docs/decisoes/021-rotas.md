# Decisão 021 · Retomar uma revisão com a alternativa publicada

**Estado — proposta** · 12/12/2026 · WOLF 0.18.0 · base `c7f533f` com alterações locais

## Decisão proposta

Preservar o [executor mínimo para coletar](001-executor.md) e permitir que a supervisão escolha a alternativa já publicada para um especialista. A decisão vale só para a etapa atual da rodada, antes da primeira reserva. O operador continua a partir dela. O critério de melhoria é quantos pareceres precisam ser solicitados novamente após restaurar uma revisão sem o canal do segundo especialista.

Na [cópia criada pela 0.17](../pesquisa/avaliacao-rotas.md), Integridade tinha terminado, com uma pergunta sobre a base histórica para Variação. O canal do Hermes ficou indisponível. Esperar sua volta era possível, mas a equipe já previa um executor local com a mesma regra. Para continuar sem o canal, a 0.17 exigiu cancelar, publicar outra equipe nesse projeto e abrir nova rodada. Isso repetiu o parecer de Integridade. Uma troca automática impediria a supervisão de decidir se vale a pena esperar pelo executor original.

| Resultado após restaurar o mesmo projeto | 0.17.0 | 0.18.0 |
| --- | ---: | ---: |
| Ações bem-sucedidas até a revisão | 4 | 2 |
| Pareceres adicionais solicitados | 2 | 1 |
| Reservas acumuladas em todas as rodadas | 3 | 2 |
| Classificações acumuladas de achados | 7 | 5 |
| Consultas adicionais à fonte | 0 | 0 |
| Achados finais, dos quais quatro de prioridade alta | 5 | 5 |

O resultado é específico das regras e dos três catálogos sintéticos. O [ensaio comparativo](../../ensaios/avaliar_rotas.py) alterna a ordem das versões e mede apenas as ações de recuperação. Com três pares de execuções, a diferença de tempo é sensível à carga da máquina. Nenhuma economia monetária foi medida.

## O que fica registrado

1. A [janela](../pesquisa/painel-rotas.md) e o [terminal](../uso-terminal.md#redirecionar-antes-da-reserva) enviam a etapa, a rodada e o pedido vigente. O destino sai da [equipe publicada](../../packages/agents/roteamento.py). Regra, versão, triagem, prazo e teto permanecem fixos. O canal do Hermes continua obrigatório quando for o destino.
2. A [fila](../../packages/orchestration/fila.py) exige permissão de decisão. Em projetos protegidos ela é exclusiva do supervisor. A [revisão](../../packages/agents/analise.py) valida a etapa e o pedido novamente ao gravar. Com a primeira troca, o evento, o novo pedido, a conclusão da auditoria e a atualização do índice ficam na mesma transação. A decisão não reserva uma tentativa.
3. Ao reabrir, o WOLF confere o [encadeamento dos eventos](../../packages/core/execucao.py), o formato da rodada, o nome da conta quando presente e a compatibilidade com a equipe. A conta pode estar ausente em decisões de um projeto aberto. Os [testes](../../tests/test_rotas.py) incluem número de rodada booleano ou fracionário, identificador malformado, etapa, destino e origem adulterados mesmo com os resumos recalculados. Os resumos ajudam a conferir consistência. Quem controla os arquivos ainda pode reescrever um histórico coerente.
4. A escolha é irreversível na etapa. O executor só inicia quando o operador avança. Após uma reserva incerta, a supervisão precisa resolver a situação. Um novo envio autorizado usa a alternativa escolhida e consome outra tentativa. Na falha de prazo injetada na alternativa, a rodada bloqueou com uma tentativa disponível. Não houve retorno automático ao provedor inicial. Uma nova rodada volta a seguir os perfis da versão escolhida.

## Persistência e recuperação

Os [seis cortes](../pesquisa/cortes-rotas.md) atingiram os dois lados do commit das duas trocas e da aprovação. Cada processo terminou com código 137. A última reabertura terminou com código zero. O mesmo volume preservou as 30 leituras das três missões, zero releituras, dois recibos, uma consulta respondida e uma tentativa livre das três permitidas. A auditoria registrou três decisões concluídas e doze recusas por papel. Antes do commit sobreviveu apenas a abertura da ação. Depois dele, o pedido anterior ficou inválido. A prova cobre interrupção de processo, sem simular corrupção do armazenamento ou perda física de energia.

[Faça uma cópia](../recuperacao.md) antes da primeira escolha. A partir dela, a versão mínima para abrir ou restaurar o projeto é a 0.18.0. O índice usa 29 em projeto aberto e 30 em protegido, ou 31 e 32 com treino. A 0.17 recusou tanto abrir quanto restaurar o novo formato. A identidade 0.13.0 dos executores locais continua válida. Nenhuma destas decisões muda uma tarefa de coleta ou o limite de consultas ao conector.

## Regressão da Issue 1

A nova execução de A usou a [mesma entrada](../../fixtures/estudo-001.json) e o [comparador](../../ensaios/hermes_001/comparar.py) da [decisão 020](020-mcp.md#regressão-da-issue-1). Conferimos byte a byte o executor, a entrada e os cinco arquivos do ensaio em `ensaios/hermes_001` (`worker.py`, `comparar.py`, `perdas_seguidas.py`, `ambiente.py` e `preparar.py`) contra o ZIP de fontes da 0.17. Os sete são idênticos. Os dados de BR abaixo vêm da comparação anterior. O teste do servidor ACP para revisão é independente do Kanban de coleta.

| Observação no executor mínimo | Resultado |
| --- | --- |
| 1. Três retomadas com limitação transitória | 11 leituras por execução, zero chamadas de modelo e nenhuma releitura de confirmado |
| 2. Reenvio da tarefa concluída | Zero consultas e zero chamadas de modelo |
| 3. Isolamento | Mesma tarefa em dois projetos. Beta obteve 81 em uma leitura e alpha preservou 4 |
| 4. Permissões | Quatro recusas no conector, incluindo escrita direta e acesso cruzado |
| 5. Limitação permanente | 12 leituras totais e término parcial com o item 5 limitado a três tentativas |
| 6. Cortes no commit do item 5 | Antes, retomou no item 5 e somou 11 leituras. Depois, retomou no item 6 e somou 10 leituras |

Na perda da primeira resposta 429 antes de gravá-la, o item 5 foi consultado nos instantes lógicos 0, 4 e 7. Na [perda de três respostas seguidas](../../ensaios/hermes_001/perdas_seguidas.py), foram 0, 4 e 8. O estado final permaneceu parcial e o reenvio não fez chamadas. A reserva protege o limite e o prazo conservador conhecido antes do envio. Não recupera um cabeçalho que só existia em memória. No [comparativo de BR](001-executor.md), o Hermes com reserva antecipada também preservou os confirmados, com 13 chamadas simuladas de modelo na retomada transitória.

A prova de A usou Python 3.14.10 e SQLite 3.46.1 em contêiner Linux sem rede. Para reproduzir a partir das imagens e da distribuição pública verificadas, siga o [procedimento da decisão 001](001-executor.md#reprodução-ambiente-e-consumo). Os comandos de comparação com BR permitem repetir ambos sob o mesmo contrato.

## Evidências do pacote

Na compilação final, a [avaliação](../pesquisa/avaliacao-rotas.md) precisou de três despachos adicionais em três restaurações, contra seis na 0.17. A mediana do tempo das ações passou de 1.331,744 ms para 730,238 ms. Na série provisória os tempos seguiram a direção oposta. A redução de trabalho se repetiu sob as duas cargas.

No [laboratório](../guia-laboratorio.md), usamos o servidor ACP do Hermes v1.0.2, revisão `750c82d8c6ea29fe0d431cd71d4baef86692eb64`, com o modelo simulado `custom:synthetic`. Na primeira rodada, Integridade executou localmente e Variação no Hermes. Durante o despacho, outro processo consultou a rodada e recebeu cinco recusas ao tentar interferir. Na segunda, Integridade executou no Hermes e Variação em ACP local. As duas chegaram aos mesmos cinco achados.

Na terceira rodada, ambos os perfis tinham Hermes como provedor principal. O primeiro recibo e a pergunta pendente foram incluídos em uma cópia. Depois de restaurar sem o canal, a tentativa de processar foi recusada antes da reserva. A supervisão escolheu a alternativa local publicada de Variação. Na reabertura seguinte, o segundo parecer respondeu à consulta. A revisão usou duas das duas tentativas e apresentou os mesmos cinco achados. Não houve nova leitura nem nova chamada ao Hermes. Uma execução anterior com a compilação provisória `a6b26923` parou ao conferir a primeira rodada, após as cinco recusas. A causa ficou inconclusiva. O ensaio completo passou com o pacote abaixo, sem relaxar o prazo de 60 segundos ou as condições verificadas.

| Verificação | Evidência na 0.18.0 |
| --- | --- |
| Suíte em Linux, Python 3.12.12 e SQLite 3.46.1 | 523 de 533 testes passaram e dez dependentes do Windows foram omitidos. Todas as 18 comparações de modos tiveram 11 leituras. |
| Seleção nativa, Windows, Python 3.12.10 e SQLite 3.49.1 | 39 aprovados. O cruzamento dos nomes completos inclui os dez omitidos. Total de 533 casos distintos cobertos. |
| [Triagem integrada](../../ensaios/verificar_triagem_integrada.py) | 144 revisões em 36 combinações e quatro ordens. Trinta achados por revisão. Nenhum reenvio ou repetição de inferência. |
| [Disputa de revisões](../../ensaios/disputa_revisoes.py) | Dois pares avançaram no projeto. Com retorno ou corte, cinco operações concorrentes foram recusadas no par ocupado. Dois recibos confirmados em cada caso e nenhuma releitura. |
| [Consulta por MCP](../../ensaios/verificar_mcp.py) | Preservou escopo por projeto, zero, ausência e falha. A limitação permanente deixou oito valores conhecidos, um ausente e uma falha. |
| [Portátil](../../ensaios/verificar_portatil.py) | 124 arquivos, sete entradas da janela em pastas separadas. Em cópias, o terminal e a janela confirmaram os dois recibos, a resposta sobre SKU-006 e os cinco achados. Os exercícios entregues conservam o estado inicial. |

As provas de janela usaram Tk oculto. Não medimos legibilidade em telas físicas nem avaliamos provedores comerciais. O WOLF local processa somente os exemplos sintéticos desta fase. O [uso de Hermes pelo OpenBot](001-executor.md#como-os-agentes-trabalham-juntos) é referência documental. Não executamos o OpenBot nem medimos superioridade geral sobre outros sistemas.

### Atualizar projetos anteriores

A primeira tentativa de [comparar o lote](../../ensaios/compatibilidade_lote.py) da 0.17 com a resposta completa da 0.18 falhou. A resposta inclui agora `alternativa_disponivel` e `redirecionamentos`. O [comparador corrigido](../../ensaios/migracao_times.py) exige a lista vazia e a alternativa exata calculada a partir do perfil legado, ou nenhuma quando a etapa terminou. Depois, compara o resumo de todos os campos anteriores. As versões antigas precisam omitir os dois campos.

Repetimos a prova com 0.13, 0.14, 0.15, 0.16 e 0.17. Cada versão preparou uma missão em espera e uma revisão com o primeiro recibo. A 0.18 retomou ambas, preservou as quatro confirmações da coleta e terminou com dez resultados em onze leituras. As duas versões reabriram os mesmos dois recibos e duas inclusões manuais no índice 25. A compatibilidade de volta foi exercitada sem confirmar uma troca de provedor.

Nas [quatro migrações de execução](../../ensaios/migracao_execucao.py) da 0.12, com e sem base histórica e proteção de acesso, dois cortes por projeto preservaram todas as 20 ou 30 confirmações. Nos [dois projetos com treino](../../ensaios/migracao_treinos.py), os índices 21 e 22 passaram a 27 e 28. Cada caso preservou 255 confirmações, um treino e 42 achados. As duas cópias de cada caso foram restauradas. O processo não releu os itens nem repetiu a classificação de Integridade.

## Uso local e reprodução

O [exercício de provedores](../guia-local.md#continuar-a-revisão-com-outro-provedor) usa uma primeira reserva local confirmada e simula o segundo provedor com ACP. O ZIP pode ser extraído sem Docker. A [prova do laboratório](../../ensaios/verificar_laboratorio.py) requer Docker Linux e o servidor do Hermes v1.0.2 com inferência simulada. Nenhuma dessas provas configura uma conta comercial ou autoriza dados de clientes.

No Windows com Python 3.12 e Tk, defina `$portatil` e `$laboratorio` com os caminhos dos ZIPs e `$anterior` com o aplicativo 0.17.0. Use `$arquivo` para a distribuição pública verificada do Hermes. Para os testes de contêiner, siga os pré-requisitos da [suíte](../../ensaios/validar.py) e do [ensaio de cortes](../pesquisa/cortes-rotas.md).

```powershell
python -I -B -S ensaios/validar.py --comparar
python -I -B -S ensaios/avaliar_rotas.py $anterior --sha256 11b41c63410c3f326984c6d3e97a568995a0c63dc1d72964a4d95b70818af42d
python -I -B -S ensaios/verificar_rotas.py
python -I -B -S ensaios/cortes_rotas.py
python -I -B -S ensaios/verificar_mcp.py --sha256 11b41c63410c3f326984c6d3e97a568995a0c63dc1d72964a4d95b70818af42d
python -I -B -S ensaios/verificar_triagem_integrada.py --sha256 11b41c63410c3f326984c6d3e97a568995a0c63dc1d72964a4d95b70818af42d
python -I -B -S ensaios/disputa_revisoes.py
python -I -B -S ensaios/verificar_portatil.py $portatil
python -I -B -S ensaios/verificar_laboratorio.py $laboratorio --arquivo $arquivo
```

Para conferir as atualizações, execute `python -I -B -S ensaios/compatibilidade_lote.py $anterior` para cada aplicativo original das versões 0.13 a 0.17. Com `$v012` apontando para a distribuição verificada da 0.12, use `python -I -B -S ensaios/migracao_execucao.py $v012` e `python -I -B -S ensaios/migracao_treinos.py $v012`.

Os tempos e o estado inicial dos exercícios podem alterar o hash de um novo portátil. Para uma compilação própria, confira o manifesto e informe ao verificador o SHA-256 esperado com `--sha256`. O [guia de recuperação](../recuperacao.md) explica como voltar à cópia anterior.

### Conferência da distribuição

| Arquivo | SHA-256 |
| --- | --- |
| `WOLF-0.18.0-coleta.zip` | `6380b0402a9048bade790cbce61e1adb61cdfbfd29d6323b0ac1b9376a9704c0` |
| `WOLF-0.18.0-laboratorio.zip` | `efc3c3b8b9c59babc9d176c0ed15698aef4fa4823931390e6b18b781d339806b` |
| `WOLF-0.18.0-lote.zip` | `0163a41c1c97f61dcb31bc64cdf345eac6675344fba2f6999155d96e604b6235` |
| `WOLF-0.18.0-portatil.zip` | `cecedf9ec0ea68e2dd88e83e71f8b0cd306e97350083804b0a7c2eb55ba6e216` |
| `WOLF-0.18.0-treino.zip` | `d1bcdc6337f3fec9631e148e13ff0f657cabe93004d619e3e076e03c00805a17` |
| `WOLF-0.18.0.pyzw` | `11b41c63410c3f326984c6d3e97a568995a0c63dc1d72964a4d95b70818af42d` |
| `WOLF-0.18.0.zip` | `1a5015417e2f19afb7219ee56066ef9c2103187332338123e0cd03a37fffd5fe` |

Uma preparação interrompida pela mudança dos fontes recusou misturar compilações. Para repetir a conferência na entrega completa, use o [verificador](../../ensaios/verificar_entrega.py) a partir do checkout correspondente. Com os oito arquivos, incluindo o ZIP de fontes, e o manifesto na mesma pasta, execute `python -I -B -S ensaios/verificar_entrega.py $pasta --sha256 $resumo`. Use em `$resumo` o SHA-256 do manifesto recebido por canal confiável. Ele fica fora do ZIP de fontes para evitar uma dependência circular.

O verificador lê os arquivos sem instalar, extrair ou executar os programas distribuídos. Confere os oito hashes, compara o aplicativo dos quatro pacotes de exercícios e recompila os kits comum e de laboratório em pasta temporária a partir do checkout local. O ZIP de fontes é conferido pelo hash externo. Os testes de recusa incluíram manifesto repetido, incompleto e com caminho indevido, além de programas divergentes com o manifesto recalculado. A conferência não identifica o autor da distribuição.
