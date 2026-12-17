# Decisão 047 · Grupos mistos, retomada e liberação gradual

Proposta de 16/12/2026 sobre `0f8ee6a`. O [roadmap](../roadmap.md) continua em homologação. A decisão 001 e os seis critérios da Issue #1 permanecem inalterados.

## O que foi verificado

Em Windows x64 com Python 3.12.10, dois grupos individuais usaram os mesmos quatro modelos reais com instruções públicas distintas sobre uso e diagnóstico do WOLF. O coordenador dividiu o trabalho entre os especialistas e preparou a revisão em paralelo. Solicitou uma correção ao especialista local e consolidou a resposta. As assinaturas pertencem ao operador da estação, que confirmou as condições de uso extra e a conta Google pessoal. Não houve envio de dados comerciais nem uso dos conectores de API paga.

| Cliente e modelo informado | Função | Tentativas na segunda tarefa | Tokens de entrada / saída informados |
| --- | --- | ---: | ---: |
| Codex 0.178.0 · gpt-6.2-sol | Plano, preparação, revisão e conclusão | 4 | 50.529 / 904 |
| Ollama 0.40.22 · qwen3:4b-instruct | Parecer local e correção | 2 | 1.064 / 196 |
| Claude Code 2.1.332 · sonnet | Custos | 1 | 1.706 / 282 |
| Antigravity 1.5.32 · gemini-4-neon-medium | Recuperação | 1 | 831 / 735 |

**Primeira tarefa.** O parecer do Ollama atingiu o limite de 180 s. O servidor indicou erro 500. Quatro respostas das assinaturas já estavam confirmadas. Após a conferência da falha, uma nova reserva local permitiu concluir o parecer. O processo terminou antes da revisão, com cinco confirmações. Na retomada, o especialista local tentou encaminhar a própria correção. O WOLF bloqueou o encaminhamento. Após o ajuste, a retomada aproveitou a correção gravada e enviou apenas a consolidação pendente. Foram nove tentativas, oito respostas confirmadas e uma tentativa local sem medição. Os quatro recibos originais permaneceram íntegros. A primeira tarefa atravessou mudanças no código, antes da exigência de vínculo de conta.

**Segunda tarefa.** Os três vínculos de assinatura estavam ativos desde a criação. Os três pareceres e a preparação tiveram um intervalo comum de execução. Os pareceres duraram 81,83 s no Ollama, 13,84 s no Claude Code e 35,94 s no Antigravity. O teste encerrou o processo com código 77 depois de cinco confirmações. Um novo processo verificou os resumos SHA-256 dos resultados cifrados, os números dos recibos, as medições e os tempos antes de prosseguir. Só executou revisão, correção local e consolidação. A correção levou 56,25 s. As oito tentativas tinham medição, sem duplicatas nem pendências. A reabertura de cada tarefa concluída fez zero novos envios.

Os intervalos foram medidos no cliente. A verificação de presença dos termos solicitados nas duas conclusões passou. Isso não mede qualidade ou acerto operacional. Os recibos permitem auditar os envios do WOLF. A cobrança e o saldo remanescente dependem do extrato de cada provedor. Um parecer local pode seguir para o coordenador remoto.

## Regras implementadas

