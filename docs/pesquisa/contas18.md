# Franquias por agente no Estúdio 18

16/12/2026 · Base `ec2b09e` e alterações desta entrega · [Roadmap 18](../roadmap.md#versão-18) · [Contas e consumo na edição 17](contas17.md)

## Consulta pelo projeto

Na edição 17, trocar de agente apagava a medição visível de franquia. O gestor consultava o livro da organização, mas não sabia quando o titular tinha conferido a assinatura. A edição 18 mantém uma observação por vínculo consultado, limitada às 32 consultas mais recentes de vínculos distintos no projeto. Apenas o titular pode iniciar a verificação no cliente oficial.

1. Como operador titular, em **Empresa → Contas e consumo**, consulte um vínculo ativo de assinatura e clique em **Verificar titular e franquia no cliente**. A ação pede dados da conta e do catálogo sem enviar mensagens ao modelo. A tela informa que o resultado será visível para a gestão e a auditoria do projeto.
2. Como gestor ou auditor, no mesmo projeto, abra **Franquias por agente → Consultar medições locais**. A lista identifica grupo, agente, revisão, provedor, modelo, referência interna e horário. Essa leitura trabalha exclusivamente com os registros locais. Os filtros de consumo acima da lista não alteram a seleção.
3. Consulte **Ver consumo** para conferir reservas, turnos, tokens, custos comprovados e pendências por período. Um traço sinaliza limite ou medição ausente. Para consultar outro projeto, entre nele com a respectiva autorização. O projeto de administração vê o total da organização em **Ver consumo**. A lista de franquias permanece restrita aos vínculos do projeto aberto.

## Interpretação das medições

O [adaptador](../../apps/studio/contas_ui.py) valida a autorização e a revisão antes e após a chamada ao cliente. No [Codex](../../packages/providers/assinaturas.py), as janelas aceitas pela política local exibem o percentual livre. Uso de 90% ou mais em qualquer janela já bloqueava a verificação na edição anterior. O cliente do Claude Code pode comprovar o vínculo sem fornecer percentuais. A lista mostra essa ausência de medição. Uma tentativa interrompida ou uma troca de titular detectada na verificação deixa a observação inconclusiva.

A [interface](../../apps/studio/web/contas.js) mostra o horário da consulta e oculta os percentuais após cinco minutos. Esse intervalo limita a exibição de um dado histórico. Não representa a duração da janela do provedor. Ao reler o painel, uma reserva, envio em curso, tentativa incerta ou atividade posterior para o mesmo provedor no projeto também impede a exibição do percentual. Essa regra conservadora cobre agentes com referências diferentes para uma mesma assinatura. Uso externo ao projeto pode alterar a franquia antes de qualquer nova verificação. Atualize o painel após cada operação.

O [livro de consumo](../../packages/providers/consumo.py) consulta os saldos locais dos vínculos em uma transação, calcula uma vez cada limite aplicável e usa o menor saldo diário, semanal ou mensal. Sem teto geral da organização, o envio fica bloqueado. Limites por missão ou dispositivo podem reduzir o saldo exibido no vínculo. Os percentuais das janelas e os saldos compartilhados entre agentes não devem ser somados. A lista não estima valores em dinheiro, não reserva turnos e não autoriza o [despacho](../../packages/orchestration/despacho.py).

## Persistência e limites

O [protetor local](../../packages/security/protecao_local.py) vincula o arquivo descartável ao perfil Windows, à instalação e ao projeto. A gravação sob a trava do projeto substitui o arquivo de forma atômica. A consulta passa pela auditoria e omite vínculos expirados, revogados ou com alterações no operador ou supervisor. O arquivo contém identificadores técnicos, resumos de validação e medições, sem e-mails, credenciais, respostas ou saldo monetário. O cache fica na raiz protegida ao lado das pastas de projeto e fora da [cópia de custódia](../../packages/security/custodia.py). Uma restauração em nova estação exige nova verificação dos vínculos. A mudança não altera o esquema do livro.

Os itens 18.1 e 18.2 ainda exigem autorização empresarial, validação do titular e plano, confronto com extratos reais e comprovação dos limites entre estações. A observação local é independente da medição do provedor em tempo real. Não foi habilitado acesso pago, Antigravity empresarial ou replicação do SQLite.

## Reprodução e resultados locais

Windows, Python 3.12.10, Node 25.9.0 e Edge com perfil temporário. Contas, permissões e mensagens fictícias, clientes substituídos e nenhuma assinatura real.

```powershell
node --check apps/studio/web/contas.js
python -E -s -B -S -m unittest -v tests.test_contas_ui tests.test_consumo tests.test_contas
python -E -s -B -S -m tests.test_contas_ui
```

Passaram os 23 testes de [interface de contas](../../tests/test_contas_ui.py), [consumo](../../tests/test_consumo.py) e [vínculos](../../tests/test_contas.py). Dois agentes viram o mesmo turno disponível. O envio simulado consumiu o único turno e 13 tokens de uma reserva de 200, deixando 187 disponíveis. Em casos independentes, a troca de titular, a expiração da medição, a revogação, a reativação de um supervisor e a cópia da medição para outro projeto impediram a reutilização do percentual.

O último comando fez 23 verificações no navegador, incluindo larguras de 320 e 1.440 pixels. A medição do operador apareceu para o auditor após nova sessão. Após o envio, a consulta exibiu zero turnos disponíveis e omitiu a franquia anterior. A revogação removeu o vínculo da lista visível. Um clique duplo no envio resultou em uma chamada ao cliente simulado.
