# Decisão 035 · Coordenação paralela entre assinaturas

**Estado — proposta** · 14/12/2026 · [Guia](../guia-estudio.md#coordenar-tarefas-em-paralelo) · [Grupo sequencial](034-antigravity.md) · [Executor](001-executor.md)

## Escolha

Manter o envio sequencial como padrão e oferecer coordenação paralela por pedido explícito em Conversas. A primeira versão do grupo impedia o retorno ao coordenador e só mantinha uma tentativa aberta. A nova opção permite que o mesmo agente distribua, confira e consolide. O [controlador de conversas](../../packages/agents/livre.py) mantém a trava por projeto. Apenas as chamadas a especialistas na mesma etapa usam threads simultâneas. Não há novo serviço, dependência externa ou agendamento.

A [interface](../../apps/studio/web/livre.js) exige consentimento e permite preencher os limites para uma rodada. São de três a oito perfis ativos do grupo, todos com Enviar e Receber. O coordenador precisa de três turnos disponíveis e os outros de dois cada. Para N perfis, o teto mínimo por envio é N + 3. O débito efetivo é N + 2 se a revisão aprovar e N + 3 se pedir a correção. Um turno do WOLF é uma tentativa no cliente, que pode ter mais de um passo interno. O teto de tentativas não determina o custo financeiro.

## Como funciona

1. A [coordenação](../../packages/agents/coordenacao.py) verifica versão do catálogo, grupo, consentimento, permissões, saldo e disponibilidade de cada modelo. O coordenador emite uma tarefa delimitada por posição para cada especialista autorizado. Posições ausentes, repetidas ou externas impedem o despacho.
2. O controlador revalida os clientes, reserva todos os especialistas em uma transação e dispara as chamadas. Cada um recebe o pedido comum, a própria tarefa, seu papel e até quatro trocas próprias do canal. O controlador confirma cada resposta assim que chega. A apresentação preserva a ordem do grupo.
3. O coordenador recebe o conjunto de tarefas e pareceres. Pode aprovar ou selecionar um único autor para corrigir. Só esse autor recebe novamente o pedido, a tarefa, seu parecer e a solicitação. Por escolha de controle de consumo, a rodada aceita uma correção. Um especialista não cria novas delegações.
4. O coordenador produz a resposta final com os pareceres, a revisão e a eventual correção. Uma resposta faltante interrompe a rodada. A tela identifica os passos concluídos. O conteúdo continua transitório. Cada agente conserva em memória uma troca por rodada completa, com o parecer corrigido ou a conclusão quando aplicável.

Os [adaptadores](../../packages/providers/assinaturas.py) usam os mesmos clientes oficiais e controles das decisões [033](033-grupo-misto.md) e [034](034-antigravity.md). O [Antigravity](../../packages/providers/antigravity.py) recebe a fase dentro da tarefa do agente temporário. A validação das escolhas é independente da instrução do modelo. Permanecem os limites descritos naquelas provas, inclusive ferramentas anunciadas pelo cliente, verificação parcial da cobrança e uso pessoal com dados sintéticos. A execução não homologa compartilhamento de assinatura ou tratamento de dados empresariais.

## Persistência e interrupção

No primeiro uso paralelo, o [catálogo](../../packages/agents/catalogo_grupos.py) passa ao formato 5 na transação da primeira reserva. O índice único de pendência passa a ser por agente. A tabela `etapas_livres` relaciona a tentativa, o número da primeira reserva da rodada e a etapa. O histórico anterior continua legível. Guarde a pasta original antes de atualizar.

Um único controlador grava no SQLite. O encerramento exige que o recibo específico permaneça pendente. A reserva inteira precede o envio do lote. Se o processo cair nessa janela, as reservas podem incluir chamadas ainda não iniciadas. A reabertura bloqueia novos envios até conferir cada tentativa sem confirmação. A conferência mantém o débito sem inventar medição. Não há reexecução automática nem retomada do conteúdo da conversa. A parada sinaliza os clientes em execução e impede novas etapas. Uma consulta de disponibilidade já iniciada pode levar até o prazo do cliente para terminar.

## Prova real separada

Windows, Python 3.12.10, pasta descartável e clientes oficiais do mesmo titular. A disponibilidade dos três modelos foi verificada. O cenário sintético pediu uma revisão com uma errata deliberada para exercitar a correção. O operador enviou um pedido ao controlador com Nina como coordenadora. Não houve intervenção entre etapas.

| Etapa | Cliente | Entrada | Saída | Duração da chamada |
| --- | --- | ---: | ---: | ---: |
| Planejamento | Antigravity 1.5.30 · gemini-4-hydrogen-low | 940 | 434 | 8,70 s |
| Parecer de Lia | Claude Code 2.1.332 · sonnet | 1.831 | 384 | 10,62 s |
| Parecer de Caio | Codex 0.177.4 · gpt-6-luna | 10.099 | 48 | 8,02 s |
| Revisão | Antigravity | 1.305 | 196 | 6,34 s |
| Correção de Lia | Claude Code | 2.211 | 497 | 10,86 s |
| Consolidação | Antigravity | 1.596 | 309 | 7,14 s |
| Total | 6 tentativas confirmadas | 17.982 | 1.868 | |

A interseção dos intervalos das chamadas de Claude Code e Codex foi de **6,297 segundos**. Medimos o menor término menos o maior início com relógio monotônico ao redor de `assinaturas._executar`, excluindo os diagnósticos anteriores. A evidência comprova simultaneidade dos clientes locais. Não mede o processamento interno dos servidores nem uma aceleração média.

Verificamos a ordem dos provedores e os numerais esperados por fase. Para 12 livros, entrada de 7 e venda de 3, os pareceres indicaram 16 e movimento de 4. A revisão solicitou o ajuste de 2 e a correção trouxe 14. A conclusão continha 16 e 14. Essa checagem não valida toda a argumentação ou a detecção espontânea de erros. A reabertura confirmou seis recibos, nenhuma pendência e nenhuma falta de medição. Um marcador do pedido não foi encontrado nos arquivos do projeto de teste.

Os totais somam tokens reportados pelos clientes, incluindo cache do Claude. Não usamos chaves de API nem compramos créditos. Não houve conciliação de faturas. Para repetir, siga o guia com os modelos da tabela, limite total de seis turnos novos e três para Nina, dois para Lia e dois para Caio. A nova rodada consome franquia e pode variar.

## Testes locais com clientes simulados

Em cópia temporária com ambiente filtrado, execute os testes a partir da raiz. O [validador do navegador](../../ensaios/validar_estudio.py) monta o pacote e substitui os clientes. As imagens são da simulação.

```powershell
python -E -s -B -S -m unittest tests.test_coordenacao tests.test_misto tests.test_claude tests.test_antigravity tests.test_livre tests.test_conversas_ui tests.test_grupos_ui tests.test_estudio tests.test_mesa_ui tests.test_wolf_engine tests.test_dupla_ia tests.test_ia tests.test_painel_ia tests.test_contratos_ia tests.test_assinaturas
python -I -B -S ensaios/validar_estudio.py
python -I -B -S ensaios/validar_estudio.py --conversas
python -I -B -S ensaios/validar_estudio.py --livre
python -I -B -S ensaios/validar_estudio.py --misto
```

Passaram 158 testes Python em 210,376 segundos, incluindo os 12 do executor mínimo. Os [11 testes novos](../../tests/test_coordenacao.py) usam uma barreira entre especialistas, verificam aprovações com e sem correção, limites, permissões, destinos inválidos, cancelamento, falha parcial, interrupção após reserva e conciliação de duas pendências. No Edge 159.0.4402.55 com Node.js 25.9.0 passaram 92 verificações gerais, 22 do exemplo, 17 da conversa livre e 30 do grupo misto. Os percursos se sobrepõem.

O aplicativo 09 gravou três turnos simulados em catálogo novo. O aplicativo 10 reabriu a mesma pasta, executou a coordenação e preservou nove recibos, seis etapas em uma rodada, nenhum débito pendente e a atribuição por provedor. SHA-256 do aplicativo testado no Edge · `390a760d5804900009f41e607baf881185148096373190ad70c2c8e292736931`.
