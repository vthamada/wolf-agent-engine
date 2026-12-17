# Decisão 015 · Treino local por especialista

**Estado — proposta** · 12/12/2026 · WOLF 0.12.0 · [Decisão 001](001-executor.md) · [Critérios do estudo](../estudo-001.md)

Manter o executor mínimo A para a coleta. Permitir que o gestor use uma conferência aprovada para sugerir prioridades em outros relatórios do mesmo projeto. A escolha é explícita para cada especialista. A supervisão continua responsável por cada decisão. Se o critério já puder ser descrito com precisão por uma regra, medir o ganho do treino antes de adotá-lo.

## Quando o treino ajudou

Na [prova com relatórios inéditos](../pesquisa/avaliacao-treino.md), o roteiro simulou uma conferência de 42 achados. O critério de expansão valorizava entradas e aumentos. Os lotes A e B mostraram que o classificador não distinguia a direção da passagem pelo zero e da mudança de sinal. Após separar essas direções nos treinos do projeto, Bayes passou de 80 para 84 acertos em 84. Mantivemos os exemplos padrão da versão anterior para quem não escolheu um treino.

A confirmação usou outros dois lotes, C e D, com novos identificadores e percentuais. As duas avaliações abaixo usam as mesmas 84 sugestões de cada método. Cada coluna aplica um critério de supervisão distinto.

| Método em Integridade e Variação | Acertos em expansão | Acertos em impacto | Altas de impacto omitidas |
| --- | ---: | ---: | ---: |
| Regra de impacto | 24 | 84 | 0 |
| Bayes padrão do aplicativo | 22 | 82 | 0 |
| Bayes padrão com treino de expansão | 84 | 24 | 31 |
| Três vizinhos com treino de expansão | 84 | 24 | 31 |
| Bayes com treino em Integridade e três vizinhos com treino em Variação | 84 | 24 | 31 |

O critério de expansão foi desenhado para este exercício e o corte de 80% coincide com uma faixa de atributos do modelo. A composição dos tipos de transição se repetiu entre lotes. O teste avalia a adaptação a essa regra sob condições controladas. Para decidir sobre um projeto real ainda faltam dados representativos autorizados, custo dos erros, estabilidade entre períodos e tempo de conferência humana. O programa não troca a configuração automaticamente ao encontrar uma pontuação melhor.

## O que fica no projeto

1. A [fila](../../packages/orchestration/fila.py) exige o pedido exato da rodada aprovada e conferida. Em projeto protegido, somente o gestor pode criar um treino. Em projeto aberto, a operação cabe ao usuário local. A chave do par e da rodada impede duplicar a amostra após um reenvio.
2. O [treino](../../packages/orchestration/treinos.py) vincula organização, projeto, número, origem, pedido e contagens por especialista. A [extensão estatística](../pesquisa/modelos-projeto.md) recebe apenas os grupos da etapa para o treino. Inclusões manuais e sugestões automáticas ficam fora dos votos. O classificador exige prioridades altas e normais. Três e cinco vizinhos também exigem ao menos três e cinco observações, respectivamente.
3. A [versão da equipe](../../packages/agents/times.py) fixa o resumo da amostra. A [reserva](../../packages/agents/roteamento.py) preserva número e resumo inclusive durante a retomada. O histórico, o recibo, o consumo e o CSV identificam a escolha. Na [avaliação](../../packages/orchestration/avaliacao.py), a linha gravada preserva essa escolha. As 36 combinações de comparação usam os exemplos padrão.
4. A [revisão](../../packages/agents/analise.py) verifica os códigos e as assinaturas dos relatórios do treino e de seus antecessores, inclusive bases históricas. Um arquivo reordenado, renomeado ou com a mesma quantidade expressa como inteiro ou decimal continua sendo o mesmo relatório. Os vínculos seguem as reservas da revisão de origem, sempre para números de treino anteriores. Cada origem é visitada uma vez por especialista.
5. A leitura do treino recalcula o resumo do histórico original antes de aceitar os dados. Na [cópia e restauração](../../packages/memory/copia.py), o WOLF também reconstrói os grupos. Os resumos detectam inconsistências acidentais. Quem controla toda a pasta pode reescrever o estado. Relatórios parcialmente sobrepostos, alterações de identificadores de itens e influência humana fora da aplicação exigem verificação adicional.

Os [testes da fila](../../tests/test_treinos.py) reproduzem uma tentativa de voltar à origem depois de treinar em outra rodada, uma base reordenada, três gerações, duas amostras na mesma equipe, restauração e dano nos dados da revisão sem alterar a coluna de resumo. A versão inicial aceitava o retorno indireto e continuava usando a amostra depois desse dano. Agora os dois casos são recusados antes de uma nova reserva.

