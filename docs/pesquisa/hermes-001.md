# Hermes Agent · Como reproduzir a comparação da Issue #1

Ensaio local de 11/12/2026. A [decisão 001](../decisoes/001-executor.md) consolida resultados, consumo e recomendação. Este documento permite distinguir o que executou no Hermes do que o adaptador e o provedor simulado entregaram.

## Origem e ambiente

- Base WOLF [`c7f533f`](https://github.com/vthamada/wolf-agent-engine/commit/c7f533f3a79fccea02017ee924938c15f0bbb130), com os arquivos locais de ensaio. A [fixture v1](../../fixtures/estudo-001.json) está intacta. O verificador remove os dois blocos `expected` e envia por stdin apenas o projeto e a falha da rodada.
- Hermes Agent v1.0.2, commit [`750c82d8c6ea29fe0d431cd71d4baef86692eb64`](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/pyproject.toml). O cabeçalho PAX da distribuição aponta para esse commit. A [ficha anterior](hermes-agent.md) distingue a revisão inicial da escolhida para executar. O SHA-256 do arquivo distribuído é `59492b2b1db24563ed8597791d257ff09f4eb88da4789284d1061c919efed119` e o do [uv.lock](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/uv.lock) é `f5d8a4ac11add93379fb83a94c86e001feeb93592e45270c5577e25947895292`.
- Docker Desktop, Engine Linux 29.8.1 amd64, imagem local Python 3.14.10 slim com SQLite 3.46.1. ID da imagem `sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604`. A comparação mantém a mesma biblioteca SQLite nos dois lados. A [imagem oficial do Hermes](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/Dockerfile#L1-L45) compila outra versão. Não extrapolar estes resultados para ela, para concorrência em WAL ou para perda do host.
- O [preparador](../../ensaios/hermes_001/preparar.py) usa a biblioteca padrão e o pip da imagem. Confere o arquivo, seleciona fontes e recursos regulares, resolve os marcadores da plataforma e os extras exigidos pelas dependências diretas. Foram selecionados 76 wheels diretos e transitivos. A etapa de obtenção acessa arquivos públicos do PyPI, sem montar o repositório, credenciais ou a fixture. Não executa o código do Hermes. A instalação seguinte é offline, sem compilação, com verificação dos hashes do lock. Não há instalação no Windows, dependências opcionais de provedores, instalador oficial, serviços ou autenticação.
- A [licença MIT](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/LICENSE) exige preservar os avisos aplicáveis. As credenciais OAuth não são transferidas. O ensaio usa uma distribuição local descartável, sem incorporar os fontes ou wheels ao repositório. A adoção empresarial exigiria rever dependências transitivas, versão do SQLite, suporte e condições do provedor.

## Reprodução

Em Docker Linux, com a imagem local correspondente e Python 3.12 ou posterior no host, use a raiz do repositório. Confira o ID antes de usar outra imagem. Para repetir com uma base diferente, registre a nova revisão e rode as duas alternativas novamente.

```powershell
docker image inspect python:3.14-slim --format '{{.Id}}'
$arquivo = Join-Path ([IO.Path]::GetTempPath()) ("hermes-" + [guid]::NewGuid().ToString("N") + ".tar.gz")
Invoke-WebRequest -Uri 'https://codeload.github.com/NousResearch/hermes-agent/tar.gz/refs/tags/v1.0.2' -OutFile $arquivo
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes A BR
```

O [verificador](../../ensaios/hermes_001/comparar.py) exige Python sem `-O`. Ele mantém o arquivo de entrada do operador e remove os volumes descartáveis que cria ao terminar. Nesta execução separamos a preparação em `verificar`, `baixar` e `instalar`, e usamos `--runtime` com o volume preparado. Esse modo só deve receber o volume verificado deste ensaio. A opção `--modes A BR` seleciona os seis cenários do executor mínimo e do Hermes com reserva antecipada. Sem a opção, a série anterior A, B0 e B continua disponível.

Para investigar também a perda da resposta 429 antes da gravação, execute as variações abaixo. Cada corte tem banco próprio. A segunda linha reproduz o controle negativo da versão sem reserva.

```powershell
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes A BR --loss-only
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes B --loss-only
```

O verificador retorna código 1 quando a contagem observada supera o teto. B chegou à quarta leitura depois de perder a primeira resposta. O teste de A e BR verifica a perda do primeiro e, separadamente, do último 429 de i05.

### Como BR recupera tentativas

1. Antes de consultar um item, o adaptador grava um comentário de reserva com identificador, ordinal e instante. As reservas gravadas determinam o próximo ordinal. Uma espera registrada pelo Kanban não gasta outra tentativa.
2. O recibo de um resultado e o evento que o acompanha compartilham uma transação nativa. Na retomada, os itens com recibo saem do plano. Um cartão concluído devolve o lote consolidado.
3. Se o primeiro item pendente tem uma reserva sem desfecho, o novo responsável verifica o orçamento. Com saldo e prazo positivo conhecido, agenda uma espera conservadora a partir da recuperação da posse. Com prazo zero, retoma na mesma execução. Com saldo e prazo desconhecido, interrompe para revisão. Se o teto já foi atingido, grava falha explícita e passa ao próximo item.
4. Fora do contêiner, o verificador compara as reservas persistidas com as chamadas observadas, inclusive as do processo morto. Exige ordinais consecutivos, o teto por item e os mesmos resultados da fixture. A igualdade de contagens vale para esses pontos de corte, todos posteriores à chamada. Uma queda entre reserva e saída pode consumir orçamento sem efetuar leitura.

O adaptador grava os comentários no quadro do projeto e pressupõe que ninguém mais os edita. Há um único trabalhador, uma fila ordenada e uma única posse ativa. A reserva faz parte do ensaio WOLF, sem alteração dos fontes do Hermes.

## O que o verificador compara

Um contêiner novo a cada instante. Para A, B e BR, mesmos limites de uma CPU, 768 MiB e 64 processos, entrada restrita, usuário 65534, raiz somente leitura, capacidades removidas, privilégios novos negados e rede desativada. O [processo de teste](../../ensaios/hermes_001/worker.py) confere a interface de loopback como única disponível. Os dois arquivos de código WOLF entram somente para leitura e o volume do runtime só é montado para Hermes, também somente para leitura. Nenhuma sessão da máquina é compartilhada. Cada projeto recebe um volume, cada cenário recebe um diretório e os reinícios reutilizam o estado daquele cenário.

**A** executa [`run_job`](../../wolf_engine.py) com o relógio lógico e o conector sintético. **B e BR** usam do mesmo arquivo apenas a representação do caso e o conector com a auditoria. Essas variantes não chamam `run_job` nem leem o banco de A. O armazenamento é o Kanban nativo. Não há outro banco de progresso. A alternativa C envolveria uma autoridade externa sobre progresso e orçamento.

| Operação | Executada pelo Hermes | Fornecida pelo ensaio |
| --- | --- | --- |
| Identidade | [Criação e consulta pela chave](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db.py#L1121-L1198) | Serialização de projeto, tarefa e snapshot, diretórios e bancos isolados. O ID devolvido é comparado por hash e o verificador exige um único cartão. |
| Turno | [AIAgent](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/run_agent.py#L238-L282), [laço de conversa](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/agent/conversation_loop.py), despacho e retorno de ferramentas | A [chamada sem streaming](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/agent/turn_api_call.py#L90-L110) recebe objetos `ChatCompletion` determinísticos. A sequência segue os identificadores pendentes. O modelo não recebe o gabarito e não calcula a qualidade do resultado. |
| Permissão | [Registro de ferramentas](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/tools/registry.py#L778-L801), [montagem do catálogo](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/tools/schemas.py#L361-L380) e [recusa de ferramenta indisponível](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/agent/conversation_loop.py#L1118-L1139) | Perfil sintético com `tools.tool_search.enabled: "off"`, modo seguro, sem instalação tardia, memória ou contexto pessoal. O primeiro piloto expôs a camada de descoberta. O ensaio interrompe se o catálogo do agente ou do provedor contiver algo além de `read_item`. O conector aplica uma segunda verificação de projeto, operação e item. |
| Espera | [schedule_task e wake_due_scheduled](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db_schedule.py#L129-L193) | O adaptador converte a espera do conector em prazo UTC, grava item e tentativa no motivo do agendamento e conta [eventos](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db.py#L1795-L1797) ao reiniciar. O relógio do Kanban usa uma época fixa acrescida do tempo lógico. O tempo de desempenho é medido à parte. |
| Resultado | [Comentários transacionais](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db.py#L1635-L1676) e [conclusão do cartão](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db.py#L2607-L2630) | B e BR representam cada recibo de item por um comentário JSON sintético, reconstroem os pendentes e consolidam a lista em `result`. B0 conserva só a pausa e o resultado do lote. A interpretação dos comentários e o esquema do recibo são código nosso. |
| Queda | [Posse da tarefa](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db.py#L2138-L2160) e [liberação de posse vencida](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db.py#L2284-L2335) | `SIGKILL` antes ou depois do commit de i05. Posse de três segundos, reinício no instante 4. O verificador exige saída 137 e uma liberação em B e BR. O tempo de expiração representa uma condição de teste. |

Os eventos de chamadas saem antes do corte, com campos limitados. A confirmação é conferida no banco reaberto e o verificador externo compara cada valor com a fonte sintética. As métricas incluem o código do adaptador. A escolha de modelo, o raciocínio, a latência de um serviço, os tokens faturáveis, a qualidade de linguagem, a segurança contra prompts reais e a confiabilidade de APIs remotas continuam sem teste.

O ensaio dá ao processo uma identidade confiável e permite só um trabalhador por vez. A API de comentários não recebe a revisão da posse como condição de escrita. O adaptador não demonstra unicidade concorrente. Cron, gateway, MCP, instalação integral da CLI e o ciclo de vida de um daemon ficam fora do escopo.
