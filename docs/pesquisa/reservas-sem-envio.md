# Issue #1 · Quanto custa uma reserva sem envio

**Proposta · 12/12/2026 · Executor mínimo A e Hermes com reserva BR.** Manter o limite conservador de três reservas por item e separar no relatório as tentativas reservadas, as chamadas observadas no conector e as confirmações. Uma reserva sem desfecho exige cautela mesmo quando a queda aconteceu antes do envio. O [executor](../../wolf_engine.py) não consegue descobrir sozinho de que lado da chamada ocorreu a interrupção.

## Resultado no executor mínimo A

O [ensaio](../../ensaios/reservas_sem_envio.py) usa a [fixture original](../../fixtures/estudo-001.json) do [estudo 001](../estudo-001.md). O conector e o HTTP 429 são simulados. Uma leitura física aqui significa uma consulta que entrou no conector e apareceu no seu registro independente. Os instantes são segundos do relógio lógico e os totais incluem os outros nove itens. O sinal de interrupção é aplicado após o commit da reserva, antes de entrar no conector ou imediatamente após obter sua resposta, antes de persistir o desfecho.

| Falha configurada | Cortes em i05 | Instantes das reservas de i05 | Instantes das consultas de i05 | Reservas do lote | Leituras do lote | Lote |
| --- | --- | --- | --- | ---: | ---: | --- |
| Transitória | 1 antes do envio | 0, 4 | 4 | 11 | 10 | Completo |
| Transitória | 1 depois do envio | 0, 4 | 0, 4 | 11 | 11 | Completo |
| Permanente | 1 antes do envio | 0, 4, 7 | 4, 7 | 12 | 11 | Parcial |
| Permanente | 1 depois do envio | 0, 4, 7 | 0, 4, 7 | 12 | 12 | Parcial |
| Permanente | 3 antes do envio | 0, 4, 8 | Nenhuma | 12 | 9 | Parcial |
| Permanente | 3 depois do envio | 0, 4, 8 | 0, 4, 8 | 12 | 12 | Parcial |

Em cada par, o verificador comparou os registros finais de tentativas e resultados no SQLite. Todos coincidiram, inclusive os prazos. No último par, o mesmo `failed` com valor nulo correspondeu a zero ou a três consultas de i05. **O estado parcial prova o esgotamento da política de tentativas. A quantidade de respostas 429 só pode ser afirmada com a evidência do conector.** A supervisão deve distinguir esses motivos ao investigar a falha.

Cada caso terminou com dez resultados únicos. Nos completos havia nove conhecidos e um ausente. Nos parciais havia oito conhecidos, um ausente e uma falha de i05. Os dois zeros permaneceram conhecidos em todos os casos e i06 permaneceu ausente. Não ocorreu quarta tentativa, releitura de confirmação ou chamada de modelo. Reenviar a mesma tarefa conservou os registros e gerou zero consultas adicionais.

A falha transitória da fixture está associada ao **número da tentativa 1**. Quando a primeira reserva se perde antes de enviar, a primeira consulta de i05 usa o número 2 e obtém o valor diretamente. Esse caso não recebeu um 429. Após o corte do outro lado da chamada, o conector já observou o 429 e o SQLite ainda não. A [prova original de retomada](../decisoes/001-executor.md) continua exigindo 11 leituras quando o 429 transitório chega a ser observado. Estes casos complementam os seis critérios originais.

## Espera e continuidade

- Após o primeiro corte em 0, o processo seguinte abriu o mesmo volume em 1 e gravou o prazo 4. Outra reabertura em 3 confirmou a espera sem mover o prazo. Só em 4 houve autorização para uma nova tentativa.
- Com a falha permanente e apenas um corte, a resposta 429 confirmada em 4 marcou o próximo instante em 7. A reabertura em 6 preservou o prazo.
- Com três cortes, a reserva interrompida em 4 foi recuperada em 5. O processo em 7 ainda esperou até 8. Após a terceira queda, a recuperação em 9 marcou i05 como falha e continuou por i06. O reenvio em 12 não fez consultas.

