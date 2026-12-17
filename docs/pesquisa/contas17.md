# Contas e consumo no WOLF Estúdio

14/12/2026 · Base local `d6ea8c4` · [Roadmap](../roadmap.md) · [Interface](../../apps/studio/web/contas.js) · [Adaptador](../../apps/studio/contas_ui.py) · [Sessão empresarial](../../apps/studio/empresa_ui.py) · [Testes](../../tests/test_contas_ui.py)

Em **Empresa**, entre no projeto protegido e abra **Contas e consumo**. O painel só consulta um cliente de IA após uma ação explícita. A abertura da tela, a leitura do vínculo e a consulta de recibos são locais. O [despacho empresarial](despacho16.md) e as conversas individuais têm controles distintos.

## Percurso por papel

1. **Gestor**. Entre no projeto `administracao` e defina o limite global da organização. Escolha dia, semana ou mês, informe o número de turnos e confira o escopo antes de salvar. Sem limite global o envio por assinatura fica bloqueado. Para restringir um projeto, entre nele como gestor e use os filtros opcionais de grupo, agente, missão e dispositivo. Cada novo limite substitui o do mesmo período e recorte. Zero turnos bloqueia envios. Deixar em branco um teto opcional remove esse teto.
2. **Operador**. Informe os identificadores de grupo e agente, consulte o vínculo e, quando necessário, proponha uma assinatura. Use uma referência interna estável no formato `ref-` seguido de 16 dígitos hexadecimais. Não insira senha, e-mail ou chave de API nesse campo. Buscar modelos consulta o catálogo do cliente. Propor o vínculo verifica a identidade e a modalidade pelo cliente do titular. A referência, o modelo e a revisão ficam vinculados ao par dentro do projeto.
3. **Supervisor**. Entre com outra identidade, consulte o mesmo par e confira o comprovante de titularidade e as condições de uso. Informe o SHA-256 do documento, confirme a consulta e aprove ou revogue. A aprovação exige que a sonda encontre a mesma conta. A revogação bloqueia novos envios e a leitura da resposta.
4. **Operador titular**. Com o vínculo ativo, informe missão e chave de etapa. Para um turno novo, expanda **Enviar uma mensagem pública**. Informe dispositivo, reserva de tokens, complexidade, qualidade mínima e somente texto público. Confira créditos extras desativados e confirme o envio. O envio pode consumir a assinatura. O texto da resposta fica oculto por padrão. Marque **Exibir a resposta** somente em tela privada.
5. **Auditor**. Consulte os totais e localize o recibo por grupo, agente, missão e chave. O auditor vê a medição e a referência do vínculo sem abrir a resposta. Só concilie um valor comprovado. Informe o SHA-256 da referência única do lançamento e o valor em milionésimos de dólar. US$ 1 corresponde a 1.000.000. Sem medição de tokens, deixe o campo opcional vazio. Sem custo comprovado, mantenha a pendência.

## Verificar disponibilidade

Com o vínculo ativo, o operador pode selecionar **Verificar titular e franquia no cliente**. A consulta confirma o titular, o modelo e a modalidade sem enviar mensagens ao modelo. Para Codex, mostra os percentuais livres nas janelas que o cliente informar, após a conferência de assinatura, créditos e limite. Se qualquer janela já consumiu 90% ou mais, a política conservadora do WOLF recusa a operação. Para Claude Code, a identidade pode ser confirmada sem que as janelas de uso estejam disponíveis. O WOLF não converte percentuais em dólares ou tokens. A tela descarta o resultado ao trocar o vínculo. A consulta não fornece extrato nem autoriza excedentes.

## Retomada e leitura de custos

Guarde os identificadores técnicos da etapa. Se a operação for interrompida, consulte a mesma chave antes de tomar qualquer outra ação. O controlador reserva o turno antes da transmissão e impede reenvio de uma tentativa enviada, confirmada ou incerta com a mesma chave. Uma reserva ainda válida pode ser retomada pelo titular com os mesmos parâmetros e nova confirmação. A resposta é protegida no perfil Windows e pode ser aberta por até 24 horas com vínculo e sessão válidos. A conciliação de custo não recupera uma resposta perdida. Consulte o [contrato do recibo](despacho16.md).

O painel usa o [livro de consumo](../../packages/providers/consumo.py) da organização. Mostra os períodos em UTC, o menor saldo aplicável e as contagens de reservas, tentativas pendentes, tokens medidos e ausência de extrato. Um traço indica medição ou limite ausente. O saldo do WOLF não comprova a franquia restante do provedor. Para assinaturas, use os limites de turnos e tokens. A reserva não força o cliente a produzir uma resposta menor. O teto em dinheiro restringe rotas de preço conhecido. Não há troca automática para API paga.

A interface aceita Codex e Claude Code em modalidade assinatura. Os demais meios de acesso continuam fora do despacho protegido. A identificação fornecida pelo cliente não comprova autorização comercial nem o estado da cobrança extra. A classificação de texto público depende do operador. Instalações com livros independentes não compartilham limites.

## Evidência local

Windows, Python 3.12.10, Node 25.9.0, Edge 159.0.4402.55. Projetos temporários, senhas aleatórias e clientes de assinatura simulados. Nenhuma credencial real, consulta externa de conta ou inferência de provedor.

```powershell
node --check apps/studio/web/contas.js
python -E -s -B -S -m unittest -v tests.test_contas_ui
python -E -s -B -S -m tests.test_contas_ui
```

Passaram a verificação de sintaxe e cinco testes de integração. As provas cobriram parâmetros injetados, recusa antes da sonda, permissões, limite comum e por agente, custo desconhecido e zero comprovado, recibo oculto, troca de conteúdo com a mesma chave, revogação e conciliação sem reenvio.

O último comando reutiliza a abertura do navegador do [ensaio do Estúdio](../../ensaios/estudio.cjs). Passaram 19 verificações no Edge com o servidor local e sessões de operador, supervisor e auditor. Houve uma chamada simulada após clique duplo. A leitura posterior não gerou outra chamada. A resposta com marcação HTML apareceu como texto e foi removida ao trocar de agente. A prova conferiu largura de 320 e 1.440 pixels, estados por papel, aprovação, conciliação e revogação. O roteiro de navegador requer Node e Edge ou Chrome. É separado da suíte de cinco testes.

A quinta verificação e o teste de janelas em [assinaturas](../../tests/test_assinaturas.py) foram acrescentados em 15/12/2026. Para os itens 18.1, 18.2 e 20.3, a prova demonstra a integração local dos controles à interface. A homologação empresarial ainda requer plano e titular autorizados, extratos reais, validação entre estações com livro comum. O escopo de 20.3 está detalhado na [decisão 042](../decisoes/042-estudio-17.md). O percurso automatizado não conta como observação de operadores para 19.3.
