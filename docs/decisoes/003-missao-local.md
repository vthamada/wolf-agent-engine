# Decisão 003 · Missão local do início à supervisão

**Estado — proposta** · 12/12/2026 · [Critérios da Issue #1](../estudo-001.md) · [Programa das dez trilhas](../programa-de-estudos.md)

**Registro da primeira série.** Os resultados e limites abaixo descrevem a prova original. A [central local](004-central-local.md) acrescentou uma fila persistente e [reconciliação de revisões](../pesquisa/reconciliacao.md) mediante recibo íntegro, mantendo o bloqueio quando falta evidência.

## O que adotar nesta etapa

Usar o [executor mínimo](001-executor.md), adaptador direto e conferência determinística de cobertura. A leitura pode terminar com falha em um item e ainda produzir um relatório completo sobre o que aconteceu. O operador deve enxergar tanto o estado da missão quanto a qualidade da coleta. Toda proposta comercial fica na [extensão fora do núcleo](../pesquisa/prova-010.md).

A [arquitetura da decisão 002](002-fronteiras.md) foi exercitada como uma prova local. A unidade de trabalho é uma consulta sintética, com um único escritor por missão e um relógio controlado. Os perfis por eventos e a revisão com provedor simulado servem para comparar caminhos de recuperação. Permanecem opcionais. A mesma conferência local detectou todas as omissões inseridas. Uma revisão adicional só se justifica diante de um erro que a verificação simples deixe passar, com ganho de qualidade medido por avaliador independente.

## Como reproduzir

Na raiz do checkout, use uma cópia de teste sem arquivos pessoais ou variáveis de credenciais. A prova só lê a [fixture original](../../fixtures/estudo-001.json). A execução completa em contêiner usa Docker Linux com a imagem local de Python 3.12.12 do [verificador](../../ensaios/validar.py). A imagem precisa existir previamente. Os scripts não baixam imagens ou dependências.

```powershell
python -I -B -S ensaios/validar.py --comparar
python -I -B -S ensaios/cortes_missao.py
```

O primeiro comando monta somente os arquivos enumerados, executa a suíte e mede três rodadas por combinação em outro contêiner. O segundo inicia um novo contêiner para cada interrupção e recuperação. Os dois usam usuário sem privilégios, rede desligada, raiz somente leitura, 1 CPU, 128 MiB, no máximo 32 processos e nenhum perfil compartilhado. O armazenamento gravável da suíte é um sistema de arquivos temporário. A verificação de cortes usa um volume nomeado descartável, com diretório distinto por caso.

Para uma missão isolada e a demonstração offline, em Python 3.12 com biblioteca padrão, use o [programa local](../../ensaios/sistema.py).

```powershell
python -I -B -S ensaios/sistema.py
python -I -B -S ensaios/sistema.py --adaptador eventos --modo delegado --fonte permanente --omitir i05 --falha tardia --alternativa direto --perfil disponibilidade
python -I -B -S ensaios/sistema.py --interativo --modo delegado --alternativa direto
$saida = Join-Path ([IO.Path]::GetTempPath()) ("wolf-" + [guid]::NewGuid().ToString("N") + ".html")
python -I -B -S ensaios/sistema.py --painel $saida
```

No modo interativo, digite uma das ações exibidas. Para observar uma transferência, use `autorizar`, `avancar`, `transferir`, `avancar` e `avancar`. O último avanço chega à revisão. Teste `pausar` e `retomar` ou siga com dois avanços e `aprovar`. A transferência não reinicia o relógio ou o limite por item. A saída 0 indica relatório concluído, inclusive quando a coleta é parcial. A saída 3 indica missão sem conclusão, incluindo revisão pendente, saída voluntária e cancelamento. Os arquivos SQLite da demonstração duram até a saída. Os testes de recuperação mantêm a partição até a verificação final.

O HTML é uma leitura estática de quatro execuções novas com valores fictícios. As abas mostram retomada, delegação, isolamento e revisão pendente. A seção de tentativas permite conferir horários e resultados. O relatório não envia comandos. As autorizações do modo automático são simuladas. O terminal interativo permite escolher as ações sem autenticar uma pessoa.

## Contrato exercitado

1. O [carregador](../../packages/missions/cenarios.py) fixa o resumo da fixture v1 e projeta projeto, itens e falha. Os adaptadores não recebem o gabarito nem os valores. O controlador de teste é a origem confiável dos IDs e papéis.
2. A [missão](../../packages/missions/fluxo.py) resolve uma partição pela organização, projeto, tarefa e snapshot. O plano e o conteúdo têm resumo imutável. Um pedido de ação vincula missão, revisão, responsável, etapa e recibos. Rejeitar pedido antigo ou de outro projeto.
3. O supervisor aprova o manifesto de leitura v1. O [adaptador](../../packages/missions/adaptadores.py) produz um pedido direto ou eventos de início, progresso e fim. O verificador exige ordem, chave e esquema. Uma cópia idêntica do fim não gera outro pedido. A fonte só é chamada após a autorização do núcleo e a reserva durável. O próprio conector confere projeto, item e operação.
4. Estado, relógio, recibos e trilha persistem no SQLite. Uma trava cobre a transição de supervisão. A coleta mantém a trava e as transações da Issue #1. A espera preserva o instante mínimo mesmo quando muda o coletor. Um prazo global de missão encerra novos avanços. O teste de falta de saldo da fonte é por item.
5. A coordenação pode conferir o relatório localmente, usar o modelo simulado no coordenador ou delegar a um revisor. O filho recebe somente IDs e devolve omissões. A transferência invalida a revisão anterior. O registro de uma revisão em andamento precede as chamadas. Após queda sem recibo de revisão, o consumo continua desconhecido e a prova só permite cancelar. Faltaria reconciliar o consumo com o provedor antes de liberar novo envio.
6. O coordenador recompõe a cobertura usando os resultados duráveis. Aprovar o relatório exige uma revisão corrente e um prazo válido. Cancelar impede novos despachos e conserva os resultados já confirmados. A [extensão](../../extensions/local/catalogo.py) apenas ordena revisões de lotes concluídos. Não há escrita na fonte.

## Evidência integrada

Base Git `c7f533f` mais os arquivos locais de estudo. Imagem `sha256:f3fa41d74a768c2fce8016b98c191ae8c1bacd8f1152870a3f9f87d350920b7c`, Linux amd64, Python 3.12.12 e SQLite 3.46.1. A referência A da [decisão 001](001-executor.md) permanece com os mesmos critérios. Não repetimos o Hermes nesta série.

A suíte passou em 47 testes. A [matriz integrada](../../tests/test_missao.py) cobriu as duas falhas, os dois adaptadores e três modos de coordenação. Cada caso foi reenviado após a conclusão. A coleta transitória deu 11 leituras para dez resultados únicos, incluindo dois zeros e uma ausência. Na permanente foram 12 leituras, três em i05, oito conhecidos, uma ausência e uma falha. Nenhum reenvio acrescentou consulta ou segunda consolidação.

### Três rodadas por combinação

Mesmo lote transitório e omissão de i06 no rascunho. Cada linha representa três missões em estado novo. Tempo de relógio em milissegundos. A ordem dos modos muda a cada rodada. O processo é compartilhado pelas 18 missões.

| Coordenação | Adaptador | Rodada 1 | Rodada 2 | Rodada 3 | Mediana | Modelo / mensagens por missão |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Determinística | Direto | 89,69 | 137,72 | 103,09 | 103,09 | 0 / 0 |
| Determinística | Eventos | 107,01 | 105,41 | 137,08 | 107,01 | 0 / 0 |
| Central | Direto | 114,77 | 111,07 | 187,48 | 114,77 | 1 / 0 |
| Central | Eventos | 128,57 | 126,20 | 191,76 | 128,57 | 1 / 0 |
| Delegada | Direto | 111,87 | 115,61 | 104,25 | 111,87 | 1 / 2 |
| Delegada | Eventos | 116,48 | 150,47 | 109,49 | 116,48 | 1 / 2 |

Todos detectaram a omissão, consolidaram uma vez e exigiram duas decisões do supervisor sintético. Cada execução por eventos filtrou 11 entregas repetidas. A medição inclui reabertura do banco e simulação de cada etapa. Exclui inicialização do contêiner e do interpretador, preparação da entrada, espera real, verificação final e renderização do painel. A variação entre rodadas impede concluir que uma forma de revisão é mais rápida. Os tempos não são comparáveis ao ensaio do Hermes. Não houve preço, tokens ou tempo humano medidos. Custo monetário por missão e capacidade em produção são inconclusivos.

### Ensaios de interrupção e retomada

Os [cortes de processo](../../tests/test_missao.py) encerram um processo sem limpeza antes do commit, depois do commit, entre coleta e atualização da missão, após receber o primeiro 429 e após obter a resposta de revisão. No corte do 429 no instante 10, o pedido seguinte em 1 foi rejeitado por regressão do relógio. A recuperação em 11 conservou o prazo 14 e as três consultas ocorreram em 10, 14 e 17. O teste também confere a integridade do SQLite. Na interrupção após concluir a coleta, o reenvio consolidou os dez resultados sem nova consulta.

O [verificador entre contêineres](../../ensaios/cortes_missao.py) interrompeu o processo com `SIGKILL`, exigiu saída 137 e abriu o mesmo volume em outro contêiner. O verificador ficou com o gabarito e enviou apenas a projeção de alpha. Cada célula corresponde a um corte e uma retomada. Os oito casos passaram.

| Ponto de corte | Direto | Eventos | O que sobreviveu |
| --- | --- | --- | --- |
| Antes do commit de i05 | 11 leituras | 11 leituras | i01 a i04 confirmados. Repetiu apenas a leitura ainda sem confirmação. |
| Depois do commit de i05 | 10 leituras | 10 leituras | Cinco confirmações e retomada em i06. |
| Primeiro 429 permanente antes de gravar a resposta | 12 leituras | 12 leituras | i05 em 0, 4 e 7. Nenhuma quarta tentativa. Relatório parcial consolidado uma vez. |
| Depois da resposta do revisor, antes de gravá-la | 10 leituras | 10 leituras | Todas as consultas confirmadas. Consumo de revisão incerto, nenhuma consolidação ou nova chamada. |

O primeiro lançamento do verificador não selecionou o modo de trabalho no contêiner e terminou antes da simulação. Após incluir `--worker`, toda a série foi executada de novo. Não houve releitura de itens confirmados nem duplicação de resultados. O processo da fonte é sintético. O registro local observa as chamadas feitas antes dos cortes programados, sem demonstrar entrega única a um sistema externo.

### Ameaças e limites

| Risco | Controle exercitado | Limite da evidência |
| --- | --- | --- |
| Instrução externa exige escrita, shell ou outra identidade | [Pedidos adulterados](../../tests/test_protecao_missao.py) foram negados antes da reserva. O conector também recusou acesso direto e o texto de teste não apareceu na trilha ou no banco. | Só há uma ferramenta sintética. Nenhuma ferramenta de produção, conta ou dado privado foi exposto. |
| Replay ou alteração do contrato | Validar chave, versão inteira, ordem e evento final. A revisão encontrou que valores booleanos e decimais comparavam iguais ao inteiro 1. A correção verifica tipo inclusive na cópia final. | O adaptador não é um serviço remoto autenticado. A memória de transporte existe por avanço. |
| Cancelamento ou nova atribuição durante a espera | Preservar recibos e prazo, impedir confirmação pelo antigo responsável e congelar etapas dependentes. Uma aprovação vencida exige nova revisão do pedido. | A prova atua entre passos, com um escritor. Faltam cancelamento de operações remotas em trânsito e perda de posse em concorrência distribuída. |
| Confundir sessão ou memória com progresso | [Memória e skills](../pesquisa/prova-004.md) têm escopo, prazo de retenção e versão aprovada. Reenviar não revive uma memória vencida. A coleta reabre os recibos sem importar contexto pessoal. | Expurgo lógico, sem garantia de apagamento físico. Os manifestos não instalam nem executam pacotes de terceiros. |
| Reiniciar cota por troca de modelo | [Revisão simulada](../pesquisa/prova-005.md) com teto comum, resposta tardia, prazo esgotado e erro terminal. O 429 da fonte continua sob o controle da coleta. | Não há cobrança, balanceamento real de contas, disjuntor compartilhado entre missões ou credenciais para auditar. |
| Confundir proposta com autorização | Aprovação do relatório e [classificação de catálogo](../pesquisa/prova-010.md) são separadas. Zero, ausência e falha têm tratamentos distintos. | O ensaio sugere revisões sem alterar catálogo, pedidos, preços ou estoque. |

### O que continua fora da etapa

Os dez temas têm evidência de estudo ou de simulação. O programa não homologou um serviço empresarial. Não houve implantação, autenticação, integração com sistemas comerciais, instalação do OpenBot ou chamadas pagas. A [pesquisa das 16 referências](../pesquisa/README.md) conserva as revisões, condições de uso e perguntas pendentes. As próximas decisões dependem de uma tarefa de interpretação mensurável, uma política de credenciais e dados aprovada e uma prova de recuperação que cubra efeitos externos e concorrência real. A evidência atual justifica continuar com um processo local para a tarefa estudada.
