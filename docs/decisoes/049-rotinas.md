# 049 · Rotinas no WOLF Desktop

16/12/2026 · Base `b71f6cc` · Windows x64 · [Roadmap](../roadmap.md) · [Instalação](../instalacao-desktop.md) · [Estudo de produto](../pesquisa/agentes-continuos.md)

## Escopo da entrega

Uma pessoa pode criar uma responsabilidade recorrente sem abrir um projeto empresarial ou configurar uma IA. O monitor tem nome, alvo, prazo, quantidade de execuções e autorização próprios. Na primeira leitura ele estabelece uma referência. Depois avisa sobre mudança, indisponibilidade e recuperação. Um lembrete gera aviso a cada ocorrência. O painel exibe os últimos 50 avisos, as rotinas abertas e até 30 encerradas. Não há notificações fora do aplicativo.

| Uso | Condição observada | Limite |
| --- | --- | --- |
| Estudos, casa ou trabalho independente | Horário de uma tarefa e objetivo pessoal | Atraso relativo em minutos, sem agenda de calendário |
| Pesquisa, inscrições ou acompanhamento de publicação | Mudança de texto público ou presença de termo | Texto estático. O leitor não reproduz fielmente estilos ou páginas que dependem de JavaScript |
| Desenvolvimento de software | Alteração do identificador HEAD local | Sem rede, diff, hooks ou execução de comandos do repositório |
| Equipe | Monitor individual de uma fonte pública | Não herda permissões da área protegida nem distribui avisos a terceiros |

## Decisões de implementação

O [executor](../../packages/orchestration/rotinas.py) usa um processo separado e SQLite no perfil individual. Reaproveita a [proteção local](../../packages/security/protecao_local.py) e os [clientes HTTP](../../packages/providers/modelos_http.py). A [fila do Estúdio](../pesquisa/servico.md) tem permissões restritas ao piloto. Ampliar aquela autorização para dados pessoais ou acesso à internet misturaria escopos. A nova rota só existe no Desktop e exige a origem e a chave temporária da janela.

- O estado de cada rotina e os dados dos recibos são protegidos com DPAPI, vinculados ao perfil, à pasta e ao identificador. Índices, números, horários e sinalizadores permitem a seleção local. A remoção do aplicativo preserva os dados. Revogar termina a autorização e não equivale a apagar o histórico.
- A aquisição de uma trava SQLite limita a execução a um trabalhador local. A saída abrupta libera a trava. Uma reserva sem resultado confirmado fica incerta. O usuário pode revogar ou reconhecer a ocorrência, que é consumida sem repetição e deixa a próxima pausada, se houver. O recibo e o avanço são gravados na mesma transação. O botão de pausa não desfaz uma operação já recebida por uma fonte.
- A frequência mínima é cinco minutos para repetições. Uma rotina atrasada executa uma vez e calcula a próxima a partir do término. Há até 64 rotinas pendentes, 100 execuções por rotina e 20 com IA local. A autorização termina 24 horas após o último horário previsto na criação. O executor trabalha em série. Um modelo lento pode atrasar outras rotinas.
- O [leitor de página](../../packages/browser/navegador049.py) valida a URL e os endereços resolvidos. Faz GET para o IP conferido com TLS e nome do host, sem seguir redirecionamentos. Aceita HTML ou texto em UTF-8 ou ASCII, até 512 KiB, 65.536 caracteres normalizados e prazo de 25 s. O Edge ou Chrome abre uma cópia filtrada em perfil temporário. Não há login, cliques, download de anexos, cookies pessoais ou execução de scripts do site. A assinatura do texto ou o indicador de presença fica no recibo lógico da rotina, sem o corpo da página.
- O [monitor Git](../../packages/browser/revisao049.py) lê HEAD direto ou uma referência local, inclusive em packed-refs, em pasta com diretório .git regular. Recusa origens de rede, links, junções e referências externas. Worktrees com arquivo .git não entram neste escopo.
- Sugestões locais são opcionais. O objetivo informado, o tipo de atividade e a descrição resumida do evento seguem para o servidor local autorizado. A URL, o endereço do repositório, o termo, o identificador Git e o conteúdo da página ficam fora do pedido. O servidor precisa ser confiável e não encaminhar dados para fora. Não há acesso a ferramentas, assinatura ou API paga. Uma troca da configuração interrompe a geração. O modelo recebe até 384 tokens de saída, sujeito ao teto menor da conexão. A medição fica no aviso, separada do chat.
- O resultado da leitura é salvo antes da inferência. Se a geração ficar sem confirmação, a leitura permanece registrada e a rotina exige conferência. A sugestão é apresentada como texto e não executa comandos. O monitor é independente do cadastro e da memória dos agentes de chat.
- O [instalador](../../infrastructure/windows/gerenciar.py) oferece início ao entrar no Windows, desligado por padrão. A ativação vale para a versão instalada. A troca de versão e a remoção pelo gerenciador 049 retiram a entrada reconhecida. O executor pode ser iniciado em primeiro plano no perfil atual com `python -I -B -S estudio.py rotinas executar`. Os comandos `rotinas estado` e `rotinas parar` exibem contagens ou pausam as atividades. O executor termina sem rotinas ativas. A reabertura do Desktop tenta recuperar agendas ainda autorizadas.

