# Operação local de equipes, fila e orçamento

**Ensaio de 14/12/2026** · [Roadmap](../roadmap.md) · [Código da fila](../../packages/enterprise/operacao.py) · [Testes](../../tests/test_operacao.py)

## Objetivo e fronteira

Validar num único computador a retomada de uma missão com dependências, redistribuição, duas correções e aprovação. Um livro SQLite distinto por organização e projeto compartilha um teto de turnos fictícios entre os grupos alpha e beta do mesmo projeto. O operador controla o avanço. O ensaio não instala serviços, não lê contas e não usa ferramentas ou provedores externos.

A [coordenação das conversas](../decisoes/035-coordenacao-paralela.md) e o [livro das assinaturas](../decisoes/027-turnos.md) continuam independentes. As decisões da fila seguem a separação entre reservar, enviar e confirmar. Integrar esses livros posteriormente requer definir a conta de consumo e a autoridade de cada escopo.

## Como reproduzir

Em Windows com Python 3.12.10, na raiz do repositório, executar em ambiente descartável.

```powershell
python -E -s -B -S -m unittest tests.test_operacao
python -E -s -B -S -c "from tests.test_operacao import comparar; comparar()"
```

O [módulo de operação](../../packages/enterprise/operacao.py) recebe uma pasta pelo controlador. Em Python, `Operacao(pasta).executar(d)` aceita os seguintes pedidos locais.

| Ação | Campos adicionais | Efeito |
| --- | --- | --- |
| `estado` | Nenhum | Lê missões e uso, trata prazos vencidos e libera reservas abandonadas sem envio. |
| `criar` | `evento`, `grupo`, `prioridade` de 1 a 9, `solo` opcional | Registra uma ocorrência única com validade de sete dias. Uma configuração divergente com o mesmo evento é recusada. |
| `proxima` | Nenhum | Avança uma única etapa elegível por maior prioridade, depois por ordem de criação. |
| `avancar`, `pausar`, `retomar`, `cancelar` | `id` e `versao` atuais | Avança ou altera o estado da missão. Cancelar durante o envio conserva o recibo e impede envios posteriores. |
| `aprovar`, `rejeitar`, `conciliar` | `id` e `versao` atuais | Registra a decisão. A conciliação da tentativa incerta mantém o turno no consumo, sem inferir tokens, e bloqueia a missão. |

### Coordenação e recuperação

O cenário fixo usa 12 livros, uma entrada de 7, venda de 3 e devolução de 2. A proposta correta é o saldo 14 e o movimento líquido 2. Nina distribui as tarefas de saldo e movimento. A falha confirmada de Caio transfere o movimento para Iris. O auditor Atlas confere os dois resultados com uma referência sintética e gera solicitações apenas para as divergências. Lia e Iris corrigem as próprias entregas, Atlas audita outra vez e Nina sintetiza o resultado para aprovação humana. O ensaio automatizado seleciona a aprovação de forma explícita. No fluxo interativo ela depende do operador.

As etapas referenciam somente antecessores existentes. Cada cliente recebe apenas os valores das dependências declaradas. Há no máximo dois ciclos de ajuste, nove níveis e 18 tentativas por missão. O contrato de exemplo calcula resultados inteiros e usa zero no parecer de auditoria para indicar ausência de divergência. Uma falha explícita continua sem valor. Uma tentativa com execução desconhecida fica incerta.

O controle de versão da missão e a reserva do turno compartilham uma transação `BEGIN IMMEDIATE`. O envio só começa após nova conferência de saldo, disponibilidade e perfil. O resultado e a atualização do plano entram juntos no commit. Índices únicos protegem a entrega de cada etapa e uma tentativa ativa por missão. O recuo após falhas confirmadas usa esperas de dois e quatro segundos lógicos. Duas falhas seguidas suspendem a rota por trinta segundos. O cancelamento não autoriza novo despacho.

### Agenda e consumo

Os métodos locais `programar`, `disparar` e `revogar` testam janelas UTC com intervalo em segundos, expiração e máximo de ocorrências. Repetir o mesmo horário não gera outra missão. Horários perdidos convergem no mais recente. Apenas perfis simulados da modalidade local são elegíveis para a agenda. Não há disparo em segundo plano.

Os métodos `perfil`, `disponibilidade` e `limitar` são exclusivos do controlador Python. O piloto não permite passar um preço, credencial, provedor ou teto no pedido de missão. Cada recibo identifica o perfil fictício utilizado. O modelo alternativo precisa estar configurado na mesma modalidade, atingir a capacidade necessária e estar disponível. Um plano indisponível não é convertido em API. Os limites por dia, semana e mês usam UTC e permitem distinguir projeto, grupo, agente e missão. Reservas em aberto continuam contando na virada do período. O total do projeto é definido na primeira inicialização e persiste entre reaberturas.

## Medições

Passaram 16 testes em 5,074 segundos. Duas equipes disputaram em paralelo um único turno disponível em conexões SQLite diferentes. Apenas uma reserva foi aceita. Também foram verificadas a separação de projetos, a revogação antes do envio, a expiração das reservas, a recusa de ciclos, o cancelamento durante a chamada e a recusa de troca para API.

Três repetições alternadas com o relógio lógico fixado em 100 e diretório novo por execução. Os tempos incluem a inicialização da fila, as gravações, as consultas de estado e a aprovação simulada.

| Configuração | Tempos em segundos | Mediana | Saldo correto | Tentativas por missão | Entrada e saída sintéticas |
| --- | --- | ---: | ---: | ---: | --- |
| Nina em todos os papéis | 1,088 / 2,144 / 1,293 | 1,293 | 3 de 3 | 8 | 93 e 16 |
| Equipe com falha e redistribuição | 1,327 / 1,230 / 1,469 | 1,327 | 3 de 3 | 9 | 104 e 16 |

As unidades de entrada e saída são contadores determinísticos do teste. A falha de Caio só existe na configuração em equipe, por isso o turno adicional é esperado. A comparação não identifica vantagem de qualidade de um modelo ou economia no provedor.

### Cortes de processo

Os testes encerraram o filho com `os._exit(77)` e reabriram a mesma pasta após 61 segundos de relógio simulado, acima do prazo de 60 segundos. Os clientes foram simulados em todas as execuções.

| Corte | Reabertura | Verificação |
| --- | --- | --- |
| Antes de registrar o envio | Pronta para planejar | Reserva liberada, zero tentativas consumidas e exatamente um plano após o avanço. |
| Após o envio e antes de confirmar | Incerta | Uma tentativa conservada, nenhum avanço permitido. |
| Após confirmar o plano | Pronta para o saldo | Uma entrega preservada. O avanço seguinte confirmou o saldo sem repetir o plano. |

### Limites

A fila não substitui o executor A da [Issue #1](../decisoes/001-executor.md). Não há orquestração generativa arbitrária, autenticação de operadores, implantação, serviço 24 horas, avaliação de máquinas distintas, soma de saldos entre projetos ou verificação de fatura. A validação usou queda de processo local, sem desligar o computador. Os perfis não são os agentes personalizados de Conversas. O cenário permaneceu restrito à pasta sintética e à fonte fictícia de estoque.
