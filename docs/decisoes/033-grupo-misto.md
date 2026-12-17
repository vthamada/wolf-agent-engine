# Decisão 033 · Grupo com três assinaturas individuais

**Estado — proposta** · 14/12/2026 · [Guia de uso](../guia-estudio.md#reunir-três-provedores-no-grupo-conselho) · [Controle de conversas](032-assinatura-livre.md) · [Levantamento dos fornecedores](../pesquisa/assinaturas-grupos.md)

## Pergunta e decisão

É possível delegar uma tarefa entre três clientes oficiais do mesmo titular, com um único envio humano e limites verificados em cada etapa? A prova com um lote fictício confirmou o percurso Claude Code → Codex → Antigravity. Adotamos o roteamento por perfil e a revisão final restrita no Google. Uma execução bem-sucedida não mede a confiabilidade em outros modelos, contas, versões ou tarefas.

O [controlador](../../packages/agents/livre.py) recebe os identificadores dos perfis e modelos selecionados. Compara o provedor com o cadastro e a versão vigente. Um pedido antigo sem a indicação de provedor só serve para um agente Codex. Os clientes novos exigem indicação e confirmação explícitas. Uma menção escolhe a origem. Na seleção automática começa o primeiro Claude Code ou Codex habilitado com saldo. A ordem da lista acompanha o cadastro.

Cada modelo que pode delegar devolve texto e uma posição numérica. Apenas posições do grupo ativo que ainda não participaram e têm permissão para receber e saldo são aceitas. O remetente precisa poder enviar. O zero encerra. O limite é de oito participantes distintos e pode ser reduzido pelo operador. O próximo agente recebe o pedido e o parecer anterior. Um provedor indisponível durante a rodada interrompe a cadeia. Não há troca automática para outra conta, modelo ou API.

O [catálogo](../../packages/agents/catalogo_grupos.py) migra para o formato 4 ao reservar um turno. A associação entre tentativa e provedor é gravada na mesma transação. As tentativas do formato 3 pertencem ao Codex, único cliente habilitado no 07, mesmo se o perfil for modificado. O agente conserva seu consumo entre modelos, grupos e provedores. A falta de tokens em um resultado válido é apresentada separadamente. Uma tentativa sem confirmação bloqueia o próximo envio e exige conferência. Confirmar o consumo preserva o débito. O histórico local de mensagens livres continua transitório.

## Clientes e limites

- [Claude Code 2.1.332](../../packages/providers/claude.py). A [autenticação](https://code.claude.com/docs/en/cli-reference) deve identificar plano pessoal e acesso direto do Claude. Usamos o cliente original em modo restrito, sem persistência de sessão, ferramentas de usuário ou configuração MCP externa. A saída estruturada usa o formatador do próprio cliente. Até dois passos internos podem ocorrer em uma tentativa WOLF. Os nomes sonnet, haiku e opus são opções do cliente e não uma sondagem da disponibilidade de cada modelo na conta. A [assinatura](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan) pode dar lugar a [créditos adicionais](https://support.claude.com/en/articles/12429409-manage-usage-credits-for-paid-claude-plans). A desativação foi confirmada pelo titular. Políticas e [hooks gerenciados](https://code.claude.com/docs/en/hooks) não foram homologados.
- [Codex 0.177.4](../../packages/providers/assinaturas.py). Mantém login ChatGPT, catálogo oficial, verificação de disponibilidade e execução efêmera da [decisão anterior](032-assinatura-livre.md).
- [Antigravity 1.5.30](../../packages/providers/antigravity.py). A [seção 6 dos termos](https://antigravity.google/terms/) contempla o cliente oficial como subagente. Ele executa uma tarefa delimitada de revisão final. Só recebe o pedido e o parecer imediato. Não inicia conversas nem redireciona. O cliente recuperou o login por seus [mecanismos oficiais](https://antigravity.google/docs/install/) com diretórios de usuário, dados de aplicativos e temporários isolados. O inventário de extensões passou de 21 no perfil habitual para zero no temporário. Nenhum arquivo de credenciais foi copiado. Exigimos login, ausência de extensões e mais de 10% de [franquia Gemini](https://antigravity.google/docs/cli/commands/usage/) nas duas janelas. O titular confirmou conta pessoal sem projeto Cloud. A opção [useG1Credits](https://antigravity.google/docs/cli/credits/) foi desligada na sessão. Configuramos [permissões](https://antigravity.google/docs/settings/) estritas com negativas para comandos, leitura, escrita, URLs e MCP. A inicialização ainda anunciou ferramentas nativas. O leitor de eventos rejeita passos de ferramentas. Não houve tais passos na prova. Isso não equivale à certificação do isolamento do sistema operacional.

Usar somente em instalação individual. Os [termos de integração da Anthropic](https://code.claude.com/docs/en/legal-and-compliance) restringem o uso de planos pessoais em nome de terceiros. O WOLF não oferece login próprio dos provedores nem distribui a conta entre operadores. As restrições locais não auditam a retenção do fornecedor. Não há autorização para uso empresarial compartilhado, documentos internos, tarefas contínuas ou compras de créditos. Referências consultadas em 14/12/2026.

## Prova real separada

Windows, Python 3.12.10, uma pasta temporária, grupo Conselho e apenas um envio ao controlador. Limites de uma tentativa por agente e três no conjunto. A equipe recebeu um problema de estoque fictício que exigia somar uma entrada e deduzir uma saída. A posição de cada destinatário foi escolhida pelo agente anterior segundo o papel configurado. A tarefa não foi repartida manualmente.

| Ordem | Cliente | Modelo da prova | Entrada | Saída | Verificação |
| --- | --- | --- | ---: | ---: | --- |
| Lia | Claude Code | sonnet, identificado como claude-sonnet-5-5 | 1.592 | 147 | Indicou Caio |
| Caio | Codex | gpt-6-luna | 10.018 | 29 | Indicou Nina |
| Nina | Antigravity | gemini-4-hydrogen-low | 10.292 | 388 | Encerrou |
| Total | 3 tentativas | | 21.902 | 564 | 0 pendências |

Os três resultados continham o numeral esperado, 16. A validação automática confirmou a ordem, o encerramento e a presença do numeral. Não avaliou toda a justificativa. O cliente Claude reportou dois passos internos e o Antigravity reportou um. O total de entrada inclui leitura e criação de cache informadas pelo Claude. As unidades dos fornecedores não representam uma tarifa comum. A prova utilizou as assinaturas, sem fornecer chaves de API ou comprar créditos. Não houve conciliação de fatura.

Na reabertura, os três débitos estavam registrados com medição e sem pendência. A busca pelo marcador da pergunta nos arquivos do projeto de teste não encontrou coincidência. O pacote novo não contém esses dados. Para repetir, siga o guia com as assinaturas individuais habilitadas. Uma nova execução consome franquia e pode escolher outra ordem ou encerrar antes.

## Ensaios locais com clientes substituídos

Em cópias temporárias dos fontes com ambiente filtrado, sem solicitar inferência, usamos os seguintes comandos.

```powershell
python -E -s -B -S -m unittest tests.test_misto tests.test_claude tests.test_antigravity tests.test_livre tests.test_conversas_ui tests.test_grupos_ui tests.test_estudio tests.test_mesa_ui tests.test_wolf_engine tests.test_dupla_ia tests.test_ia tests.test_painel_ia tests.test_contratos_ia tests.test_assinaturas
python -I -B -S ensaios/validar_estudio.py
python -I -B -S ensaios/validar_estudio.py --conversas
python -I -B -S ensaios/validar_estudio.py --livre
python -I -B -S ensaios/validar_estudio.py --misto
```

Passaram 141 testes Python em 121,914 segundos, incluindo os [testes de integração](../../tests/test_misto.py), os contratos do [Claude Code](../../tests/test_claude.py) e do [Antigravity](../../tests/test_antigravity.py). No Edge 159.0.4402.55 com Node.js 25.9.0, passaram 92 verificações do fluxo completo, 22 do exemplo simulado, 17 da conversa livre e 14 do grupo misto. Os percursos se sobrepõem. O [validador](../../ensaios/validar_estudio.py) substitui todos os clientes. As capturas são do ensaio de interface, sem a transcrição da prova real.

Uma migração adicional usou o pacote 07 para gerar uma tentativa Codex e o pacote 08 para editar o agente e executar uma tentativa Claude. A reabertura preservou dois débitos para o mesmo perfil e as medições separadas. SHA-256 do aplicativo verificado no navegador e distribuído em 08 · `fbf69fa33f2ae022ea694b81e25b44561b4b13a5c4c102dbadf0a4076be74143`.
