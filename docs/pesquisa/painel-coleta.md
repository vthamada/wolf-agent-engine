# Auditoria da coleta de uma missão

**WOLF 0.13.0 · 12/12/2026 · Ensaio local com dados sintéticos**

Uma reserva pode sobreviver a uma interrupção entre o registro da tentativa e a consulta. Também é possível que a fonte já tenha respondido e que o resultado ainda não esteja confirmado no SQLite. A [janela da missão](../../apps/desktop/janela.py) oferece a consulta **Coleta** para distinguir essas situações.

## Como consultar

1. Selecione a missão na fila e clique em **Coleta** ao lado do título. Em um projeto protegido, a consulta exige sessão válida e permissão de leitura. O auditor pode abrir o painel.
2. Confira os totais de resultados gravados, reservas e leituras observadas. O total de resultados inclui falhas explícitas. Uma falha conserva o valor como desconhecido. As contagens de cotas pendentes e de tentativas incertas são separadas.
3. Em **Mostrar**, escolha um filtro como **Cota pendente**, **Incertezas**, **Sem leitura registrada**, **HTTP 429** ou **Falha final**. Para restringir a uma referência, digite o código interno completo, por exemplo `i05`, e pressione Enter ou **Filtrar**. **Limpar** remove as duas condições. A tabela mostra até cem tentativas por página.
4. Selecione uma linha para ler a explicação. O cabeçalho mostra a hora da consulta e, quando houver espera, quantos segundos faltavam naquele instante. Use **Atualizar coleta** para obter outra posição.
5. Para tratar uma reserva pendente, feche a janela e confira a ação **Reconciliar cota** na missão. A decisão cabe à supervisão. A reconciliação preserva o custo da tentativa e a espera. Consultar o painel não dispara uma leitura da fonte nem decide pela supervisão.

## Experimentar a retomada no Windows

O [gerador da demonstração](../../ensaios/preparar_coleta.py) cria um ZIP em uma pasta local fora do repositório. Para repetir, execute na raiz do projeto com Python 3.12 e Tk.

```powershell
$arquivo = Join-Path ([IO.Path]::GetTempPath()) ("wolf-coleta-" + [guid]::NewGuid().ToString("N") + ".zip")
python -I -B -S ensaios/preparar_coleta.py $arquivo
Write-Output $arquivo
```

Extraia o ZIP inteiro em uma pasta nova e abra **Abrir coleta.cmd**. O projeto aberto `local / coleta` guarda o progresso na pasta extraída, em claro. O exercício usa dados fictícios e dispensa conta ou rede.

1. Selecione **retomada → Coleta**. A linha de i05 ficou pendente. A primeira interrupção ocorreu após reservar a tentativa e antes de enviar a leitura. A segunda ocorreu depois de gravar a decisão de reconciliação na missão e antes de confirmar a cota compartilhada.
2. Feche o painel e selecione **em-fila**. Essa missão já está autorizada. O processamento aguarda a liberação da cota da primeira missão.
3. Volte a **retomada** e clique em **Reconciliar cota**. O prazo original de três segundos já passou. Confira em **Coleta** a primeira tentativa incerta. Feche o painel e use **Processar**. A referência i05 deve aparecer duas vezes, com somente uma leitura observada. O total esperado é de 11 reservas, dez leituras e dez resultados. A aprovação cabe ao usuário.
4. Confirme que **em-fila** já pode ser processada. Em **historico → Coleta**, filtre por **HTTP 429** e confira a primeira tentativa de i05. A segunda confirmou o valor. O roteiro simulou a aprovação dessa missão.

A preparação usa um relógio que começa dois minutos antes do instante real. As missões têm prazo de 365 dias. Se a validade da amostra tiver terminado, gere outro ZIP. Para reiniciar uma amostra vigente, extraia o ZIP original em outra pasta.

O gerador empacota o aplicativo e cria uma amostra nova em um processo isolado. Antes da entrega, outro processo tenta processar as duas missões bloqueadas e aplicar um pedido de reconciliação da missão errada em uma cópia extraída. As três ações devem ser recusadas. Em seguida, ele exige que a nova reconciliação preserve a trilha e o prazo original e que a retomada complete os dois lotes. Verificamos a recusa de um arquivo já existente, uma extensão errada e um destino interno ao repositório. O ZIP contém 15 arquivos, incluindo os bancos e marcadores do projeto sintético.

Em uma execução adicional no Windows, abrimos a janela de uma cópia extraída com Tk 8.6.15 oculto. Confirmamos a ausência do botão **Processar** em **em-fila** antes de reconciliar. Acionamos **Reconciliar cota** e **Processar** em **retomada**, depois **Processar** em **em-fila**. Também conferimos o HTTP 429 em **historico** e o SHA-256 do ZIP intacto. A prova carregou a janela a partir do aplicativo empacotado. O clique no atalho do Windows ficou fora da verificação.

## O que a linha comprova

