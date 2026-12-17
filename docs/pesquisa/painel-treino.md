# Treino local por especialista

**WOLF 0.12.0 · 12/12/2026 · Dados sintéticos**

Na versão anterior, a conferência humana permitia comparar as sugestões dos classificadores com as prioridades aprovadas. Agora o gestor também pode escolher uma rodada para produzir exemplos locais. A [fila](../../packages/orchestration/fila.py) mantém a seleção no projeto. Cada especialista usa os exemplos da própria etapa e a versão da equipe define qual treino será usado.

**Antes da atualização, [guarde uma cópia](../recuperacao.md).** A primeira reserva de equipe feita no WOLF 0.12 ou a criação do primeiro treino exige a versão 0.12 ou posterior para reabrir o projeto.

## Criar a amostra

1. [Confira](painel-conferencia.md) todos os achados de uma rodada e aprove a revisão. Ao menos um especialista precisa ter recebido as duas prioridades humanas, alta e normal. As inclusões manuais da supervisão ficam fora dos exemplos.
2. Em **Revisões**, selecione a rodada aprovada e clique em **Criar treino**. Em projetos protegidos, o controle aparece apenas para o gestor. Em projetos abertos, o usuário local pode criar o treino.
3. Confira o par de relatórios, a rodada e a eventual base histórica. Recusar a confirmação preserva os dados. Ao confirmar, confira o número do treino e as contagens de exemplos por prioridade. O [registro do treino](../../packages/orchestration/treinos.py) guarda os exemplos agregados. Repetir a solicitação para a mesma rodada devolve o mesmo treino.

## Escolher os exemplos de cada especialista

Em **Equipes → Nova equipe** ou **Equipes → Editar**, defina a regra e a execução do parecer. Na faixa **Triagem local**, selecione um método. Quando houver treinos no projeto, a faixa **Treino local** permite escolher a amostra de cada especialista. Abaixo das escolhas, confira a origem e as contagens. Só aparecem nessa etapa os treinos com exemplos das duas prioridades.

| Triagem | Requisito para usar um treino do projeto |
| --- | --- |
| Bayes padrão ou cauteloso | Pelo menos uma prioridade alta e uma normal |
| Vizinhos com k=3 ou k=5 | Ambas as prioridades e pelo menos três ou cinco exemplos, respectivamente |
| Regra de impacto ou desativada | Selecione **Sem treino do projeto** |

Em Bayes e Vizinhos, **Sem treino do projeto** mantém os exemplos sintéticos fornecidos com o WOLF. A [publicação](../../apps/desktop/painel_times.py) preserva a escolha separada entre execução do parecer, regra e triagem. Um treino de triagem local não altera o modelo de inferência do Hermes.

## Usar em outra revisão

Escolha relatórios independentes das fontes do treino, inclusive a base histórica. A [mesa de revisão](../../apps/desktop/mesa.py) desabilita o início quando reconhece um relatório em comum. O [núcleo](../../packages/agents/analise.py) também verifica o conteúdo ao criar a rodada. Renomear o mesmo relatório não o torna uma amostra independente.

O identificador do treino aparece na configuração da rodada, no método da aba **Triagem** e nos detalhes de **Tentativas** e **Consumo**. Na [avaliação](../../apps/desktop/painel_avaliacao.py), a linha **Gravada** usa os recibos da execução. A indicação **T1**, por exemplo, significa que o especialista usou o treino 1. As 36 combinações numeradas recalculam os métodos padrão sem os exemplos do projeto. A linha **Original** conserva a ordem dos achados. A comparação serve para examinar a rodada avaliada. Ela não comprova melhoria em novos lotes.

## Verificação

Usamos Windows e Python 3.12.10 com Tk oculto em uma cópia descartável. O [roteiro](../../ensaios/verificar_treino.py) prepara duas comparações com identificadores sintéticos distintos. A primeira fornece dois exemplos de Integridade e três de Variação. A segunda verifica o fluxo da interface sobre valores equivalentes. Este ensaio mede o comportamento da interface e o vínculo dos recibos com a amostra. Para medir qualidade preditiva, os exemplos precisam variar também nas características relevantes.

