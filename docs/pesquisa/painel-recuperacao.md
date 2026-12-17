# Recuperar uma leitura sem repetir a consulta

**A partir da 0.20.0**, o [painel de recibos](painel-recibo.md) também permite conferir uma resposta validada antes da confirmação da cota e uma leitura do CSV importado. Na primeira situação, a reconciliação genérica fica indisponível enquanto for possível recuperar a resposta.

**WOLF 0.19.0 · 12/12/2026 · Ensaio local com dados sintéticos**

Quando a fonte simulada responde e a missão é interrompida antes de gravar o resultado, a [janela](../../apps/desktop/janela.py) avisa que avançar pode reler a fonte. No exemplo com `i02`, recuperar o zero observado permitiu concluir a coleta com dez leituras. Ao aceitar o reprocessamento sem recuperar, foram onze. A segunda leitura atingiu somente `i02`.

## Como decidir

1. Abra **Coleta** na missão sinalizada. O [painel](../../apps/desktop/painel_coleta.py) seleciona a tentativa indicada pela fila. Use **Limpar** se algum filtro a ocultar.
2. Confira o item, a tentativa, a leitura e a cota. Em um projeto protegido, só a supervisão pode usar **Recuperar leitura**. O botão também fica disponível em projeto aberto. Selecionar outra tentativa remove a ação.
3. Confira a pergunta. **Não** é a resposta padrão. Para HTTP 429, verifique o horário original da espera e se o limite foi atingido. **Sim** registra a decisão na tentativa existente. A recuperação dispensa nova consulta e mantém o orçamento consumido. A aprovação do relatório é separada.
4. Confira a linha atualizada, feche o painel e retome a missão quando ela permitir. Se a tela avisar que não conseguiu confirmar a recuperação, clique em **Atualizar coleta** antes de decidir novamente. Uma segunda janela pode já ter resolvido a pendência.

**Processar** e **Um passo** no detalhe individual pedem confirmação adicional enquanto houver leitura recuperável. A resposta padrão é **Não**. O aviso deixa o operador optar pelo fluxo normal, que pode consumir outra tentativa. Ele não cobre execução em lote, CLI nem chamadas diretas à API.

## Qual registro é suficiente

A [fila](../../packages/orchestration/fila.py) consulta a [inspeção da coleta](../../packages/orchestration/coleta.py). Uma linha **Incerta** isolada não basta. É preciso que a última tentativa de um exemplo sintético esteja no prazo e coincida com o evento da leitura, a resposta validada pela cota e os resultados anteriores. A interface envia o pedido e o comprovante associados à tentativa exibida. Esses dois identificadores ficam fora do texto da tela. A fila confere o estado novamente ao aplicar a decisão.

Sem leitura registrada, uma cota pendente segue o fluxo [Reconciliar cota](painel-coleta.md). Uma missão vencida, um CSV e uma tentativa com resultado já gravado também ficam sem a ação de recuperação.

## Prova no Windows

Na raiz do repositório, com Python 3.12 e Tk instalados, execute os [testes do painel](../../tests/test_painel_coleta.py) e o [roteiro de janela](../../ensaios/verificar_recuperacao.py).

```powershell
python -B -S -m unittest tests.test_painel_coleta
python -I -B -S ensaios/verificar_recuperacao.py
```

O roteiro gera o [aplicativo](../../scripts/empacotar.py) em pasta temporária, carrega a janela da cópia empacotada em outro processo com perfil vazio e usa os [itens do estudo 001](../../fixtures/estudo-001.json). O relógio é controlado. As interrupções usam exceções nos pontos de controle. Durante a recuperação, o teste faz qualquer chamada ao conector falhar e verifica que não houve chamada. A conclusão da coleta usa outra instância da fila na mesma pasta.

| Leitura interrompida antes do commit | Depois da decisão e da retomada | Leituras e reservas finais |
| --- | --- | ---: |
| `i02` com zero | Conhecido, valor 0 | 10 |
| `i06` ausente | Ausente, sem valor | 10 |
| Primeiro HTTP 429 em `i05` | Segunda tentativa após o prazo, valor 1 | 11 |
| Terceiro HTTP 429 em `i05` | Falha sem valor, sem quarta tentativa | 12 |

Nas quatro missões, a recusa manteve a coleta intacta. A confirmação preservou as contagens de reservas e de leituras até a retomada. Em ambos os casos de HTTP 429, a decisão veio um segundo após a leitura e manteve o vencimento original de três segundos. A missão aguardou o prazo e terminou com dez resultados distintos, à espera de aprovação.

O teste recusou um pedido obsoleto após uma decisão em outra instância. Auditor, operador e gestor puderam consultar a coleta sem botão de recuperação. Expirar a sessão durante a confirmação fechou o painel, limpou a fila visível e preservou a leitura para nova decisão.

A prova usa Tk oculto com respostas programadas às caixas de diálogo. Ela não mede legibilidade em diferentes escalas, queda do sistema operacional ou comportamento de fontes externas.

## Reabertura da edição portátil

O [verificador do ZIP](../../ensaios/verificar_portatil.py) abriu uma cópia descartável com as três missões prontas para recuperar. Testou primeiro a desistência e depois a confirmação em cada uma, mantendo o conector bloqueado. A janela foi fechada após as decisões. Outro processo abriu a mesma pasta, conferiu que os comprovantes tinham sido consumidos e acionou **Processar**. As missões `zero`, `ausente` e `limite` chegaram à aprovação com 10, 10 e 11 leituras, respectivamente. Houve uma única recuperação por missão. O ZIP original permaneceu intacto.

Para repetir no Windows, execute `python -I -B -S ensaios/verificar_portatil.py .\WOLF-0.19.0-portatil.zip` com a [edição conferida](../decisoes/022-recuperar-leitura.md#conferência-da-distribuição). A [prova com duas contas de supervisão](../decisoes/022-recuperar-leitura.md#dois-supervisores-com-o-mesmo-pedido) testa a disputa dentro da decisão.