A [inspeção](../../packages/orchestration/coleta.py) cruza o registro de tentativas, a trilha local, os resultados e a autoridade de cota. O [painel](../../apps/desktop/painel_coleta.py) exibe as referências internas. Identificadores externos e valores importados ficam fora dessa janela. O filtro por referência usa igualdade e ignora diferenças entre maiúsculas e minúsculas.

| Coluna | Interpretação |
| --- | --- |
| Reserva | **Só cota** indica admissão pela cota sem registro de tentativa no executor. **Sim** indica tentativa registrada. |
| Leitura | **Sem registro** indica que falta uma observação do conector. Isso por si só não permite concluir que a consulta nunca saiu. **HTTP 429** identifica uma resposta observada. |
| Resultado | **Conhecido** inclui zero. **Ausente** representa resposta válida sem dado. **Falha** indica esgotamento das tentativas. O traço significa que essa tentativa não produziu resultado confirmado. |
| Cota | Uma cota **OK** pode coexistir com um resultado ainda incerto. **Pendente** exige conferência. O traço aparece nos exemplos de importação por CSV, que dispensam a cota compartilhada. |
| Espera até | Prazo registrado para a tentativa, em hora local. O histórico pode conservar um prazo vencido ou um 429 da última tentativa. O horário sozinho não autoriza nova execução. |
| Situação | O painel distingue **Pendente**, **Incerta**, **Limitada**, **Confirmada** e **Esgotada**. Uma nova tentativa pode completar o item e preservar a incerteza anterior. |

## Prazo de um HTTP 429 após interrupção

Se o executor já tiver gravado um HTTP 429 e a tentativa ainda puder ser repetida, a fila e o cabeçalho **Coleta** recuperam o prazo mesmo quando o processo parou antes de atualizar a missão. Selecione **Atualizar coleta** para conferir o instante e a linha da tentativa. Com o limite de tentativas atingido, o prazo histórico da linha não autoriza uma quarta leitura. A [decisão 016](../decisoes/016-coleta.md#recuperação-do-prazo-já-gravado) distingue a espera do item da espera da fonte compartilhada.

## Verificação

Usamos Windows, Python 3.12.10, Tk 8.6.15 e SQLite 3.49.1, com relógio controlado, pastas temporárias e os dados do [estudo 001](../../fixtures/estudo-001.json). O [roteiro de janela](../../ensaios/verificar_coleta.py) aciona os botões em Tk oculto. As interrupções são exceções nos pontos de controle da aplicação. A [decisão 001](../decisoes/001-executor.md) reúne as provas de interrupção de processos e contêineres.

| Cenário | Evidência observada |
| --- | --- |
| Antes da chamada de i05 | Cinco reservas e quatro leituras. Atualizar preservou a cota pendente. Depois da reconciliação, o painel indicou três segundos de espera. A conclusão registrou 11 reservas e dez leituras. |
| Depois de ler i05, antes do commit | Cinco leituras observadas. Resultado de i05 em branco e situação incerta. Só i05 precisou de nova tentativa. O lote terminou com 11 leituras e dez resultados. |
| Depois do commit de i05 | Cinco leituras observadas e i05 confirmado. O lote terminou com dez leituras e dez resultados. |
| Falha persistente | Três respostas HTTP 429 para i05 e uma falha explícita na última tentativa. A espera comum também alcançou o item seguinte. Em outro lote, i06 foi exibido como ausente. |
| Controle de acesso | O auditor percorreu 204 observações em três páginas. Os códigos externos e valores do CSV ficaram fora do painel. Atualizar depois de expirar a sessão fechou o painel e limpou a fila. |

Os [seis testes de apresentação](../../tests/test_painel_coleta.py) passaram, inclusive o percurso de dez mil referências distribuídas em cem páginas. O [roteiro anterior da janela](../../ensaios/verificar_janela.py) também passou. O ensaio funcional não mediu a legibilidade em diferentes escalas de tela nem a latência com um provedor externo.

Repetimos o roteiro de coleta com o programa do [gerador de distribuição](../../scripts/empacotar.py) em uma pasta isolada contendo apenas o aplicativo e o roteiro. A candidata local `WOLF.pyzw` com SHA-256 `62d0eb2bd51d585847f6851be34b95070ac14960d43a2391e3c81a5964ca0874` reproduziu os resultados. A [versão final](../decisoes/016-coleta.md#ambiente-e-reprodução) repetiu os seis roteiros de janela, incluindo a conferência da coleta. O prazo de HTTP 429 foi verificado adicionalmente na API local e no teste de interrupção do aplicativo empacotado.

Para repetir em um ambiente descartável com Python 3.12 e Tk disponíveis, use a raiz do repositório.

```powershell
python -E -s -B -S -m unittest -v tests.test_painel_coleta
python -I -B -S ensaios/verificar_coleta.py
python -I -B -S ensaios/verificar_janela.py
```
