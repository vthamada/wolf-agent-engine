# Decisão 036 · Memória de agentes e retomada de conversas

**Estado — proposta** · 14/12/2026 · [Guia](../guia-estudio.md#retomar-uma-conversa-ou-tarefa) · [Coordenação paralela](035-coordenacao-paralela.md) · [Executor](001-executor.md)

**Evolução no piloto 12.** A [decisão 037](037-auxiliar-de-turno.md) separa o cliente do processo principal. Enquanto o auxiliar está ativo, a rodada aparece em andamento. Se ele confirmar a resposta, a memória abaixo permite continuar sem repetir o pedido. O bloqueio por incerteza permanece para a perda do próprio auxiliar sem resultado.

## Objetivo

Restaurar conversas individuais e de grupo no mesmo projeto após fechar o WOLF. Reconstituir as decisões já recebidas sem pedir ao modelo que as reproduza. Na versão 10 o SQLite conservava apenas os recibos e o tipo das etapas. Faltavam o pedido, as entregas e a identificação do próximo destinatário.

Escolhemos persistir o conteúdo protegido no mesmo [catálogo SQLite](../../packages/agents/catalogo_grupos.py) dos recibos. Um arquivo de mensagens separado exigiria reconciliar duas gravações após uma queda. O formato 6 entra na primeira reserva nova de conversa por assinatura. A migração parte dos formatos 0, 2, 3, 4 ou 5 reconhecidos pelo Estúdio, dentro da transação da reserva. O leitor anterior não abre o formato 6.

## Persistência e memória

- O [registro por canal](../../packages/memory/memoria_livre.py) associa cada rodada ao primeiro recibo. O pedido protegido inclui texto, ordem do grupo, nomes dos perfis ativos, permissões, resumos SHA-256 dos perfis, modelos e limites. A autorização de envio não é armazenada. O perfil é comparado pelo resumo de sua configuração, excluindo o consumo simulado.
- Cada passo referencia o recibo. A chave única reúne rodada, etapa e agente. O WOLF protege a resposta validada e a posição de encaminhamento. Não guarda o fluxo bruto do cliente, argumentos de autenticação ou transcrições em logs.
- A [proteção local](../../packages/security/protecao_local.py) usa [CryptProtectData](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata) no escopo do usuário Windows, sem interface, e [CryptUnprotectData](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptunprotectdata) com verificação adicional do conteúdo. A entropia contextual inclui a identidade do catálogo, o canal e a rodada. Para a resposta também inclui recibo, autor, provedor, modelo e etapa. A leitura recusa dados corrompidos. Se a proteção falhar antes da primeira reserva, o pedido não é despachado. Referências consultadas em 14/12/2026.
- Os dados protegidos são os pedidos e resultados. Nomes e instruções dos perfis, metadados dos turnos, consumo e estados continuam no catálogo local. Outro processo com acesso à mesma conta Windows pode ter acesso ao conteúdo. Não testamos recuperação em outra conta ou máquina. Nenhuma alteração foi feita nas políticas dos provedores.
- O [Histórico local](../../apps/studio/web/livre.js) mostra os 20 pedidos mais recentes de cada canal. A memória vem das últimas quatro trocas concluídas de cada agente nessa janela, com até 4.000 caracteres da resposta por troca. Leva em conta o identificador, a configuração do agente e os integrantes na ordem original. O coordenador conserva a conclusão. Uma correção substitui o primeiro parecer do autor na memória, preservando os dois registros no histórico.
- Apagar um canal exige confirmação e ausência de pendências. A operação remove todos os pedidos e resultados daquele canal do catálogo, inclusive os que saíram da janela de 20, e mantém os débitos. Não elimina cópias anteriores nem garante apagamento físico de setores no disco.

## Fronteiras de falha

| Ponto de interrupção | Estado observado | Ação permitida |
| --- | --- | --- |
| Antes de confirmar a primeira reserva | Nenhum envio iniciado | Elaborar um pedido |
| Reserva confirmada, sem marca de início | Pausada | Reutilizar a reserva com nova autorização |
| Início gravado e resultado ausente | Incerta | Conferir no cliente, sem reenvio |
| Resultado e recibo confirmados | Etapa disponível | Reconstruir localmente |
| Incerteza conciliada sem resposta | Bloqueada | Ler entregas disponíveis, sem recriar o resultado |
| Conclusão confirmada | Concluída | Reabrir sem consulta aos clientes |

O [controlador](../../packages/agents/livre.py) registra o início antes de entregar o pedido ao cliente. Uma falha nesse intervalo pode deixar incerteza mesmo sem consumo externo. Resultado, decisão, medição e confirmação do recibo entram no mesmo commit. O estado final deriva dos recibos e das respostas, dispensando uma gravação posterior de conclusão. Uma tentativa sem confirmação é conservadora. Não há garantia de execução única dentro de um serviço externo.

A [coordenação](../../packages/agents/coordenacao.py) reconstrói o plano e os pareceres por posição e autor. Apenas tarefas sem resultado confirmado e sem despacho anterior podem chegar ao cliente. Na sequência simples, o WOLF segue as escolhas já salvas até o primeiro turno faltante. A leitura de uma rodada concluída dispensa até o diagnóstico de modelos. Uma rodada pausada exige anuência nova, versão atual do catálogo, mesmo grupo e perfis, limites originais e disponibilidade dos clientes que faltam. Um envio novo, mesmo com texto igual, é um novo pedido. A retomada identifica a rodada pelo recibo, não pelo texto.

## Ensaio de encerramento abrupto

Windows, Python 3.12.10, apenas dados sintéticos. O [ensaio](../../ensaios/validar_retomada.py) empacota o aplicativo, cria uma pasta por cenário e encerra o processo filho com `os._exit(77)` sem finalizar a sessão. Um segundo processo abre a mesma pasta. Os substitutos de Antigravity, Claude Code e Codex contam somente fase e modelo sintético. Toda resolução de executável de provedor é bloqueada.

| Corte | Entregas confirmadas na reabertura | Chamadas após reiniciar | Desfecho |
| --- | ---: | ---: | --- |
| Primeira reserva, antes de despachar | 0 | 6 | Concluída |
| Plano confirmado | 1 | 5 | Concluída |
| Lote dos especialistas reservado | 1 | 5 | Concluída |
| Primeiro parecer confirmado, segundo sem despacho | 2 | 4 | Concluída |
| Dois pareceres confirmados | 3 | 3 | Concluída |
| Revisão com pedido de correção | 4 | 2 | Concluída |
| Correção confirmada | 5 | 1 | Concluída |
| Resultado final confirmado, antes de retornar à janela | 6 | 0 | Concluída |
| Revisão enviada, dentro do cliente e antes da resposta | 3 | 0 | Incerta, quatro chamadas no total |
| Resposta da revisão gravada dentro da transação, antes do commit | 3 | 0 | Incerta, quatro chamadas no total |

Os oito percursos completos terminaram cada um com seis chamadas distintas, seis recibos, zero pendências e a mesma soma de medições. A segunda tentativa de retomar o resultado final também retornou sem consulta ao provedor. Nos dois últimos cortes, o WOLF recusou repetir a revisão. No último, o SQLite desfez a alteração sem commit. Em ambos, a conferência manteve as quatro tentativas e uma medição ausente. Um terceiro processo verificou a persistência do bloqueio. Esses dez cenários usaram apenas clientes simulados.

Na [prova separada com Antigravity, Claude Code e Codex](../pesquisa/retomada-assinaturas.md), o processo terminou após confirmar o plano e os dois pareceres. A retomada executou apenas revisão, correção e consolidação. Reabrir a conclusão em um terceiro processo preservou os seis recibos sem acionar clientes. O teste mediu os envios do WOLF e os tokens informados pelos clientes. Não mediu a franquia nos provedores.

Na [segunda prova, durante a revisão](../pesquisa/retomada-assinaturas.md#corte-durante-a-revisão), um observador externo recebeu a medição do Antigravity 2,031 segundos após a queda. O WOLF conservou três entregas e uma tentativa sem medição. Nenhuma das três reaberturas acionou clientes. Mantemos a decisão de bloquear o reenvio de uma etapa iniciada sem resultado. A conferência do uso encerra a pendência de consumo, mas falta a resposta para concluir a rodada.

## Reprodução e verificações adicionais

```powershell
python -I -B -S ensaios/validar_retomada.py
python -E -s -B -S -m unittest tests.test_memoria_livre tests.test_protecao_local tests.test_coordenacao tests.test_misto tests.test_claude tests.test_antigravity tests.test_livre tests.test_conversas_ui tests.test_grupos_ui tests.test_estudio tests.test_mesa_ui tests.test_wolf_engine tests.test_dupla_ia tests.test_ia tests.test_painel_ia tests.test_contratos_ia tests.test_assinaturas
python -I -B -S ensaios/validar_estudio.py
python -I -B -S ensaios/validar_estudio.py --conversas
python -I -B -S ensaios/validar_estudio.py --livre
python -I -B -S ensaios/validar_estudio.py --misto
```

No pacote final, passaram 171 testes Python em 231,130 segundos, incluindo os 12 testes do executor mínimo. A suíte usou uma cópia temporária dos fontes e variáveis de ambiente filtradas. Os [testes de memória](../../tests/test_memoria_livre.py) verificam os canais individual e de grupo, a retomada sequencial, a autorização, mudanças de perfil, os limites e a exclusão. Os [testes de proteção](../../tests/test_protecao_local.py) cobrem alteração do conteúdo e do contexto, texto Unicode, bytes nulos e indisponibilidade da proteção.

O teste de rejeição de cabeçalhos inválidos encontrou um encerramento intermitente da conexão no Windows (10053). Reproduzimos uma falha em dez execuções adicionais. O [servidor local](../../estudio.py) agora responde com o erro e descarta o corpo curto com tamanho declarado, sem interpretá-lo, antes de fechar a conexão. Não alteramos as verificações de sessão e origem. Depois do ajuste, 25 repetições de cada um dos dois testes de isolamento HTTP passaram.

Edge 159.0.4402.55 e Node.js 25.9.0 executaram 92 verificações gerais, 22 do exemplo, 17 da conversa livre e 40 do grupo misto. Os percursos se sobrepõem. Os testes de interface e as capturas usam clientes substituídos. O fluxo de grupo parou após a revisão, exigiu novo consentimento e gastou apenas os dois turnos simulados restantes. Apagar o histórico preservou dezesseis recibos acumulados no ensaio e a conversa individual.

Na migração separada, o aplicativo 10 criou seis recibos em um grupo. O 11 reabriu a mesma pasta, mostrou zero mensagens antigas, completou outra rodada simulada e preservou doze recibos com uma conversa recuperável. Não há como recuperar o conteúdo das mensagens livres descartadas pelas versões anteriores. A pasta do usuário não foi migrada por este ensaio.

SHA-256 do aplicativo testado no navegador e nos cortes · `9bd65181eb984b9437db6eedea3220e41fcb579f8f110bddc74a6f3e43a1f8cd`.