## Evidência de 16/12

- Python 3.12.10, 79 testes em 125,342 s. Incluem a Issue #1, [reserva, queda, concorrência, cancelamento, IA e retomada](../../tests/test_rotinas049.py), [leitor](../../tests/test_navegador049.py), [Git](../../tests/test_revisao049.py) e regressões do Estúdio. Nos cortes do novo executor, uma saída de processo antes do commit deixou a ocorrência incerta. Após o commit o recibo foi reaproveitado. A interrupção de inferência foi simulada.
- No Edge, 13 verificações do painel em tamanhos de 360 e 1280 pixels e cinco verificações anteriores de limites de conexão. A tela foi exercitada em perfil temporário com a rota real. Os formulários de Git e página não acessaram a rede nesse ensaio.
- Leitura real da revisão do próprio projeto coincidiu com Git no início da implementação. Em perfis descartáveis, duas chamadas ao trabalhador sobre cada rotina de execução única deixaram um aviso por rotina. O leitor encontrou o termo solicitado em [texto público](https://www.python.org/robots.txt) em 5,547 s e em [HTML](https://www.python.org/about/) em 4,562 s. A leitura de [example.com](https://example.com/) falhou na validação do certificado TLS, código 20 nesta estação. O resultado ficou indisponível. A validação foi mantida.
- O [ensaio com Ollama](../../ensaios/desktop/provar_rotina.py) 0.40.22 usou cópia conferida do Qwen3 4B Instruct, loopback e nuvem desativada. Um lembrete de estudo produziu uma sugestão local em 23,953 s, com 147 tokens de entrada e 35 de saída. Duas inicializações devolveram o mesmo recibo e um aviso. Não foi avaliada a qualidade da recomendação. LM Studio e llama.cpp ainda precisam da mesma prova com os modelos reais.
- O [ciclo do pacote](../../ensaios/desktop/verificar.py) com Python 3.14.11 incorporado verificou instalação 048, atualização, exclusão mútua, reinstalação, ativação e desativação em perfil descartável, chamada de retomada sem janela, reversão e remoção. Não ocorreu login real do Windows, boot, operação de 24 horas ou instalação no perfil do usuário. ZIP local sem assinatura de distribuição. SHA-256 da candidata 049 `953f821d0a78696f44bb64cc830bef7c61c3b734a4409d7cf0d57229e7db6da1`.

## Reprodução

Usar um checkout local e perfil de teste Windows. O ensaio de sugestão real exige a [instalação conferida do Ollama e do modelo](../pesquisa/contas15.md#modelo-local). Ele inicia e encerra um servidor temporário. Para o ensaio manual de leitura pública no Desktop, usar uma ocorrência por URL, IA desativada, termo `user-agent` no texto ou `Python` no HTML. Os sites podem mudar.

```powershell
python -B -S -m unittest tests.test_rotinas049 tests.test_desktop tests.test_estudio tests.test_servico tests.test_continuidade048 tests.test_wolf_engine tests.test_navegador049 tests.test_revisao049
python -I -B -S ensaios/desktop/verificar_limites.py --rotinas
python -I -B -S ensaios/desktop/verificar_limites.py
python -I -B -S ensaios/desktop/provar_rotina.py
python -I -B -S scripts/desktop/empacotar.py WOLF-Desktop-049.zip
python -I -B -S ensaios/desktop/verificar.py WOLF-Desktop-048.zip WOLF-Desktop-049.zip
```

Usar destino novo na montagem. O pacote não inclui modelo, dados de teste ou credenciais. Disponibilidade contínua com a máquina desligada requer outro executor autorizado e não foi demonstrada. A trilha de computação assistida segue no roadmap.
