# Demonstração portátil de retomada por seleção

**WOLF 0.14.0 · 12/12/2026 · Ensaio local com dados sintéticos**

Quantas vezes o operador precisa mandar a fila continuar até a revisão de dois relatórios? Com três segundos ainda por cumprir após um HTTP 429, foram **três comandos individuais, dois por seleção sem espera e um por seleção com espera**. Os três modos fizeram as mesmas 15 leituras novas. A espera só reduz os comandos quando o prazo ainda impede a próxima leitura.

## Gerar e abrir no Windows

Na raiz de uma cópia descartável do repositório, use Python 3.12 com Tk e uma pasta temporária local fora do projeto. O [gerador](../../ensaios/preparar_lote.py) verifica quatro extrações independentes antes de salvar o ZIP. Se houver erro, a demonstração não está validada.

```powershell
$arquivo = Join-Path ([IO.Path]::GetTempPath()) ("wolf-lote-" + [guid]::NewGuid().ToString("N") + ".zip")
python -I -B -S ensaios/preparar_lote.py $arquivo
if ($LASTEXITCODE -eq 0) { Write-Output $arquivo }
```

1. Extraia o ZIP inteiro numa pasta nova. Abra **Abrir lote.cmd**. O projeto `local / alpha` guarda o andamento em claro e dispensa contas e rede. Use apenas a amostra fictícia.
2. Em [Coleta](painel-coleta.md), confira os quatro resultados de `batch-01` e os dois de `catalogo`. O roteiro autorizou essas duas missões, pausou cada uma depois de gravar os resultados e as deixou prontas para continuar. A terceira missão, `pendente`, continua sem autorização.
3. Abra [Processar seleção](painel-lote.md). Selecione `batch-01` e `catalogo` com **Ctrl** e clique. Em **Espera total em segundos**, informe **15**. Clique em **Iniciar seleção**, confira o projeto e as missões, confirme e mantenha a janela aberta.
4. Confira os dois relatórios disponíveis para aprovação e clique em **Fechar**. Em **Coleta**, filtre por **HTTP 429** em `batch-01`. A primeira tentativa de `i05` foi limitada. Remova o filtro para ver a segunda tentativa confirmada. Confira as 11 leituras dessa missão, as dez de `catalogo` e nenhuma em `pendente`.
5. Extraia outra cópia para repetir com espera zero. Se o prazo ainda estiver em curso, aguarde até o horário informado, clique em **Atualizar lista** e inicie outra seleção apenas com `batch-01`. Quando o processamento do CSV já tiver ocupado todo o intervalo, a fila poderá concluir com a primeira seleção.

A espera máxima vale para o conjunto de missões em primeiro plano. O tempo de trabalho fica fora desse limite. A fila para antes de aprovar relatórios. Se a validade da revisão vencer, use **Renovar** e confira os resultados antes de decidir. As missões da amostra têm prazo de 365 dias a partir da preparação.

## Como medimos

O [cenário do estudo 001](../../fixtures/estudo-001.json) limita a primeira consulta de `i05` em `batch-01` por três segundos. A missão `catalogo` usa uma cópia CSV local dos mesmos dez valores, independente dessa cota. O arquivo de entrada é removido antes da retomada. O programa do ZIP recebe apenas os dados e as regras sintéticas, sem os campos de respostas esperadas.

Cada comando é uma chamada do operador a `Fila.processar` ou a [`Fila.executar_lote`](../../packages/orchestration/lote.py). A contagem começa depois das autorizações e termina quando os dois relatórios aguardam decisão. Exclui a prova de recusa, a navegação, a conferência e a aprovação. Não mede cliques nem minutos de trabalho humano.

| Modo | Comandos por execução | Leituras novas | Total acumulado | Intervalo entre as tentativas de i05 |
| --- | ---: | ---: | ---: | ---: |
| Individual | 3 | 15 | 21 | 3 s |
| Seleção sem espera | 2 | 15 | 21 | 3 s |
| Seleção com espera de até 15 s | 1 | 15 | 21 | 3 s |
| Seleção com até 15 s e relógio do sistema | 1 | 15 | 21 | 3 a 4 s |

Nos três controles, o relógio da fila fica fixo durante o processamento inicial. Nos dois primeiros, o roteiro reabre a fila ao avançar o relógio até o instante liberado para a nova tentativa. No terceiro, o relógio passa a acompanhar o tempo monotônico durante a espera. Nos três, as oito leituras restantes do CSV aconteceram enquanto a primeira missão aguardava. A quarta execução usa o relógio normal do aplicativo desde a abertura. A métrica `espera_ms` soma as pausas da fila. O intervalo entre leituras inclui o trabalho da outra missão e é registrado em segundos inteiros.

## Evidências e limites

No Windows com Python 3.12.10 e SQLite 3.49.1, executamos três rodadas do gerador e uma pela linha de comando, cada qual com quatro extrações. As 16 retomadas preservaram os totais da tabela. A espera registrada ficou entre 3.000 e 3.016 ms com relógio controlado e entre 0 e 1.016 ms com o relógio do sistema. O trabalho no CSV cobriu parte ou todo o intervalo entre as duas leituras de `i05`.

A revisão local em teste partiu de `c7f533f` e incluiu as alterações da versão 0.14.0. O SHA-256 do `WOLF.pyzw` nessas rodadas foi `6e67d7e96138c612940f4cf8f2a6ec52cb034e174ef356992504d8d29565f588`. O gerador informa também o SHA-256 do ZIP. O arquivo externo muda a cada preparação porque os prazos ficam registrados no estado local.

A [geração final](../decisoes/017-lote.md#distribuição-e-compatibilidade), após o ajuste para bloqueio por concorrência, repetiu os quatro modos no aplicativo `069fd15c6799a68c504a3f51e290df122706f443b4ed6f9538cee6a538071e1d`. A execução pelo relógio do Windows registrou três segundos entre tentativas, sem espera ociosa adicional. O CSV ocupou o intervalo.

- Cada modo partiu de sua própria extração do mesmo ZIP. A tentativa de incluir `pendente` foi recusada antes de qualquer consulta, sem mudar os pedidos. A missão permaneceu intacta até o fim.
- O observador de chamadas do conector delegou cada `read_item` à implementação local. As seis confirmações anteriores permaneceram iguais e nenhum desses itens foi relido. Só `i05` de `batch-01` teve duas tentativas. Em cada relatório houve dez resultados distintos, nove conhecidos, dois deles com valor zero, e uma ausência em `i06`.
- A trilha anterior permaneceu íntegra. Cada missão autorizada teve uma consolidação, zero chamadas ao provedor e nenhuma aprovação automática. A preparação e as retomadas bloquearam e contaram eventos Python de `socket`, `subprocess` e `os.system`. Nenhum evento foi observado. Essa verificação cobre os processos Python do ensaio.
- O ZIP contém 15 arquivos, incluindo o aplicativo, o atalho, o guia e o estado inicial. O teste de integridade passou. O gerador recusou um arquivo já existente, uma extensão incorreta e um destino dentro do repositório. O ZIP original manteve o mesmo SHA-256. A [demonstração de coleta](../../ensaios/preparar_coleta.py) também manteve seus 15 arquivos e o atalho original.
- A prova automatizada executou a fila do aplicativo empacotado em processos Python separados. A verificação do [painel Tk](painel-lote.md) é independente. Este exercício não avalia operação em produção, serviços externos nem interrupção de contêiner. Os critérios da [decisão 001](../decisoes/001-executor.md) continuam em vigor.