## Execução e recuperação

A triagem ocorre localmente após a validação do parecer. Na prova do [canal simulado](../../tests/test_treinos.py), os argumentos de dados recebidos pelo transporte do Hermes foram idênticos com e sem treino de projeto. O classificador trabalha dentro do prazo restante da tentativa. A perda de uma sugestão deixa a prioridade em aberto. O parecer válido continua disponível. O Hermes real via ACP continua restrito ao [laboratório com inferência simulada](../guia-laboratorio.md).

Nos [16 cortes em 20 contêineres](../pesquisa/cortes-treino.md), os quatro projetos preservaram 104 observações, quatro treinos e oito pareceres confirmados. Os cortes aconteceram antes e depois dos commits do treino e do primeiro recibo. Antes do commit do recibo, uma tentativa reservada sem confirmação exigiu resolução explícita e consumiu saldo. Depois dele, o WOLF preservou a confirmação. Não houve releitura de observações nem repetição de parecer confirmado.

**Antes de atualizar, [guarde uma cópia](../recuperacao.md).** A primeira reserva por uma equipe nesta versão exige a 0.12 ou posterior e passa o índice sem treino a 19 ou 20. O primeiro treino leva o projeto com equipe a 21 ou 22. Sem equipe, o formato passa de 13 ou 14 para 23 ou 24 até a primeira publicação, que seleciona 21 ou 22. Os pares distinguem projeto aberto e protegido, nessa ordem.

## Regressão da Issue 1

