# Histórico do Kanban após perder a resposta 429

**Issue #1 · 12/12/2026 · dados sintéticos**

A [prova em memória](integridade-historico.md) verifica sequências montadas pelo ensaio. Aqui o [leitor independente](../../ensaios/hermes_001/historico_real.py) coleta os registros que o [adaptador BR](../../ensaios/hermes_001/worker.py) gravou de fato no Kanban do [Hermes Agent v1.0.2](hermes-001.md#origem-e-ambiente), revisão `750c82d8c6ea29fe0d431cd71d4baef86692eb64`. BR é a alternativa da [decisão 001](../decisoes/001-executor.md) que reserva cada tentativa antes da leitura.

## Resultado

**O verificador aceitou as seis observações do mesmo cartão e recusou os dez desvios em cópias.** A queda deixou quatro resultados confirmados e uma reserva incerta. O primeiro 429 chegou ao conector, mas o SQLite ainda não tinha o evento de espera. Na retomada em 4, o adaptador consumiu a tentativa interrompida e contou três segundos a partir da recuperação. Em 6 não houve despacho. As três leituras de i05 ocorreram em 0, 7 e 10.

| Segundo | Estado do cartão | Reservas | Recibos | Agendamentos | Próximo prazo | Leituras | Chamadas ao modelo simulado |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | `running` após o corte | 5 | 4 | 0 | — | 5 | 5 |
| 4 | `scheduled` após recuperar a posse | 5 | 4 | 1 | 7 | 5 | 5 |
| 6 | `scheduled` durante a espera | 5 | 4 | 1 | 7 | 5 | 5 |
| 7 | `scheduled` após outro 429 | 6 | 4 | 2 | 10 | 6 | 7 |
| 10 | `done` | 12 | 10 | 2 | — | 12 | 14 |
| 11 | `done` após reenvio | 12 | 10 | 2 | — | 12 | 14 |

Os contadores são acumulados. O cartão terminou com **dez recibos únicos e resultado parcial**. Oito valores eram conhecidos, incluindo dois zeros. A consulta de i05 falhou ao esgotar as três tentativas e i06 permaneceu sem valor na fonte. Nenhum item confirmado foi relido ou duplicado. O reenvio não gerou outra chamada ao conector ou ao modelo.

## Procedimento

Usamos a variação de falha permanente da [fixture do estudo](../../fixtures/estudo-001.json). O controlador retira os resultados esperados antes de montar a entrada do trabalhador. O provedor de IA e o conector são simulados. O Kanban, a execução do agente e a persistência em SQLite são reais. O relógio avança em segundos simulados. Cada passo abre um contêiner novo com o mesmo volume de estado do projeto sintético alpha.

Após o primeiro 429 de i05, o trabalhador envia a observação ao controlador e recebe `SIGKILL` antes de registrar a espera. A reserva já passou pelo commit. O controlador mantém as observações externas entre passos, sem devolvê-las ao trabalhador. Depois que o escritor sai, outro contêiner monta o volume somente para leitura e copia a base e eventuais arquivos de recuperação para um sistema de arquivos temporário em memória. O SQLite pode recuperar a cópia sem alterar a evidência original.

O leitor confere `PRAGMA quick_check`, exige um único cartão e lê os comentários de reserva e de resultado por identificador crescente. Reconstitui os motivos dos eventos `scheduled` diretamente da tabela de eventos, também por identificador. Assim é possível observar o estado logo após a queda, quando o processo interrompido não entregou resumo. Nos demais passos, os registros são comparados à saída do adaptador. Na conclusão também se compara o resultado do cartão aos comentários de confirmação.

## Controles negativos e limites

O controlador altera uma cópia independente em memória para cada caso. Exige o código de recusa previsto do [verificador](../../ensaios/hermes_001/integridade.py) e repete a conferência do original depois dos controles. Nenhuma alteração retorna ao banco ou ao agente.

| Instante | Mudança na cópia | Código esperado |
| --- | --- | --- |
| 0 | Retirar a reserva de i05 mantendo a chamada observada | `chamadas` |
| 0 | Começar i05 pela segunda tentativa | `tentativa` |
| 0 | Marcar o cartão como concluído com quatro confirmações | `incompleta` |
| 4 | Antecipar o prazo do cartão para 6 e manter o evento em 7 | `prazo` |
| 7 | Encurtar a espera do segundo 429 para dois segundos | `espera` |
| 10 | Registrar em 6 a reserva que dependia da liberação em 7 | `antecipada` |
| 10 | Trocar o zero de i02 por um booleano, a falha de i05 por ausência ou o valor ausente de i06 por zero, em três cópias distintas | `resultado` |
| 10 | Atribuir a última chamada a outro projeto | `chamada` |

O teste verifica coerência de listas em uma fila serial e seus vínculos com uma trilha externa sintética. Se a reserva e a chamada desaparecerem juntas no fim de uma série, o prefixo restante pode parecer legítimo. A aprovação não autentica o histórico, não comprova execução única e não libera consultas. O verificador roda fora do adaptador. Esta prova cobre uma variação do sexto cenário, sem medir concorrência, latência de rede ou custo de um provedor real.

## Reprodução

A execução usou Windows com Python 3.12.10 e Docker Linux local. O trabalhador reportou Python 3.14.10 e SQLite 3.46.1. Os prefixos SHA-256 dos arquivos com finais de linha LF foram `365eb7ac410f2a86` para o adaptador, `fcd17d95325e8888` para o verificador e `058992a09448c087` para o roteiro. O ensaio terminou com código zero e removeu os dois volumes temporários. Na raiz do repositório, execute sem otimização.

```powershell
python -I -B -S ensaios/hermes_001/historico_real.py --obter
```

A [preparação descartável](../../ensaios/hermes_acp/central.py) usa rede para obter a distribuição, a imagem se necessária e as dependências fixadas. A opção `--arquivo` seguida do caminho do pacote local substitui `--obter` se a imagem já estiver presente. Ainda há download das dependências. O [preparador](../../ensaios/hermes_001/preparar.py) verifica o SHA-256 da distribuição e dos pacotes selecionados. Na execução, escritor e leitor operam sem rede, sem privilégios, sem credenciais e sem perfis pessoais. O controlador remove apenas os volumes criados pela própria prova.
