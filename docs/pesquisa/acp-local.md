# ACP local para dois analistas determinísticos

**WOLF 0.5.0 · Prova sintética de 12/12/2026 · Trilhas 002, 003 e 006.** O [cliente e o agente de teste](../../packages/providers/acp.py) executam uma análise local por sessão ACP v1. A pergunta é se o mesmo lote produz os mesmos achados quando o cliente precisa negociar o modelo e conferir o turno de um processo separado.

**Decisão proposta.** Oferecer `acp` como opção explícita de análise. O modo `local` continua com o menor custo medido. O ganho de ACP neste ensaio é verificar a negociação, o vínculo entre sessão e resposta e o tratamento de falhas. O [estudo documental](acp.md) cobre a hipótese mais ampla de supervisão de runtimes. O ensaio atual termina na entrega de um parecer e mantém a retomada da missão a cargo do WOLF.

**Ensaio posterior.** A [decisão 009](../decisoes/009-hermes-acp.md) mede uma troca pelo servidor direto do Hermes com [outro cliente](../../ensaios/hermes_acp/cliente.py). O perfil abaixo permanece exclusivo do agente interno.

## Recorte do protocolo

Revisão pública [`6cfd016aa671d049c7ae35a0354f09b68168050c`](https://github.com/agentclientprotocol/agent-client-protocol/blob/6cfd016aa671d049c7ae35a0354f09b68168050c/README.md), [Apache-2.0](https://github.com/agentclientprotocol/agent-client-protocol/blob/6cfd016aa671d049c7ae35a0354f09b68168050c/LICENSE). A implementação usa a biblioteca padrão do Python, sem SDK ou binários de terceiros. O [transporte stdio](https://github.com/agentclientprotocol/agent-client-protocol/blob/6cfd016aa671d049c7ae35a0354f09b68168050c/docs/protocol/v1/transports.mdx) usa JSON-RPC 2.0 em UTF-8, uma mensagem por linha. O perfil interno aceita até 2 MiB por mensagem, incluído o LF final, e exatamente quatro pedidos e cinco mensagens de retorno.

| Ordem | Interação | Condição de aceitação no WOLF |
| --- | --- | --- |
| 1 | [`initialize`](https://github.com/agentclientprotocol/agent-client-protocol/blob/6cfd016aa671d049c7ae35a0354f09b68168050c/docs/protocol/v1/initialization.mdx) | Protocolo 1, identidades de teste e versões conhecidas, capacidades vazias e nenhum método de autenticação. |
| 2 | [`session/new`](https://github.com/agentclientprotocol/agent-client-protocol/blob/6cfd016aa671d049c7ae35a0354f09b68168050c/docs/protocol/v1/session-setup.mdx) | Diretório temporário do próprio processo, zero servidores MCP, sessão inédita gerada pelo agente e lista conhecida de modelos. |
| 3 | [`session/set_config_option`](https://github.com/agentclientprotocol/agent-client-protocol/blob/6cfd016aa671d049c7ae35a0354f09b68168050c/docs/protocol/v1/session-config-options.mdx) | Seleção explícita de `model`, inclusive para o valor inicial. A resposta deve confirmar a seleção e devolver a lista completa de opções. |
| 4 | [`session/prompt`, `session/update` e fim de turno](https://github.com/agentclientprotocol/agent-client-protocol/blob/6cfd016aa671d049c7ae35a0354f09b68168050c/docs/protocol/v1/prompt-turn.mdx) | Um bloco de texto estruturado, uma atualização `agent_message_chunk` associada à sessão e um resultado `end_turn` com o ID do pedido. O cliente fecha a entrada do agente e exige fim da saída e código zero. |

O JSON dentro do texto é um **contrato privado do ensaio**. Ele contém versão, identificador aleatório do pedido, etapa, modelo e lote. A resposta contém o SHA-256 da representação compacta do pedido completo, inclusive ID de sessão, e uma lista ordenada de achados com `ref` e `motivo`. O resumo vincula a resposta ao turno. Ele não autentica o processo.

O [contrato dos analistas](../../extensions/local/analistas.py) admite até 10.000 referências opacas por lote. Integridade usa `cobertura` ou `cadastro`, com os valores ocultos. Variação usa `limiar` ou `robusto` e só recebe pares de números conhecidos. A análise usa regras e estatística descritiva. Os nomes de modelos identificam essas variantes. Nenhum deles é um modelo de linguagem.

O cliente confere campos, tipos, IDs, ordem da interação, modelo, resumo, referências, ordem dos achados e motivos aceitos. O cálculo determinístico é repetido em memória sobre o mesmo lote para detectar omissões e motivos plausíveis incorretos. Isso aumenta o custo de CPU, sem consultar as fontes novamente. A mesma implementação calcula e confere, por isso um erro comum na regra de negócio pode passar. Uma falha invalida o turno inteiro, sem troca automática ou reapresentação do pedido.

## Evidências e reprodução

Em uma cópia descartável do projeto, sem ambiente pessoal nem credenciais, execute os [testes](../../tests/test_acp.py) a partir da raiz.

```powershell
python -E -s -S -B -m unittest -v tests.test_acp
```

Em Windows x64, Python 3.12.10, os nove testes passaram em 11,179 s. A suíte incluiu os quatro modelos, lote vazio, lote máximo, nova sessão e novo pedido para a mesma entrada e uma distribuição mínima em `WOLF.pyzw` executada com `python.exe` e `pythonw.exe`. O teste de prazo interrompeu um processo real que esperaria 30 s, com limite de 0,2 s, e verificou seu encerramento.

Processos de teste produziram falha, texto inesperado, excesso de saída, conteúdo após o turno e término com código de erro. Mensagens sintéticas em memória exercitaram versão ou sessão incorreta, seleção divergente, alteração de diretório, ferramenta, autenticação, permissão, turno duplicado, atualização incompleta, reaproveitamento de resposta, referência alheia, omissão e motivo incorreto. Esses casos foram recusados.

Para repetir a medição abaixo no mesmo ambiente, use o lote do teste `test_dez_mil_linhas_e_recusa_antes_de_iniciar`. A etapa foi `integridade` e o modelo foi `cadastro`. As referências vieram em ordem decrescente, com qualidade anterior `known`, atual `failed` e ambos os valores ocultos. Foram três rodadas, cada uma na ordem `local`, `processo`, `acp`. O cronômetro `perf_counter` cobriu cada chamada ao despachante, incluindo criação e encerramento do processo quando aplicável. A conferência externa dos 10.000 achados ordenados com motivo `falhou` ocorreu após cada medição.

| Despachante | 1ª rodada, ms | 2ª rodada, ms | 3ª rodada, ms | Mediana, ms |
| --- | ---: | ---: | ---: | ---: |
| [Local](../../packages/providers/processo.py) | 148,22 | 58,59 | 63,96 | 63,96 |
| [Processo](processo.md) | 542,32 | 334,33 | 374,70 | 374,70 |
| ACP | 528,72 | 434,17 | 505,48 | 505,48 |

Em uma passagem separada, o pedido de análise teve 440.271 bytes e a atualização com achados teve 430.282 bytes. A inicialização, criação de sessão, seleção e término acrescentaram 1.445 bytes nessa execução. O tamanho varia com o diretório temporário. Não houve chamadas de IA, consumo de saldo nem consulta empresarial. O pico de memória ficou sem medição. A comparação inclui o custo da conferência adicional do cliente ACP e varia com a carga da máquina.

## Limites

- O processo nasce com Python `-I -B -S`, código conhecido do checkout ou pacote, diretórios de trabalho e de perfil temporários e ambiente reduzido. No Windows, preserva apenas `SystemRoot` do ambiente original. Não há parâmetro para comando, agente externo, servidor de ferramentas ou diretório do operador. O agente usa os canais padrão e realiza o cálculo em memória.
- O [modelo de confiança do ACP](https://github.com/agentclientprotocol/agent-client-protocol/blob/6cfd016aa671d049c7ae35a0354f09b68168050c/docs/protocol/v1/security.mdx) exige avaliar os privilégios do processo. O perfil separa contexto e memória e descarta a saída de erro. Ele não cria uma sandbox do sistema operacional nem impede que código substituído acesse a máquina. A prova pressupõe código local confiável.
- O prazo padrão é de 15 s, configurável até 300 s. Um temporizador encerra o processo se ele bloquear nos canais. A criação do processo, a conferência local e a limpeza podem exceder o prazo. Uma entrega tardia é recusada.
- A implementação recusa extensões e sequências que um cliente ACP de uso geral poderia aceitar. Ela não oferece histórico, reconexão, cancelamento negociado, autenticação externa ou recuperação da sessão do agente. Não testamos interoperabilidade com Hermes, OpenBot, editores ou agentes de terceiros. Uma integração desse tipo exige revisão própria de isolamento, permissões, versões, licença e custos.
