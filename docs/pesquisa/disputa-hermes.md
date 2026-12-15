# Perda de posse durante a leitura pelo Hermes

**Evidência da Issue #1 · 12/12/2026 · Decisão proposta.** A [série sequencial](hermes-001.md) já cobria quedas do processo. Aqui o primeiro trabalhador do Kanban permanece vivo além do prazo de posse. A questão é se ele consegue gravar um resultado tardio ou continuar a coleta depois de outro trabalhador assumir o cartão.

## Origem e contrato

O [adaptador BR](../../ensaios/hermes_001/worker.py) usa Hermes Agent v1.0.2, revisão [750c82d8](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/pyproject.toml). Conferimos novamente o hash do arquivo de distribuição e o commit no cabeçalho PAX antes de examinar o código. O [procedimento de preparo](hermes-001.md#origem-e-ambiente) registra a origem, as licenças e os limites do ambiente. O Hermes permaneceu intacto. A correção se restringe ao adaptador do estudo.

O [verificador adicional](../../ensaios/hermes_001/disputa.py) usa a [mesma fixture](../../fixtures/estudo-001.json), com o gabarito restrito ao controlador. O agente executa o turno do Hermes com provedor simulado e acesso apenas à leitura. O volume de dependências foi preparado com o extra ACP e montado somente para leitura. Cada cenário cria um volume de estado vazio e compartilha esse volume entre os processos da disputa. A imagem é a mesma de [comparar.py](../../ensaios/hermes_001/comparar.py), com Python 3.14.10, SQLite 3.46.1, uma CPU por contêiner, 768 MiB, usuário 65534 e rede desativada.

O controle usa o `worker.py` da distribuição WOLF 0.10.0, SHA-256 `400f0bbfe88dfa82e38be9422c5867b6bfe520a6d7537c62f4cc7df05da604ef`. O candidato usa o adaptador do repositório, SHA-256 `365eb7ac410f2a86450168f6eff13b8af6b409e58dc3f60734bf3e40fa44e2e6`. Em ambos os casos a barreira pertence ao verificador, mantendo os arquivos dos trabalhadores sob teste sem instrumentação adicional.

## O que muda no Kanban

O Hermes obtém a posse por uma [transição condicional e criação da execução](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db.py#L2091-L2170). A [recuperação](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db.py#L2284-L2396) pode estender uma posse local se o PID do responsável estiver registrado e ativo. O ensaio usa `claim_task` com o rótulo sintético comum, sem associar um PID à posse, e participantes em contêineres distintos. O relógio do Kanban avança em passos lógicos, com tempo de posse de três segundos. Este recorte reproduz a retomada de uma execução sem confirmação local de atividade. O comportamento do dispatcher com verificação de PID e renovação automática continua fora da prova.

O [agendamento](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db_schedule.py#L156-L193) e a [conclusão](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db.py#L2644-L2684) admitem `expected_run_id`. O [registro de comentários](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db.py#L1635-L1650) verifica a existência do cartão e aceita uma transação externa. O adaptador anterior usava esses comentários para reservas e recibos sem conferir a execução. A recusa da conclusão tardia chegava depois de gravações que já tinham sido confirmadas.

A revisão de BR monta o plano após adquirir a posse. Antes de gravar cada reserva, recibo ou falha por esgotamento, confere o cartão, o projeto, o estado `running` e o identificador da execução corrente dentro da mesma [transação de escrita imediata](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db_connect.py#L1292-L1343) que envolve o comentário. A consulta à fonte fica fora da transação. Se a posse mudou ou o agendamento foi recusado, o adaptador interrompe o plano e reporta `posse-perdida`. Isso evita que o laço do agente interprete uma recusa da ferramenta como oportunidade de seguir para o próximo item.

## Sequência observada

1. Em 0 o primeiro processo adquiriu o cartão. O verificador o manteve parado por entrada padrão no item i05. Durante a consulta, a barreira fica depois da emissão do evento de leitura do conector e antes de devolver a resposta ao agente. No cenário de recibo ela fica depois do commit.
2. Em 1 um segundo processo viu o cartão ocupado, sem emitir leitura ou chamada simulada. Em 4 um sucessor adquiriu nova execução. Os eventos do quadro registraram duas posses distintas.
3. O primeiro processo recebeu o sinal de continuação ainda vivo. O verificador comparou as reservas, os recibos por item, os identificadores das posses, o estado, o conteúdo consolidado e o número de conclusões diretamente no SQLite, reaberto em modo de leitura. Contou separadamente as operações físicas observadas na saída de cada processo.
4. No cenário simultâneo, o sucessor também parou na leitura de i05. Assim, o antigo tentou confirmar durante uma nova execução com o mesmo rótulo e o mesmo estado `running`. No cenário 429, o sucessor recuperou a reserva inicial e agendou a próxima tentativa para 7.

## Resultados

Contamos leituras tardias como chamadas novas do trabalhador antigo após liberá-lo da barreira. A leitura de i05 já iniciada antes da barreira é contada no total físico, sem entrar nessa coluna. Os oito cartões registraram uma única conclusão, inclusive nos casos em que havia recibos duplicados.

| Ponto do atraso | Adaptador | Leituras | Tardias | Reservas | Recibos | Chamadas simuladas |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Consulta de i05 | 0.10.0 | 16 | 5 | 16 | 16 | 18 |
| Consulta de i05 | BR corrigido | 11 | 0 | 11 | 10 | 13 |
| Commit do recibo de i05 concluído | 0.10.0 | 15 | 5 | 15 | 15 | 17 |
| Commit do recibo de i05 concluído | BR corrigido | 10 | 0 | 10 | 10 | 13 |
| Resposta 429 de i05 | 0.10.0 | 12 | 5 | 12 | 10 | 15 |
| Resposta 429 de i05 | BR corrigido | 12 | 0 | 12 | 10 | 15 |
| Sucessor ainda executando i05 | 0.10.0 | 16 | 5 | 16 | 16 | 18 |
| Sucessor ainda executando i05 | BR corrigido | 11 | 0 | 11 | 10 | 13 |

No controle, os dois primeiros cenários permitiram cinco chamadas tardias a i06–i10. No primeiro, também se gravou a resposta da primeira tentativa de i05 depois de o sucessor concluir o cartão. Nas duas reaberturas a conferência detectou recibos duplicados. A revisão corrigida preservou dez resultados únicos. Quando i05 já tinha recibo, houve exatamente dez chamadas. Quando a resposta estava pendente, o sucessor tomou a segunda tentativa e o retorno da primeira não alterou os registros conferidos.

A primeira tentativa de reproduzir o atraso do 429 parou no controlador. Ele previa recusa imediata de agendamento e não reconhecia o desfecho de lote incompleto. A repetição com o mesmo trabalhador original revelou cinco leituras tardias e nove recibos no momento em que a tarefa deveria estar aguardando. O teste passou a distinguir esse caso do excesso de tentativas medido na [variação sequencial](../decisoes/001-executor.md#variação-do-caso-6--429-recebido-antes-de-registrar-a-resposta).

Com o 429, ambos terminaram com 12 leituras e dez resultados únicos, mas os cinco últimos itens do controle vieram do antigo trabalhador durante a espera. Com a correção, a leitura no instante 6 do estado da tarefa ainda indicou espera, com quatro recibos e apenas as cinco chamadas iniciais. Houve quatro posses no total, incluindo as retomadas em 7 e 10. As tentativas físicas de i05 ocorreram em 0, 7 e 10 e terminaram com falha explícita e valor nulo. O lote ficou parcial.

Quando as duas consultas a i05 estavam simultaneamente abertas, a versão anterior aceitou os recibos do responsável obsoleto durante a execução do sucessor. O sucessor concluiu o cartão, mas a verificação de consistência falhou e o reenvio detectou duplicação. Na nova versão, a conferência do identificador de execução protegeu o sucessor mesmo com o estado ainda igual a `running`. Nos quatro ensaios corrigidos, o antigo reportou `posse-perdida` sem alteração nos registros comparados. O reenvio devolveu o resultado confirmado sem novas leituras ou chamadas simuladas.

## Reprodução

Use o mesmo ambiente descartável do [roteiro da Issue #1](hermes-001.md#reprodução). A variável `$arquivo` aponta para o tar.gz oficial da revisão conferida. A variável `$fontes` deve indicar o ZIP de fontes 0.10.0. O controle aceita apenas o trabalhador com tamanho e SHA-256 exatos e ignora os demais arquivos do ZIP.

```powershell
python -I -B -S ensaios/hermes_001/disputa.py --archive $arquivo --controle $fontes
python -I -B -S ensaios/hermes_001/disputa.py --archive $arquivo
```

A opção `--archive` prepara o ambiente e baixa as wheels públicas. Na execução registrada usamos `--runtime` com o volume já conferido do mesmo ensaio, sem nova instalação. O verificador descarta os volumes de estado que cria. A opção `--caso` aceita `leitura`, `recibo`, `429` ou `simultanea`. Repetimos separadamente o controle de 429 após ajustar o diagnóstico e executamos a disputa simultânea em chamadas adicionais nas duas versões. O controle exige a reprodução da falha anterior para retornar sucesso. A execução sem `--controle` exige recusa do trabalhador obsoleto, nenhuma operação de leitura tardia, dez recibos únicos e reenvio sem novas consultas ou chamadas simuladas.

## Limites

O identificador vigente detecta a mudança de execução que já ocorreu no cartão. O relógio de cada processo é fixado pelo cenário. A passagem do tempo sem recuperação da posse por outro participante não está sob teste. Uma reserva confirmada pode anteceder tanto uma queda antes do envio quanto uma leitura de desfecho incerto. A transação local não garante uma única chamada física e não cancela uma consulta já iniciada. O resultado pressupõe comentários íntegros, a mesma fonte sintética, dois responsáveis sucessivos e um banco local. Mantemos o [executor mínimo como proposta para a coleta](../decisoes/001-executor.md).
