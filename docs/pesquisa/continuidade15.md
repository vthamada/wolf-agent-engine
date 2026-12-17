# Continuidade do trabalhador e recuperação de recibos

**14/12/2026 · Base 94a411d · Windows e Python 3.12.10**
[Roadmap](../roadmap.md#versão-17) · [Operação inicial](servico.md) · [Serviço](../../packages/orchestration/servico.py) · [Fila](../../packages/enterprise/operacao.py) · [Testes](../../tests/test_continuidade.py)

## Alcance da revisão

A fila do Estúdio e o trabalhador local usam o mesmo SQLite. A revisão mantém o esquema, as autorizações e o formato histórico. Uma agenda só pode despachar pela modalidade local. Os exercícios usam organizações, tarefas e dados fictícios. O fluxo de conversas pelas assinaturas continua separado.

No comportamento inicial, o WOLF podia ficar sem o retorno depois de a fonte confirmar a operação. O livro local então exibia uma tentativa incerta, mesmo que a fonte mantivesse uma cópia consultável. A nova opção `fonte_local` de `Servico` recebe um adaptador de confiança definido pelo controlador Python. A CLI e a interface não aceitam caminhos ou nomes de adaptadores fornecidos por usuários ou modelos.

| Etapa | Ação do controlador |
| --- | --- |
| Reserva | O identificador deriva do evento vinculado à autorização, da tentativa, etapa, agente e modelo. O envio começa somente após o commit da reserva e a revalidação do trabalhador. |
| Envio | `executar(referencia, etapa, agente, dados)` fornece um inteiro ou `None` para falha explícita do exercício. Interrupções de transporte precisam ser sinalizadas por exceção. Uma desconexão torna a tentativa incerta. |
| Queda | Sem sinal por 20 s, o painel indica a perda. Após 60 s, a fila libera uma reserva sem envio ou retém um envio sem confirmação. Não deduz o efeito pelo tempo. |
| Consulta | `recuperar(missao, versao)` chama `consultar(referencia)` sem manter uma transação aberta. A origem retorna `None` se não houver confirmação, ou um objeto contendo apenas a referência e o valor confirmado. |
| Confirmação | Revalida missão, versão, recibo, prazo, cancelamento e autorização em nova transação. Aceita a resposta uma vez, no mesmo recibo. O custo e os tokens permanecem sem medição. Se não houver evidência ou se o operador tiver cancelado a missão, não retoma o trabalho. |
| Conciliação manual | Na falta de resposta recuperável, a ação `conciliar` continua contabilizando a tentativa sem desbloquear novas etapas. |

A espera após falhas confirmadas é de dois e quatro segundos. A segunda falha consecutiva da fonte a suspende por 30 segundos, inclusive após a espera da etapa. No teste, as chamadas ocorreram nos instantes 100, 102 e 132. A terceira falha bloqueou a entrega.

## Notificações e suporte

Com a pasta do catálogo já configurada, execute o monitor de leitura em outro terminal. O comando abaixo observa por até 60 leituras, com intervalo de um segundo. Substitua a variável pela pasta apropriada.

```powershell
python -I -B -S wolf_servico.py --pasta $catalogo avisos --ciclos 60 --depois 0
```

No aplicativo, troque `wolf_servico.py` por `WOLF-Estudio.pyz servico`. O monitor emite uma linha JSON para o estado de saúde inicial e cada mudança. As notificações de missão incluem somente tipo, sequência, missão e instante. O consumidor pode confirmar localmente a última sequência processada e fornecê-la em `--depois`. Cada consulta lê até cem eventos. A retomada com um cursor antigo pode repetir a notificação. Ela nunca reenvia uma operação. O monitor termina após o número solicitado de ciclos, não instala serviço e não envia mensagens externas.

- Em `sem_sinal`, o operador verifica se há um processo ativo e a validade da autorização. Em caso de dúvida, usa `parar` e preserva a cópia local.
- Em `conciliar`, o auditor compara o recibo com a origem antes de qualquer decisão. O supervisor decide se libera a retomada. Falta de evidência mantém a suspensão.
- Em `aprovar`, o operador revisa o resultado e a tentativa. O alerta `conclusao` só aparece depois da decisão registrada.
- Para a homologação, propõem-se alerta de perda de sinal em até um ciclo após o prazo de 20 s, zero perda de confirmações em queda de processo e recuperação em até cinco minutos quando a origem confirma o recibo e o armazenamento segue íntegro. Metas contratuais de disponibilidade, perda de disco, prazos e nomes de plantão dependem do responsável pela operação.

## Prova local

```powershell
python -E -s -B -S -m unittest tests.test_continuidade tests.test_operacao tests.test_servico
```

Os 31 testes passaram em 48,037 s. Um processo concorrente reenviou o mesmo evento e tentou assumir o trabalho enquanto o primeiro ainda tinha a concessão. Nenhuma tarefa extra foi criada. Uma prova encerrou o processo com código 74 logo após o commit em um SQLite independente. Outra encerrou o envio de um socket local sem devolver os dados persistidos. As duas recuperaram a primeira entrega com uma única chamada de execução à fonte. A prova completa registrou nove chamadas, oito etapas confirmadas e uma falha redistribuída. A síntese com 14 livros exigiu aprovação. O monitor registrou conciliação, recuperação, falha, aprovação e conclusão. Também foram recusados recibo de outra referência, reuso de versão antiga, revogação durante a consulta e retomada após cancelamento. Não houve inferência, uso de assinaturas ou rede externa.

## Reinício da estação de homologação

Em uma máquina Windows descartável autorizada, escolha uma pasta absoluta nova, local, fora do repositório e de pastas sincronizadas. Execute a primeira fase. Preserve o caminho e a cópia da fonte.

```powershell
python -I -B -S tests/test_continuidade.py preparar $pastaNova
```

Depois de o operador reiniciar a estação, reabra o mesmo checkout e use a mesma pasta. Aguarde ao menos 61 segundos desde o preparo e complete em até 24 horas. Mantenha a hora do sistema correta.

```powershell
python -I -B -S tests/test_continuidade.py verificar $pastaNova
```

O verificador compara o tempo de atividade do Windows com o intervalo decorrido desde o corte. Essa indicação depende do relógio e deve ser acompanhada pela comprovação do operador. A verificação exige que o reenvio do evento não crie outra tarefa e que a recuperação resulte em nove chamadas, oito entregas e saldo 14. Uma segunda verificação concluída não repete etapas. O roteiro não reinicia a máquina e não configura agendamento.

Nesta rodada, o preparo real em pasta temporária saiu com código zero. A verificação imediata sem reinício foi recusada com código 1. A passagem completa das duas fases foi exercitada com relógio e tempo de atividade simulados. O reinício físico segue pendente.

## Limites de recuperação por fonte

A [prova anterior de assinaturas](retomada-assinaturas.md) mostrou que um lançamento de consumo não fornece o texto da resposta. O [auxiliar por tentativa](../decisoes/037-auxiliar-de-turno.md) pode preservar o retorno em disco no mesmo computador. Para usar uma origem remota seria necessário comprovar a autenticação da fonte, o vínculo à conta e ao projeto, a disponibilidade de consulta por tentativa, a política de retenção e o custo da consulta. A referência de correlação do exercício não autentica uma resposta. Não há prova aqui de consulta autorizada de recibos externos de Codex, Claude Code ou Antigravity.

A disputa testada envolve processos no mesmo host e armazenamento local. A concessão SQLite não foi avaliada como mecanismo distribuído. Não compartilhar o banco em rede. Coordenar vários hosts exige um serviço central capaz de impedir que um trabalhador com concessão vencida confirme um efeito em nome do novo proprietário. Essa implantação e os objetivos de serviço empresariais permanecem abertos.
