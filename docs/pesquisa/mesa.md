# Mesa de revisão local de dois relatórios

Prova funcional de 12/12/2026. A [mesa](../../apps/desktop/mesa.py) usa dois especialistas para conferir relatórios já aprovados do mesmo projeto. A [fila](../../packages/orchestration/fila.py) guarda as rodadas e os pareceres. A análise não consulta a fonte outra vez.

## Como operar

1. Abra a missão mais recente, escolha **Comparar**, selecione o relatório anterior e use **Analisar em equipe**. Confira a ordem das duas missões. Uma queda de valor em uma direção pode aparecer como alta na outra.
2. Escolha a regra de cada especialista e onde será executada. **No aplicativo** e **Processo separado** executam cálculos locais. Nenhum dos dois usa um modelo de IA. Clique em **Criar revisão**.
3. Use **Um passo** para examinar cada parecer à medida que fica pronto ou **Processar** para avançar até a decisão humana. A consolidação exige os dois pareceres. A aba **Achados** mostra até cem linhas por página. Consulte **Histórico** para verificar as etapas da rodada.
4. Confira os valores antes de aprovar. Zero é exibido como número. **Ausente** indica consulta válida sem valor. **Falha** indica uma consulta sem resultado confirmado. **Sem registro** indica que o identificador não aparece naquele relatório.
5. Escolha **Aprovar revisão** e confirme na caixa de diálogo. Se o prazo de cinco minutos vencer, use **Atualizar**, **Renovar** e confira os achados novamente. O CSV fica disponível após a aprovação. **Cancelar revisão** encerra a rodada e preserva os dois relatórios originais.
6. Após aprovação ou cancelamento, **Nova rodada** permite trocar os perfis. **Iniciar rodada** pede confirmação. O histórico das rodadas anteriores permanece no projeto.
7. Na janela principal, **Revisões** lista as rodadas do projeto com as pendentes primeiro. **Abrir rodada** retoma a rodada mais recente do par. **Exportar rodada** permite recuperar uma decisão anterior já aprovada, inclusive após cancelar a seguinte.

Na versão 0.3.1, a aba **Outras mudanças** apresenta diferenças que não geraram alertas. Selecione uma linha e use **Incluir nos achados** para encaminhá-la ao relatório com a etapa `supervisor`. Para reverter essa decisão antes da aprovação, selecione a linha na aba **Achados** e use **Desfazer inclusão**. Essa operação preserva os pareceres automáticos, exige a revisão vigente e mantém o prazo original. O histórico conserva uma referência interna por decisão manual.

No exemplo, os especialistas selecionam quatro itens. SKU-001, SKU-006 e SKU-011 aparecem em **Outras mudanças**. O número de achados e a quantidade de mudanças são medidas diferentes. Um dado que permaneceu ausente nos dois relatórios, por exemplo, pode gerar um alerta de integridade sem ter mudado.

## Regras disponíveis

Os [analistas locais](../../extensions/local/analistas.py) recebem referências internas. O especialista de integridade verifica a presença e a qualidade dos registros. O de variação recebe pares de valores conhecidos.

| Especialista | Regra | O que sinaliza |
| --- | --- | --- |
| Integridade | Cobertura | Saída de um item, falha ou ausência de valor na versão atual. |
| Integridade | Cadastro | Inclui também os novos identificadores com valor conhecido. |
| Variação | Limiar | Mudanças envolvendo zero ou sinal, e altas ou quedas de pelo menos 50%. |
| Variação | Robusto | Também sinaliza mudanças envolvendo zero ou sinal. Para os outros pares, considera a mediana das variações e o desvio absoluto mediano. Se houver menos de cinco pares comparáveis, usa o limiar de 50%. |

A [coordenação](../../packages/agents/analise.py) registra os dois pareceres antes da decisão. Os pedidos identificam a versão exibida. Diante de uma recusa, atualize a mesa antes de agir. A interface evita disparos repetidos, executa o trabalho fora da thread gráfica e aguarda sua conclusão antes de fechar. A ação de cancelamento atua entre etapas.

## Verificação

Em cópia temporária sem credenciais, execute os [seis testes do controlador](../../tests/test_mesa.py) na raiz da cópia. Eles verificam a seleção dos perfis, o limite da decisão humana, a aprovação vencida, a recusa de pedido antigo, a vinculação da exportação à rodada, os valores desconhecidos e a entrega assíncrona. Não precisam de monitor.

```powershell
python -E -s -B -S -m unittest -v tests.test_mesa
```

Os seis testes passaram no Windows com Python 3.12.10. Uma verificação adicional usou Tk 8.6.15 com janela oculta e dois relatórios sintéticos. Na primeira rodada, um especialista executou no aplicativo e outro em processo separado. A confirmação recusada deixou a revisão pendente. Após avanço de 300 segundos no relógio de teste, foi preciso renovar antes de aprovar e exportar o CSV. A segunda rodada foi cancelada. As respostas aos diálogos e a escolha do arquivo foram simuladas. Esta prova não mede a qualidade das regras em dados empresariais ou a acessibilidade visual da janela.
