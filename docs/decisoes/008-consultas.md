# Decisão 008 · Consultas sobre valores recuperados

**Estado — proposta** · 12/12/2026 · WOLF 0.6.0 · Base `c7f533f` com alterações locais.

## Problema e decisão

O SKU-006 aparece com 2 no [lote atual](../../fixtures/catalogo-revisao.csv). O [anterior](../../fixtures/catalogo-exemplo.csv) não tem valor. A [base mais antiga](../../fixtures/catalogo-base.csv) mostra 8. A comparação habitual identifica a recuperação, mas deixa a queda fora dos alertas. Qual parte do ganho vem da informação histórica e qual vem de usar mais agentes?

Manter a coleta do [executor mínimo](001-executor.md) e as [equipes versionadas](007-equipes.md). Permitir uma referência adicional por rodada, mediante seleção do operador. A [pergunta de produto do OpenBot](../pesquisa/openbot.md#colaboração-observada-na-documentação-da-segunda-revisão) orientou a ligação entre quem pede e quem responde. O código foi desenvolvido no WOLF. Nenhum componente, ativo ou prompt do OpenBot entrou no aplicativo.

Na [amostra sintética](../pesquisa/avaliacao-consultas.md), acrescentar o histórico a uma regra simples ou à equipe deu o mesmo resultado. A dupla tornou verificáveis os pedidos e as respostas por especialista, com custo de tempo e persistência. A proposta mantém essa opção para revisões que exijam rastreabilidade por papel. Não há evidência de que um agente adicional aumentaria a precisão.

| Mesmo conjunto de 24 IDs e 12 incidentes | Acertos em incidentes | Falsos positivos | Omissões | Mediana em quatro rodadas |
| --- | ---: | ---: | ---: | ---: |
| Regra direta, dois relatórios | 5 | 2 | 7 | 109,158 ms |
| Equipe local, dois relatórios | 5 | 2 | 7 | 190,174 ms |
| Regra direta, três relatórios | 9 | 4 | 3 | 119,962 ms |
| Equipe local, três relatórios | 9 | 4 | 3 | 270,990 ms |

Os tratamentos usaram Cadastro e Limiar em Windows. O controle direto do ensaio não grava uma rodada. Com histórico, a sensibilidade passou de 41,7% a 75,0% e a precisão caiu de 71,4% a 69,2%. Os rótulos são artificiais e as repetições medem tempo. Não demonstram superioridade em outros conjuntos de dados.

## Como ocorre a troca

1. A [fila](../../packages/orchestration/fila.py) restringe a escolha a outro relatório aprovado, da mesma organização, projeto e modalidade. O operador verifica ordem e unidade. O formato de entrada não traz datas de observação. A base, os pedidos das missões, a versão da equipe e a rodada ficam vinculados por resumos criptográficos.
2. A [revisão](../../packages/agents/analise.py) reserva uma tentativa. Integridade vê referências locais e qualidades. Se o valor voltou depois de ausência ou falha, pede conferência. A lista de pedidos e o recibo do especialista entram no mesmo commit. Um item novo no catálogo não conta como recuperação.
3. O [coordenador](../../packages/orchestration/consultas.py) usa o identificador para localizar cada referência pedida. Um histórico ausente, com falha ou sem o item fica como `sem_base`. Se existe par de números, inclusive zero, ele segue para Variação sem o identificador original. Variação recebe dois conjuntos separados, para preservar a distribuição estatística de cada período.
4. O [contrato de análise](../pesquisa/dialogo.md) exige uma resposta para cada referência encaminhada. A reserva de Variação cobre os dois conjuntos. As respostas e o seu parecer são gravados juntos. O cálculo determinístico é conferido em memória antes da aceitação. A restauração valida vínculos, cobertura e sequência sem reenviar o trabalho.
5. Na [mesa](../pesquisa/painel-consultas.md), o supervisor vê o pedido e a resposta na mesma linha. Os alertas históricos identificam a base e mantêm a qualidade do lote anterior. A [exportação aprovada](../../packages/core/arquivos.py) preserva esses campos. Respostas sem alerta continuam disponíveis em Consultas. As mudanças não selecionadas seguem visíveis para inclusão manual.

Trata-se de uma troca estruturada com dois responsáveis fixos. A resposta volta à rodada que originou o pedido e o coordenador reúne os dois pareceres. Não há conversa livre, ferramentas escolhidas pelos agentes, reatribuição automática nem nova chamada ao remetente. A validação usa os mesmos cálculos locais que os especialistas. Os resumos detectam divergências, mas uma pessoa que controla todos os arquivos pode alterá-los.

## Recuperação verificada

Docker Linux com a [imagem fixada no repositório](../../ensaios/validar.py), Python 3.12.12 e SQLite 3.46.1. Cada retomada abriu a mesma pasta e o mesmo volume do corte, em outro contêiner sem rede. Os scripts conferiram a saída 137 e descartaram os volumes criados para os testes. Os instantes da fonte são simulados.

### Cinco quedas na mesma missão

O [ensaio encadeado](../../ensaios/cortes_encadeados.py) repetiu a sequência com uma base numérica e com uma base na qual o quinto item já havia falhado. O projeto beta manteve 81 no primeiro item e recusou os pedidos de alpha, que manteve 4. Os dois projetos usaram os mesmos códigos de relatórios e de equipe.

| Corte | Condição verificada na retomada |
| --- | --- |
| Antes de persistir a resposta 429 do quinto item | Os quatro primeiros itens já estavam confirmados. O quinto consumiu apenas três tentativas, nos instantes 10, 14 e 17. O lote parcial terminou com 12 leituras e dez registros, sem quarta chamada. |
| Depois do commit de Integridade | O relatório atual já tinha recuperado o item. A solicitação persistiu. Integridade não foi chamada outra vez. |
| Depois do retorno de Variação e antes do recibo | A rodada ficou incerta. O despacho automático foi recusado. O ensaio simulou a decisão de supervisão e usou a última tentativa no processo alternativo. |
| Depois do commit de Variação | A consolidação dispensou novas chamadas. As três reservas permaneceram contabilizadas. |
| Depois do commit da aprovação | A reabertura mostrou uma aprovação e uma consolidação. O reenvio devolveu a mesma rodada. Uma ordem extra de processamento foi recusada. |

Com a base numérica, a recuperação de 1 após a falha foi comparada com 1 e ficou `respondida` com `sem_alerta`. Com falha também na base, o resultado foi `sem_base`, sem motivo numérico. Em ambos os casos o supervisor continuou vendo o item recuperado em Outras mudanças. Um cálculo sem recibo pode ter ocorrido duas vezes. Nenhuma confirmação exigiu nova leitura da fonte.

### Cortes independentes e migração

O [ensaio de equipes](../../ensaios/cortes_equipes.py) testou cinco momentos para cada especialista em projeto protegido, com e sem base. Antes da reserva o saldo não mudou. Depois da reserva, após o retorno e antes do commit do parecer, foi necessária uma decisão do supervisor. Depois do commit o WOLF pulou o especialista. As dez rodadas com histórico terminaram com uma resposta e cinco achados. As dez sem histórico tiveram quatro achados. Cada caso com base preservou as 30 leituras originais.

A [migração da 0.5.0](../../ensaios/migracao_consultas.py) retomou uma rodada existente sem base. Um corte simulado antes do commit de criação da rodada histórica manteve o índice protegido na versão 4. Depois do commit a versão passou a 6 e a aplicação anterior recusou o índice sem modificá-lo. Em projetos abertos, a transição correspondente é de 3 para 5. O uso da base é escolhido novamente a cada rodada. Foram verificadas também as migrações da [0.2.0](../../ensaios/migracao_local.py), [0.3.1](../../ensaios/migracao_acessos.py) e [0.4.0](../../ensaios/migracao_times.py).

O [teste do ZIP](../../ensaios/verificar_kit.py) recuperou uma cópia cifrada com a solicitação de Integridade pendente, executou Variação e exportou cinco achados com uma tentativa restante. Os quatro roteiros Tk passaram separadamente. A ficha do [painel](../pesquisa/painel-consultas.md) descreve a falha observada em um experimento com múltiplas raízes Tk no mesmo interpretador. O uso normal mantém uma janela principal.

### Resultados da distribuição 0.6.0

| Verificação | Resultado |
| --- | --- |
| Windows | 242 aprovações em 243 testes na suíte. O [teste de vínculo físico](../../tests/test_copia.py) foi omitido por restrição do ambiente. A repetição individual em diretório temporário com suporte a vínculos passou. |
| Linux | 233 aprovações em 243 testes. Os dez casos de cifra e cofre exclusivos do Windows ficaram de fora. |
| [Revisões sem catálogo de equipes](../../ensaios/cortes_analise.py) | Oito cortes no projeto aberto e oito no protegido. As etapas confirmadas não foram repetidas e as 16 rodadas conservaram os quatro achados. |
| [Central](../../ensaios/cortes_central.py) | Seis cortes. Antes do commit houve uma leitura adicional para o item sem confirmação. Após o commit foram dez leituras para dez itens. A falha permanente encerrou com três tentativas e resultado parcial. |
| [Missão integrada](../../ensaios/cortes_missao.py) | Dez cortes. As duas interrupções antes do recibo de revisão mantiveram o estado incerto. As oito demais terminaram com uma consolidação. |

Somados aos 20 cortes de equipes e aos dez encadeados, foram **62 interrupções forçadas**. A contagem inclui os desfechos incertos previstos no contrato. As [verificações de consultas](../../tests/test_consultas.py) cobrem também recusa de bases indevidas, cancelamento, resposta omitida, troca por prazo, preservação do zero, restauração e rejeição de um recibo de outra rodada. O guia e os três arquivos de exemplo foram conferidos no pacote. Duas gerações consecutivas produziram bytes idênticos.

## Reprodução

Use uma cópia temporária sem credenciais. A suíte do Windows usa Python 3.12.10, Tk 8.6 e SQLite 3.49.1. A suíte Linux e os cortes usam a imagem local já conferida. Para migrar, forneça os aplicativos das versões correspondentes. Execute os comandos separadamente, com um destino novo para o ZIP.

```powershell
python -E -s -B -S -m unittest
python -I -B -S ensaios/validar.py --comparar
python -I -B -S ensaios/avaliar_consultas.py
python -I -B -S ensaios/cortes_encadeados.py
python -I -B -S ensaios/cortes_equipes.py --consultas
python -I -B -S ensaios/cortes_equipes.py
python -I -B -S ensaios/cortes_analise.py --protegida
python -I -B -S ensaios/cortes_analise.py
python -I -B -S ensaios/cortes_central.py
python -I -B -S ensaios/cortes_missao.py
python -I -B -S ensaios/verificar_janela.py
python -I -B -S ensaios/verificar_acessos.py
python -I -B -S ensaios/verificar_times.py
python -I -B -S ensaios/verificar_consultas.py
python -I -B -S scripts/empacotar.py WOLF-0.6.0.zip
python -I -B -S ensaios/verificar_kit.py WOLF-0.6.0.zip
python -I -B -S ensaios/migracao_local.py WOLF-0.2.0.pyzw
python -I -B -S ensaios/migracao_acessos.py WOLF-0.3.1.pyzw
python -I -B -S ensaios/migracao_times.py WOLF-0.4.0.pyzw
python -I -B -S ensaios/migracao_consultas.py WOLF-0.5.0.pyzw
```

| Distribuição Windows | SHA-256 |
| --- | --- |
| WOLF-0.6.0.zip | `8889475f69e398f4f7ca8ee7707966a93752ccbd703f3ac79fd1c4ee53af94f5` |
| WOLF.pyzw | `70970ca262a623d0067e54d761ac97d2b2bdd70e42cadc3980f6f49686536c78` |

O [projeto de treino](../../ensaios/preparar_demonstracao.py) usa o mesmo aplicativo, cria dados locais em uma nova pasta e simula as aprovações de preparação. Uma cópia foi aberta na interface a partir de Revisões. A segunda rodada exibiu o pedido pendente, executou Variação e mostrou os cinco achados. O ZIP de distribuição contém apenas programa, iniciador, guia, três CSVs sintéticos e manifesto.

## Limites

O SQLite em uso continua em claro. O processo local compartilha as permissões do usuário. As regras não são modelos de IA. O agente ACP é o agente de teste do WOLF. A série não conectou o Hermes por ACP, não acessou contas de provedores, nem usou dados empresariais. Ainda faltam avaliação com outros perfis, medição do esforço humano para revisar os falsos positivos e validação de interoperabilidade com runtimes separados.
