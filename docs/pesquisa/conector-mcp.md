# Consultar a fonte da Issue 1 por MCP stdio

**Estudo 001 · 12/12/2026 · WOLF 0.17.0 em desenvolvimento · Base `c7f533f` com alterações locais.**

O [cliente de ensaio](../../integrations/mcp/conector.py) permite trocar o transporte de `read_item` e manter no [executor mínimo](../../wolf_engine.py) a reserva antecipada, o controle do prazo e a gravação do resultado. O [servidor sintético](../../integrations/mcp/servidor.py) usa o mesmo `SyntheticConnector` da consulta direta. Assim a [comparação da Issue 1](../../ensaios/mcp_001/comparar.py) pode medir o custo da fronteira entre processos mantendo a fonte, a política de falhas e o SQLite. O recorte cobre uma ferramenta do [estudo 001](../estudo-001.md). A [consulta local de missões por MCP](consulta-mcp.md) é outra prova.

## Contrato estudado

Os dois lados usam a biblioteca padrão do Python. O [módulo de protocolo](../../integrations/mcp/mcp.py) atende o servidor. O cliente tem sua própria leitura e validação das mensagens. O perfil local admite somente a revisão MCP **2026-07-28**. Cada requisição declara a versão, os dados públicos do cliente e as capacidades em `params._meta`, conforme [versionamento](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning) e [transporte stdio](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio). O cliente recusa versões incompatíveis e encerra a conversa sem tentar outra versão.

