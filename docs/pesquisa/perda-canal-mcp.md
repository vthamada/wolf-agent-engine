# O servidor leu o item e caiu antes de responder

**Issue #1 · WOLF 0.17.0 · 12/12/2026 · proposta** · [Comparação dos modos de consulta](cortes-mcp.md)

No corte em `i05`, o servidor executou cinco consultas físicas, o cliente validou quatro respostas de leitura e o SQLite guardou quatro resultados. A primeira tentativa do quinto item já estava reservada. A diferença entre as duas contagens mostra por que a auditoria do cliente, sozinha, não mede todas as consultas realizadas pela fonte.

| Resposta perdida no servidor | Segundos das leituras de `i05` | Consultas físicas no lote | Respostas de leitura validadas | Resultados únicos | Estado final |
| --- | --- | ---: | ---: | ---: | --- |
| Valor conhecido | 0 e 4 | 11 | 10 | 10 | Completo |
| Primeiro de três erros 429 | 0, 4 e 7 | 12 | 11 | 10 | Parcial |

No primeiro caso, o valor entregue pela fonte em 0 não chegou ao cliente. Em 4, a nova tentativa leu o mesmo item e confirmou o valor 1. No segundo, o cliente recebeu o segundo 429 em 4 e persistiu o prazo 7. A reabertura em 6 não consultou a fonte. O terceiro 429 esgotou as tentativas e deixou `i05` como `failed` com valor nulo. Em ambos, os demais itens foram consultados uma única vez. Os dois zeros permaneceram numéricos e `i06` permaneceu ausente. O reenvio em 9 devolveu o mesmo resultado sem nova leitura, criação de tarefa ou abertura do servidor.

Foram doze contêineres com Python 3.12.12 e SQLite 3.46.1. Em dois deles só o processo servidor recebeu o sinal fatal. O processo pai permaneceu ativo o suficiente para constatar a falha do canal. Todas as verificações passaram e o controlador confirmou a remoção do volume.

## Como distinguir as evidências

O [ensaio](../../ensaios/mcp_001/perda_canal.py) confere o SHA-256 do [servidor sintético](../../integrations/mcp/servidor.py) e altera apenas uma cópia temporária. A instrumentação entra imediatamente depois do retorno de `SyntheticConnector.call`, antes de o servidor montar a resposta. Ela registra escopo sintético, item, tentativa, instante, ferramenta, versão e desfecho em um arquivo fora do canal MCP, sem guardar valores. Depois de gravar a primeira leitura de `i05`, o próprio servidor se encerra por `SIGKILL`.

O processo pai confere o código de saída −9 do filho e captura a falha do canal. Ele só lê o arquivo de observação ao sair do executor. O arquivo fica em memória temporária e desaparece com o contêiner. Nenhum passo posterior o recebe. O [cliente](../../integrations/mcp/conector.py) envia cinco pedidos `tools/call`, aceita quatro respostas e emite quatro eventos de leitura. Descoberta e listagem são contadas à parte. O cliente não reenvia a consulta dentro da mesma conexão.

Uma conexão SQLite separada confere as reservas, a qualidade e o valor de cada resultado, a integridade e as chaves estrangeiras. A tentativa 1 de `i05` ficou em `reserved`, sem desfecho e sem prazo no instante do corte. O [executor](../../wolf_engine.py) recebeu uma espera conservadora de três segundos nos dois cenários. Na recuperação em 1, fixou a nova tentativa para 4. Na reabertura em 3 conservou esse prazo. Esses avanços não abriram o processo servidor.

## Reprodução

Na raiz do projeto, com Python 3.12 ou posterior e a imagem Docker Linux da [suíte local](../../ensaios/validar.py) já disponível, execute

```powershell
python -I -B -S ensaios/mcp_001/perda_canal.py
```

O ensaio usa o [controlador Docker do comparativo](../../ensaios/mcp_001/comparar.py) no modo de abertura no despacho. A [fixture](../../fixtures/estudo-001.json) fica no controlador. A sonda e o servidor recebem apenas os dados sintéticos de alpha para o caso corrente, sem gabaritos. O único volume persistente guarda dois bancos independentes, um por cenário, e volta a ser montado a cada avanço. A rede externa fica desativada e o cliente usa um perfil temporário.

| Identificação | Revisão ou SHA-256 com finais de linha LF |
| --- | --- |
| Base com alterações locais | `c7f533f` |
| Servidor original | `824f6e99be3f05d0ccc981f1bad2d80badf64d980f9ba32051d96e69d44819e2` |
| Cópia temporária instrumentada | `d775f0594163b1e709ef3dde224f0c5718835c26cda0d38d0f4917b5230edb33` |
| Cliente com abertura no despacho | `6fcf95cdbc284fde7310cd80b5d760f2abc73bf368391197d5ce0cd75f9d4c56` |
| Ensaio de perda do servidor | `704d352fd71ec4327163b0e06b81b7e1637e850cba755cd5eaea06b18ea00683` |

O executor, o protocolo, o controlador e a imagem seguem as [revisões da série com abertura no despacho](cortes-mcp.md#como-reproduzir). A observação depende da cooperação desta cópia do servidor local. Não é um recibo independente de uma fonte remota. Um corte antes de gravar o marcador, indisponibilidade do disco, morte simultânea do pai ou operações empresariais com efeito externo ficam fora do teste.
