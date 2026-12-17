# 044 · Consultas assíncronas entre agentes

16/12/2026 · Implementação local sobre WOLF `c37f920` · [Roadmap](../roadmap.md) · [Guia do Estúdio](../guia-estudio.md#coordenar-tarefas-em-paralelo)

## O que muda para quem usa

Numa missão protegida, o coordenador ou um especialista pode pedir um parecer por um canal autorizado, continuar outra atividade e voltar à mesma consulta. Em Conversas, a opção **Preparar a revisão enquanto a equipe responde** permite ao coordenador criar critérios de conferência durante a coleta dos pareceres. Com três agentes, a rodada com correção passa de seis para sete turnos. A opção começa desligada. A revisão aguarda todos os pareceres necessários.

Os dois fluxos continuam separados. As consultas de missão estão disponíveis na API empresarial. A opção em Conversas usa o catálogo individual e os auxiliares de assinatura do Estúdio. Uma conversa pessoal não encaminha dados para uma missão empresarial. A versão já distribuída do Estúdio 18 permanece inalterada.

## Decisão e protocolos

- Adaptamos a continuidade do trabalho descrita no [estudo do agentes.chat, revisão 96755df](../pesquisa/agentes-chat.md). O grafo de espera das consultas abertas recusa ciclos. Nenhuma dependência externa foi acrescentada.
- Em [Equipes](../../packages/agents/equipes.py), a pergunta é um evento da missão. Remetente e destinatário consultam o mesmo registro. Reservar a tentativa ocupa uma vaga e um turno. O commit grava resultado, estado e recibo juntos. O consumidor só despacha após uma reserva nova. Um evento repetido com os mesmos dados recupera o estado. A mesma chave com outros dados é recusada. Veja [papéis e contrato](../pesquisa/equipes.md).
- No [Estúdio](../../packages/agents/coordenacao.py), a preparação tem recibo próprio no lote dos pareceres. A função de cada participante é reconstruída pelo [pedido protegido e pelo autor](../../packages/memory/memoria_livre.py). Assim, catálogos anteriores permanecem legíveis sem migração. O coordenador prepara critérios a partir do plano, sem acesso antecipado a pareceres. Só os especialistas podem receber correções. O andamento mostra quantas entregas foram confirmadas e quem ainda falta.
- O [Paperclip, revisão e80ea98](../pesquisa/paperclip.md), sugere separar conclusão da tarefa e confirmação da mensagem na conversa de destino. Aqui, a interface lê diretamente os recibos locais. O teste de respostas iguais verifica que dois autores continuam distintos. Uma futura entrega entre sistemas deverá persistir o vínculo com a conversa, o responsável e a versão, inclusive se o destinatário mudar enquanto o aviso estiver pendente.

## Evidência de recuperação

Windows, Python 3.12.10, SQLite local e dados sintéticos. Cada cenário usou uma pasta temporária própria, reaberta pelos processos seguintes. Nenhum provedor real, credencial ou canal empresarial. O [ensaio de retomada](../../ensaios/validar_retomada.py) montou um pacote temporário com SHA-256 `10b286dd9dc5629e9909633affe95cc6f6dd6584a6bc4d21342c408ffa041cc8`. Os clientes simulados registraram cada chamada fora do SQLite. Os cortes encerraram o processo por `os._exit` e o ensaio conferiu também os identificadores e o conteúdo recuperado após nova abertura.

| Corte por modalidade | Coordenação original | Com preparação assíncrona |
| --- | --- | --- |
| Reserva inicial, plano, reserva do lote, confirmação parcial, lote completo, revisão, correção ou final | 8 casos, 6 chamadas por caso, uma consolidação | 8 casos, 7 chamadas por caso, uma consolidação |
| Cliente em execução ou resposta escrita antes do commit da revisão | 2 casos, 4 chamadas por caso, sem reenvio | 2 casos, 5 chamadas por caso, sem reenvio |

Nos 20 casos, nenhuma chamada repetida e nenhum recibo duplicado. No corte parcial assíncrono, o histórico tinha os recibos 1, 2 e 4. O recibo 3 ainda não havia sido enviado. A retomada executou somente esse especialista e as etapas seguintes. Nos quatro cortes incertos, a rodada ficou bloqueada mesmo após a baixa da pendência. A resposta sem commit não pôde ser recuperada automaticamente.

Na [API de missões](../../tests/test_equipes.py), dois cortes antes e depois do commit produziram uma reserva, uma chamada simulada e uma resposta por caso. Antes do commit, o ensaio avançou o relógio 300 segundos e simulou a conciliação por um responsável com evidência da resposta. Depois do commit, bastou recuperar o estado. Uma queda sem evidência externa pode exigir intervenção permanente.

## Reprodução

Na raiz do projeto, em ambiente descartável do Windows, com Node e Edge disponíveis para o ensaio visual.

```powershell
python -E -s -B -S -m unittest tests.test_coordenacao tests.test_memoria_livre tests.test_livre tests.test_misto tests.test_antigravity tests.test_wolf_engine tests.test_equipes tests.test_empresa
python -E -s -B -S -m unittest tests.test_equipes tests.test_empresa tests.test_evolution_pesquisa tests.test_pesquisa tests.test_wolf_engine
python -I -B -S ensaios/validar_retomada.py
python -I -B -S ensaios/validar_estudio.py --misto
```

A primeira bateria passou em 88 testes. Após ampliar o ensaio com o executor mínimo e acrescentar a prova com textos idênticos, a segunda passou em 46 testes, incluindo casos comuns à primeira. A fonte sintética teve 11 leituras para dez itens, com uma nova tentativa pelo HTTP 429. Os dois pareceres chegaram em ordem inversa, identificando dois zeros e um ausente. A reabertura depois de cada parecer acrescentou zero leituras.

O [ensaio da interface](../../ensaios/estudio.cjs) passou em 62 verificações. Cobriu limites, consentimento, disposição em tela estreita, histórico e retomada só da correção e consolidação. A [regressão da Issue 1](../../tests/test_wolf_engine.py) foi preservada. A [decisão 001](001-executor.md) continua proposta.

## Continuidade

A [decisão 045](045-entrega-protegida.md) documenta a prova posterior com três assinaturas e a entrega automática na área protegida do projeto.

## Limites da prova inicial

A garantia local depende da reutilização do evento ou da rodada original. Uma nova pergunta deliberada recebe outra identidade. A bateria não mediu cobrança real, latência dos provedores, ganho de qualidade, desligamento físico ou restauração em outra estação. Continuam abertas a comparação cronometrada com um único responsável e a entrega automática de avisos entre a missão e uma conversa protegida. A preparação permanece opcional até demonstrar benefício que justifique seu turno adicional.
