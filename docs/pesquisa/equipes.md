# Equipes com entregas dependentes

**14/12/2026 · [Roadmap 16](../roadmap.md#versão-16) · [Controlador](../../wolf_local/equipes.py) · [Roteiro e testes](../../test_equipes.py)**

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

## Reproduzir a missão

O exemplo usa somente participantes fictícios e o perfil local do Windows. A função `plano` mostra o contrato de entrada, inclusive as dependências e os critérios de cada entrega. A função `roteiro` demonstra as chamadas do operador, da coordenação, dos especialistas e da auditoria.

```python
from tempfile import TemporaryDirectory
from test_equipes import roteiro

with TemporaryDirectory() as pasta:
    resultado = roteiro(pasta, solo=False)
    assert resultado["estado"] == "aprovada"
    assert resultado["ausentes"] == []
    assert resultado["turnos"] == 6
    assert resultado["etapas"]["saldo"]["tentativas"][-1]["texto"] == "14"
```

Na raiz do checkout, executar a regressão e a comparação em pastas temporárias.

```powershell
python -E -s -B -S -m unittest test_equipes
python -E -s -B -S -c "from test_equipes import comparar; comparar()"
```

## Evidências e limitações

Windows, Python 3.12.10, biblioteca padrão, nenhum cliente de IA. Oito testes passaram em 1,043 segundo. Houve duas correções em especialidades distintas, redistribuição depois de falha confirmada, reabertura do controlador após uma entrega e repetição do mesmo evento sem nova confirmação. Um teste disputou a última vaga de um especialista em duas missões concorrentes e apenas uma reserva foi emitida. Outros cobriram ciclos, profundidade, orçamento, prazo, cancelamento, incerteza, canais, separação de funções e estado após revisão desfavorável.

| Modo | Saldo | Tempos em segundos | Mediana | Turnos por execução |
| --- | --- | --- | ---: | ---: |
| Um especialista | 14 em 3 de 3 | 0,250 / 0,290 / 0,271 | 0,271 | 5 |
| Equipe | 14 em 3 de 3 | 0,328 / 0,329 / 0,321 | 0,328 | 6 |

Os dois modos mantêm coordenação, auditor e operador simulados. Apenas a equipe sofreu uma falha intencional. O roteiro mediu persistência, transições e conferência do saldo sintético. A medição não estima latência de IA ou de operador real e não justifica adotar equipe por padrão. Não houve desligamento de máquina. A abertura de uma nova instância e o reenvio do evento confirmado testam a recuperação do estado já persistido. A [regressão da Issue 1](../decisoes/001-executor.md) continua independente.
