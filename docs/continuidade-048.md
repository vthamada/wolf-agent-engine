# Retomada do trabalhador local quando o último sinal ainda vale

16/12/2026 · Base `9b846dc` · [Roadmap](roadmap.md) 17.3 e 22.3 · [Serviço](../packages/orchestration/servico.py) · [Testes](../tests/test_continuidade048.py)

## Janela de risco

A função [de abertura do Estúdio](../estudio.py) consulta a fila uma vez. Antes desta revisão, se o trabalhador caísse e o Estúdio fosse reaberto nos 20 segundos seguintes ao último sinal, a verificação classificava o trabalhador como ativo e encerrava a tentativa. A fila podia ficar sem executor até uma nova abertura.

Uma agenda automática vigente permite iniciar uma espera separada, sem bloquear a interface. O processo observa a posse, o último sinal e as origens das autorizações automáticas. Confere esses dados aproximadamente a cada segundo, liberando a transação durante a espera. Uma renovação, uma troca da posse, uma mudança nas autorizações ou o comando de parada encerram a tentativa. Se o sinal expirar, a tomada de posse revalida a mesma condição em transação exclusiva de escrita. A janela de observação usa o relógio monotônico por até 21 segundos, ao que pode se somar o tempo de uma transação bloqueada.

O prazo do recibo continua sendo 60 segundos, independente da validade do sinal. Uma reserva sem início pode ser liberada após esse prazo. Um envio sem confirmação fica incerto, exige conferência e não é repetido pelo trabalhador. Uma confirmação prévia permanece no livro.

## Diagnóstico

```powershell
python -I -B -S wolf_servico.py --pasta $catalogo painel
python -I -B -S wolf_servico.py --pasta $catalogo avisos --ciclos 60
```

Em um catálogo configurado, acompanhe `idade_sinal_s`, `validade_sinal_s`, `parada_solicitada` e as contagens de `pendencias` separadas em reservada, enviada e incerta. Sem posse, a idade e a validade são nulas. A abertura da fila pode liberar reservas vencidas e marcar incertezas. Esses comandos não enviam pedidos. Consulte o [procedimento de conciliação](pesquisa/continuidade15.md) antes de decidir sobre uma chamada interrompida. Para impedir a retomada automática, use `parar` e confira o painel.

## Evidência

```powershell
python -B -S -m unittest -v tests.test_continuidade048 tests.test_servico tests.test_continuidade
```

Windows x64 e Python 3.12.10. Três subprocessos encerrados abruptamente com código 77, cada um em um catálogo temporário próprio. Em cada caso o teste chamou a retomada automática uma vez, antes do vencimento do sinal. A duração mede o intervalo da detecção do término até a observação do estado terminal do ensaio, com relógio real. O prazo interno usa segundos inteiros, o que permite observar uma fração a menos no relógio monotônico após a queda. A fila de treino usa o cálculo determinístico interno, sem dados da empresa, contas ou clientes de IA.

| Momento do corte | Tempo observado | Resultado |
| --- | ---: | --- |
| Reserva persistida, antes de iniciar | 63,50 s | Reserva liberada, nove tentativas, oito entregas, aguardando aprovação |
| Início gravado, antes do cálculo | 59,91 s | Uma tentativa incerta, sem reenvio |
| Primeira confirmação gravada | 20,80 s | Recibo inicial idêntico, nove tentativas, oito entregas, aguardando aprovação |

Na primeira execução da suíte, uma consulta do painel encontrou uma falha de validação de arquivo durante uma gravação concorrente. O comportamento é compatível com a remoção do journal do SQLite no Windows. A nova consulta repete toda a validação em até três tentativas, espaçadas de 50 ms. Uma falha persistente continua impedindo a abertura do painel. Não há repetição do despacho.

A tentativa marcada como enviada é tratada conservadoramente mesmo quando o teste sabe que o cálculo ainda não começou. Os testes com relógio controlado também verificam a parada manual, renovação e troca de agenda entre observação e tomada de posse.

A retomada exige a abertura do Estúdio e uma agenda automática já autorizada. Esta mudança não instala monitor permanente, não ativa agendas, não se aplica à interface individual do Desktop e não testa chamadas comerciais. Permanecem em aberto o reinício físico do Windows, a medição de disponibilidade em operação e o aceite das metas e do plantão pelo responsável. Consulte a [prova de recuperação](pesquisa/recuperacao18.md) e o [diagnóstico do Desktop](continuidade-047.md).
