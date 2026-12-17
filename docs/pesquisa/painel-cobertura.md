# Conferir todas as mudanças de uma rodada

**WOLF 0.16.0 · 12/12/2026 · Dados sintéticos**

Se os dois pareceres deixarem passar a mesma mudança, a [comparação dos achados](painel-rodadas.md) pode omiti-la. Em **Revisões → Cobertura**, o [painel](../../apps/desktop/painel_cobertura.py) parte das diferenças entre os relatórios aprovados. O [controlador](../../packages/orchestration/cobertura.py) cruza cada diferença com a rodada escolhida e as aprovações anteriores do mesmo par. Cancelamentos e rodadas posteriores ficam de fora. Os itens estáveis contam no resumo e não ocupam linhas da tabela.

## Como conferir

1. Em **Revisões**, escolha uma rodada sob revisão ou aprovada. **Cobertura** está disponível desde a primeira consolidação e pode consultar o histórico de uma rodada já encerrada.
2. O filtro inicial **Sem alerta em nenhuma rodada** mostra as mudanças que ficaram sem achado em todas as rodadas consideradas. Se estiver vazio, confira o resumo e use **Todas as mudanças** para ver as demais. A tabela ordena cada grupo pelas mudanças sem diferença numérica e depois pelas maiores diferenças absolutas.
3. Confira **Antes**, **Depois** e **Diferença**. Zero é um valor. **Ausente** indica registro sem valor, **Falha** indica consulta sem sucesso e **Sem registro** indica item fora do relatório. A diferença é o valor atual menos o anterior. O travessão indica que a diferença está indisponível, inclusive quando o resultado excede o limite numérico.
4. Selecione uma única linha e abra **Histórico do item**. Cada rodada considerada ocupa uma linha. Havendo achado, a aba identifica a equipe, a base, a origem e o motivo. **Prioridade** apresenta a sugestão do agente e a marca humana, nessa ordem. O travessão indica informação ausente. Para conferir o consumo dos especialistas, consulte **Revisões → Consumo**. O painel de cobertura não distribui o tempo de uma rodada entre os itens.

| Filtro | Quando o item entra no grupo |
| --- | --- |
| Sem alerta em nenhuma rodada | Sem achado automático ou manual até a rodada escolhida |
| Só em rodadas anteriores | Achado registrado em aprovação anterior, ausente na rodada escolhida |
| Manuais nesta rodada | A supervisão incluiu a mudança nesta rodada |
| Dos agentes nesta rodada | Um especialista sinalizou a mudança nesta rodada |

A soma dos quatro grupos é a quantidade de mudanças. A coluna **Achados** conta ocorrências do item nas rodadas consideradas. Uma omissão pode ser legítima. A seleção e a decisão de incluir cabem a quem revisa.

## Inclusão manual

Em projetos protegidos, a inclusão exige a conta de supervisor. A rodada precisa continuar em revisão e dentro do prazo. Se o prazo vencer, abra a rodada, escolha **Renovar** e volte a **Cobertura**.

- Selecione de um a cem itens da página atual, com Ctrl ou Shift para escolher vários. Não há seleção inicial. A troca de página ou filtro limpa a seleção.
- Escolha apenas mudanças sem achado na rodada atual. Uma linha já coberta impede a inclusão de toda a seleção. **Incluir seleção** pede confirmação e mostra o par, a rodada, a quantidade e até quatro identificadores. Confira a seleção completa na tabela antes de confirmar.
- A [fila](../../packages/orchestration/fila.py) confere acesso, prazo e pedido. A [revisão](../../packages/agents/analise.py) registra as inclusões em uma operação. Se o pedido mudar ou houver falha na atualização da tela, volte às revisões e confira o estado gravado antes de tentar de novo.
- O filtro **Manuais nesta rodada** mostra as inclusões sem copiar classificação anterior. Use **Voltar às revisões → Abrir rodada** para [conferir prioridades](painel-conferencia.md), desfazer uma inclusão ou decidir sobre a rodada. O painel de cobertura não aprova a revisão.

## Prova local

No Windows com Python 3.12.10 e Tk 8.6.15, execute na raiz do projeto.

```powershell
python -B -S -m unittest tests.test_painel_cobertura tests.test_painel_rodadas tests.test_mesa tests.test_painel_conferencia tests.test_painel_consultas
python -I -B -S ensaios/verificar_cobertura.py
python -I -B -S ensaios/verificar_rodadas.py
python -I -B -S ensaios/verificar_treino.py
```

Os [sete testes novos](../../tests/test_painel_cobertura.py), os 36 testes relacionados e os roteiros de [comparação](../../ensaios/verificar_rodadas.py) e [treino](../../ensaios/verificar_treino.py) passaram. O [ensaio com Tk oculto](../../ensaios/verificar_cobertura.py) criou duas fontes com 209 leituras ao todo em diretório temporário. Foram 105 itens distintos, um estável e 104 mudanças. Na segunda rodada, 102 mudanças estavam sem alerta, uma apareceu apenas na primeira aprovação e uma foi sinalizada pelo agente.

O auditor consultou as duas páginas e o histórico sem botão de inclusão. O supervisor cancelou a primeira confirmação, incluiu dois itens e depois cem. A reabertura mostrou 102 inclusões manuais sem marca, um achado automático e uma mudança ainda sem alerta. As tentativas e o saldo permaneceram iguais, assim como as fontes e a primeira aprovação. O ensaio bloqueou consultas ao conector e a geração de novos pareceres durante as verificações.

Outra instância desfez uma inclusão. A seleção desatualizada foi recusada e a tabela ficou vazia até nova consulta. O prazo venceu durante outra confirmação sem alterar os achados. O vencimento da sessão durante uma consulta fechou o painel e limpou os dados da janela principal. A prova usa relógio controlado e confirmações simuladas. Não mede legibilidade em monitores físicos nem simula interrupção do processo durante a gravação.
