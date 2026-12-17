# Conferência de prioridades na mesa de revisão

**Proposta · 12/12/2026 · WOLF 0.9.0**

## Quando usar

Na [avaliação de triagem](avaliacao-triagem.md), até uma lista com dez críticos nas dez primeiras posições podia deixar quatro críticos classificados como normais. A conferência permite que a supervisão registre a prioridade de cada achado e avalie a triagem sobre uma rodada aprovada. A prioridade humana fica ao lado da sugestão original, inclusive quando as duas divergem.

A conferência é opcional no início de cada rodada. **Faça uma [cópia do projeto](../recuperacao.md) antes da primeira marcação ou da primeira reserva de equipe no WOLF 0.9.** O primeiro desses eventos exige a versão 0.9 ou posterior para reabri-lo. Em um projeto protegido, o supervisor decide. As contas com permissão de leitura podem consultar as classificações.

## Como conferir os achados

1. Em **Revisões**, selecione uma rodada vigente e use **Abrir rodada**. Quando a consolidação terminar, examine **Achados** e **Outras mudanças**. Inclua nos achados as mudanças adicionais que precisam de conferência.
2. Na aba **Conferência**, compare os valores de antes e depois e, quando disponível, a base histórica. A coluna **Sugestão** preserva a decisão do método local. **Sem triagem** pode indicar uma inclusão manual, uma etapa sem método ou uma falha. A aba **Triagem**, quando disponível, informa as falhas. A coluna **Supervisão** começa como **Pendente**.
3. Selecione uma linha e escolha **Alta** ou **Normal**. A primeira marcação pede confirmação com **Não** selecionado. Aceitar exige conferir todos os achados antes de aprovar essa rodada, mesmo que todas as marcações sejam desfeitas. Recusar mantém a rodada no estado anterior.
4. Para marcar um grupo na mesma página, selecione as linhas com **Ctrl** ou **Shift**. A mesa envia apenas os itens que precisam mudar. Quando há mais de uma alteração, confira a quantidade na confirmação do lote. A seleção fica restrita à página atual de até 100 achados.
5. Use **Próximo pendente** para avançar entre páginas. Depois da última pendência, a busca volta ao início. Se precisar interromper, aguarde o fim da gravação e feche a mesa. Ao reabrir uma revisão com pendências, a aba seleciona o primeiro achado ainda sem prioridade humana.
6. Para corrigir uma decisão, marque a outra prioridade ou use **Desmarcar**. Antes de desfazer uma inclusão manual que já recebeu uma prioridade humana, desmarque-a. A renovação de um prazo vencido conserva as marcações existentes.
7. Confira os totais. Uma divergência exige que haja tanto uma sugestão como uma marca humana, com classes distintas. Quando não houver mais pendências, **Aprovar revisão** fica disponível dentro do prazo. A marcação do último achado não aprova a rodada.

Em **Revisões**, selecione uma rodada aprovada com prioridades humanas e use **Avaliar métodos**. **Original** conserva a ordem da lista. **Gravada** recupera as sugestões registradas. As outras 36 linhas comparam pares de métodos locais, incluindo a opção desativada. Altere **Tamanho do topo** e use **Recalcular** para medir quantas prioridades humanas altas cabem nas primeiras posições. A avaliação mantém os pareceres e as prioridades da rodada. Como o supervisor vê a sugestão durante a marcação, esta comparação não é um ensaio cego.

## Evidência e reprodução

O [painel](../../apps/desktop/painel_conferencia.py) apresenta os valores e encaminha os comandos para a [mesa](../../apps/desktop/mesa.py). A [conferência](../../packages/orchestration/conferencia.py) verifica as referências, as mudanças de prioridade e a completude antes de aprovar. O [avaliador](../../packages/orchestration/avaliacao.py) usa a rodada aprovada e o [painel de avaliação](../../apps/desktop/painel_avaliacao.py) mostra as métricas.

Em uma cópia descartável no Windows com Python 3.12 e Tk, sem credenciais e com dados sintéticos, use os comandos abaixo.

```powershell
python -E -s -B -S -m unittest -v tests.test_mesa tests.test_painel_consultas tests.test_painel_conferencia
python -I -B -S ensaios/verificar_consultas.py
python -I -B -S ensaios/verificar_janela.py
python -I -B -S ensaios/verificar_times.py
$treino = Join-Path ([IO.Path]::GetTempPath()) ("wolf-conferencia-" + [guid]::NewGuid().ToString("N"))
python -I -B -S ensaios/preparar_demonstracao.py $treino --verificar-janela
```

Passaram os 23 testes de [mesa](../../tests/test_mesa.py), [consultas](../../tests/test_painel_consultas.py) e [conferência](../../tests/test_painel_conferencia.py). Os roteiros de janela, equipes e [consultas com Tk oculto](../../ensaios/verificar_consultas.py) verificaram o fluxo antigo sem conferência e o novo fluxo com seleção manual, recusa de ativação e de lote, interrupção, correção e aprovação. O teste de conferência verificou a preservação das tentativas dos especialistas.

Em um teste separado de navegação, 204 linhas sintéticas ocuparam três páginas. A busca saiu da primeira página, chegou à última e voltou à primeira. Essa prova usou a tabela e um receptor de comandos de teste. O lote real da mesa tinha quatro achados, incluindo um manual. Na demonstração empacotada, a avaliação da primeira rodada exibiu as 38 linhas e recalculou o topo de dois para um sem modificar a rodada. A retomada da segunda rodada produziu cinco achados, uma tentativa de saldo e nenhum reenvio. O roteiro preservou a pasta inicial de treino. Os testes de Tk usaram janelas ocultas e não mediram o tempo de trabalho de um supervisor.
