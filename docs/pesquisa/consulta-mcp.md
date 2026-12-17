# Consulta local por MCP em uma missão sintética

**WOLF 0.17.0 · MCP 2026-07-28 · 12/12/2026**

## O que o cliente pode consultar

O [comando de terminal](../../apps/cli/cli.py) delimita pasta, organização, projeto, missão e pedido na abertura do subprocesso. O pedido identifica a revisão vista no WOLF. Quem executa o processo já precisa ter acesso à pasta local. O identificador do pedido, sozinho, não autentica a pessoa. A prova usa somente projetos descartáveis sem proteção, exemplos sintéticos e um [cliente externo](../../ensaios/verificar_mcp.py) sem conta de usuário.

| Ferramenta | Argumentos | Resposta no escopo escolhido |
| --- | --- | --- |
| `wolf_mission_status` | Objeto vazio | Estado, quantidade de registros por qualidade, progresso, reservas, leituras, pendências, incertezas, próxima tentativa e limite |
| `wolf_confirmed_item` | Apenas `item` | Identificador, qualidade e valor já confirmados |

Na resposta de um item confirmado, `known` admite zero. Tanto `missing` quanto `failed` trazem valor nulo e mantêm sua qualidade própria. Uma consulta sem resultado disponível retorna erro de ferramenta. O cliente não pode escolher outra missão nos argumentos, autorizar operações ou pedir uma nova coleta. A mudança do pedido exige que o responsável confira novamente o estado antes de abrir outro processo com o pedido vigente.

## Especificação e decisões locais

- O [protocolo básico](https://modelcontextprotocol.io/specification/2026-07-28/basic) usa JSON-RPC 2.0. A [negociação de versão](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning) ocorre em cada requisição. Uma primeira chamada direta é válida. O servidor deve implementar `server/discover`. Uma versão desconhecida recebe o erro `-32022` com a versão solicitada e as versões aceitas.
- Segundo o [schema da revisão](https://modelcontextprotocol.io/specification/2026-07-28/schema), a versão e as capacidades do cliente são obrigatórias em `params._meta`. A identificação do software cliente é opcional e não concede permissões. O WOLF devolve `resultType` e identifica o servidor nos metadados dos resultados. Tanto a descoberta quanto a listagem trazem `cacheScope` privado e `ttlMs` zero.
- Em [stdio](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio), cada mensagem UTF-8 ocupa uma linha. O cliente fecha a entrada ao terminar. A saída padrão fica reservada ao protocolo. A implementação [local](../../integrations/mcp/mcp.py) executa em série e limita cada linha a 16 KiB, incluindo LF, e cada processo a 128 mensagens. Esses dois limites pertencem ao WOLF.
- A [especificação de ferramentas](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) distingue erros de protocolo e de execução. O ensaio confere o código de erro JSON-RPC para método, ferramenta ou parâmetros de protocolo inválidos. Para uma ferramenta existente com argumentos rejeitados ou dados indisponíveis, confere `isError` e o conteúdo estruturado. Também compara o JSON do bloco textual com `structuredContent`.

## Como reproduzir

No Windows com Python 3.12, execute na raiz do repositório.

```powershell
python -I -B -S ensaios/verificar_mcp.py --sha256 34621f2d86ea29f8727fdf5824de8291a87781e57f42501b5584b95c5f15828b
```

O cliente usa o [empacotador](../../scripts/empacotar.py) para construir `WOLF.pyzw` em diretório temporário. A execução registrada usou o comando sem `--sha256` e conferiu a soma ao final. O comando acima também exige a mesma soma antes de abrir o aplicativo. A criação das missões e as mudanças de pedido passam pela interface de terminal do aplicativo empacotado, em processos diferentes do servidor. O cliente produz e interpreta o JSON-RPC com a biblioteca padrão. Os processos recebem apenas diretórios temporários e variáveis de sistema do Windows. Não há rede, instalação de dependências ou serviço residente na prova.

O teste usa os valores sintéticos do [estudo 001](../../fixtures/estudo-001.json) e o relógio do computador. Ele aguarda os prazos do HTTP 429. As únicas leituras da fonte previstas vêm das etapas de preparação e da retomada acionada pelo terminal. O roteiro compara o pedido, os resultados, os contadores e a trilha da missão após as consultas.

## Evidências da execução local

No Windows com Python 3.12.10, o primeiro processo terminou antes de responder à descoberta. Faltava a importação de `sqlite3` ao abrir a missão em [modo de leitura](../../packages/missions/fluxo.py). Depois da correção, o ensaio passou contra o aplicativo empacotado de SHA-256 `34621f2d86ea29f8727fdf5824de8291a87781e57f42501b5584b95c5f15828b`.

| Prova | Observado |
| --- | --- |
| Descoberta e listagem | Duas ferramentas de leitura. A lista se manteve igual. Uma chamada direta em outro processo funcionou sem descoberta prévia. A ausência de versão ou capacidades foi recusada. |
| Projeto alpha, 429 transitório | Quatro itens confirmados em cinco leituras. `i02` valia zero. Consultar `i05` ou `i06` antes da confirmação devolveu indisponibilidade. |
| Retomada externa | O terminal retomou a coleta no mesmo projeto durante a execução do servidor. Com o pedido antigo, as consultas ao resumo e ao item já confirmado `i01` passaram a devolver indisponibilidade. O processo encerrou ao fechar a entrada. |
| Resultado final de alpha | Dez itens em onze leituras. Nove conhecidos, incluindo dois zeros. O único ausente foi `i06`. Uma nova consulta de `i01` retornou 4. |
| Projeto beta | O mesmo código de missão e o mesmo item `i01` retornaram 81 em beta. O pedido de alpha foi recusado em beta. |
| Falha persistente | Na sétima leitura, o terceiro 429 encerrou `i05` com falha. A cota ainda bloqueava `i06`. Após a espera, doze leituras resultaram em oito conhecidos, um ausente e uma falha. |
| Recusas | Projetos inexistentes, outro código de missão, pedido ausente ou repetido, opção de usuário, fonte CSV já processada, ferramenta de escrita e tentativas de ampliar o escopo pelos argumentos não liberaram dados. |
| Transporte | Notificação sem resposta, ID textual com acentos, linha válida de 16 KiB, rejeição de 16 KiB mais um byte, linha incompleta, UTF-8 inválido, ID nulo e resposta às primeiras 128 de 129 requisições. |

As comparações de SHA-256 dos bancos SQLite antes e depois dos blocos de consulta preservaram os arquivos das missões e dos projetos. O teste também comparou os resultados e a trilha das missões. Essas verificações medem o estado final e não excluem, por si sós, gravações temporárias que tenham sido revertidas.

A prova cobre o subconjunto stdio do [adaptador de consulta](../../integrations/mcp/consulta_mcp.py). Não testa outro SDK, cliente legado, servidor HTTP, credenciais, projeto protegido, cancelamento em voo ou a passagem integral do limite de cinco minutos do processo. A alteração do pedido foi exercitada com um subprocesso ainda aberto. O teste de interoperabilidade não substitui uma avaliação de conformidade completa.
