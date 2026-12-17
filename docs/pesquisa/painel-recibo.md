# Recuperar a leitura pelo comprovante

**WOLF 0.20.0 · 12/12/2026 · Ensaio local com dados sintéticos**

O [painel Coleta](../../apps/desktop/painel_coleta.py) passa a distinguir duas situações que antes pareciam iguais. Se a fonte respondeu, a missão pode ter guardado apenas a observação ou também o comprovante da resposta validada. A observação sozinha não autoriza recuperar o resultado. A [decisão anterior](../decisoes/022-recuperar-leitura.md) continua aplicável aos exemplos com cota confirmada.

## Como escolher a ação

Abra **Coleta** na missão interrompida. O painel seleciona a tentativa recuperável, inclusive em páginas posteriores de um CSV. Selecione **Limpar** para remover filtros e voltar à tentativa. A recuperação exige um projeto aberto ou uma sessão de supervisão no projeto protegido.

| O que ficou gravado | Como proceder |
| --- | --- |
| CSV importado, com comprovante e sem resultado | Confira a referência interna e o tipo de leitura. **Recuperar leitura** usa a cópia importada mesmo quando o arquivo original já não está na pasta. O CSV não usa cota compartilhada. |
| Resposta validada, cota pendente | Use **Recuperar leitura**. A decisão também conclui a cota. A janela não oferece **Reconciliar cota**, **Processar** ou **Um passo** enquanto aguarda essa decisão. |
| Cota pendente sem comprovante | Use **Reconciliar cota** após conferir a tentativa. Mesmo uma linha com leitura **Conhecido** pode estar nessa situação. |
| Cota confirmada e resultado pendente | Confira a leitura e a cota como no [procedimento da 0.19](painel-recuperacao.md). |
| Resultado já gravado | A recuperação fica indisponível. Retome o trabalho restante. |

A pergunta identifica missão, referência interna, tentativa e desfecho. Para um HTTP 429, informa o horário original de espera e avisa se o limite foi atingido. **Não** é a resposta padrão. **Sim** consome o comprovante sem nova leitura ou tentativa. A aprovação do relatório continua separada. Se a confirmação falhar, use **Atualizar coleta** antes de tentar novamente.

Nos casos de CSV ou cota já confirmada, os comandos individuais **Processar** e **Um passo** pedem confirmação adicional quando há uma leitura recuperável. Aceitar pode provocar nova consulta. A [janela](../../apps/desktop/janela.py) mostra um aviso diferente se a resposta ainda aguarda a confirmação da cota.

## Evidência exigida

O [fluxo da missão](../../packages/missions/fluxo.py) guarda um recibo da última resposta validada, vinculado à entrada imutável, ao evento da leitura e ao prazo. A [inspeção](../../packages/orchestration/coleta.py) confere reserva, trilha, resultados anteriores e estado da cota. A [fila](../../packages/orchestration/fila.py) expõe a origem `arquivo` ou `antes_cota` nos novos casos. Ao confirmar, revalida o pedido e o comprovante. A interface limita a ação à linha indicada. A janela de Coleta e a pergunta omitem o caminho, o identificador externo, o valor, o pedido e o comprovante.

## Reprodução

Na raiz do repositório, com Python 3.12 e Tk no Windows, execute os [testes de apresentação](../../tests/test_painel_coleta.py) e o [ensaio da janela](../../ensaios/verificar_recuperacao.py).

```powershell
python -B -S -m unittest tests.test_painel_coleta
python -I -B -S ensaios/verificar_recuperacao.py
```

O roteiro gera o [aplicativo](../../scripts/empacotar.py) em uma pasta temporária. Cada grupo usa seu próprio processo, perfil vazio, projeto descartável e relógio controlado. A prova interrompe a execução com exceções nos pontos de controle. O conector está bloqueado durante a decisão. Outra instância da fila retoma o processamento na mesma pasta.

### Resultado com o programa empacotado

Os doze testes unitários e os cinco grupos da janela passaram no Windows com Python 3.12.10, Tcl 8.6.15 e SQLite 3.49.1. O SHA-256 de `WOLF.pyzw` foi `9d3bcd64432d9ea63d10e104b9fb894489e678ef70259d926b44e57d4ab80a73`.

A prova repetiu os mesmos casos do [estudo 001](../../fixtures/estudo-001.json) em dois pontos. O corte `after_receipt` ocorreu antes de confirmar a cota. O corte `before_commit` ocorreu após confirmá-la e antes do commit do resultado. Cada célula numérica abaixo mostra o total de leituras da missão, igual ao número de reservas.

| Caso | Antes de confirmar a cota | Com cota confirmada | Resultado do item |
| --- | ---: | ---: | --- |
| Zero em `i02` | 10 | 10 | Conhecido, valor 0 |
| Ausência em `i06` | 10 | 10 | Ausente, sem valor |
| Primeiro 429 em `i05` | 11 | 11 | Conhecido na segunda tentativa |
| Terceiro 429 em `i05` | 12 | 12 | Falha sem quarta tentativa |

Cada missão terminou com dez resultados distintos à espera de aprovação. Nos dois cortes com HTTP 429, confirmar um segundo depois da consulta preservou o prazo de três segundos contado desde a resposta original. Os demais itens tiveram uma única tentativa.

- **CSV sem o original.** Em 102 itens, o painel abriu na segunda página e recuperou o zero de `i00102` após `after_receipt`. Em dois itens, recuperou a ausência em `i00002` após `before_commit`. As duas importações terminaram com uma leitura e uma reserva por item. O ensaio verificou a remoção do arquivo temporário original antes de abrir cada painel.
- **Sem comprovante.** Um corte em `before_receipt` deixou leitura conhecida tanto no CSV como no exemplo sintético com cota. Nenhum ofereceu recuperação. Só o segundo exibiu o encaminhamento para reconciliar a cota. O teste também recusou recuperação antes da chamada, após o commit e com a missão vencida.
- **Consentimento e acesso.** Recusar a pergunta preservou o estado da coleta. Aceitar o processamento comum sem recuperar o zero repetiu apenas `i02`, com onze leituras no total. Gestor, operador e auditor não receberam o botão. Uma decisão concorrente invalidou o pedido aberto. Expirar a sessão durante a confirmação limpou a tela e preservou o comprovante. A supervisão entrou novamente e recuperou a leitura com registro na trilha.

A janela Tk permaneceu oculta e as respostas às perguntas foram programadas. A prova cobre os comandos e o estado persistido. Ficam fora dela a legibilidade em diferentes escalas, um encerramento forçado pelo sistema operacional e fontes externas.