- O [Desktop](../instalacao-desktop.md) confere a identidade da sessão de assinatura por agente no início e no auxiliar de execução. A referência é opaca. Uma mudança de vínculo impede o reaproveitamento automático da memória desse agente entre contas. Confira as instruções para [agentes existentes](../modelos-http.md).
- Cada esquema HTTP limita os destinos à etapa atual. Na recuperação, uma correção local solicitada na revisão retorna ao coordenador. A sugestão de encaminhamento extra é sinalizada e o recibo original permanece cifrado. O tempo de geração local passou a 420 s.
- A [reposição de parecer local](../../packages/agents/livre.py) exige auxiliar encerrado, conferência da falha, mesma configuração e autorização adicional. Cada especialista tem direito a uma reposição por rodada. A reserva mantém a tentativa anterior e exige uma segunda ação para retomar. O limite acumulado de 1.000 continua em vigor. Não há reposição automática de chamadas incertas.
- O [livro empresarial](../../packages/providers/consumo.py) informa excedentes medidos frente às reservas de tokens e aos valores estimados de APIs. A [liberação gradual](../rollout-047.md) exige atividade confirmada de cada operador selecionado, janela de observação e identificação da instalação. Um grupo do Desktop individual não satisfaz o aceite empresarial.
- O [diagnóstico de continuidade](../continuidade-047.md) diferencia uma nova execução do WOLF de um novo boot do Windows. Na mesma inicialização, os nove recibos da primeira tarefa foram preservados, com oito confirmações e zero novas tentativas. A [recuperação conjunta](../recuperacao-047.md) inclui o livro de consumo e mantém despachos suspensos no destino.

## Reprodução e pacote

Use somente um perfil individual autorizado, franquias conferidas e Ollama com o modelo instalado em loopback. O [ensaio real](../../ensaios/homologar_misto.py) exige uma pasta nova, consome franquia e marca cada par de etapa e provedor antes de chamar o cliente. O pedido define a equipe e exige correção. O comportamento dos modelos pode variar. Em caso de interrupção, preserve o perfil e confira os recibos antes de qualquer decisão. O [procedimento de recuperação](../../ensaios/recuperar_misto.py) é específico para a sequência da primeira prova com o segundo recibo perdido.

```powershell
python -I -B -S ensaios/homologar_misto.py .private/guia-misto-047 --guia --confirmo-assinaturas --modelos gpt-6.2-sol qwen3:4b-instruct sonnet gemini-4-neon-medium
```

Regressões isoladas executadas em lotes, com sobreposição entre as suítes. Os guias acima incluem os comandos de continuidade, custódia e implantação. Uma alteração concorrente da impressão de instalação bloqueou o avanço no primeiro lote de implantação. Com o código estável os nove testes de implantação passaram.

```powershell
python -B -S -m unittest tests.test_desktop tests.test_antigravity tests.test_misto tests.test_livre tests.test_memoria_livre tests.test_coordenacao tests.test_grupos_ui tests.test_wolf_engine
python -B -S -m unittest tests.test_desktop tests.test_consumo tests.test_contas_ui
python -B -S -m unittest tests.test_desktop.Desktop.test_reposicao_local_unica_sem_despacho
python -I -B -S scripts/desktop/empacotar.py WOLF-Desktop-047.zip
python -I -B -S ensaios/desktop/verificar.py WOLF-Desktop.zip WOLF-Desktop-047.zip
```

O ZIP 047 tem SHA-256 `1830cd44ee1806cc1de06a2c7957f750657adc03e2302e642bc071e84bef3ae8`. A integridade, instalação, recusa com base ocupada, atualização, reinstalação, reversão e remoção passaram em perfil temporário. O Python 3.14.11 incorporado abriu uma cópia protegida da segunda tarefa e recuperou as oito respostas com oito tentativas e zero pendências, com novos envios bloqueados. O pacote não inclui os históricos, os clientes de IA ou os modelos. A distribuição permanece sem assinatura de código.

## Condições de saída para produção

| Itens | Evidência pendente |
| --- | --- |
| 17.3, 20.4 | Reiniciar a estação em janela autorizada e comparar os marcos. Restaurar em outra estação autorizada e conferir a organização completa. |
| 18.1, 18.2, 18.4 | Validar modalidades e franquias por titular, medir limites e custos entre dispositivos e homologar separadamente APIs pagas e Hermes com avaliação de qualidade, tempo, licenças e custo. |
| 19.3, 21.4, E21 | Registrar percurso de operadores reais, tempo, erros, conferência manual, decisão do responsável e referência humana suficiente para avaliar a evolução. |
| 22.3, 22.4 | Acordar responsáveis e metas, exercitar incidentes e recuperação, assinar a distribuição e acompanhar a liberação gradual com suporte e aceite. |
