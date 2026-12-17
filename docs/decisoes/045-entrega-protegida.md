# 045 · Entrega automática em conversas protegidas

16/12/2026 · Windows, Python 3.12.10 e SQLite · Base WOLF `7ababa1` · [Roadmap](../roadmap.md) · [Como usar](../guia-estudio.md#conversas-protegidas) · [Decisão 044](044-consultas-assincronas.md)

**Resultado.** Duas rodadas com assinaturas reais recuperaram os quatro recibos anteriores à interrupção. A segunda também comprovou a sobreposição das três chamadas com partida sincronizada no ensaio. Em projetos descartáveis, os dois pareceres e a consolidação de cada rodada chegaram ao operador correto uma vez. O aceite empresarial de produção continua aberto.

## Como o WOLF entrega

O [estudo do Paperclip](../pesquisa/paperclip.md) identifica o [vínculo entre tarefa e conversa](https://github.com/paperclipai/paperclip/blob/e80ea98ba0bb7a4961685902d42ebe611de30303/packages/db/src/schema/chat_completion_deliveries.ts#L8-L34) e a [validação do destino](https://github.com/paperclipai/paperclip/blob/e80ea98ba0bb7a4961685902d42ebe611de30303/server/src/services/chat-completion-delivery.ts#L319-L343) na revisão `e80ea98`. Usamos os conceitos de geração, destinatário e identificação inequívoca da conclusão. Nenhuma dependência ou trecho do projeto foi incorporado.

No WOLF, a conversa protegida e a missão usam o mesmo banco local. O [controlador de equipes](../../packages/agents/equipes.py) grava a transição e a referência da mensagem no mesmo registro cifrado e no mesmo commit. Esse desenho elimina o intervalo entre confirmar um resultado e criar o aviso local. Dispensa um serviço de retransmissão. O texto permanece na consulta ou consolidação de origem. O recibo indica disponibilidade local, sem afirmar que uma pessoa leu a mensagem.

| Evento | Efeito |
| --- | --- |
| Criação autenticada em [Empresa](../../packages/enterprise/empresa.py) | Vincula o resultado futuro ao coordenador, ao projeto, à revisão de sua conta e à geração inicial da conversa. |
| Consulta autorizada | Vincula o parecer ao solicitante da consulta. O especialista só recebe os próprios retornos. |
| Parecer entregue ou conciliado com prova de sucesso durante missão ativa | Registra uma mensagem. Evento repetido recupera o mesmo estado. Textos iguais de consultas distintas preservam ambos os recibos. |
| Auditoria favorável e decisão de aprovação | Publica a consolidação para o coordenador. Rejeição, falha ou tentativa incerta não publicam sucesso. |
| Reinício confirmado da conversa | Avança sua geração sem alterar o contador de execução da missão. A conversa nova começa vazia. As consultas posteriores recebem o vínculo novo. |
| Suspensão, troca de credencial ou reatribuição | A mudança de conta invalida os vínculos antigos. Reatribuir uma etapa invalida o encaminhamento da consolidação e dos pareceres pendentes. O resultado original permanece na missão. |

A [entrega](../../packages/orchestration/entregas.py) deriva a identidade da sessão autenticada. A rota local `/empresa/conversas` aceita `listar` e `reiniciar` com missão e geração atuais. A [tela](../../apps/studio/web/empresa.js) atualiza a cada 15 segundos enquanto aberta, trata texto como dado e apaga a visualização ao sair. A listagem percorre as missões locais do projeto sob a trava de acesso. Falta medir o custo com muitas missões e avaliar um índice de destinatários sem conteúdo. Missões legadas continuam legíveis pela API sem criar um canal retroativo.

## Provas com assinaturas individuais

Foram usados Claude Code 2.1.332 com `sonnet`, Codex 0.178.0 com `gpt-6-luna` e Antigravity 1.5.32 com `gemini-4-hydrogen-medium`. Os clientes oficiais verificaram login e disponibilidade. O primeiro diagnóstico do Antigravity foi inconclusivo e a nova consulta de disponibilidade passou antes dos envios. O ensaio manteve a restrição de créditos Google, os controles de franquia do Codex e a confirmação prévia do titular sobre o plano Google e os excedentes do Claude. Foram usados exclusivamente dados fictícios e os clientes de assinatura.

O [controlador](../../ensaios/homologar_assincrona.py) reservou sete turnos por rodada e instrumentou a entrada e saída dos clientes nos auxiliares. Uma marca criada em modo exclusivo impede nova chamada para a mesma etapa e provedor neste roteiro. O processo principal encerrou com código 77 após plano, dois pareceres e preparação. O processo seguinte reabriu a mesma pasta e fez revisão, correção e consolidação. Um terceiro processo bloqueou novos envios e comparou recibos, resumos dos registros cifrados, medições e respostas. As verificações de integridade e chaves estrangeiras passaram.

| Caso | Antes do corte | Retomada | Nova abertura | Saldo | Sobreposição |
| --- | ---: | ---: | ---: | ---: | --- |
| 12 + 7 − 3 − 2 | 4 | 3 | 0 | 14 | Os especialistas coincidiram. A preparação começou 703 ms após terminar o último parecer. |
| 19 + 7 − 3 − 2 | 4 | 3 | 0 | 21 | 4,688 s em comum nas três chamadas. Barreira de partida apenas no ensaio. |

O primeiro caso retornou código 3 por não atingir o critério de simultaneidade tripla. A retomada e o saldo passaram. Na preparação do segundo caso, a simulação detectou uma comparação com o enunciado anterior. Corrigimos o verificador e validamos a simulação antes de enviar a nova tarefa. A barreira de teste aguarda os três clientes após seus diagnósticos, antes da medição. A sobreposição mede os intervalos locais de chamada. A execução normal permite latências diferentes.

| Cliente | Chamadas por rodada | Entrada / saída na primeira | Entrada / saída na segunda |
| --- | ---: | ---: | ---: |
| Antigravity | 4 | 4.737 / 3.572 | 4.540 / 3.272 |
| Claude Code | 2 | 3.810 / 599 | 3.704 / 431 |
| Codex | 1 | 10.115 / 35 | 10.119 / 35 |
| Total | 7 | 18.662 / 4.206 | 18.363 / 3.738 |

As medições são os tokens informados pelos clientes, com cache conforme o adaptador. Não houve novo despacho do WOLF ou mudança dos contadores na reabertura. O ensaio não auditou faturas, processamento interno do fornecedor ou execução única fora do WOLF. O corte real ocorreu entre etapas. A [prova anterior de queda durante chamada](../pesquisa/retomada-assinaturas.md) tem escopo distinto.

## Entregas, falhas e regressão

Em uma verificação posterior sem inferências, o ensaio reconheceu o pedido sintético, validou os recibos e aplicou os dois pareceres, a correção e a consolidação de cada rodada em um projeto autenticado descartável. Simulou auditoria e aceite, repetiu os eventos de retorno e de decisão e reabriu a sessão. Cada conversa manteve os mesmos três identificadores e textos. O transporte do catálogo do ensaio ao projeto é exclusivo da prova. A aplicação não importa conversas pessoais automaticamente e não enviou dados empresariais a provedores.

Os [testes de entrega](../../tests/test_entregas.py) encerraram processos antes e depois do commit. Antes, nem a mensagem nem a confirmação ficaram visíveis. Reaplicar o resultado conhecido permitiu confirmar a tentativa existente. Depois, a mensagem já estava disponível e reaplicar o mesmo evento não a duplicou. Um resultado desconhecido exige conciliação. Dois leitores concorrentes obtiveram o mesmo recibo após a liberação da trava. Outros casos cobriram suspensão, geração obsoleta, textos idênticos, troca de responsável, escopo e papéis.

As duas baterias passaram em 52 e 33 testes, com 78 casos distintos. Os seis critérios da [Issue 1](../estudo-001.md) permanecem na regressão e a [decisão 001](001-executor.md) continua proposta. No Edge, o [ensaio do pacote](../../ensaios/validar_estudio.py) passou em 49 verificações da interface empresarial, incluindo dois perfis temporários de navegador, uma missão autenticada sintética, nova leitura, texto escapado, reinício e largura de 320 pixels. SHA-256 do aplicativo testado `7e00cb6f721b2ee12a5b5f44a5aa94010ec2105803da852fb5dd205c087dae66`.

## Reprodução

Na raiz do repositório, as seguintes provas são locais e independem de assinaturas.

```powershell
python -E -s -B -S -m unittest -v tests.test_entregas tests.test_equipes tests.test_empresa tests.test_empresa_ui tests.test_custodia tests.test_wolf_engine
python -E -s -B -S -m unittest -v tests.test_entregas tests.test_coordenacao tests.test_memoria_livre
python -I -B -S ensaios/validar_estudio.py --empresa
python -I -B -S ensaios/homologar_assincrona.py --simulado
python -I -B -S ensaios/homologar_assincrona.py --simulado --sincronizar
```

O modo `--diagnostico` consulta os clientes oficiais. O modo `--conferir --pasta <pasta-da-prova>` relê a rodada concluída sem chamar modelos. Use também `--sincronizar` se foi o segundo caso. O código 3 assinala critério incompleto mesmo quando o saldo está correto.

Somente com autorização para consumir franquia, em pasta privada **nova** por prova, depois de confirmar modalidade, titularidade e ausência de excedentes, usar o comando abaixo. Acrescentar `--sincronizar` para o segundo enunciado. Interromper diante de uma falha e conferir os recibos antes de considerar outro envio.

```powershell
python -I -B -S ensaios/homologar_assincrona.py --real --pasta .private/nova-prova --claude sonnet --codex gpt-6-luna --antigravity gemini-4-hydrogen-medium --confirmo-assinaturas
```
