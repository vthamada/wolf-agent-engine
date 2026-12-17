# Decisão 004 · Central de missões local

**Estado — proposta** · 12/12/2026 · WOLF 0.2.0 · [Critérios da Issue #1](../estudo-001.md) · [Guia de uso](../guia-local.md)

## Decisão e alcance

Manter o [executor A](001-executor.md) para leituras estruturadas. Oferecer a operação de uma fila local no [Windows](../../apps/desktop/janela.py) e no [terminal](../uso-terminal.md). A primeira atividade útil é conferir duas versões de um catálogo fictício. Toda execução termina no computador do operador. As ações de agentes e provedores nos exemplos são simulações. A aprovação libera um relatório local e as propostas para revisão humana.

O [mapa das 16 referências](../pesquisa/README.md) descreve o que foi avaliado. A [comparação anterior com Hermes Agent v1.0.2](001-executor.md) teve medianas de 2,38 s e 25,7 MiB para A e de 29,04 s e 198,6 MiB para o adaptador BR, na consulta delimitada e com provedor simulado. Essa medição não inclui a central gráfica. Mantivemos o Hermes como candidato para interpretação. A [documentação do OpenBot](../pesquisa/openbot.md) orientou a separação de perfis e a transferência de responsabilidade. O OpenBot não foi executado. Não há base para um ranking geral dos projetos.

## Como funciona

| Necessidade | Mecanismo | Limite |
| --- | --- | --- |
| Retomar o trabalho | [Fila](../../packages/orchestration/fila.py) por organização e projeto. A entrada fica no índice, com prioridade, dependência e prazo. Um escritor coordena o projeto. Cada missão tem seu próprio SQLite. | Abertura de projeto depende dos arquivos locais e de um relógio sem regressão. A prioridade não interrompe uma ação já iniciada. |
| Evitar decisões sobre dados trocados | O resumo da entrada inclui IDs externos, valores, perfil de triagem e demais opções. A [missão](../../packages/missions/fluxo.py) usa esse resumo na identidade persistida e nos pedidos de cada revisão. | A identificação vincula o conteúdo e a etapa. A autorização do operador depende da conta do sistema operacional. |
| Preservar resultados | O [executor](../../wolf_engine.py) reserva a tentativa antes de ler. O resultado e o desfecho da tentativa ficam na mesma transação. A supervisão reconstrói o relatório a partir dos recibos. | Uma leitura anterior ao commit pode ser repetida. Um efeito externo irreversível exigiria reconciliação própria. |
| Respeitar limites | [Cota dos exemplos](../pesquisa/cotas.md) de 30 consultas a cada dez segundos por projeto. Uma reserva pendente bloqueia a vaga. Reconciliação conserva o gasto e aplica uma espera. A revisão pode gastar até três unidades simuladas. | Os CSV não consomem cota de provedor. Os valores dos exemplos não representam preços. |
| Coordenar responsáveis | [Equipe de exemplo](../pesquisa/equipe.md) com perfis independentes, duas análises, transferência e consolidação. A [reconciliação](../pesquisa/reconciliacao.md) usa recibo do provedor simulado para recuperar a confirmação. | Os agentes trocam referências tipadas em um processo local. A avaliação não mede raciocínio de modelos reais. |
| Conferir catálogos | [Importação e exportação](../../packages/core/arquivos.py), [comparação de versões](../pesquisa/comparacao.md) e [triagem de catálogo](../pesquisa/prova-010.md) fora do executor. Um CSV só usa a rota determinística. | Formato simples, até 5.000 IDs. Valores incompatíveis com o formato são recusados. Não há gravação de preço, estoque ou anúncio. |
| Recuperar o projeto | [Cópia consistente e restauração](../recuperacao.md) com conferência de escopo, inventário de bancos e integridade. | A recuperação exige cópia confiável e raiz vazia. A pasta não é criptografada pelo aplicativo. |

## Verificações da versão

Foram utilizados apenas dados sintéticos. A [fixture](../../fixtures/estudo-001.json) permanece com SHA-256 `ef96400361338d08e84801d7c2b63c34f5a11a37e99acca7bab8f936f9677aba` nesta cópia. Para repetir a partir de uma cópia descartável, sem contas ou credenciais, execute com Python 3.12. Os quatro primeiros comandos usam o Docker Linux local. A imagem de Python 3.12.12 já precisa estar disponível. A prova gráfica também exige Tk.

```powershell
python -I -B -S ensaios/validar.py --comparar
python -I -B -S ensaios/docker_001.py
python -I -B -S ensaios/cortes_missao.py
python -I -B -S ensaios/cortes_central.py
python -I -B -S ensaios/verificar_janela.py
python -I -B -S ensaios/carga_local.py
```

**Suíte.** Os [114 testes](../../ensaios/validar.py) passaram em 92,195 s com Python 3.12.12 e SQLite 3.46.1, raiz somente leitura, usuário sem privilégios, sem rede externa, 1 CPU e 128 MiB. Incluem os [critérios originais](../../tests/test_wolf_engine.py), [fila](../../tests/test_fila.py), [arquivos](../../tests/test_arquivos.py), [cópia](../../tests/test_copia.py) e [distribuição](../../tests/test_distribuicao.py). A [prova da missão integrada](../../ensaios/cortes_missao.py) passou nos cinco pontos de interrupção de cada adaptador. A queda antes do recibo do revisor preservou o estado incerto, sem consolidação. Depois da gravação do recibo, a reconciliação concluiu a missão uma única vez.

**Executor isolado.** A repetição em Docker Engine 29.8.1 dos 12 testes de A e dos cortes da [prova original](../../ensaios/docker_001.py) passou. Os 12 testes fazem parte dos 114 da suíte. Nos três lotes transitórios houve 11 leituras por lote e nenhuma nova consulta no reenvio. A prova que derruba o processo a cada um dos três retornos 429 registrou chamadas nos segundos 0, 4 e 8, 12 leituras no total e um resultado parcial. Esse cenário difere do corte único do aplicativo abaixo. Depois dos testes, não restaram volumes com as etiquetas das duas séries.

**Aplicativo distribuído.** O [teste do pacote](../../ensaios/cortes_central.py) monta apenas o aplicativo e o verificador. Cada cenário abre um diretório independente no volume da prova, encerra o processo no quinto item com SIGKILL e inicia outro contêiner usando o mesmo volume. O relógio lógico começa em zero e reinicia a execução no segundo 1. Todos os casos produziram dez IDs únicos, uma consolidação e nenhuma releitura de item já confirmado.

| Interrupção | Confirmados antes da retomada | Instantes de consulta a i05 | Leituras ao todo | Resultado |
| --- | ---: | --- | ---: | --- |
| Reserva antes da chamada | 4 | 4 | 10 | Completo após reconciliação da cota |
| Antes do commit do valor | 4 | 0, 1 | 11 | Completo, repetiu só a leitura sem confirmação |
| Após o commit do valor | 5 | 0 | 10 | Completo |
| 429 transitório antes da gravação na missão | 4 | 0, 4 | 11 | Completo |
| 429 permanente antes da gravação na missão | 4 | 0, 4, 7 | 12 | Parcial, falha explícita em i05 |
| 429 permanente após a gravação na missão | 4 | 0, 3, 6 | 12 | Parcial, falha explícita em i05 |

A cota pode ter recebido o 429 antes do SQLite da missão. Nessa janela, a recuperação do item sem desfecho aplica três segundos conservadores a partir da reabertura. Quando o prazo estava salvo na missão, ele foi respeitado desde a primeira chamada. A segunda missão do projeto fez zero leituras enquanto bloqueada. No terceiro 429, a cota coletiva ainda adiou os itens seguintes por três segundos. Não houve quarta tentativa.

**Comparação dos modos.** O [simulador](../../ensaios/sistema.py) alternou três modos com dois adaptadores, três rodadas por par. Os tempos em milissegundos abaixo medem a simulação integrada em diretório temporário no contêiner. Excluem abertura da janela, criação do contêiner, espera real da fonte e latência externa.

| Modo | Direto, três rodadas | Eventos, três rodadas | Chamadas simuladas por rodada | Mensagens entre agentes |
| --- | --- | --- | ---: | ---: |
| Determinístico | 32,10 / 34,44 / 35,38 | 32,49 / 32,85 / 32,89 | 0 | 0 |
| Central | 32,45 / 34,29 / 32,65 | 32,61 / 33,54 / 32,68 | 1 | 0 |
| Delegado | 30,51 / 33,62 / 31,37 | 35,17 / 34,75 / 33,20 | 1 | 2 |

Todas as 18 rodadas fizeram 11 consultas e duas intervenções de supervisão. O adaptador de eventos descartou 11 entregas repetidas por rodada. A decisão pelo modo determinístico decorre da cobertura e da ausência de chamadas adicionais. As diferenças de tempo nesta série curta não demonstram ganho sistemático.

## Experiência no Windows

O [fluxo gráfico](../../ensaios/verificar_janela.py) foi exercitado com Python 3.12.10, Tk 8.6 e SQLite 3.49.1, inclusive carregando os módulos do aplicativo empacotado. O teste acionou os controles numa janela de teste, simulou os seletores de arquivos e a decisão do operador, exportou, comparou, pausou, transferiu, consolidou, salvou e restaurou o projeto. A reabertura preservou cinco missões e a dependência bloqueada. A comparação dos dois exemplos encontrou uma entrada, uma saída, uma ausência, uma recuperação, uma mudança para zero, um aumento, uma diminuição e quatro itens iguais.

Na [prova de carga](../../ensaios/carga_local.py), uma pausa após o centésimo item foi seguida da remoção do arquivo sintético de entrada e da reabertura da fila. Foram observadas 5.000 leituras, 5.000 IDs únicos exportados, 4.000 valores conhecidos, incluindo 364 zeros, e 1.000 ausências. O lote foi conferido sem modelo. A execução final levou 180,42 s, incluindo persistência e exportação, com outros testes simultâneos. É uma referência de capacidade funcional, sem garantia de latência.

A revisão independente reproduziu uma aprovação indevida entre duas raízes com o mesmo código e os mesmos números, mas IDs externos diferentes. Os [testes de regressão](../../tests/test_arquivos.py) verificam a recusa de pedidos e bancos trocados, inclusive ao mudar apenas o perfil. Também verificam que dois decimais que seriam arredondados não entram no projeto e que uma falha na exportação não publica um CSV incompleto.

O [empacotador](../../scripts/empacotar.py) inclui apenas arquivos enumerados. O ZIP foi gerado duas vezes com bytes idênticos na máquina de teste. SHA-256 desta distribuição em Windows, sem assinatura de editor, `273450c5c66d21ecf38dcfd058ad4dba157592829245b3c2a591cd64084cb9a6`. Outra codificação de fim de linha ou biblioteca de compressão pode alterar o resumo.

## Condições para avançar

1. Homologar separadamente cada provedor, modelo, licença, autorização empresarial, política de dados, limites e custo por missão. Uma falha após despacho deve ser reconciliável antes de repetir uma chamada faturável.
2. Antes de liberar informações empresariais, validar identidades, isolamento entre usuários, acesso aos arquivos, retenção de dados e restauração a partir de cópia protegida. Os testes atuais cobrem processos locais cooperantes e dados sintéticos.
3. Medir a qualidade dos pareceres com casos cegos e gabarito independente. Exigir benefício sobre a verificação simples sem perda nos seis critérios da Issue #1. A aplicação inicial da Nova Estrela continuará separada do núcleo.
