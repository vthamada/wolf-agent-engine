# Percurso guiado e revisão da conferência

16/12/2026 · Base `ec2b09e` · [Roadmap](../roadmap.md) · [Diário anterior](diario17.md) · [Protocolo do terminal](homologacao16.md)

O [diário](../../packages/enterprise/homologacao.py) registra a observação de um operador, a comparação com a referência humana e a decisão do supervisor. A [tela de homologação](../../apps/studio/web/homologacao.js) usa os papéis do projeto. As provas abaixo usam dados fictícios. Nenhuma delas substitui a participação dos responsáveis nas entregas 19.3, 21.4 e E21.

## Percurso do operador

1. O gestor prepara uma etapa em **Empresa → Homologação**, escolhe os responsáveis e confere o SHA-256 do arquivo HTML original, a revisão do software, o público e as metas. O identificador da amostra impresso no relatório difere da soma do arquivo. Use o modo de treinamento em projeto descartável para ensaiar o percurso.
2. O operador inicia a medição antes da tarefa. Identifica o responsável, localiza a fonte, verifica a tentativa, retoma somente o trabalho autorizado e indica se recomenda prosseguir, corrigir ou interromper. Diante de um envio incerto, consulta o recibo antes de qualquer nova tentativa.
3. Em cada passo, informa quantos erros observou e se teve dificuldade. Para sair, conclua o registro do passo atual. Após novo login no projeto, o mesmo operador pode retomar no próximo passo. O relógio do servidor mede intervalos inteiros de segundos, incluindo pausas e tempo fora da tela. O total termina quando o operador registra sua indicação. O tempo informado no relatório de conferência é uma medição separada.
4. Se a resposta for interrompida, consulte **Atualizar** antes de tentar novamente. Cada passo confirmado consome uma versão do diário. Uma falha de versão, uma repetição ou uma tentativa de pular o próximo passo é recusada.

No terminal, após `iniciar`, envie uma ação `passo` por vez com `versao`, `etapa`, `erros` e `dificuldade` booleana. A ordem é `responsavel`, `fonte`, `tentativa`, `retomada`, `decisao`. Somente a última exige o campo `decisao` com o valor `prosseguir`, `corrigir` ou `interromper`. O comando anterior `concluir` segue disponível para o registro agregado desde que nenhum passo individual tenha sido salvo. Ele não fornece tempos parciais.

## Conferência pelo auditor

Abra o relatório local e selecione **Iniciar conferência**. Confira as linhas com a fonte indicada pelo responsável. Na primeira aplicação, vale o disponível digital da Olist. Preserve falhas e ausências como inconclusivas e mantenha zero como quantidade conhecida. Registre a decisão e use **Salvar avaliação**. Mantenha os arquivos privados fora dos fontes.

Em **Homologação**, o auditor seleciona o HTML íntegro e o JSON da avaliação. Informe custo somente quando conhecido, inclusive se for zero. **Revisar métricas** chama o [verificador](../../integrations/olist/conferir_avaliacao.py) sem consumir versão do diário nem executar o Evolution. O acesso continua auditado. O resultado mostra contagens, tempo, custo, decisão, cobertura e divergências manuais sem previsão. A cobertura usa como numerador as linhas com resultado conclusivo dos dois lados, incluindo erros, e como denominador todas as linhas. O sistema trunca o percentual em duas casas decimais.

Confira os resultados e confirme a importação. Alterar um campo remove a prévia. O [adaptador](../../apps/studio/diario_ui.py) aceita apenas os dois anexos esperados, com até 1 MiB de HTML e 16 KiB de JSON. O servidor recalcula os resultados e o vínculo entre projeto, versão, soma do relatório, bytes da avaliação e custo. A prévia não atesta autoria, data ou veracidade da avaliação. O diário preserva os indicadores e a referência de controle, sem notas privadas, valores de estoque ou identificadores de produtos.

No terminal, `prever` usa os argumentos de `conferir` e devolve `conferencia.previa`. Para verificar a correspondência, inclua esse valor no campo `previa` do pedido de confirmação, com a mesma versão e os mesmos dados. A chamada direta anterior de `conferir` continua recalculando as métricas mesmo sem prévia.

## Revisão da regra e decisão operacional

Quando o gestor autoriza o ensaio separado e a conferência foi concluída, o [avaliador de triagem](../../integrations/olist/triagem_olist.py) recebe apenas pares de classificações conclusivas. A cada três pares, o primeiro fica separado para teste. Uma recomendação de revisão exige a cobertura acordada, as duas classes humanas no treino e no teste, ganho de acertos, nenhuma omissão adicional e ausência de divergência humana sem previsão. O painel exibe os impedimentos e as contagens das duas alternativas. O experimento não ativa uma regra. Uma amostra pequena ou ordenada pode distorcer o resultado. Essa divisão não demonstra capacidade de generalização.

Uma indicação de corrigir ou interromper pelo operador impede o aceite da etapa, assim como erros e dificuldades no percurso. O parecer da conferência e a revisão do Evolution são independentes. O supervisor conserva a decisão e pode solicitar correção ou interromper o piloto. Em avaliação empresarial, duração manual nula ou zero impede o aceite. O auditor continua responsável por conferir a evidência de custo, tempo e suporte.

Preparar a modalidade empresarial exige aceite e liberação em **Operação** para novos despachos protegidos. Incidente, suspensão e reavaliação interrompem novos despachos do projeto. O treinamento não altera despachos. Um projeto já marcado como empresarial não volta ao modo de treinamento. O controle não encerra chamadas em andamento, agendas independentes ou clientes individuais. Consulte a [política de liberação](../../packages/enterprise/implantacao.py).

## Reprodução

Windows, Python 3.12.10, Node 25.9.0 e Edge em perfil temporário.

```powershell
node --check apps/studio/web/homologacao.js
python -E -s -B -S -m unittest -v tests.test_homologacao16 tests.test_diario_ui
python -E -s -B -S -m tests.test_diario_ui
```

Os [testes do controlador](../../tests/test_homologacao16.py) e da [interface](../../tests/test_diario_ui.py) reutilizam 12 linhas sintéticas. O percurso de 20 segundos preservou cinco intervalos de 2, 3, 4, 5 e 6 segundos após novo login. A alteração de custo, conteúdo, versão ou vínculo invalidou a confirmação. Uma candidata com ganho e apenas uma classe no treino teve a recomendação bloqueada. A candidata com as duas classes e quatro acertos no teste foi encaminhada para revisão, sem ativação e sem aceite do piloto.

Passaram os 11 testes em 96,206 s e a verificação de sintaxe. Duas execuções do protótipo no Edge excederam o tempo de execução antes do login. A versão final do roteiro carrega os anexos sintéticos em pasta temporária, dispensa a entrada padrão e falha se a conexão for encerrada antes de abrir. Passaram 12 verificações de retomada, ausência de aceite implícito, prévia com custo desconhecido, invalidação ao mudar para zero, critérios do Evolution e layout em 320 e 1.440 pixels. Não foram usados arquivos empresariais, credenciais reais, chamadas a modelos ou escrita em canais.
