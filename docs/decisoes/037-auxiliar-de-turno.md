# Decisão 037 · Um processo auxiliar por chamada de IA

**Estado — proposta** · 14/12/2026 · [Guia do Estúdio](../guia-estudio.md#retomar-uma-conversa-ou-tarefa) · [Persistência](036-memoria-e-retomada.md) · [Prova com assinaturas](../pesquisa/retomada-assinaturas.md#recuperação-da-revisão-no-piloto-12)

## Problema e escolha

No piloto 11, a [queda durante a revisão](../pesquisa/retomada-assinaturas.md#corte-durante-a-revisão) deixou o recibo sem resposta, embora o cliente oficial tenha terminado o turno. Repetir o pedido poderia consumir a assinatura duas vezes. O novo objetivo é preservar a resposta de uma chamada já autorizada quando só o processo do Estúdio termina.

O [auxiliar](../../packages/orchestration/turno.py) faz uma única chamada e confirma seu próprio recibo. A [coordenação](../../packages/agents/coordenacao.py) e as [conversas individuais ou sequenciais](../../packages/agents/livre.py) mantêm a autorização, os limites e a escolha da etapa seguinte no processo principal. O auxiliar termina após a gravação ou falha. Não há serviço residente, fila de pedidos em texto claro ou nova dependência. O custo adicional é abrir um processo Python por chamada, inclusive um para cada parecer em paralelo. Não medimos o impacto de latência isoladamente.

## Fluxo

1. A coordenação valida perfis e saldo, consulta a disponibilidade dos modelos e reserva o lote no catálogo. O processo principal inicia o mesmo código do pacote em Python isolado com `-I -B -S` e sem janela no Windows. A entrada padrão recebe uma mensagem com tamanho explícito. O pedido do turno, a versão e os números de reserva são protegidos pela DPAPI e vinculados ao catálogo e à etapa. O pedido não aparece na linha de comando.
2. O auxiliar abre o projeto existente com o mesmo perfil Windows. Uma trava SQLite por posição impede a conferência manual durante a chamada e cai com o processo. Oito posições reutilizáveis cobrem o lote máximo de oito agentes com recibos consecutivos. A proteção contra repetição fica no SQLite do catálogo, na transição condicional de reserva pendente para iniciada.
3. Antes de enviar, o auxiliar valida o contexto e a versão, descontando apenas confirmações dos demais recibos do lote. O provedor e o modelo vêm da reserva. Ele grava o início e libera as transações antes de aguardar o cliente. Uma disputa curta pela trava do índice pode repetir uma operação local por até oito segundos. A chamada externa fica fora dessas tentativas.
4. O auxiliar confere o contexto novamente e grava a resposta protegida, o encaminhamento, os tokens e a confirmação em uma única transação. O processo principal lê o resultado do SQLite. Se já tiver terminado, o mesmo resultado fica disponível na reabertura.
5. O fechamento do canal de controle por queda do processo principal permite ao auxiliar concluir. A [janela](../../apps/studio/web/livre.js) sinaliza a saída para suspender os próximos envios. **Parar** pede também o cancelamento da chamada atual. Uma inferência já aceita pode consumir franquia mesmo quando cancelada.

## O que o usuário encontra ao voltar

| Situação | Histórico | Ação |
| --- | --- | --- |
| Cliente ainda trabalhando | Em andamento | Aguardar e atualizar a janela. A baixa manual do recibo ativo é recusada. |
| Resposta salva e trabalho restante | Pausada | Reabrir a rodada e autorizar as etapas restantes. |
| Resposta final salva | Concluída | Consultar localmente. |
| Início gravado, auxiliar encerrado e resultado ausente | Incerta | Conferir consumo. O sistema não reenvia a solicitação. |

O formato do catálogo permanece 6. Não usar versões anteriores simultaneamente na mesma pasta. A versão antiga não reconhece a trava do auxiliar. As chamadas ainda dependem do Windows, da conta que protege os dados e da disponibilidade da pasta. Uma queda do sistema operacional, encerramento da árvore de processos ou falha de disco pode impedir a confirmação. Não há garantia de execução única no provedor. Os clientes não fornecem aqui um recibo externo que permita recuperar uma resposta perdida nessas condições.

## Verificações

Windows, Python 3.12.10. SHA-256 do aplicativo empacotado e usado na prova real · `2e466d5d22f206753df3bae99cdf7e9348fd4e6fd88b5c9cfb68deab460562b1`.

```powershell
python -I -B -S ensaios/validar_auxiliar.py
python -I -B -S ensaios/validar_retomada.py
python -E -s -B -S -m unittest tests.test_memoria_livre
python -I -B -S ensaios/validar_estudio.py --misto
```

- O [ensaio do auxiliar](../../ensaios/validar_auxiliar.py) usou processos separados e clientes sintéticos, sem credenciais. Encerrou o Estúdio durante a revisão, reabriu enquanto o auxiliar aguardava, verificou que tanto retomar quanto baixar o turno ativo eram recusados e liberou a resposta. O histórico recuperou a revisão. A contagem de chamadas nas quatro execuções foi 4, 4, 6 e 6, com 102 tokens sintéticos de entrada e 30 de saída ao final.
- Nos [dez cortes](../../ensaios/validar_retomada.py) os clientes e o transporte foram substituídos dentro do processo que sofre o corte. Assim também se verifica a perda do executor antes de confirmar, inclusive dentro da transação. Nenhum reenvio ocorreu.
- A suíte de 17 módulos da [decisão 036](036-memoria-e-retomada.md) passou com 171 testes em cópia temporária. Os [11 testes de memória](../../tests/test_memoria_livre.py) passaram em nova execução, incluindo três casos acrescentados depois da suíte. Eles cobrem adulteração e reutilização do pacote, saída da janela e disputa local na confirmação. Há sobreposição entre as execuções.
- O [percurso misto do Estúdio](../../ensaios/validar_estudio.py) passou por 40 verificações em navegador com clientes substituídos. A prova com assinaturas usou o controlador do pacote, sem automação de contas pela interface.
