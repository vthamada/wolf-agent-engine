# Decisão 029 · Uma janela para acompanhar a missão

**Estado — proposta** · 13/12/2026 · [Guia do Estúdio](../guia-estudio.md) · [Executor](001-executor.md)

## O que muda para quem opera

A [rodada anterior](028-cooperacao.md) separou as duas análises. Faltava apresentar na mesma tela quem trabalhou, o que encontrou, quanto consumiu e qual decisão falta. A primeira versão do Estúdio abre com um parecer confirmado e uma etapa pendente.

A [pesquisa de interfaces](../pesquisa/interfaces-agentes.md) registra as fontes e suas limitações. Do ChatGPT aproveitamos a ideia de retomar pelo projeto e pela busca. Do OpenBot, a passagem explícita entre agentes. Do Claude, a consulta de um resultado junto da atividade. Do Antigravity, a revisão antes de prosseguir. O desenho, a ilustração, os ícones e a implementação são próprios.

A navegação agrupa missões, agentes, uso e histórico. A atividade, as evidências e os eventos pertencem à missão selecionada. O painel recolhível apresenta responsáveis, progresso e consumo. O botão da próxima etapa informa o perfil e o turno necessário. A busca e a leitura de evidências não gastam turnos. A aba e a missão sobrevivem à recarga da janela. As confirmações e os resultados sobrevivem ao encerramento do programa.

## Marca WOLF

A barra lateral usa a [marca horizontal minimalista](../../apps/studio/web/wolf-minimalista-horizontal.png) fornecida pela WOLF. O [símbolo isolado](../../apps/studio/web/wolf.png) identifica o coordenador, a aba e o atalho de navegação em janelas estreitas ou com o menu recolhido. O tema escuro inverte a cor na interface e preserva os arquivos originais. Clicar na marca da navegação abre as missões do projeto.

## Fronteira com o executor

### Visualização da cooperação

A aba Fluxo pertence à conferência entre dois especialistas. Uma etapa só aparece como concluída com recibo confirmado e parecer disponível. O agente seguinte vem do diálogo persistido. A interface confere o saldo das etapas pendentes antes de oferecer a execução. O executor continua responsável pela reserva. A leitura da rodada por número é restrita à equipe piloto. A Mesa devolve o parecer e apenas provedor, estado e instante do recibo histórico, sem entregar a base numérica da comparação ao navegador.

Na revisão com a marca WOLF e a aba Fluxo passaram 80 testes locais e 45 verificações no Edge, incluindo 13 verificações de largura. Trocar o perfil de Integridade para Codex preservou o recibo anterior de Claude Code. O histórico permaneceu com dois recibos após a consulta. Esgotar o saldo de Variação impediu iniciar a rodada seguinte. Uma rodada incompleta arquivada não ganhou um segundo parecer ao ser consultada. A interface lista as rodadas representadas nos últimos 100 recibos da equipe, com prioridade para pendências. Rodadas sem recibo ficam fora dessa lista.

### Componentes locais

- [Estúdio](../../estudio.py) abre o navegador em perfil temporário, com recursos locais e porta dinâmica em 127.0.0.1. Verifica host, origem, chave efêmera e formato da requisição. Uma janela sem contato por três minutos perde a conexão. O histórico continua no disco.
- [Mesa](../../apps/studio/mesa_ui.py) limita o projeto, a equipe, os campos, as etapas e as fontes sintéticas. Recusa arquivos importados, contas protegidas e clientes externos. O projeto é de demonstração e permanece sem proteção por operador.
- [Interface](../../apps/studio/web/app.js) envia a revisão da equipe ou o identificador de pedido emitido pela fila. O relógio do navegador agenda uma consulta de estado. A decisão sobre liberar nova leitura após 429 continua na fila. Uma atualização automática aguarda o fechamento de formulários.
- O [pacote](../../scripts/empacotar_estudio.py) contém os dados sintéticos de entrada e deixa fora o cliente de assinaturas e o histórico do usuário. A interface Tk anterior continua disponível para as funções administrativas. O Estúdio não migra projetos.

## Verificação local da primeira versão

Windows, Python 3.12.10, Edge 159.0.4402.55 e Node 25.9.0. O Node é necessário apenas no ensaio automatizado de navegador. Para reproduzir na raiz, use uma pasta de capturas e um ZIP novos.

```powershell
python -E -s -B -S -m unittest tests.test_estudio tests.test_mesa_ui tests.test_wolf_engine tests.test_dupla_ia tests.test_ia tests.test_painel_ia tests.test_contratos_ia tests.test_assinaturas
python -I -B -S ensaios/validar_estudio.py --capturas capturas-estudio
python -I -B -S scripts/empacotar_estudio.py WOLF-Estudio-04.zip
```

Passaram 78 testes em cópia temporária, incluindo 12 do executor, oito da Mesa e quatro do servidor. O [ensaio do pacote](../../ensaios/validar_estudio.py) verificou as somas dos arquivos e o destino de abertura do lançador Python com a criação da janela substituída por uma verificação. O [roteiro no Edge](../../ensaios/estudio.cjs) abriu o aplicativo empacotado em perfil descartável e passou por 17 verificações de interação e nove verificações de largura. As janelas foram de 1440 × 900, 1280 × 720 e 390 × 844.

- A segunda análise completou dois recibos. Recarregar manteve os dois. Uma revisão nova voltou a aguardar Integridade.
- A missão criada exigiu autorização e aprovação. Reabrir a aba de evidências após recarregar preservou dez resultados.
- A falha persistente bloqueou o avanço antes do prazo. O fim da espera preservou o rascunho aberto. Após fechar o formulário, a leitura voltou a ficar disponível.
- A busca encontrou a missão pelo nome, Ctrl K levou o foco para a busca e Esc devolveu o foco ao botão de detalhes.

A janela estreita foi emulada no Edge de desktop. Não testamos leitor de tela, uso em telefone físico, Chrome ou o duplo clique no Windows Explorer. O ensaio não mede o tempo de operação de uma pessoa. O próximo critério de adoção é observar se um operador identifica o responsável e o saldo e retoma uma missão sem reexecutar etapa confirmada. Não houve chamadas de IA, publicação, nova comparação com Hermes ou implantação.
