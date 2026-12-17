# Operação contínua da fila local

**14/12/2026 · Base a766f13 com alterações locais · Windows, Python 3.12.10** · [Roadmap 17](../roadmap.md#versão-17) · [Trabalhador](../../packages/orchestration/servico.py) · [Fila](../../packages/enterprise/operacao.py) · [Testes](../../tests/test_servico.py)

## O que pode ser executado

O trabalhador é um processo independente da interface. Atende somente agendas explicitamente autorizadas na pasta do catálogo local, organização `local` e projeto `piloto`. Os dois grupos de livros usam regras locais, inclusive a falha deliberada que redistribui uma etapa. A autorização não concede acesso ao chat, credenciais, ferramentas, APIs ou assinaturas. Missões manuais não entram nessa fila automática. Há também monitoramento autorizado da competência local do Evolution.

A primeira autorização acrescenta tabelas no livro SQLite da fila. Antes de migrar, feche o Estúdio, aguarde os processos e copie o diretório completo. A versão 13 anterior recusa o esquema ampliado. Para reverter, interrompa o trabalhador e use a cópia anterior em pasta separada. Concilie o progresso posterior antes de nova tentativa. A ausência de configuração não cria agenda nem inicia subprocesso.

## Testar sem instalar serviço

Na raiz dos fontes, use uma pasta descartável fora do repositório. O exemplo abaixo autoriza uma única missão de teste por evento e faz nove avanços em primeiro plano. O comando `perfis-locais` substitui **todos os perfis simulados da fila nessa pasta** por regras locais. Em uma instalação já usada, avalie o impacto antes de fazer essa mudança. Este comando não altera os perfis das conversas reais.

```powershell
$pasta = Join-Path ([IO.Path]::GetTempPath()) ("wolf-" + [guid]::NewGuid())
$agora = [DateTimeOffset]::Now
$inicio = $agora.ToString("o")
$fim = $agora.AddMinutes(15).ToString("o")
python -I -B -S wolf_servico.py --pasta $pasta autorizar livros --tipo evento --grupo alpha --responsavel equipe1 --inicio $inicio --fim $fim --limite 1 --confirmar
python -I -B -S wolf_servico.py --pasta $pasta perfis-locais --confirmar
python -I -B -S wolf_servico.py --pasta $pasta evento livros lote1
python -I -B -S wolf_servico.py --pasta $pasta executar --ciclos 9
python -I -B -S wolf_servico.py --pasta $pasta fila
python -I -B -S wolf_servico.py --pasta $pasta painel
python -I -B -S wolf_servico.py --pasta $pasta revogar livros
```

No pacote, substitua `wolf_servico.py` por `WOLF-Estudio.pyz servico`. Na instalação padrão já inicializada pelo Estúdio 14, use `--pasta .\dados-estudio-14`. Não crie essa pasta antes da primeira abertura do Estúdio. Para acompanhar continuamente, execute `executar` sem `--ciclos`. Para encerrar, use `parar` em outro terminal ou interrompa o processo. A parada persistida por `parar` também impede partidas automáticas até a próxima execução manual. Para cancelar a autorização e suspender novos envios da agenda, use `revogar NOME`. Uma chamada já enviada pode concluir.

Use `missao ACAO ID VERSAO` com a revisão exibida por `fila` para pausar, retomar, cancelar, aprovar ou rejeitar. A ação `conciliar` contabiliza uma tentativa incerta sem gerar reenvio e bloqueia a missão. Consulte `painel --depois N` para buscar até cem novos alertas posteriores à sequência N. Há avisos de falha confirmada, falta de rota, espera, bloqueio, incerteza, necessidade de aprovação, conclusão e interrupção. A identificação do responsável é um código impessoal informado na autorização e guardado por hash. A autoridade de administração é o acesso local à pasta. A autenticação e a separação de funções entre operadores do produto empresarial continuam necessárias.

## Regras de execução

- A opção `--automatico` em `autorizar` habilita partida quando o Estúdio for aberto. O trabalhador iniciado dessa maneira só executa as agendas que receberam a opção. Não instala programa no login ou na inicialização do Windows. Um trabalhador manual atende as agendas vigentes na pasta. Fica ocioso entre consultas com intervalo de dois segundos e termina após a última validade.
- Horários de início e fim exigem ISO 8601 com deslocamento explícito de UTC. Para `--tipo horario`, use `--intervalo 3600` para executar a cada hora absoluta. Não há recalculo por horário de verão. Horários perdidos convergem na última ocorrência vigente. O limite é de 1 a 100 ocorrências por agenda, até 32 agendas simultâneas, com validade de até 366 dias. Identificadores de agenda não são reutilizáveis. Em `evento`, o identificador do evento identifica a ocorrência dentro da autorização.
- A prioridade vai de 1 a 9. Um trabalhador por pasta usa reserva exclusiva de 20 segundos renovada a cada ciclo. Outro trabalhador não assume enquanto a reserva estiver válida. Depois de uma queda, o painel indica perda de sinal após esse prazo. A próxima execução reconcilia o estado. O recibo tem prazo próprio de 60 segundos. Reservas sem envio são liberadas. Envios sem confirmação ficam incertos. O [controle original de concorrência e saldo](operacao.md) continua valendo. Uma fonte com duas falhas seguidas é suspensa por 30 segundos. A espera progressiva usa dois e quatro segundos nas falhas confirmadas sem redistribuição.
- **E17** usa `--tipo avaliacao`, grupo alpha, para monitorar a regra do analista do Conselho. Exige versão ativa e nível efetivo de ao menos 1. Não promove candidatas ou altera permissões. O intervalo mínimo é de um minuto. A avaliação usa os casos de monitoramento locais já definidos no [Evolution](evolution.md). O recibo de deduplicação e o resultado do monitoramento pertencem à mesma transação do Evolution. A fila registra a ocorrência em seguida. Se a fila cair nesse intervalo, retomar a mesma ocorrência encontra o recibo sem reavaliar. O painel contabiliza também verificações sem permissão ou sem regra. A remoção da permissão impede novo monitoramento.

## Evidências e limites

```powershell
python -E -s -B -S -m unittest tests.test_servico tests.test_operacao tests.test_evolution
```

Passaram 35 testes em 14,934 segundos. Uma primeira rodada detectou disputa ao verificar o arquivo transitório de journal. A correção usa uma só leitura dos atributos em vez de verificações de existência e tipo separadas. Os testes cobrem quatro entregas concorrentes de um evento com uma única criação, dois trabalhadores disputando a mesma execução, revogação, vencimento, reserva sem envio, tentativa incerta, interrupção entre dois commits de avaliação e retomada após morte do processo filho. O ensaio adicional com o aplicativo empacotado executou uma agenda automática em pasta temporária, obteve 14 livros em nove turnos locais, parou para aprovação e foi encerrado por comando.

O ensaio não reiniciou fisicamente a máquina. O armazenamento é SQLite local e não há recibo remoto nos clientes simulados. Uma ocorrência sem confirmação externa não pode ser inferida a partir do prazo. Recuperação fora da máquina depende de um identificador verificável do provedor e de consulta autorizada a sua origem. Não usar a pasta sincronizada ou uma unidade de rede para coordenar múltiplos hosts. Ainda faltam teste de reinício da máquina de homologação, investigação por fonte real e validação operacional com operadores.
