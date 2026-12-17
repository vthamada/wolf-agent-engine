# Avaliação após a conferência do supervisor

**Proposta · WOLF 0.9.0 · 12/12/2026**

Qual combinação de métodos teria colocado mais achados de prioridade alta no início de uma revisão já encerrada? O [avaliador](../../packages/orchestration/avaliacao.py) usa a marcação final do supervisor como referência **daquela rodada**. Acreditar que uma escolha funcionará melhor em outras missões exige evidência em novas rodadas.

## Como consultar

Na [fila](../../packages/orchestration/fila.py), a operação `avaliar_triagem` exige acesso de leitura, rodada explícita, conferência completa e aprovação. Inclui as escolhas humanas para os achados adicionados manualmente. Uma aprovação sem conferência não gera rótulos retroativos. O exemplo considera um projeto aberto com os dois relatórios e a rodada já conferida e aprovada. Use a mesma pasta da central.

```powershell
$r = python -I -B -S wolf.py --pasta $pasta avaliar-triagem exemplo revisao --rodada 2 --limite 3 | ConvertFrom-Json
$r.original
$r.registrada
$r.combinacoes | Format-Table integridade, variacao, altas_no_topo, acertos_altas, falsos_positivos, falsos_negativos, sem_classe, falhas
```

A fila valida o histórico e as referências antes de entregar os dados. O avaliador usa os achados já consolidados, duas projeções específicas e a lista de consultas históricas. Uma consulta respondida sem alerta participa como entrada de Variação. Quando faltam números na base, nenhum valor é inventado. As [regras dos especialistas](../../extensions/local/analistas.py) não são reexecutadas. A operação preserva a aprovação, os recibos e a seleção vigente da equipe.

A [triagem](../../packages/orchestration/prioridades.py) recebe cópias com referências opacas, as evidências permitidas e o motivo de cada achado automático. Identificadores externos, usuário, sugestões anteriores, inclusões manuais e decisões humanas ficam fora dos argumentos dos métodos. A avaliação não treina modelos nem dispara chamadas externas. Ela calcula uma vez cada um dos [cinco métodos](../../extensions/local/triagem.py) por etapa, totalizando dez chamadas quando todas cabem no prazo. Acrescenta a opção desligada de cada lado e combina as respostas em 36 duplas. Os totais incluem os achados manuais, sempre sem sugestão automática.

## Como interpretar

- **Original** mantém a ordem de consolidação, sem sugerir prioridades. **Registrada** usa a classificação efetivamente gravada, inclusive uma falha ou perda de prazo. As 36 combinações usam o código atual e podem divergir do registro.
- `altas_no_topo` conta as prioridades humanas altas nas primeiras `topo` posições. O topo é o menor entre o limite escolhido e o número de achados. A API e o terminal usam dez por padrão e aceitam inteiros de 1 a 10.000. Se a lista inteira cabe no topo, esse indicador perde poder de comparação. Empates preservam a ordem de consolidação.
- `acertos_altas` conta sugestões altas confirmadas pela supervisão na fila inteira. Dividir por `altas_humanas` fornece a cobertura, quando há pelo menos uma prioridade humana alta. Uma sugestão alta para um normal é falso positivo. Uma sugestão normal para uma alta é falso negativo.
- `sem_classe` conta todas as ausências de sugestão. Subtraia `manuais` para obter as automáticas sem classificação. A mesma relação vale entre `altas_sem_classe` e `altas_manuais`. Os acertos de altas, falsos negativos e altas sem classe somam o total de altas humanas.
- `falhas` identifica as etapas sem resposta válida ou fora do prazo. Uma falha descarta toda a sugestão daquela etapa e preserva a outra. Os métodos locais compartilham 60 segundos, conferidos antes e após cada chamada. Um método em execução pode ultrapassar o prazo até retornar.

A ordem põe combinações com falha no fim. Nos dois grupos, prioriza mais altas no topo, mais acertos de altas, menos falsos positivos e menos achados sem classe, nessa sequência. Empates completos preservam a ordem do catálogo. A primeira linha não altera a equipe. O supervisor pode ter visto as sugestões ao classificar, e a preferência observada pode refletir essa exposição. A prova não mede efeito de uma decisão comercial nem detecta omissões compartilhadas por todos os pareceres.

## Evidência local

Windows com Python 3.12.10 e SQLite 3.49.1, em pasta temporária e ambiente reduzido. Os [dez testes](../../tests/test_avaliacao.py) passaram. Na raiz de uma cópia descartável sem credenciais, use o comando abaixo.

```powershell
python -E -s -B -S -m unittest -v tests.test_avaliacao
```

- A comparação com o [gabarito sintético](avaliacao-triagem.md) conferiu as 36 duplas nas quatro ordens da mesma amostra de 30 achados. As 144 comparações coincidiram em altas no topo, acertos de altas, falsos positivos e negativos, ausências de classe e altas sem classe. Os classificadores são compartilhados entre as provas. A comparação verifica a reconstrução dos dados e a pontuação.
- O exercício em SQLite criou cinco rodadas com os três catálogos sintéticos. A primeira usou perfis avulsos. As quatro versões da equipe usaram triagem desligada, regra de impacto, três vizinhos e Bayes padrão. Cada rodada incluiu um achado manual e alternou prioridades humanas por posição para testar a contagem. A fila foi reaberta a cada aprovação. As 15 consultas a rodadas anteriores e atuais recuperaram a classificação registrada entre as 36 combinações, sem falhas e sem alterar o estado aprovado.
- A troca de todas as prioridades humanas por normais preservou os argumentos das dez chamadas. O ensaio também cobriu empates, ausência de achados, respostas incompletas, exceção, prazo vencido, referências trocadas, aprovação ausente e conferência pendente.

Em medição adicional, construímos projeções sintéticas diretamente em memória, alternando alta e normal por posição. Medimos somente `avaliar` com limite dez. Cada linha mostra três repetições, sem leitura do SQLite, abertura da janela ou geração dos casos.

| Projeção | Tempos em ms | Mediana em ms |
| --- | --- | ---: |
| 5.000 quedas de 100 × i para 30 × i, com i de 1 a 5.000 | 797,0 · 1.157,7 · 852,9 | 852,9 |
| 5.000 saídas de valores conhecidos seguidas de 5.000 entradas de valores conhecidos | 653,0 · 705,7 · 706,0 | 705,7 |

As duas projeções repetem poucos padrões e favorecem o reaproveitamento local dos atributos dentro de cada chamada. A diferença de métodos e de entradas entre as linhas impede deduzir uma relação de tempo por item. Nas seis medições, as 36 combinações terminaram sem falha e as contagens de classes fecharam.
