# Hermes por especialista e retomada no WOLF

**Proposta · 12/12/2026 · WOLF 0.10.0 · Trilhas 002, 003, 005 e 006**

A pergunta é se o [coordenador](../../packages/agents/analise.py) consegue respeitar o provedor escolhido para cada especialista, inclusive após perder o processo, sem conceder acesso ao Hermes por meio de um arquivo de projeto. O [executor mínimo da Issue #1](../decisoes/001-executor.md) continua responsável pela coleta. Este ensaio começa com a revisão de três missões concluídas.

## Limite entre provedor, transporte e triagem

O [operador](../../ensaios/hermes_acp/operador.py) publica o provedor no perfil da equipe. O processo que cria a análise com Hermes e cada processo que reserva um turno dele devem fornecer `Fila(..., hermes=transportar)`. Exige-se também uma base histórica. A função de transporte existe só naquele processo. Um novo processo pode ler o projeto, conferir recibos, resolver uma incerteza, dar um passo local autorizado ou finalizar uma revisão pronta sem carregar o canal. Se o próximo turno requer Hermes, `passo` e `processar` sem canal devem ser recusados com o estado e o saldo intactos.

A [identidade](../../packages/core/execucao.py) e o [despacho ACP](../../packages/providers/acp.py) vêm do próprio pacote. O teste observa despachos e classificações e impede novas leituras da fonte. A [série anterior](../decisoes/010-execucao.md) usava o rótulo de transporte `acp` também para o Hermes. Preservamos a leitura daqueles recibos.

A [primeira nova reserva de equipe](../../ensaios/migracao_execucao.py) na 0.10.0 exige índice 15 ou 16, conforme a proteção do projeto. Se uma rodada antiga já tem os pareceres, a [primeira marca humana](../../ensaios/migracao_conferencia.py) pode ocorrer sem nova reserva. Nesse caso o projeto com catálogo usa 11 ou 12 e o projeto sem catálogo usa 13 ou 14. O roteiro da 0.8.0 cobre o cenário protegido com catálogo, passando de 10 para 12 no commit da marca.

| Perfil nesta prova | Executor | Campo `modelo_ia` | Campo `triagem` |
| --- | --- | --- | --- |
| `hermes` | `hermes-acp` | `custom:synthetic` | Classificador local do especialista |
| `acp` no controle | `wolf-acp` | Classificador do especialista | Mesmo classificador |
| `local` ou `processo` | `wolf-local` ou `wolf-processo` | Classificador do especialista | Mesmo classificador |

Integridade usa a regra Cobertura e `bayes:padrao`. Variação usa Robusto e `vizinhos:k3`. Ao Hermes chegam referências internas. Integridade recebe uma consulta vazia. Variação pode comparar o valor histórico 8 ao atual 2 para a referência pendente. Os dois especialistas partilham três tentativas. O prazo é de 60 segundos por turno, incluindo a inicialização do Hermes após a reserva. O processo Linux tem limite de 65 segundos, com mais dois para encerramento forçado. O controlador limita a 90 segundos a vida do cliente Docker.

## Como interpretar as 16 rodadas

O [controlador](../../ensaios/hermes_acp/prova.py) usa um volume de estado por rodada. Todos os processos WOLF dessa rodada, inclusive os de retomada, recebem o mesmo volume. O [servidor direto](../../ensaios/hermes_acp/servidor.py) recebe o ambiente de dependências em leitura e um diretório temporário próprio. Cada contêiner de execução usa uma CPU, até 768 MiB, usuário 65534 e rede externa desligada. O controlador intermedeia as mensagens para observar as falhas. A [ponte de laboratório](ponte-hermes.md) exercita separadamente a conexão direta do cliente com um servidor por turno.

| Rodadas | Condição | Critério para aceitar |
| ---: | --- | --- |
| 3 + 3 | Controle com ACP interno e dupla Hermes, em ordem alternada | Dois pareceres confirmados, saldo 1, cinco achados conferidos. |
| 2 | Integridade local e Variação Hermes, depois Integridade Hermes e Variação por processo | Cada especialista usa o provedor publicado. |
| 3 | Omissão, cancelamento durante o turno e queda do servidor após emitir o fim do turno | Bloqueio com um parecer confirmado e saldo 1. Sem reenvio, aprovação ou avaliação da rodada. |
| 2 | `SIGKILL` no WOLF após o retorno e antes do commit do recibo, uma vez por especialista | A reserva continua debitada. Sem recibo, exige resolução explícita. Só a alternativa autorizada refaz o trabalho incerto. Saldo final 0. |
| 2 | Mesmo corte após o commit, uma vez por especialista | Preservar recibo e triagem sem novo despacho da etapa. Saldo final 1. |
| 1 | Integridade local e Variação Hermes com sondagem da opção de modelo | O servidor aceita a mensagem de configuração com lista vazia. A inferência simulada permanece em `custom:synthetic`. |

O cancelamento exige que o servidor sinalize a entrada no turno antes do envio de `session/cancel` e devolva `cancelled`. Na queda, a saída 137 impede aceitar o parecer mesmo que o servidor já tenha escrito `end_turn`. Cada turno no servidor deve registrar um agente, uma chamada ao modelo simulado e zero ferramentas, acessos de rede, bancos ou processos auxiliares monitorados. O [contrato ACP](hermes-acp-contrato.md) e a [análise de isolamento](hermes-acp-isolamento.md) delimitam o que essa auditoria cobre.

## Conferência e comparação

Os arquivos [exemplo](../../fixtures/catalogo-exemplo.csv), [revisão](../../fixtures/catalogo-revisao.csv) e [base](../../fixtures/catalogo-base.csv) têm SHA-256 fixados no controlador. O teste exige dez leituras por missão. Na revisão, uma consulta ao conector ou reabertura de CSV interrompe a prova. A cada retomada verificam-se o histórico, as reservas ou recibos, o consumo por provedor e a integridade do SQLite.

| Item | Achado esperado | Sugestão | Marca de supervisão simulada |
| --- | --- | --- | --- |
| SKU-005 | Dado ausente | Alta | Alta |
| SKU-009 | Saiu do catálogo | Alta | Alta |
| SKU-003 | Passou a zero | Alta | Alta |
| SKU-007 | Queda | Normal | Normal |
| SKU-006 | Queda em relação à base histórica | Alta | Normal |

Após as primeiras três marcas, a aprovação deve falhar sem alterar a revisão. Após as duas restantes, as sugestões, os recibos e o saldo devem permanecer intactos. A aprovação é única. A divergência proposital em SKU-006 verifica a separação entre sugestão e decisão.

A [avaliação de triagem](../decisoes/011-triagem.md) é explícita e ocorre depois da aprovação. Com cinco métodos e a opção sem triagem por especialista, há 36 pares distintos. A configuração usada deve acertar as três altas e gerar um falso positivo e nenhum falso negativo. Os dados sintéticos não estimam a precisão em uma empresa.

Nos resumos, `despachos`, `locais` e `classificacoes` contam operações da fase atual. `despachos` inclui ACP interno e Hermes. `locais` inclui execução local e por processo. A releitura e a [conferência](../decisoes/012-conferencia.md) não repetem inferências. Só o pedido de avaliação acrescenta dez chamadas locais de classificação para calcular as 36 combinações de `comparacoes`. Essas chamadas são verificadas separadamente.

## Evidência e reprodução

No Windows, em cópia descartável com Python 3.12.10 e SQLite 3.49.1, passaram os sete [testes do controlador](../../tests/test_prova_hermes.py) e os onze [testes do cliente](../../tests/test_cliente_hermes.py). Incluem uma rodada inteira com canal em memória, reabertura sem canal e verificação das marcas e recibos. Esses testes não iniciam o Docker.

```powershell
python -E -s -B -S -m unittest -v tests.test_prova_hermes tests.test_cliente_hermes
```

Para o ensaio em contêineres, siga a [preparação e as condições de licença](../decisoes/009-hermes-acp.md#reprodução) em ambiente descartável. Use o Hermes Agent v1.0.2 na revisão `750c82d8c6ea29fe0d431cd71d4baef86692eb64`, SDK Python ACP 0.9.0. A variável `$arquivo` deve apontar para o arquivo de distribuição com SHA-256 `59492b2b1db24563ed8597791d257ff09f4eb88da4789284d1061c919efed119`. O preparo pode obter dependências públicas.

```powershell
python -I -B -S ensaios/hermes_acp/prova.py --archive $arquivo
```

A matriz teve 13 conclusões e três bloqueios esperados. A [decisão 013](../decisoes/013-hermes-nativo.md) distingue a execução durante o desenvolvimento da verificação dos pacotes. As versões dos arquivos de teste podem ser conferidas com `Get-FileHash -Algorithm SHA256`.

| Arquivo | SHA-256 nesta revisão |
| --- | --- |
| `ensaios/hermes_acp/operador.py` | `db107872481b94c9f1831afb55cfed0040d628935304e910c8821a8ef97184d8` |
| `ensaios/hermes_acp/prova.py` | `b2d716ecb65feef99ccc5a7cef59ecfac214361ed2da5b88deb27c44bad77642` |
| `test_prova_hermes.py` | `ae393a3ad0507757e89224015c37086960de672650ee1f3027ffc67afcdf6c1d` |

Uma reserva interrompida antes do recibo pode corresponder a trabalho já feito no provedor. Esta prova verifica a contabilização e a recuperação local. Ela não autoriza repetição automática, não mede cobrança de APIs, não testa a execução do OpenBot e não estabelece superioridade comercial.
