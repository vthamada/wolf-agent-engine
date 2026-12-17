# Disputa pelo executor mínimo da Issue #1

**Proposta · 12/12/2026 · Trilhas 001 e 007**

**O segundo processo só assumiu o lote após o encerramento do primeiro.** No [ensaio de disputa](../../ensaios/disputa_executor.py), dois contêineres Linux usaram o mesmo volume local em cada um dos seis casos. As 12 tentativas concorrentes retornaram `WorkerBusy` antes de consultar a fonte. Nos seis reinícios, o processo que recebeu a recusa conseguiu trabalhar, sem nova leitura de item confirmado, registro duplicado ou quarta tentativa de `i05`.

A prova complementa o [sexto cenário do estudo 001](../estudo-001.md#procedimento-reproduzível) e o [teste do limite do commit](../../tests/test_wolf_engine.py). Mantém a proposta de [usar o executor mínimo para a coleta](../decisoes/001-executor.md). O teste se refere ao método `run_job` em [wolf_engine.py](../../wolf_engine.py). A [decisão 014](../decisoes/014-concorrencia.md) trata das implicações para a central e identifica a revisão do executor na regressão.

## Como foi forçada a disputa

1. O controlador lê a [fixture original](../../fixtures/estudo-001.json), separa o gabarito e entrega aos dois processos somente o projeto sintético `alpha`, a falha aplicável e a condição de corte. A identidade é `batch-01`, versão `v1`. As duas instâncias abrem o mesmo caminho e usam o mesmo arquivo de exclusão `.runner.sqlite`.
2. O dono do lote para em uma barreira de entrada e saída síncrona. No primeiro caso, a barreira é a função de auditoria dentro de `LocalConnector.call`, antes de devolver o valor. Nos demais, é o ponto de controle de `run_job` imediatamente após a resposta ou junto ao commit. O controlador recebe a ordem das consultas inclusive no processo que será encerrado.
3. O concorrente chama o mesmo executor no instante do dono e de novo 86.400 segundos lógicos à frente. A primeira transação de escrita de `exclusive_worker` permanece aberta. O concorrente deve receber duas recusas e fazer zero consultas. Uma conexão de inspeção somente para leitura confere a mesma lista de confirmações e reservas nas duas ocasiões.
4. O controlador libera a barreira, o dono recebe `SIGKILL` e seu contêiner termina com código 137. O segundo contêiner continua vivo e o mesmo processo tenta novamente. O avanço artificial de 86.400 segundos era apenas uma sondagem recusada. A recuperação começa um segundo lógico após o último instante de trabalho efetivo.
5. O [verificador externo](../../ensaios/hermes_001/comparar.py) confere cobertura, qualidade e valores. O controlador confronta cada chamada com item, número, instante, desfecho e próximo prazo na tabela de tentativas. Também verifica a integridade e as chaves estrangeiras do SQLite. O reenvio do lote concluído um dia lógico depois deve manter os registros e não chamar o conector.

## Evidências de uma série completa

| Barreira em i05 | Resultados confirmados na disputa | Instantes de leitura de i05 | Leituras totais | Desfecho |
| --- | ---: | --- | ---: | --- |
| Dentro da chamada com valor conhecido | 4 | 0, 1 | 11 | Completo |
| Antes do commit do valor | 4 | 0, 1 | 11 | Completo |
| Depois do commit do valor | 5 | 0 | 10 | Completo |
| Primeiro 429, após retorno e antes da gravação | 4 | 0, 4, 7 | 12 | Parcial |
| Primeiro 429, prazo já confirmado | 4 | 0, 3, 6 | 12 | Parcial |
| Terceiro 429, após retorno e antes da gravação | 4 | 0, 3, 6 | 12 | Parcial |

Cada lote terminou com dez resultados distintos. Nos completos houve nove valores conhecidos, dois zeros e uma ausência. Nos parciais houve oito conhecidos, dois zeros, uma ausência e uma falha. Nos casos sem falha sintética, o prazo de recuperação configurado foi zero. As duas releituras de `i05` no conjunto desses casos correspondem às chamadas que perderam o resultado antes do commit. Após o commit de `i05`, o concorrente iniciou por `i06`.

Nos três casos com HTTP 429, a falha era persistente. Se o primeiro prazo se perde, a reserva continua consumida e a recuperação em 1 acrescenta três segundos. As sondagens em 1 e 3 não consultaram a fonte. Com prazo salvo, a retomada respeitou 3 mesmo depois da sondagem com relógio adiantado. Quando o terceiro 429 se perdeu, a recuperação em 7 reconheceu o limite, registrou a falha com valor nulo e seguiu pelos cinco itens restantes.

## Reprodução

Na raiz de uma cópia de trabalho local com Python 3.12 ou posterior e o Docker Linux já em execução, use a imagem local `sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604`. A execução registrada usou Python 3.14.10 e SQLite 3.46.1 dentro dos contêineres.

```powershell
python -I -B -S ensaios/disputa_executor.py
```

O controlador imprime o identificador da imagem e o SHA-256 do executor efetivamente copiado antes dos casos. A fixture foi fixada pelo SHA-256 `ef96400361338d08e84801d7c2b63c34f5a11a37e99acca7bab8f936f9677aba`. A base do checkout foi `c7f533f` com alterações locais. O roteiro verificado tem SHA-256 `6f3cbf4eafd899bfb7a694b9b1114c5353b0c2e432f0f3a097e9e7fb980afd65`.

O [cliente Docker local](../../ensaios/hermes_acp/ponte.py) usa configuração temporária. A prova dispensa o pacote do Hermes. Cada contêiner recebe os dois arquivos Python somente para leitura, um volume de estado compartilhado pelo par, uma CPU, 128 MiB e usuário 65534. O ensaio desativa rede, aquisição de imagens, capacidades extras e registro do Docker. Os seis volumes foram removidos e a ausência de cada um foi verificada.

## O que a prova permite concluir

O relógio adiantado não venceu a trava de um processo vivo. É uma propriedade da exclusão local por arquivo, com o mesmo armazenamento e os dois programas obedecendo à trava. Um processo travado ainda pode impedir o progresso até ser encerrado. O ensaio não estabelece posse com expiração, tolerância à remoção externa da trava, coordenação entre máquinas, proteção contra gravadores que ignorem o protocolo ou garantias de chamada física única. A disputa no Kanban do Hermes e a rejeição de uma resposta antiga após perda de posse são perguntas separadas.
