# Agentes em operação contínua e computadores de trabalho

Proposta de produto de 16/12/2026 · Base WOLF `ab4547c` · [Posicionamento](../posicionamento.md) · [Roadmap](../roadmap.md)

**A equipe atribui uma responsabilidade ao agente uma vez. Ele acompanha mudanças, trabalha em um ambiente próprio e chama uma pessoa quando há uma decisão a tomar.** A experiência começa com uma rotina que o operador já precisa conferir todos os dias. A conversa serve para combinar a tarefa, acompanhar e intervir.

## O que as referências ensinam

Leitura da documentação pública em 16/12/2026. As páginas descrevem os produtos naquela data, sem versão fixa do software. Não executei os produtos nesta comparação. A presença de um recurso no aplicativo não implica oferta de API nem permissão para automatizar a assinatura pelo WOLF.

| Referência | Comportamento documentado | Escolha proposta para o WOLF |
| --- | --- | --- |
| [Dots, OpenAI](https://openai.com/index/introducing-dots/) e [guia de uso](https://help.openai.com/en/articles/20001530-getting-started-with-your-dot) | O agente acompanha objetivos entre conversas, com computador na nuvem, navegador e aplicações conectadas. | Mostrar ao operador o objetivo em vigor, a última verificação e o próximo compromisso. |
| [Claude Duet](https://claude.com/resources/articles/claude-duet-waitlist-lifted) e [guia de uso](https://support.claude.com/en/articles/17631495-get-started-with-claude-duet) | Consulta ferramentas proativamente, prepara um resumo e usa navegador próprio quando falta um conector. A pessoa pode assumir o navegador. | Entregar à equipe um resumo das mudanças relevantes e oferecer intervenção na mesma sessão. |
| [Grok Bot](https://docs.grok.com/grok-bot/how-grok-bot-works) | Vários bots podem ter telas distintas na mesma máquina. Arquivos e logins podem ficar disponíveis entre tarefas e bots. | Permitir colaboração por entregas explícitas. Telas separadas não bastam para separar contas empresariais. |
| [Muse, Meta](https://ai.meta.com/muse/) | Uma máquina Linux virtual persistente permite que agente e pessoa usem o mesmo navegador e que a pessoa intervenha. | Manter o ambiente de trabalho separado do dispositivo pessoal, com retomada e descarte controlados. |
| [Skydive, OpenAI](https://help.openai.com/en/articles/20001745-using-skydive-on-your-mac) | A pessoa fala ou digita e acompanha ações em aplicativos do próprio Mac em tempo real. Pode interromper a tarefa. | Oferecer assistência local visível e temporária. Encerrar o controle quando a sessão assistida terminar. |

## Dois modos de uso e uma mesma missão

**Autônomo.** Para continuar com o notebook desligado, o executor precisa estar em uma máquina ligada, por exemplo um servidor da empresa ou uma VM hospedada. O agente recebe um ambiente por organização, projeto e identidade autorizada. O modelo pode rodar em outro lugar. Um modelo disponível somente no notebook desligado torna a etapa indisponível. O sistema deve aguardar ou usar uma alternativa previamente autorizada, sem enviar dados automaticamente à nuvem.

**Assistido.** Na estação do operador, o agente apresenta a ação planejada e opera apenas a janela autorizada enquanto a pessoa acompanha. A pessoa pode assumir o controle ou encerrar de imediato. A perda da sessão suspende a atuação. O modo assistido nunca concede acesso permanente ao computador pessoal.

O navegador é uma ferramenta em ambos os modos. Um computador próprio acrescenta arquivos de trabalho, aplicativos e processos persistentes. Disponibilidade contínua significa que o executor pode reagir a eventos ou horários. Entre ocorrências, ele pode dormir sem consultar um modelo.

## O que já existe no WOLF

O [serviço local](../../packages/orchestration/servico.py) e a [fila](../../packages/enterprise/operacao.py) já têm autorização com validade, recorrência, eventos, prioridade, limites, pausa e recuperação. O [escopo da fila automática](servico.md) é restrito a rotinas locais e avaliação autorizada. O [início automático](../continuidade-048.md) depende da abertura do Estúdio e de configuração vigente. Abrir a interface no navegador ainda não permite ao agente operar sites. A execução autônoma com contas reais, uma VM por ambiente, o controle de aplicativos e a disponibilidade após reinício do sistema continuam por demonstrar.

Regressão local com dados sintéticos, Windows e Python 3.12.10, sem acesso a contas empresariais. Comando `python -B -S -m unittest tests.test_servico tests.test_continuidade048`. Os 13 testes passaram em 73,8 s. Nos [três cortes em processos](../../tests/test_continuidade048.py), a reserva anterior ao envio foi liberada, o envio incerto permaneceu com uma tentativa e a confirmação preservou o recibo original. Os testes também rejeitaram o evento repetido. Esses resultados não medem disponibilidade durante 24 horas, execução em navegador ou reinício do Windows.

## Primeira entrega recomendada

Demonstrar uma única responsabilidade de leitura de ponta a ponta. Exemplo para a Nova Estrela, sujeito a autorização específica de recorrência, sem reutilizar a autorização da amostra anterior.

1. O responsável escolhe contas, fontes, prazo, frequência, teto de consultas, custo, horário de silêncio e destinatários internos. A tela oferece **Executar uma vez** e **Ativar rotina** separadamente, com o segundo controle desligado.
2. Um evento válido ou horário devido cria uma ocorrência única. O executor compara com o último resultado confirmado. Um novo horário pode exigir leitura nova do mesmo item. Uma retomada da mesma ocorrência reaproveita a confirmação.
3. O agente consulta apenas os saldos permitidos. Usa o conector autorizado quando disponível. Em um portal sem conector, o navegador precisa de permissão própria. Falha de acesso, bloqueio ou limite de consultas nunca justifica trocar de canal para contornar a restrição.
4. O resumo interno mostra cobertura, mudanças desde a última conferência e itens inconclusivos. Distingue saldo zero, dado ausente e consulta com falha. Se não houver mudança, registra a execução sem repetir avisos. Se a fonte ficar indisponível, avisa que a cobertura ficou incompleta.
5. O operador pode abrir a evidência, assumir a sessão, pausar ou revogar a rotina. Nenhuma correção de estoque, publicação ou mensagem externa faz parte da prova.

## Ordem de construção e critérios para avançar

| Etapa proposta | Prova necessária |
| --- | --- |
| 1. Responsabilidade contínua | Executar uma rotina autorizada fora da interface durante pelo menos 24 horas. Desligar a estação do usuário, reiniciar o executor separado e demonstrar retomada sem perder ocorrências ou duplicar entregas. Medir atraso, recuperação, alertas e custo ocioso. |
| 2. Navegador isolado | Permitir só destinos e operações definidos. Demonstrar que duas organizações não compartilham logins, arquivos ou resultados. Parar para login humano e retomar após devolução explícita. |
| 3. Computador próprio | Criar, suspender, restaurar e revogar um ambiente com disco protegido e limites de CPU, memória, tempo e custo. Restaurar em outra máquina sem iniciar envios nem recuperar permissões revogadas. |
| 4. Controle assistido ao vivo | Testar primeiro em aplicativo de ensaio no Windows. Exibir janela e agente ativos, medir tempo até a parada e garantir que uma pausa, troca de janela ou perda de sessão impeça o próximo comando. |
| 5. Coordenação proativa | Entregar a exceção a outro agente autorizado, limitar o número de delegações e devolver uma única decisão ao operador. Medir decisões úteis, alertas repetidos, omissões e minutos humanos poupados. |

### Controles comuns

- A política do executor limita cada ação antes de executá-la. Instruções em páginas, arquivos e resultados são dados. A permissão para ler não autoriza envio, alteração ou compra. Ver também as [aprovações do Claude Duet](https://claude.com/resources/articles/claude-duet-safety-privacy-and-security).
- Só um participante controla a sessão por vez. Quando a pessoa assume, cancelar comandos pendentes e observar novamente a tela antes de continuar. Autenticação fica com a pessoa, sem gravar códigos, senhas ou imagens do login.
- Registrar ocorrência, etapa, tentativa, ferramenta, horário e desfecho. Evitar capturas de tela permanentes por padrão. Se um envio pode ter ocorrido, suspender a repetição até conciliar o efeito. Um clique não é recibo.
- Orçar separadamente máquina, armazenamento, modelos e chamadas externas. Indicar consumo desconhecido. Nenhuma migração silenciosa de assinatura para API paga.
- Separar autonomia operacional de [autonomia do Evolution](../roadmap.md#níveis-de-autonomia). Executar uma rotina não autoriza o agente a alterar a própria política, ampliar acessos ou promover código.

Esta trilha é uma proposta vinculada a 17.3, 18.2, 19.3, 20.4 e 22.3. Preserva a contagem e os critérios atuais. Não instala serviços, não provisiona infraestrutura e não autoriza uso recorrente das contas.
