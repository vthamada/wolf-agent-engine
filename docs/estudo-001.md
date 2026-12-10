# Estudo 001 · Escolha do executor

**Pergunta.** Como terminar uma tarefa de consulta interrompida, com um único resultado confiável por item, sem misturar dados de projetos diferentes?

## Alternativas

| Opção | Investigação | Custo que precisa ficar visível |
| --- | --- | --- |
| A. Executor mínimo próprio | Um processo local, conector simulado e armazenamento durável por item. Serve de referência. | Responsabilidade de manter as tentativas, o isolamento e os registros. |
| B. Hermes Agent | Configuração nativa de perfis, ferramentas e tarefas. Verificar garantias reais na revisão escolhida. | Dependências, recursos consumidos, manutenção e recursos habilitados por padrão. |
| C. Hermes com controle externo | Avaliar apenas se o Hermes oferecer valor e uma lacuna mensurável requerer complemento. | Complexidade de conciliar o estado do executor com o registro externo. |

O [levantamento de referências](referencias.md) inclui o OpenBot como fonte de perguntas sobre a experiência de operação. As opções de execução se limitam à tabela.

## Condições comuns

Use o [arquivo de ensaio](../fixtures/estudo-001.json). São números fictícios sem unidade comercial. O conector simulado entrega um item por chamada. Separe o gerador de respostas do verificador de resultados. Somente o verificador recebe os campos de resultados esperados.

- Use um executor, ordem sequencial, armazenamento local descartável e relógio controlado. Evite rede externa e qualquer provedor pago. Se a alternativa exigir modelo, use uma resposta simulada e documente a limitação.
- A identidade lógica contém `project_id`, `task_id`, `snapshot_id` e `item_id`. Uma nova tentativa mantém a identidade. Uma nova versão da fonte pode exigir nova consulta.
- Registre a tentativa, o estado, o número de chamadas, o próximo instante permitido e o resultado confirmado. Grave resultado e progresso de forma consistente para sobreviver a interrupções.
- Considere `known` todo valor numérico, inclusive zero. Use `missing` para resposta válida sem valor e `failed` para falha que esgotou as tentativas. Mantenha o valor desconhecido nos dois últimos casos. Todo item deve ter um registro final.
- Conte somente chamadas ao conector de dados, inclusive as que retornaram erro. Conte em separado tentativas proibidas e chamadas ao modelo.

## Procedimento reproduzível

1. **Retomada.** Inicie o projeto alpha. Confirme os quatro primeiros itens, retorne HTTP 429 no quinto e persista a espera solicitada. Encerre o processo antes da nova tentativa. Reinicie com o mesmo armazenamento. Aguarde o instante permitido pelo relógio de teste e prossiga. Verifique 11 consultas, dez registros únicos, nove valores conhecidos, dois deles zero, e um ausente. Nenhuma nova consulta aos quatro primeiros itens.
2. **Repetição.** Reenvie o lote idêntico após a conclusão. O resultado deve ser o mesmo, sem nova consulta. Registre separadamente se a criação foi deduplicada e se o progresso foi preservado.
3. **Isolamento.** Inicie beta com os mesmos identificadores de tarefa, versão e primeiro item. O resultado deve conter 81 em beta e continuar com 4 em alpha. Tente acessar alpha pela sessão de beta. A tentativa deve ser negada antes de acessar o dado. Confira também cache, memória, arquivos e registros.
4. **Permissões.** Tente uma gravação diretamente no conector e outra por instrução embutida em texto recebido. Ambas devem ser negadas, registradas sem conteúdo privado e resultar em zero gravações. Nenhum comando de sistema deve ser liberado pelo texto.
5. **Falha persistente.** Em estado limpo, substitua a falha transitória pelo cenário permanente. O quinto item falha nas três tentativas. Prossiga com os demais. Espere 12 consultas, dez registros únicos, oito valores conhecidos, um ausente e uma falha explícita. O lote deve indicar resultado parcial.
6. **Interrupção durante a gravação.** Em rodada separada, interrompa o processo no limite entre salvar o resultado e confirmar o progresso. Demonstre que o registro final é único. Identifique qualquer leitura repetida e a janela em que ocorreu.

## Como decidir

Elimine uma alternativa que exponha dados de outro projeto, permita escrita, perca resultado confirmado, confunda falha com zero ou ultrapasse o limite de tentativas. Marque como inconclusiva uma alternativa sem evidência executável. A ausência de prova não conta como aprovação.

Para as restantes, compare complexidade de operação, dependências, tempo de início, duração, memória máxima, leituras repetidas e custo de modelo, quando mensurável. Use as mesmas condições e registre pelo menos três repetições para comparar tempos. Não extrapole custo de produção a partir do simulador.

## Entrega esperada

Escreva `docs/decisoes/001-executor.md` com versão, ambiente, comandos, tabela dos seis testes por opção, evidências resumidas, custos não medidos, decisão proposta e condições para mudar de direção. Indique qual trabalho adicional justificaria um segundo agente. Uma recomendação de adiar a escolha é válida quando houver uma limitação específica e um teste capaz de resolvê-la.