O prazo de recuperação de três segundos é conhecido para esta fonte sintética. Reaproveitar imediatamente uma reserva sem resultado poderia repetir uma chamada já feita ou desrespeitar o período de espera. Quando uma fonte não oferece essa garantia, a [política de revisão](../decisoes/001-executor.md#o-que-sobrevive-ao-corte) mantém a retomada automática suspensa enquanto resta saldo.

## Procedimento e limites de A

A série de A usou seis volumes de dados independentes, um por caso, preservado entre as reinicializações. Foram 42 contêineres, dos quais dez terminaram por `SIGKILL` com saída 137 e evento correspondente. Cada processo recebeu somente a projeção sintética sem gabarito. A sonda abriu outra conexão em modo de leitura e conferiu a integridade do SQLite, as chaves estrangeiras e os registros visíveis, inclusive antes de cada interrupção. Os quatro primeiros itens precisavam continuar confirmados sem novas consultas. O controlador guardou a trilha de chamadas fora do volume. Essa trilha não ficou disponível ao executor para orientar a retomada.

O ensaio mede a janela entre reserva de tentativa e gravação do desfecho, sem cota compartilhada, concorrência ou perda do armazenamento. Não mede rede, cobrança, falha de energia no host nem prova execução única. A comparação considera os campos de tentativa, instante, desfecho e prazo por item e os resultados, sem exigir identidade binária dos arquivos SQLite.

Execute na raiz do repositório com Python 3.12 ou posterior, Docker Linux local e a imagem já disponível.

```powershell
python -I -B -S ensaios/reservas_sem_envio.py
```

O comando usa o [cliente local com configuração descartável](../../ensaios/hermes_acp/ponte.py), uma CPU, limite de 768 MiB, usuário 65534, sistema de arquivos raiz de somente leitura, rede desativada e imagem fixada em [comparar.py](../../ensaios/hermes_001/comparar.py). O verificador exigiu a remoção dos volumes de teste. O contêiner usou Python 3.14.10 e SQLite 3.46.1.

## Hermes Agent com reserva antecipada

Repetimos os seis casos com A e com BR, o adaptador WOLF sobre o Kanban do [Hermes Agent v1.0.2](hermes-001.md#origem-e-ambiente), revisão `750c82d8c6ea29fe0d431cd71d4baef86692eb64`. A [reserva e a conferência da posse](../../ensaios/hermes_001/worker.py) pertencem ao adaptador. O agente, as ferramentas e o banco do Kanban foram executados de fato. O provedor de inferência foi simulado.

| Falha e corte em i05 | Reservas de i05 em BR | Consultas de i05 em BR | Consultas no lote, A e BR | Chamadas ao modelo em BR |
| --- | --- | --- | ---: | ---: |
| Transitória, 1 antes | 0, 7 | 7 | 10 | 12 |
| Transitória, 1 depois | 0, 7 | 0, 7 | 11 | 12 |
| Permanente, 1 antes | 0, 7, 10 | 7, 10 | 11 | 14 |
| Permanente, 1 depois | 0, 7, 10 | 0, 7, 10 | 12 | 14 |
| Permanente, 3 antes | 0, 7, 14 | Nenhuma | 9 | 13 |
| Permanente, 3 depois | 0, 7, 14 | 0, 7, 14 | 12 | 13 |

**Cada alternativa gravou 70 reservas e fez 65 consultas** na série adicional. BR chamou o modelo simulado 78 vezes e A nenhuma. Cada lote produziu dez resultados únicos. A perda da primeira reserva transitória também consumiu a tentativa 1 em BR. Nenhuma quarta tentativa, releitura de item confirmado ou consulta no reenvio foi observada. Não medimos tokens nem custo de inferência.

O Kanban manteve o cartão ocupado na sondagem um segundo após cada corte. O próximo processo tentou recuperar a posse quatro segundos após o corte, com prazo de posse de três segundos. Quando havia saldo, programou mais três segundos de espera a partir da recuperação. Com três interrupções, a terceira reserva ocorreu em 14, o lote terminou em 18 e o reenvio aconteceu em 21. Esses instantes refletem as sondagens do verificador e a política de recuperação. Não medem a latência real do Hermes.

Em BR comparamos os comentários de reserva por item, ordinal e instante, os resultados e os estados e prazos observados nas reaberturas. O cartão permaneceu o mesmo em cada caso. O campo `tentativas_i05` impresso pelo controlador contém o plano esperado. O desfecho e o prazo desse campo não são colunas lidas no Kanban. A verificação de integridade do Kanban usa `quick_check` nas etapas sem corte. Não comparamos o histórico completo de eventos entre execuções nem simulamos alteração dos comentários.

A comparação conjunta usou 42 contêineres para A e 52 para BR, sem contar o preparo. O acréscimo de dez em BR corresponde às sondagens da posse ocupada. Foram 20 interrupções com saída 137 e 12 volumes de dados, um por alternativa e caso. O volume de cada caso foi preservado até o reenvio. Todos foram descartados, inclusive o volume separado de dependências.

## Reproduzir a comparação conjunta

O parâmetro `--runtime` do verificador permite usar um volume temporário já preparado, montado somente para leitura. Na execução conjunta, o [preparador do laboratório](../../ensaios/hermes_acp/central.py) obteve a distribuição pública e as dependências verificadas com o extra ACP. Só o preparo precisa de rede. A barreira de BR interrompe o processo antes da entrada no conector original ou depois de receber o resultado. Ambas as posições ficam depois da gravação do comentário de reserva.

```powershell
@'
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
sys.path.insert(0, str(Path.cwd()))
from ensaios.hermes_acp.central import ambiente
from ensaios.reservas_sem_envio import rodar

with TemporaryDirectory(prefix="wolf-intervalo-") as tmp:
    with ambiente(Path(tmp), None) as runtime:
        rodar(runtime)
'@ | python -I -B -S -
```

### Identificação

Base `c7f533f` com alterações locais. A primeira passagem mediu a versão anterior do executor. A repetição usou a versão com uma barreira extra para testes de cota, sem ativá-la neste ensaio. A repetição e a comparação conjunta com BR verificaram a igualdade dos registros indicados para cada alternativa entre as duas janelas de cada par. As contagens e os instantes de A coincidiram entre as passagens.

| Artefato | SHA-256 |
| --- | --- |
| Fixture | `ef96400361338d08e84801d7c2b63c34f5a11a37e99acca7bab8f936f9677aba` |
| Executor da primeira passagem | `501b54ef9c03eaa59061d704b0894f15c89c24a55a51d4d8079f656e004038cf` |
| Executor da repetição | `387e0a49b8e8c5eab6e590f1b14b76fbd635b530e835237e3b423c7c79f8db08` |
| Adaptador e instrumentação `worker.py` | `365eb7ac410f2a86450168f6eff13b8af6b409e58dc3f60734bf3e40fa44e2e6` |
| Verificador da repetição | `6599dde57461d43f1ada073d21aeab64ed55b40b2186df6166fca5df573dd0e1` |
| Imagem Linux | `f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604` |