```powershell
python -I -B -S ensaios/verificar_treino.py
python -I -B -S ensaios/verificar_times.py
python -I -B -S ensaios/verificar_consultas.py
python -E -s -B -S -m unittest tests.test_mesa tests.test_painel_times tests.test_painel_consultas tests.test_painel_conferencia tests.test_avaliacao
```

O teste confirmou a recusa da primeira confirmação, a escolha de Bayes para Integridade e três vizinhos para Variação, a rejeição de cinco vizinhos com três exemplos e a preservação das escolhas ao reabrir o formulário. Impediu selecionar o par de origem ou incluir um relatório de treino como base histórica. A revisão do outro par terminou com cinco sugestões, dois recibos e zero novas leituras da fonte. A conta de auditor consultou o consumo e a avaliação sem poder criar treino. Os roteiros anteriores de equipes e consultas e os testes do painel continuam independentes da medição de qualidade.

## Demonstração empacotada

O [teste da demonstração](../../ensaios/verificar_demo_treino.py) usa o [mesmo gerador](../../ensaios/preparar_treino.py) do exemplo entregue ao usuário. Ele cria uma pasta temporária com nove relatórios sintéticos, um treino e três revisões. Um novo processo carrega a janela de `WOLF.pyzw` com os diretórios de usuário e de arquivos temporários apontando para essa pasta. O teste aciona os controles do Tk oculto e remove a cópia ao terminar.

Execute na raiz do repositório com Python 3.12 e Tk disponíveis.

```powershell
python -I -B -S ensaios/verificar_demo_treino.py
python -I -B -S ensaios/verificar_demo_treino.py --zip
```

Os dois caminhos foram testados. A opção `--zip` gera a demonstração portátil, valida seus 45 arquivos e a extrai antes do teste. O gerador recusa sobrescrever uma pasta ou um arquivo já existente. Uma verificação separada reempacotou os arquivos do ZIP entregue e obteve os mesmos bytes. Acrescentar um arquivo fora da lista permitida impediu a criação do pacote. Ao gerar dados novos, o instante dos registros muda e o ZIP recebe outro resumo.

Verificação concluída no Windows com WOLF 0.12.0, Python 3.12.10 e Tk 8.6.15. O SHA-256 do `WOLF.pyzw` testado foi `6494ddbc74030f949a04935229eb6545b484f6937fb16ebc5f4ba9c412796945`.

1. Em **Revisões**, abrimos a rodada da **prova A** e conferimos seus 42 achados e os recibos. De volta à lista, selecionamos a mesma rodada e usamos **Avaliar métodos**. A linha **Gravada** indicava Bayes padrão com T1 nos dois especialistas. Identificou as 14 altas deste exemplo, 10 delas nas 10 primeiras posições, sem falsos positivos nem omissões. As 36 combinações padrão ficaram separadas da avaliação gravada.
2. Em **Revisões**, a **prova B** estava pronta para continuar. **Abrir rodada → Tentativas** mostrou o recibo de Integridade com Bayes. Ao clicar em **Processar**, o aplicativo executou somente Variação, com três vizinhos. A primeira tentativa ficou intacta, a segunda recebeu outro recibo e o saldo passou de duas tentativas para uma. Não houve nova leitura da fonte.
3. **Triagem** exibiu 42 sugestões vinculadas ao treino 1. **Conferência** manteve as 42 decisões humanas pendentes. Fechamos a janela e reabrimos a fila para confirmar que a prova A continuava aprovada e a B seguia sob revisão.

O teste verifica o funcionamento dos controles e a persistência com dados fictícios. O arquivo de atalho do Windows e a apresentação visual em diferentes resoluções ficaram fora deste ensaio. A [avaliação dos métodos](avaliacao-treino.md) detalha os efeitos de mudar o critério de prioridade.
