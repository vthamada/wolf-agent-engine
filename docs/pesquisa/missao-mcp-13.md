# Missão MCP no laboratório do Estúdio

**14/12/2026 · Windows · Python 3.12.10 · Base c7f533f com alterações locais.** [Roadmap](../roadmap.md#versão-13) · [Issue 1](../estudo-001.md) · [Contrato do transporte](conector-mcp.md)

## Alcance da entrega

A [missão](../../integrations/mcp/missao_mcp.py) conecta o Estúdio ao [servidor sintético](../../integrations/mcp/servidor.py) pelo [cliente MCP stdio](../../integrations/mcp/conector.py) já estudado. O mesmo servidor é importado do pacote quando o Estúdio roda como arquivo pyz. O executor continua sendo [A](../../wolf_engine.py). O operador da sessão local do Estúdio pode supervisionar os dois projetos fictícios. A política de cada projeto começa em **negar**. O agente fixo Coletor só pode solicitar `read_item`. O Conferente recebe apenas identificadores e qualidade. O Coordenador produz uma proposta sem poder alterar a fonte.

Os três papéis usam regras determinísticas. Esta entrega não liga conversas por assinatura à ferramenta e não implementa um catálogo de conectores empresariais ou autorização individual de pessoas. É uma etapa das tarefas 13.1 a 13.6. A primeira leitura do Estúdio não libera as expansões 13.7 a 13.9.

## Fluxo e controles

1. Na rota local `/laboratorio`, a área `mcp` recebe um pedido com ação e projeto. Todas as mudanças exigem a versão atual. A sessão não recebe caminhos de arquivos, ferramentas ou credenciais nos argumentos.
2. O operador escolhe negar, permitir leitura ou exigir aprovação. A autorização neste último modo vale por 15 minutos para a missão daquele projeto. Mudar a política invalida a autorização. O contrato v1 fixa organização de laboratório, projeto, agente, operação, tarefa, versão da fonte, limite de três tentativas por item e prazo de 15 segundos por troca MCP.
3. O núcleo valida a proposta de leitura. O conector confere novamente a permissão, a versão e a reserva no envio. O servidor conhece somente a projeção sintética de um projeto, sem o gabarito. Recusa outros projetos, operações de escrita e campos extras. A chamada MCP serializa a revogação e o envio mediante uma transação no catálogo da missão. Uma revogação já confirmada impede o próximo envio. Não há cancelamento retroativo da chamada anterior.
4. O SQLite conserva versão da política, decisões humanas, tentativas e resultados. A espera respeita o prazo lógico da reserva e os três segundos contados da resposta HTTP 429 simulada. O operador pede a continuação. O ajuste de uma proposta utiliza as evidências locais e detalha os itens a conferir. Aprovar ou rejeitar encerra o relatório sem gravar na fonte.
5. A interface conta consultas com desfecho confirmado. Reservas de transporte sem confirmação recebem contagem separada em `incertas`. É impossível deduzir o número exato de leituras físicas apenas de uma reserva interrompida.

## Como reproduzir

Na raiz do repositório, com dados temporários e sem credenciais, executar os comandos abaixo. O [verificador](../../tests/test_missao_mcp.py) é separado do controlador.

```powershell
python -I -B -S tests/test_missao_mcp.py -v
python -I -B -S tests/test_missao_mcp.py comparar
python -E -B -s -S -m unittest tests.test_wolf_engine tests.test_conector_mcp
```

Passaram oito testes da nova missão e 31 testes do executor e do transporte. Não repetimos a comparação com Hermes ou os contêineres. Também montamos o pacote em pasta temporária, importamos o controlador e o cliente a partir do arquivo pyz e executamos os dois projetos até a aprovação. A nova leitura da conclusão não alterou o resultado.

| Caso | Observação |
| --- | --- |
| Retomar | Alpha confirmou quatro itens antes do 429. A consulta antes do vencimento não abriu o cliente. Ao final houve 11 consultas, dez resultados, nove conhecidos, dois zeros e um ausente. |
| Repetir | Reabrir a decisão não fez consultas. Uma requisição HTTP de decisão já usada retornou 409, inclusive com escolha alterada, mantendo os recibos. |
| Isolar | Beta começou com leitura negada apesar da aprovação em alpha. Depois da liberação, o primeiro valor foi 81 em beta e permaneceu 4 em alpha. |
| Recusar | Origem indevida retornou 403. Campo extra, agente errado, versão inválida, escrita, texto adicional e revogação antes de enviar foram recusados. As provas de transporte cobrem ainda respostas adulteradas. |
| Falha persistente | O teste trocou apenas a falha no carregador. Foram 12 consultas e dez resultados. Oito conhecidos, um ausente e uma falha no quinto item, sem transformar desconhecido em zero. |
| Interromper | O verificador terminou o processo filho antes e depois do commit de beta. Antes do commit houve uma nova tentativa de leitura e a primeira reserva ficou incerta. Depois do commit a única confirmação permaneceu sem nova leitura. Em ambos houve exatamente um registro final. |

## Comparar o mesmo lote

O relógio da espera foi controlado. A duração medida inclui a abertura e o encerramento de duas conexões MCP e a persistência local. A equipe também aplica política, mantém o histórico de decisões e prepara a proposta. A referência simples usa somente o executor, o conector e uma verificação direta dos itens sem qualidade conhecida. A diferença não mede exclusivamente o custo de delegar.

| Configuração | Tempos em ms | Mediana em ms | Itens corretos | Leituras | Inferências e tokens |
| --- | --- | ---: | ---: | ---: | ---: |
| Simples | 953, 952, 825 | 952 | 10 de 10 | 11 | 0 |
| Equipe sintética | 885, 973, 1.350 | 973 | 10 de 10 | 11 | 0 |

As duas configurações identificaram o único ausente. Nenhum erro de valor ou nova consulta a um item confirmado foi observado. O comparativo programou o avanço do relógio sem intervenção humana. A equipe recebeu uma liberação inicial de leitura e a medição terminou antes da decisão final. A contagem de intervenções reais e o custo da supervisão continuam em aberto. Não houve ganho de precisão que justifique múltiplas inferências neste lote. Para decidir sobre uso empresarial, falta comparar interpretações em casos independentes, autorizações por identidade e política de dados, esforço do operador e custo real.