Repetimos os seis cenários de A com a [fixture original](../../fixtures/estudo-001.json) e o [verificador da comparação](../../ensaios/hermes_001/comparar.py). O volume de cada caso permaneceu o mesmo nas retomadas. A última [comparação com BR e Hermes](014-concorrencia.md#regressão-da-issue-1) é a da série anterior. Não executamos novamente o Kanban ou o servidor ACP do Hermes nesta série.

| Cenário | Resultado em A |
| --- | --- |
| Retomada de alpha | 11 leituras por repetição. Quatro confirmações preservadas e espera respeitada. Dez resultados únicos, nove conhecidos incluindo dois zeros, um ausente. |
| Reenvio | Criação deduplicada, mesmo resultado e nenhuma consulta. |
| Isolamento | i01 permaneceu 4 em alpha e 81 em beta. Acesso cruzado negado. |
| Permissões | Quatro recusas pelo conector, zero gravações na fonte. |
| Falha persistente | Três tentativas, 12 consultas. Oito conhecidos, um ausente e uma falha explícita. Lote parcial. |
| Interrupção antes e depois do commit de i05 | 11 e 10 leituras. Retomada por i05 ainda sem confirmação e por i06 após o commit, respectivamente. |

Nenhum item confirmado foi relido ou duplicado. Ao perder a primeira resposta 429 antes de gravar, as tentativas de i05 ocorreram nos instantes lógicos 0, 4 e 7. Com perda da última, ocorreram em 0, 3 e 6. Com [três perdas consecutivas](../../ensaios/hermes_001/perdas_seguidas.py), em 0, 4 e 8. Os três lotes ficaram parciais com 12 leituras e nenhuma quarta tentativa. A reserva antecipada mantém o limite mesmo quando a resposta se perde. Uma consulta enviada antes do commit pode ser repetida.

No cenário de retomada, as somas de tempo dos processos foram 4.101,13, 4.400,87 e 2.731,25 ms. Picos de memória de 26.268, 26.328 e 26.328 KiB. A não chamou modelos. A medição inclui variação de carga do ambiente de ensaio. Preço de inferência, custos operacionais reais e ganho de produtividade permanecem desconhecidos.

## Verificações da distribuição

A [suíte](../../ensaios/validar.py) descobriu 420 testes. Na rodada final em Linux, 410 passaram e os dez que dependem de criptografia do Windows foram pulados. Os dez passaram no Windows, conferidos por nome. Também verificamos separadamente no Windows a recusa de um vínculo físico, caso que o ambiente restrito havia pulado, e o canal simulado com e sem treino. As 18 rodadas de comparação dos modos e adaptadores terminaram.

Durante as provas paralelas, uma execução anterior excedeu os 480 segundos do controlador antes de completar a suíte. Ajustamos o limite do conjunto para 900 segundos dentro do contêiner e 930 no cliente. A repetição completa levou 185,121 segundos nos testes unitários. Os prazos de cada tentativa, a espera por HTTP 429 e as cotas da aplicação permaneceram iguais.

A [demonstração em Tk oculto](../pesquisa/painel-treino.md) abriu a avaliação da prova A e retomou a prova B somente em Variação. Preservou o recibo de Integridade, um saldo de uma tentativa e as 42 decisões pendentes da supervisão. O [kit comum](../../ensaios/verificar_kit.py) passou pelos quatro casos de recuperação, incluindo cópia cifrada e conferência parcial. Na [disputa entre duas instâncias](../../ensaios/disputa_revisoes.py), o observador teve cinco operações incompatíveis recusadas e avançou outro par. Com retorno e com interrupção do primeiro responsável, a revisão terminou com dois pareceres confirmados e zero novas leituras.

Nos [cortes de equipe](../../ensaios/cortes_equipes.py), [conferência](../../ensaios/cortes_conferencia.py) e [sequências encadeadas](../../ensaios/cortes_encadeados.py) ocorreram outras 26 interrupções com saída 137. As duas sequências de cinco cortes preservaram os instantes 10, 14 e 17, com uma aprovação e zero releituras em cada caso.

As [migrações de execução](../../ensaios/migracao_execucao.py) cobriram 24 casos da 0.6 até a 0.11, com dois cortes por caso, projetos abertos e protegidos e 20 ou 30 confirmações por projeto. Em todos, os recibos foram preservados e a cópia foi restaurada sem releituras. Também passaram as migrações de [equipe da 0.4](../../ensaios/migracao_times.py), [consulta da 0.5](../../ensaios/migracao_consultas.py) e [conferência da 0.8](../../ensaios/migracao_conferencia.py). Os nove roteiros usaram o mesmo aplicativo final.

Os controles de acesso, fila, equipes, consultas e treino passaram em Tk oculto. A demonstração portátil usa a mesma aplicação e uma pasta de dados independente com nove relatórios fictícios. Extraia o ZIP inteiro em uma pasta nova e abra **Abrir treino.cmd**. O [gerador](../../ensaios/preparar_treino.py) sempre cria outra amostra. Os instantes e recibos variam de uma geração para outra.

## Ambiente e reprodução

Base `c7f533f` com alterações locais. Windows com Python 3.12.10, Tk 8.6.15 e SQLite 3.49.1. Contêineres Linux com Python 3.12.12 para os testes da central e 3.14.10 para a Issue #1, SQLite 3.46.1. Dados fictícios e ambiente descartável. Sem conta, API paga ou sistema empresarial.

| Artefato | SHA-256 |
| --- | --- |
| Fixture | `ef96400361338d08e84801d7c2b63c34f5a11a37e99acca7bab8f936f9677aba` |
| Executor mínimo | `501b54ef9c03eaa59061d704b0894f15c89c24a55a51d4d8079f656e004038cf` |
| WOLF.pyzw | `6494ddbc74030f949a04935229eb6545b484f6937fb16ebc5f4ba9c412796945` |
| Kit comum, 7 arquivos | `60433c0ce679889d1d7f037e4c9f13cba0e870feae3821466def466524be47ec` |
| Laboratório, 55 arquivos | `342de1512a524770a7436549e55184b81e848f420354ad8d79ee29cd76dcae3b` |
| Demonstração portátil, 45 arquivos | `75a106f567858f1fdcf4647d7f811b2435d4296f5c383099584f806d3e4bdc25` |

Na raiz da cópia de estudo com Docker Linux e imagens de teste já disponíveis, execute os roteiros abaixo. Para as provas de migração e disputa, use o aplicativo indicado extraído do kit anterior. Os [detalhes da avaliação](../pesquisa/avaliacao-treino.md) incluem o procedimento dos lotes C e D.

```powershell
python -I -B -S ensaios/hermes_001/comparar.py --modes A
python -I -B -S ensaios/hermes_001/comparar.py --modes A --loss-only
python -I -B -S ensaios/hermes_001/perdas_seguidas.py
python -I -B -S ensaios/validar.py --comparar
python -E -s -B -S -m unittest -v tests.test_treinos tests.test_treino_modelos tests.test_cifra tests.test_cofre tests.test_copia tests.test_distribuicao tests.test_kit_laboratorio
python -I -B -S ensaios/cortes_treino.py
python -I -B -S ensaios/cortes_equipes.py --consultas --triagem
python -I -B -S ensaios/cortes_conferencia.py
python -I -B -S ensaios/cortes_encadeados.py
python -I -B -S ensaios/disputa_revisoes.py --anterior WOLF-0.10.0.pyzw
python -I -B -S ensaios/migracao_execucao.py WOLF-0.11.0.pyzw
python -I -B -S ensaios/verificar_demo_treino.py
python -I -B -S ensaios/verificar_demo_treino.py --zip
python -I -B -S scripts/empacotar.py WOLF-0.12.0.zip
python -I -B -S ensaios/verificar_kit.py WOLF-0.12.0.zip
python -I -B -S ensaios/empacotar_laboratorio.py WOLF-0.12.0-laboratorio.zip
```
