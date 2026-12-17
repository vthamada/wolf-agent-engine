# Continuidade do Desktop após reinicialização do Windows

16/12/2026 · Base `0f8ee6a` · [Roadmap](roadmap.md) 17.3 e 22.3 · [Diagnóstico](../packages/memory/continuidade_desktop.py) · [Regressões](../tests/test_continuidade_desktop.py)

## Objetivo

O operador pode comparar os recibos de um catálogo de conversas já existente antes e depois de uma parada. O comando aceita os formatos 6 e 7, usa uma transação de leitura e exige pelo menos um turno confirmado para criar o marco. Não instala serviços, não consulta clientes, não reinicia o sistema e não altera tarefas. A marcação é optativa e grava um novo arquivo protegido. A conferência pode ser repetida.

A comparação é complementar ao [exercício de recuperação da fila](pesquisa/recuperacao18.md). Este diagnóstico cobre o catálogo do Desktop, sem concluir a homologação do executor empresarial.

## Procedimento na mesma estação

Na raiz do repositório, com o mesmo usuário Windows e Python 3.12 ou superior, execute antes da manutenção autorizada. Aguarde a conclusão das chamadas sempre que possível. Preserve uma cópia protegida separada segundo a política da organização.

```powershell
$dados = Join-Path $env:LOCALAPPDATA 'WOLF\Desktop\dados-estudio-18'
$antes = python -I -B -S wolf_servico.py --pasta $dados continuidade --marcar | ConvertFrom-Json
$antes.resultado
```

Guarde o identificador `marco` em registro operacional privado. A variável do PowerShell desaparece durante a reinicialização. O arquivo local `continuidade-<marco>.bin` contém resumos da integridade, sequências, tempos e uma referência da instalação com sal próprio protegidos por DPAPI. A janela é de sete dias a partir da medição. A expiração não apaga o arquivo. O operador aplica a política local de retenção após a revisão.

Após a manutenção, confira com o mesmo perfil antes de disparar novas chamadas. Se houver aviso de transação incompleta, reabra o aplicativo em condições controladas para permitir a recuperação normal do SQLite. Não remova arquivos de diário manualmente.

```powershell
$dados = Join-Path $env:LOCALAPPDATA 'WOLF\Desktop\dados-estudio-18'
$marco = Read-Host 'Identificador do marco'
python -I -B -S wolf_servico.py --pasta $dados continuidade --conferir $marco
```

No pacote que contém o módulo, pode-se usar o Python incluído a partir da pasta do programa. Substitua `python -I -B -S wolf_servico.py` por `.\python.exe -I -B -S WOLF-Estudio.pyz servico`.

## Interpretação

- `ok` informa apenas se o comando conseguiu medir. O operador deve interpretar todos os campos e registrar a decisão.
- `mesma_inicializacao` indica que o último evento continua igual. `reinicio_compativel` exige número de evento maior, horário inicial posterior ao marco e tempo ligado menor que o intervalo, com folga de dois segundos. `expirado` e `inconclusivo` impedem usar a medição como evidência de reinício.
- O evento 12 do [Microsoft-Windows-Kernel-General](https://learn.microsoft.com/en-us/troubleshoot/windows-server/performance/troubleshoot-unexpected-reboots-system-event-logs) é lido pelo utilitário do sistema. Comparamos `StartTime` ao relógio UTC descontado o tempo ligado. Uma discrepância superior a 120 segundos, ausência de permissão, relógio incompatível ou marco inválido interrompe a conferência. Limpeza do log, restauração de imagem, suspensão ou mudanças de relógio podem invalidar a prova. A confirmação física pela equipe continua necessária.
- `preservados` compara a identidade de todas as tentativas anteriores e o estado, medição e resumo dos resultados cifrados que já estavam confirmados. Alteração, exclusão do histórico ou perda de um desses registros causa divergência. Um histórico já apagado antes da marcação só permite comparar o recibo remanescente. Não são abertas as respostas nem os pedidos. Alteração de perfil ou catálogo impede comparar.
- `reservados` conta pendências sem início e `sem_confirmacao` conta chamadas iniciadas, ainda sem resposta persistida. A última situação também ocorre durante a execução normal. Aguarde o auxiliar, confira o histórico e concilie o uso no provedor antes de reenviar. Consulte `novas_tentativas` junto dos totais e das ações autorizadas. A contagem local não mede faturamento nem garante ausência de reenvio externo.
- `intervalo_segundos` mede o intervalo entre as leituras. `tempo_diagnostico_ms` mede a consulta local. O registro de indisponibilidade, início e fim da recuperação, perdas, recebimento de alerta pelo plantão e aceite cabe ao operador. Em divergência, interrompa a ampliação, preserve as evidências e encaminhe ao responsável.

## Evidência local

Em Windows com Python 3.12.10, o evento 12 real e o tempo ligado foram coerentes. Dois subprocessos do CLI marcaram e conferiram um catálogo temporário com DPAPI real na mesma inicialização. A soma do arquivo SQLite permaneceu igual, sem tentativa adicional. A regressão usou clientes substituídos e cobriu mudança de relógio, expiração, alteração do arquivo protegido, troca de estação representada por teste, mudança do recibo, adição de tentativas e chamada incerta.

```powershell
python -B -S -m unittest tests.test_continuidade_desktop
python -B -S -m unittest tests.test_servico
```

Passaram quatro testes de continuidade e oito do serviço. Nenhuma prova reiniciou o Windows ou acionou contas reais. Os itens 17.3 e 22.3 permanecem abertos.
