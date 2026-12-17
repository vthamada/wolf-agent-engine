# Equipes com entregas dependentes

**14/12/2026 · [Roadmap 16](../roadmap.md#versão-16) · [Controlador](../../packages/agents/equipes.py) · [Roteiro e testes](../../tests/test_equipes.py)**

## Decisão de implementação

A [fila do piloto 13](operacao.md) cobriu os cortes de processo com um plano fixo. Esta API aceita objetivos, critérios e dependências definidos pelo solicitante. Mantém o plano e os resultados em um banco por empresa e projeto. As mutações usam uma transação SQLite imediata. O conteúdo de cada missão é protegido pela DPAPI, vinculado a empresa, projeto, identificador e revisão. Os códigos técnicos de ocupação, escopo, agente, etapa, missão e versão não são dados secretos. Usar identificadores opacos.

O chamador autentica a sessão e entrega o papel e a identidade separadamente do pedido. O controlador não recebe credenciais nem chama modelos, ferramentas ou serviços por conta própria. Quem integra o cliente de execução deve verificar as permissões antes do envio. Cada turno conta uma reserva de trabalho e não equivale a um custo monetário.

## Contrato

Instanciar `Equipes(pasta, empresa, projeto, concorrencia=1)` em um diretório existente do projeto. A concorrência é o teto simultâneo por especialista dentro desse projeto, de 1 a 8, configurado ao criar o banco. A API recusa alterar o limite em uma reabertura. Usar `executar(pedido, ator=identificador, papel=papel)`. Códigos de até 48 caracteres começam por número ou letra ASCII minúscula e admitem também hífen e sublinhado.

O pedido sempre contém `acao` e `missao`. Acrescentar `evento` único por mutação. Cada evento confirmado comporta uma única combinação de pedido, papel e ator. A repetição idêntica retorna o estado atual com `repetido=True`. **Nunca acione outra chamada a partir de uma reserva repetida.** Uma resposta perdida após o início exige conciliação. Não reutilize o evento com outro conteúdo. As ações indicadas com * exigem também a `versao` atual. A resposta a uma reserva é vinculada à tentativa específica para aceitar entregas paralelas fora de ordem.

| Ação | Papel e efeito |
| --- | --- |
| criar | Operador define objetivo, coordenador, especialistas, auditor independente, etapas, canais dirigidos, prazo em segundos, teto de turnos e máximo de correções por etapa. O operador assume a decisão humana. Os papéis têm identidades distintas. |
| estado | Membro autorizado lê sua projeção. Especialistas recebem somente etapas atribuídas, resultados das dependências já entregues e mensagens destinadas a eles ou emitidas por eles. O papel genérico `participante` só representa coordenador ou especialista já cadastrado. |
| mensagem | Remetente e destino formam um par autorizado. A direção inversa exige autorização própria. Texto tratado como dado. |
| atribuir* | Coordenador escolhe o especialista de uma etapa pendente ou com falha confirmada. A troca invalida a liberação de risco. |
| liberar* | Operador aprova uma etapa marcada como risco. A autorização vale para aquele responsável e uma tentativa. |
| iniciar* | O especialista designado recebe reserva e número de tentativa se as dependências estiverem entregues, o prazo vigente e os limites disponíveis. |
| responder | Especialista apresenta a tentativa, o desfecho `entregue`, `falha` ou `incerta`, o texto e eventual divergência. |
| conciliar | Operador registra resultado comprovado ou falha comprovada para a tentativa incerta. A ocupação continua reservada até a conciliação. Não há verificação externa automática da prova. |
| corrigir* | Coordenador solicita correção e invalida as entregas dependentes, preservando tentativas anteriores. Uma dependência com consumidor em curso ou incerto não pode ser corrigida até a resolução. |
| consolidar* | Coordenador registra a síntese após todas as entregas. A projeção também apresenta ausências e divergências declaradas. |
| auditar* | Auditor aceita a síntese para decisão ou exige revisão. |
| decidir* | Operador aprova ou rejeita depois do parecer favorável. |
| cancelar | Operador bloqueia novas reservas e encaminha trabalhos em curso para conciliação. Não encerra chamadas externas já disparadas. |

Limites máximos por missão de 32 etapas, profundidade 8, 12 especialistas, 6 correções por etapa, 128 turnos, 64 mensagens e 7 dias. Uma etapa sem confirmação em 300 segundos se torna incerta no próximo acesso válido à missão. As ocupações persistem após a expiração e exigem conciliação. Não há liberação automática de uma tentativa sem recibo. O controlador não mantém contagem global entre projetos ou entre máquinas independentes.

## Pareceres assíncronos entre agentes · 16/12/2026

A [pesquisa sobre agentes.chat](agentes-chat.md) motivou separar o envio da pergunta e a leitura do parecer. O solicitante pode continuar outra etapa. O controlador conserva as consultas na mesma missão cifrada e permite a leitura de missões anteriores sem consultas. Nenhum serviço externo foi instalado.

| Ação | Campos além de missão, ação e evento | Efeito |
| --- | --- | --- |
| `consultar` | `destino`, `texto` | O coordenador ou um especialista pede um parecer a outro especialista. O `evento` da pergunta identifica a consulta durante toda a missão. |
| `iniciar_consulta` | `consulta`, `versao` | Só o destinatário pode reservar a pergunta pendente. A reserva ocupa uma vaga do especialista e consome um turno da missão na mesma transação. |
| `responder_consulta` | `consulta`, `tentativa`, `desfecho`, `texto` | Só o destinatário pode confirmar a tentativa em curso. `entregue` e `falha` são definitivos. `incerta` retém a vaga. |
| `conciliar_consulta` | Os mesmos de `responder_consulta` | Só o operador da missão pode registrar um resultado ou uma falha comprovada para a tentativa incerta. |

Na [API empresarial](../../packages/enterprise/empresa.py), a conta de operador representa o coordenador ou especialista atribuído à missão. O supervisor assume a conciliação. A identidade vem da sessão protegida. É necessário habilitar tanto o canal da pergunta como o da resposta no plano. Uma consulta e seu retorno ocupam juntos um dos 64 espaços de comunicação. O grafo de consultas abertas rejeita ciclos diretos e indiretos e usa o mesmo limite de oito níveis das etapas.

Em `estado`, leia `consultas[chave]` e `consultas_pendentes`. Somente remetente e destinatário recebem o conteúdo. O coordenador, o auditor e o operador da missão veem os metadados das demais consultas. Os outros especialistas não recebem esses registros. Uma consulta pendente, em execução ou incerta impede a consolidação. Uma falha comprovada aparece com seu próprio estado e encerra a consulta. O coordenador deve considerar essa limitação na síntese.

O consumidor deve guardar o evento original antes de enviar. Uma repetição com a mesma chave e os mesmos dados retorna `repetido=True`. Mudar o evento de abertura cria outra pergunta, mesmo com texto idêntico. Só iniciar o atendimento externo depois de uma reserva nova confirmada e da checagem de permissões. A resposta substitui o estado da consulta na mesma transação que libera a ocupação e grava o recibo. Ler novamente a projeção recupera o parecer pela chave. Uma interface deve atualizar pelo identificador em vez de acrescentar cópias a cada leitura.

Após 300 segundos sem recibo, a próxima leitura válida classifica a tentativa como incerta. Expirar ou cancelar a missão cancela as perguntas sem reserva e torna incertas as reservas em andamento. Nenhum desses casos autoriza reenvio. Se a prova do resultado não estiver disponível, manter a conciliação aberta. Um emissor externo que ignore a reserva ou troque a chave não tem garantia de execução única.

### Ensaio de interrupção

Windows, Python 3.12.10 e SQLite local descartável. Foram aprovados 16 testes de equipes e cinco do controlador empresarial. Reproduzir na raiz com `python -E -s -B -S -m unittest -v tests.test_equipes tests.test_empresa`.

O teste `test_corte_processo_no_commit` encerra abruptamente um processo filho com `os._exit` dentro da saída da transação de resposta. O processo principal reabre o mesmo arquivo e repete a reserva original. A contagem independente registra a chamada simulada fora do SQLite. Nos dois cenários o estado final apresentou um turno, uma chamada e um único recibo de resposta.

| Corte | Estado encontrado | Retomada |
| --- | --- | --- |
| Antes do commit da resposta | Reserva em execução, sem resposta persistida | Após avançar 300 segundos no relógio sintético, a ocupação continuou bloqueada. O operador simulou a conciliação usando um resultado conhecido. |
| Depois do commit, antes de retornar ao chamador | Resposta persistida | Repetir a reserva e o recibo devolveu o estado existente. Outro evento de resposta foi recusado. |

Os testes também cobriram a disputa simultânea pela mesma reserva, a suspensão da conta antes da reserva, a recusa entre projetos e o cancelamento. Dois especialistas simularam pareceres sobre os mesmos dez registros de [alpha](../../fixtures/estudo-001.json), com duas reservas simultaneamente abertas e entregas em ordem inversa. Identificaram dois valores zero e o único ausente. Usaram a cópia incluída na pergunta. O executor mínimo fez 11 leituras, incluindo a nova tentativa depois do HTTP 429. Reabrir o lote após cada parecer não gerou leituras adicionais. Repetir as perguntas com as chaves originais recuperou os dois resultados. Outro teste preservou os dois autores de respostas idênticas e recusou a troca de conteúdo com o mesmo evento. A [decisão 044](../decisoes/044-consultas-assincronas.md) registra os cortes no Estúdio. O ensaio não mediu consumo de assinatura, latência de modelos ou ganho de qualidade sobre um responsável único. A [regressão da Issue 1](../decisoes/001-executor.md) permanece independente.

## Retorno na conversa protegida

Em novas missões abertas pelo controlador autenticado, os pareceres entregues retornam ao solicitante. A consolidação só aparece para o coordenador após a aprovação. O [contrato de entrega e os ensaios](../decisoes/045-entrega-protegida.md) identificam quais mudanças invalidam o destino. A leitura em Empresa exige sessão de operador do mesmo projeto.

## Reproduzir a missão

O exemplo usa somente participantes fictícios e o perfil local do Windows. A função `plano` mostra o contrato de entrada, inclusive as dependências e os critérios de cada entrega. A função `roteiro` demonstra as chamadas do operador, da coordenação, dos especialistas e da auditoria.

```python
from tempfile import TemporaryDirectory
from tests.test_equipes import roteiro

with TemporaryDirectory() as pasta:
    resultado = roteiro(pasta, solo=False)
    assert resultado["estado"] == "aprovada"
    assert resultado["ausentes"] == []
    assert resultado["turnos"] == 6
    assert resultado["etapas"]["saldo"]["tentativas"][-1]["texto"] == "14"
```

Na raiz do checkout, executar a regressão e a comparação em pastas temporárias.

```powershell
python -E -s -B -S -m unittest tests.test_equipes
python -E -s -B -S -c "from tests.test_equipes import comparar; comparar()"
```

## Evidências e limitações

Windows, Python 3.12.10, biblioteca padrão, nenhum cliente de IA. Na rodada inicial, oito testes passaram em 1,043 segundo. Houve duas correções em especialidades distintas, redistribuição depois de falha confirmada, reabertura do controlador após uma entrega e repetição do mesmo evento sem nova confirmação. Um teste disputou a última vaga de um especialista em duas missões concorrentes e apenas uma reserva foi emitida. Outros cobriram ciclos, profundidade, orçamento, prazo, cancelamento, incerteza, canais, separação de funções e estado após revisão desfavorável.

| Modo | Saldo | Tempos em segundos | Mediana | Turnos por execução |
| --- | --- | --- | ---: | ---: |
| Um especialista | 14 em 3 de 3 | 0,250 / 0,290 / 0,271 | 0,271 | 5 |
| Equipe | 14 em 3 de 3 | 0,328 / 0,329 / 0,321 | 0,328 | 6 |

Os dois modos mantêm coordenação, auditor e operador simulados. Apenas a equipe sofreu uma falha intencional. O roteiro mediu persistência, transições e conferência do saldo sintético. A medição não estima latência de IA ou de operador real e não justifica adotar equipe por padrão. Não houve desligamento de máquina. A abertura de uma nova instância e o reenvio do evento confirmado testam a recuperação do estado já persistido. A [regressão da Issue 1](../decisoes/001-executor.md) continua independente.
