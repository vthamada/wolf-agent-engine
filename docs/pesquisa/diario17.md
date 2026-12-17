# Diário de homologação no Estúdio 17

14/12/2026 · Base `d6ea8c4` e alterações da candidata · [Roadmap](../roadmap.md) · [Fluxo no terminal](homologacao16.md)

## Percurso no projeto protegido

Em **Empresa**, entre na organização e no projeto, abra **Homologação** e consulte o estado atual. Cada pessoa entra com o próprio usuário. O número do registro identifica a versão do diário. Se a tela ficar desatualizada ou a resposta se perder, use **Atualizar** e consulte o histórico antes de repetir um envio.

1. O **gestor** seleciona os três responsáveis ativos, distingue treinamento de avaliação empresarial e informa revisão Git, soma SHA-256 do HTML, alcance e metas. Confira a revisão e a soma por um canal independente. Os campos de disponibilidade e cobertura recebem porcentagens com até duas casas decimais. Use segundos nos demais campos. O ensaio isolado do Evolution exige autorização específica e começa desmarcado.
2. O **operador** inicia o percurso, localiza o responsável e a fonte, verifica a tentativa, retoma a missão e indica a decisão. Ao concluir, registra a contagem de erros e as dificuldades observadas. O diário mede o intervalo entre início e conclusão, incluindo pausas. Para consultar outras telas, volte ao mesmo projeto protegido com a conta designada.
3. O **auditor** seleciona o HTML original de até 1 MiB e a avaliação manual JSON de até 16 KiB. Use o [formato de conferência](../../integrations/olist/conferir_avaliacao.py). Informe o custo comprovado em dólares com até seis casas decimais. Zero requer comprovação. Deixe em branco quando desconhecido. O sistema recalcula a comparação, mostra acertos, omissões, falsos positivos, inconclusivos e pendências. O Evolution opcional só recebe classes conclusivas após a conferência, sem ativar a regra avaliada.
4. O **auditor** informa a janela, a indisponibilidade, o maior prazo de recuperação e a perda máxima, todos em segundos. Selecione os sete documentos de evidência, de até 1 MiB cada, nos campos correspondentes. Remova credenciais e dados pessoais. Cabe ao auditor conferir autoria, resultado, data e relação entre cada documento e as medições. O resumo criptográfico por si só não valida o conteúdo.
5. O **supervisor** compara metas, medições e impedimentos antes de decidir. O aceite só aparece sem pendências e exige confirmação. A primeira etapa vai até 99%. Para ampliar um piloto aceito, repita o fluxo com alcance maior, mesma revisão e nova avaliação. Um treinamento não conta como aceite empresarial.

Qualquer participante autenticado pode registrar um incidente. A supervisão pode suspender uma etapa. Avise o plantão pelo canal acordado. Para registrar a recuperação, o auditor anexa a evidência e informa a perda. O diário calcula o tempo desde o registro do incidente e permanece suspenso. O registro não envia alertas externos, interrompe processos ou libera tráfego.

## Fronteira e privacidade

A [tela](../../apps/studio/web/homologacao.js) envia somente os campos da ação e, quando necessários, os bytes selecionados à [rota local](../../estudio.py). O [adaptador](../../apps/studio/diario_ui.py) recusa caminhos fornecidos pelo cliente, anexos extras, tamanhos indevidos e Base64 não canônico. O [controlador](../../packages/enterprise/homologacao.py) revalida sessão, função, atribuição e versão antes da mudança. O histórico abre somente para consulta. Identificadores dos responsáveis disponíveis para preparação são exibidos exclusivamente ao gestor. As respostas do diário omitem os arquivos brutos, o texto livre da avaliação e as somas internas das evidências.

## Verificação sintética

Windows, Python 3.12.10, Node 25.9.0 e Edge 159.0.4402.55. Comandos na raiz dos fontes.

```powershell
node --check apps/studio/web/homologacao.js
python -E -s -B -S -m unittest -v tests.test_diario_ui
```

Passaram os [três testes](../../tests/test_diario_ui.py) em 29,443 s. Cobrem uma etapa completa de treino, histórico, proteção dos anexos, separação por função, revogação, concorrência de versões e recuperação acima do prazo. Usamos a [mesma amostra sintética de 12 linhas](../../tests/test_homologacao16.py).

No Edge com perfil temporário, o roteiro acima foi automatizado sobre a central local em pasta descartável. Foram feitos logins alternados nos quatro papéis, com alcance de 10%, disponibilidade de 99,5%, cobertura de 100%, janela de 1.000 s, indisponibilidade de 5 s, recuperação de 56 s e perda zero. A tela registrou o piloto de treinamento, reabriu o evento 2 em leitura, registrou um incidente de rede e chegou à suspensão após apresentar a recuperação. O teste de navegador foi avulso e usou o mecanismo de automação do [ensaio do Estúdio](../../ensaios/estudio.cjs).

Na repetição com janela de 320 × 844 px após o ajuste dos indicadores, os cartões, formulários, grades e indicadores permaneceram dentro da largura disponível nos dez estados conferidos. Não houve avaliação de uma pessoa real, aceite operacional, dados comerciais ou aprendizado promovido. As entregas 19.3, 21.4, 22.3, 22.4 e E21 ainda dependem de observação, evidências e decisão dos responsáveis.