| Método | Quando ocorre | Verificação do cliente |
| --- | --- | --- |
| [`server/discover`](https://modelcontextprotocol.io/specification/2026-07-28/server/discover) | Uma vez ao abrir o processo | Servidor `wolf-sintetico` 1.0.0, uma versão, somente a capacidade de ferramentas, cache privado com validade zero |
| [`tools/list`](https://modelcontextprotocol.io/specification/2026-07-28/server/tools#listing-tools) | Logo após a descoberta | Uma ferramenta com nome, descrição e esquemas fixos. Recusa ferramentas adicionais, alteração de campos ou paginação |
| [`tools/call`](https://modelcontextprotocol.io/specification/2026-07-28/server/tools#calling-tools) | Uma vez por tentativa autorizada | Mesmo ID JSON-RPC, resultado completo, identidade declarada do servidor, tipos exatos e concordância entre o conteúdo estruturado e o texto JSON |

O hash cobre a lista `tools` inteira, serializada com `sort_keys=True`, `ensure_ascii=True` e separadores sem espaços. O SHA-256 medido foi `1cdddf5a0a96ec54594b5ade2bc93e340b972d9226195fdbadead7a83b5ae132`. A fixação detecta mudanças no contrato. O hash e o nome declarados não autenticam o processo. O cliente exige uma resposta por requisição, dispensa extensões e não interpreta texto como instrução.

O servidor recebe apenas um projeto da [fixture sintética](../../fixtures/estudo-001.json) e a modalidade de falha. A projeção é conferida por SHA-256 antes do envio e novamente no filho. O gabarito e os valores do outro projeto ficam fora da projeção. A operação recebe projeto, item, ordinal e segundo lógico. A tarefa e a versão da fonte são fixas no projeto autorizado. O cliente e o servidor recusam tentativas fora de 1 a 3, ordinais repetidos, nova consulta antes do prazo e repetição depois de um resultado válido na mesma conexão. O executor controla a sequência entre processos.

O erro [da ferramenta](https://modelcontextprotocol.io/specification/2026-07-28/server/tools#error-handling) é distinto de uma falha de protocolo. O 429 sintético chega em uma resposta MCP com `isError=true`, código HTTP simulado 429 e espera de três segundos. A própria troca usa apenas os fluxos locais. O cliente converte o atraso em prazo lógico e devolve o controle ao executor. Um valor conhecido de zero permanece numérico. Uma resposta válida sem valor produz `missing`. A perda de resposta, um erro inesperado ou uma mensagem incoerente interrompem a tentativa sem gravar um resultado inventado.

## Resultado observado

Na falha transitória, cada modalidade teve quatro execuções sucessivas sobre uma base SQLite própria. O cliente padrão abre o processo na entrada do contexto. Em modo sob demanda, há duas opções. O cliente pode abrir ao receber a primeira chamada de ferramenta ou, se o executor usar o método `despachar`, durante a autorização do primeiro passo. As duas opções sob demanda dispensaram o processo e o diretório temporário na espera e no reenvio. Os contadores abaixo separam os pedidos de abertura das consultas à fonte.

| Segundo lógico | Estado | Descoberta e lista no padrão | Descoberta e lista sob demanda | Consultas `tools/call` por modalidade |
| ---: | --- | ---: | ---: | ---: |
| 0 | Aguardando após o primeiro 429 | 2 | 2 | 5 |
| 2 | Aguardando o prazo | 2 | 0 | 0 |
| 3 | Concluída | 2 | 2 | 6 |
| 4 | Reenvio da tarefa concluída | 2 | 0 | 0 |

**A abertura sob demanda reduziu os pedidos de 19 para 15 e os processos de quatro para dois.** Cada pedido teve uma resposta aceita. Nas três modalidades, das 11 consultas, nove retornaram valor conhecido, uma retornou ausência e uma retornou 429. Os dez resultados finais coincidiram com a projeção de alpha. O mesmo ID `i01` retornou 81 em beta e 4 em alpha.

## Quando abrir o canal

**Nos ensaios que exigirem MCP, propomos preparar o canal em `dispatch`.** O executor já verificou o estado e o prazo no SQLite. Antes de reservar, o cliente confere a identidade completa da tarefa, o item e o ordinal, prepara o canal uma única vez e devolve a operação autorizada. A reserva e o envio de `tools/call` continuam separados.

```python
with Conector(job, audit=auditar, sob_demanda=True) as canal:
    estado = run_job(banco, job, agora, connector=canal, dispatch=canal.despachar)
```

O teste de beta simulou três falhas consecutivas de criação do subprocesso em três contextos distintos. Nenhuma mensagem chegou ao servidor. Os efeitos dependeram do ponto de abertura.

| Abertura | Reservas de item | Resultado |
| --- | ---: | --- |
| Ao entrar no contexto | 0 | O executor ainda não abriu o banco da tarefa |
| Sob demanda em `call` | 3 | Na retomada seguinte, o único item terminou em falha por esgotamento |
| Sob demanda em `dispatch` | 0 | A base existe e mantém o orçamento para a primeira tentativa |

Abrir em `call` também consome a reserva se o processo iniciar e a resposta de descoberta se perder. O teste dessa variante encontrou uma reserva incerta de `i01` e nenhuma consulta à fonte. O cliente recusou nova abertura naquele contexto. Na retomada em 4, o executor agendou a espera até 7 sem abrir outro canal.

Com `dispatch`, a troca do nome da ferramenta na resposta de catálogo interrompeu o canal após um pedido de descoberta e um de listagem. Não houve reserva de item, gasto de cota ou reenvio. Uma conexão nova concluiu beta usando o ordinal 1. Uma queda posterior à validação do canal continua sujeita à janela entre reserva e confirmação.

**A [cota](../../packages/missions/cotas.py) é verificada depois do despacho.** Com a única unidade já consumida, a preparação emitiu os dois pedidos de abertura antes de receber a indicação de saldo insuficiente. O executor aguardou até 3 sem reservar o item ou enviar `tools/call`. Ao liberar o saldo, o mesmo canal fez uma única consulta. Esses pedidos de controle representam custo de processo e protocolo mesmo quando a cota bloqueia a leitura.

## Perda da resposta 429

Na falha permanente, o teste deixou o servidor responder e descartou o primeiro 429 de `i05` no cliente antes de validar a resposta. A primeira conexão teve cinco consultas enviadas e quatro respostas aceitas. Uma leitura independente do SQLite confirmou quatro resultados e a reserva 1 de `i05` ainda sem desfecho. Na recuperação em 4, o executor iniciou uma espera conservadora. Não consultou em 4 ou 6. As tentativas 2 e 3 ocorreram em 7 e 10. O lote terminou parcial com dez resultados, incluindo a falha explícita de `i05`. A simulação isola a perda de resposta em memória. Os cortes de processo pertencem à [prova em contêineres](../../ensaios/mcp_001/comparar.py).

## Fronteiras e limites

O cliente inicia exclusivamente o arquivo local do servidor com o mesmo Python, em modo isolado, sem carregar o ambiente de usuário. Gera diretório temporário novo, perfil vazio e ambiente próprio. A projeção sintética chega por variável de ambiente criada para o filho e removida por ele ao iniciar. O cliente usa apenas os fluxos do processo, descarta a saída de diagnóstico do servidor e encerra o filho no fim do contexto. O limite físico por troca é de 15 segundos. Os prazos do 429 dependem somente do relógio lógico.

As recusas do cliente não geram chamadas MCP. A auditoria usa o escopo autorizado e substitui campos desconhecidos por valores neutros. Os contadores de transporte distinguem envios e respostas aceitas pelo cliente. Um envio isolado não comprova execução no servidor. Mesmo uma resposta com formato correto exige validação da projeção no executor antes do commit.

Um diretório vazio e variáveis filtradas não impedem que um processo diferente com a mesma identidade do sistema operacional leia outros arquivos acessíveis. A prova usa código local fixo e dados sintéticos. Não valida servidores arbitrários, permissões de sistemas empresariais, credenciais, autenticação remota, HTTP real, cobrança ou compatibilidade geral com SDKs. O adaptador permanece em `ensaios/`. Para esta coleta local, a consulta direta continua sendo a opção mais simples. A separação por processo se justifica quando houver uma fronteira de ferramenta a testar e orçamento para a abertura e a validação do canal.

## Reprodução

Os [19 testes](../../tests/test_conector_mcp.py) passaram em Windows com Python 3.12.10 e SQLite 3.49.1. As verificações incluíram troca de versão ou esquema, mensagem truncada, ID incorreto, chaves duplicadas, divergência entre texto e estrutura, tipo inválido, resposta perdida e tentativas de escrita e acesso cruzado. Uma resposta numérica válida no transporte com o valor de alpha no lugar do de beta foi recusada pelo executor. A consulta ao SQLite encontrou uma reserva e nenhum resultado nessa variante.

Os prefixos SHA-256 dos arquivos medidos, com finais de linha LF, foram `6fcf95cdbc284fde` para o cliente, `824f6e99be3f05d0` para o servidor, `06c795eaeeb3ae73` para o protocolo e `b5f278a9345cdcee` para o executor. Na raiz do repositório, execute o comando abaixo.

```powershell
python -E -s -B -S -m unittest -v tests.test_conector_mcp
```
