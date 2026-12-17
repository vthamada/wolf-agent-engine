# Processar uma seleção de missões

**WOLF 0.14.0 · 12/12/2026 · Ensaio local com dados sintéticos**

Na [central](../../apps/desktop/janela.py), **Rodar fila** avança uma etapa das missões prontas. **Processar** leva uma missão até a próxima espera ou decisão. **Processar seleção** permite restringir o trabalho a um conjunto de missões e definir quanto tempo o operador aceita esperar por elas. Em um projeto protegido, o comando exige conta de operador. A seleção não concede permissão para autorizar leituras, aprovar relatórios ou resolver tentativas incertas.

## Roteiro no Windows

1. Abra **Processar seleção**. A lista começa sem seleção e mostra as prioridades, os estados, os resultados gravados, as leituras e o horário da próxima tentativa registrada.
2. Use **Ctrl** ou **Shift** com clique para selecionar de uma a cem missões com **Sim** na coluna **Disponível**. A ordem de processamento segue a fila do projeto. Uma missão em espera pode estar disponível para entrar na seleção, mesmo que ainda precise aguardar para consultar a fonte.
3. Em **Espera total em segundos**, use um inteiro de 0 a 300. Com zero, a central executa as etapas prontas e pode voltar a uma missão se o trabalho das demais ocupar o intervalo de espera. A duração das consultas e do processamento fica fora desse limite.
4. Clique em **Iniciar seleção**. Confira o projeto, a quantidade de missões e o tempo de espera antes de confirmar. A confirmação mostra até cinco códigos. Para seleções maiores, confira a lista completa antes de iniciar.
5. Mantenha a janela aberta. **Parar** solicita a interrupção. Durante a coleta, o operador pode precisar aguardar a confirmação do item em curso. Se a missão ficar em **Pausada**, feche o painel e use **Retomar** na fila antes de selecioná-la novamente.
6. Confira o motivo do encerramento, as etapas executadas, a espera e os relatórios para aprovação. A coluna **Resultados** inclui falhas explicitamente registradas. Consulte [Coleta](painel-coleta.md) para distinguir uma falha de uma ausência ou de um valor zero. Use **Atualizar lista** para fazer outra seleção. **Fechar** volta à fila.

Na [demonstração portátil](../../ensaios/preparar_lote.py), escolha `batch-01` e `catalogo` e informe 15 segundos. A primeira missão enfrenta um HTTP 429 no quinto item. A segunda usa uma cópia sintética local e pode avançar enquanto a primeira aguarda. A terceira missão, `pendente`, precisa de autorização. O exercício termina antes da aprovação dos dois relatórios.

## O que persiste

O [painel](../../apps/desktop/painel_lote.py) envia à [fila](../../packages/orchestration/lote.py) os pedidos que o operador viu na seleção. Uma seleção desatualizada antes do início é recusada inteira. Se uma revisão mudar durante a execução, confira novamente a fila. As etapas já confirmadas permanecem nos bancos de cada missão. Uma interrupção do aplicativo encerra a execução em primeiro plano. Para continuar, reabra o projeto, confira as pendências e selecione novamente as missões disponíveis.

O processamento ocorre no executor local da janela. Uma fila em memória guarda só o último aviso de progresso para exibição pelo Tk. A atualização do painel não registra dados de catálogo, conteúdo de relatórios ou credenciais. A identidade é conferida antes e depois da operação. O controle de cada etapa continua na fila.

## Verificação

Em Windows com Python 3.12.10 e Tk 8.6.15, o [roteiro de janela](../../ensaios/verificar_lote.py) usou Tk oculto, pasta descartável e relógio controlado. O roteiro simulou as respostas à confirmação. Os [seis testes de apresentação](../../tests/test_painel_lote.py) também passaram.

| Situação | Resultado observado |
| --- | --- |
| Seleção vazia, missão sem autorização, espera de 301 segundos ou confirmação recusada | Nenhuma missão executada. |
| Outra instância pausou a segunda missão antes de iniciar | A seleção ficou indisponível e a primeira missão conservou zero leituras. |
| Duas missões de prioridades diferentes | Ambas chegaram à aprovação com dez leituras e dez resultados. Uma terceira missão disponível e a missão sem autorização permaneceram sem consultas. |
| HTTP 429, limite zero e interrupção durante a espera | Cinco leituras até a liberação. Ao continuar, i05 foi lido nos instantes relativos 0 e 3. O lote terminou com 11 leituras e dez resultados. |
| Parada depois de confirmar o primeiro item | A missão ficou pausada com um resultado e uma leitura. A retomada terminou com dez leituras ao todo. |
| Projeto protegido | O gestor não teve acesso ao botão. Quando a sessão do operador expirou durante a espera, o painel fechou e a fila ficou sem dados visíveis. Novo acesso confirmou as mesmas cinco leituras. |

A prova de parada após o primeiro item usa uma barreira no observador de progresso. A prova de espera usa o relógio lógico da fila. O ensaio não mede a latência de uma API, a legibilidade em todas as escalas de tela nem a duração máxima de uma etapa.

Para repetir em uma cópia descartável, a partir da raiz do projeto e sem contas ou credenciais externas, execute os dois comandos.

```powershell
python -E -s -B -S -m unittest -v tests.test_painel_lote
python -I -B -S ensaios/verificar_lote.py
```
