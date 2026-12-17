# Decisão 032 · Conversa livre e delegação por assinatura

**Estado — proposta** · 14/12/2026 · [Como operar](../guia-estudio.md#conversar-pela-assinatura-do-chatgpt) · [Canais simulados](031-conversas.md) · [Controle das provas individuais](027-turnos.md)

## Objetivo e escopo

Permitir uma conversa de texto com o modelo escolhido pelo titular e delegação autônoma depois de um envio. Manter a simulação como padrão, proteger o saldo e impedir que os modelos executem ferramentas do WOLF. O piloto é individual, com o cliente oficial do titular. A operação empresarial compartilhada e o uso de dados de clientes continuam fora da validação.

O [servidor local](../../estudio.py) separa a rota de assinatura da Mesa de demonstração. Ambas exigem a mesma origem, Host, sessão efêmera e conteúdo JSON. Abrir o Estúdio, criar a dupla, usar a simulação e consultar os gastos não acessam o Codex. **Verificar ChatGPT** consulta os modelos e a franquia. O [painel](../../apps/studio/web/livre.js) exige autorização do titular para ativar o envio. A autorização, os modelos e os tetos escolhidos ficam ativos para a conversa aberta, sem habilitar contas no próximo início.

## Provedor e dados

O [transporte](../../packages/providers/assinaturas.py) usa a [autenticação oficial](https://learn.chatgpt.com/docs/auth), as operações de conta, limites e catálogo do [app-server](https://learn.chatgpt.com/docs/app-server) e a [execução não interativa](https://learn.chatgpt.com/docs/non-interactive-mode) do Codex. Versão local 0.177.4. Consulta documental em 14/12/2026.

Antes de cada reserva, a lista de modelos precisa conter o escolhido e a conta deve atender ao controle individual da decisão 027. Exigimos login ChatGPT, plano individual previsto, ausência de créditos adicionais ou ilimitados na consulta e uso abaixo de 90% em cada janela informada. Essa margem local e o teto por tentativa não garantem a ausência de cobrança. A consulta pode envelhecer entre processos. A conta pode ser trocada fora do WOLF. Não há leitura de fatura, compra de créditos nem alternativa por chave de API.

O cliente recebe o pedido por entrada padrão em diretório temporário. O WOLF filtra variáveis de ambiente, fixa o provedor OpenAI e login ChatGPT e solicita execução efêmera, leitura apenas, sem aprovação, pesquisa, shell, aplicativos, memória ou delegação nativa. O leitor de eventos recusa ferramentas, erros de turno e respostas fora do contrato. A verificação da saída não substitui um isolamento de sistema operacional. Não auditamos a retenção do cliente oficial ou do provedor.

O [coordenador](../../packages/agents/livre.py) trata a resposta como dados. O modelo devolve texto e um número entre zero e oito. Zero encerra a rodada. Outro número tem de identificar uma das posições autorizadas do grupo. Um nome ou instrução no texto não dispara ações. O destinatário recebe o pedido original e o parecer imediato. Cada agente tem acesso às próprias quatro trocas mais recentes naquele canal, com até 4.000 caracteres de cada resposta histórica. A UI exibe até 20 envios. O WOLF não grava a transcrição. Os perfis e os metadados de consumo ficam no disco local sem criptografia.

Claude Code e Antigravity continuam em simulação. Falta comprovar o isolamento das ferramentas e a exclusão de excedentes nesses clientes. Os [mecanismos e condições dos dois fornecedores](../pesquisa/assinaturas-grupos.md) são diferentes. O WOLF não troca silenciosamente o provedor desses agentes.

## Reserva, concorrência e recuperação

1. Em conversa individual, somente o perfil escolhido pode responder. Em grupo uma menção explícita fixa o primeiro destinatário. Sem menção começa o primeiro habilitado com saldo, na ordem do grupo. A permissão de leitura do lote sintético não autoriza acesso a arquivos. A mensagem vem do operador.
2. O titular define tetos acumulados por agente e para todas as conversas na cópia do projeto. Esses tetos são separados das simulações e das sondas da decisão 027. O limite por envio é de um a oito. Nenhum agente pode participar duas vezes no mesmo envio. Uma delegação exige envio na origem, recebimento no destino, saldo e perfil Codex habilitado. Não há tarefa em segundo plano depois da rodada.
3. A trava da execução individual impede duas rodadas simultâneas no projeto. O [catálogo SQLite](../../packages/agents/catalogo_grupos.py) confere versão, saldo e pendências sob trava antes de cada turno. Na primeira reserva, migra os formatos 0 ou 2 para 3 dentro da transação. Registra canal, alvo, perfil, modelo, tempo, limites e tentativa antes da chamada. Uma solicitação com versão antiga não renova a reserva.
4. O recibo confirmado contém as contagens de tokens reportadas. Cada tentativa já conta para o teto mesmo que o cliente seja interrompido. **Parar** sinaliza o processo em curso e impede outra delegação. A verificação de franquia pode levar até 40 segundos e a inferência até 120 segundos por turno. Se a janela desaparecer, a falta de sinais de presença também impede reservas seguintes após 25 segundos.
5. Uma resposta incerta bloqueia outras conversas reais nessa cópia até conferência manual. A baixa mantém o débito e os tokens desconhecidos. Não há reenvio automático. Depois de uma atualização, os recibos permitem conferir o consumo e o conteúdo da conversa não é recuperável. Cópias paralelas, outras aplicações e outros dispositivos não compartilham esses contadores.

## Evidência e reprodução

Windows, Python 3.12.10, Edge 159.0.4402.55 e Node.js 25.9.0. Aplicativo testado com SHA-256 `83b11f80403c27446c39d43752de741b5cfdf8dc8b1a0208342d7cf6a2ec2d51`.

**Prova externa separada.** No cliente oficial, a consulta identificou nove modelos disponíveis. Em diretório temporário, com catálogo novo e um problema aritmético fictício, o controlador real confirmou dois turnos na ordem esperada. Lia usou `gpt-6-luna`, escolheu encaminhar a tarefa e Caio usou `gpt-6.2-sol`. Ambos retornaram o numeral esperado. Foram 21.976 tokens de entrada e 184 de saída no conjunto e nenhuma reserva pendente. A busca pelo marcador do pedido nos arquivos temporários do projeto não o encontrou. Foram enviados apenas contexto e dados sintéticos. Não houve conciliação do extrato. O contador do teste descartável não acompanha o pacote. A prova foi feita pelo controlador, sem o navegador.

**Ensaios locais separados.** Em cópia descartável dos fontes, com ambiente filtrado, clientes substituídos e sem contas pessoais, execute os comandos abaixo.

```powershell
python -E -s -B -S -m unittest tests.test_livre tests.test_conversas_ui tests.test_grupos_ui tests.test_estudio tests.test_mesa_ui tests.test_wolf_engine tests.test_dupla_ia tests.test_ia tests.test_painel_ia tests.test_contratos_ia tests.test_assinaturas
python -I -B -S ensaios/validar_estudio.py
python -I -B -S ensaios/validar_estudio.py --conversas
python -I -B -S ensaios/validar_estudio.py --livre
```

O [ensaio de navegador](../../ensaios/validar_estudio.py) substitui o cliente pelo próprio validador e proíbe localizar o executável. Passaram 92 verificações no percurso completo, 22 no da equipe simulada e 16 no de conversa livre. Há cobertura comum. O último incluiu troca de modelo, consentimento, mensagens escapadas, cancelamento com reserva pendente e conferência sem reembolso. As capturas de navegador usam dados de teste.

No pacote 06 criamos a equipe sintética e um recibo individual. No 07 abrimos esse mesmo catálogo, fizemos um envio com transporte substituído e reabrimos. O recibo anterior, o débito simulado e a nova tentativa de assinatura continuaram presentes separadamente. Não houve nova execução de contêineres ou do Hermes.

Passaram 120 testes Python em 200,506 segundos, incluindo os 12 do executor mínimo, os [testes de conversa](../../tests/test_livre.py), a [fronteira HTTP](../../tests/test_estudio.py) e o [contrato do cliente](../../tests/test_assinaturas.py). Entre os cenários cobertos estão a mudança de perfil durante a consulta de franquia, perda de acesso entre turnos, ciclos, autorização revogada, isolamento por canal, contexto efêmero, interrupção e reabertura de uma tentativa incerta.
