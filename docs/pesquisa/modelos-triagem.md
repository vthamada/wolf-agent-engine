# Como o WOLF sugere a prioridade de um achado

**Proposta · 12/12/2026 · WOLF local 0.8.0 sobre `c7f533f` com alterações locais.**

## Quando usar

Uma pessoa que só pode conferir parte de um lote precisa saber quais alertas examinar primeiro. A [extensão de triagem](../../extensions/local/triagem.py) sugere prioridade `alta` ou `normal` para cada achado do especialista. Os dois níveis continuam na revisão e exigem a mesma decisão humana. A [avaliação independente](avaliacao-triagem.md) verifica a utilidade dessa ordem sob um orçamento de dez conferências.

Quando a equipe conhece o critério de impacto, a regra explícita facilita a conferência e a reprodução. Os classificadores permitem experimentar como decisões históricas incompletas ou divergentes influenciariam a ordem. Neste ensaio os exemplos de treinamento foram escritos à mão e são todos fictícios.

| Opção | Como decide entre alta e normal |
| --- | --- |
| `regra:impacto` | Em Integridade, alta para falha atual ou perda de um valor conhecido. Em Variação, alta para passagem a zero, inversão de sinal ou queda de pelo menos 70% em relação ao módulo do valor de referência. |
| `bayes:padrao` | Alta se a probabilidade estimada pelo modelo de Bayes atingir 1/2. |
| `bayes:cauteloso` | Exige pelo menos 2/3 no mesmo modelo. Pode deixar um caso crítico mais abaixo na fila. |
| `vizinhos:k3` | Alta se a maioria dos três exemplos mais próximos tiver prioridade alta. |
| `vizinhos:k5` | Repete a votação com cinco exemplos. |

Os dois algoritmos de classificação e a regra são locais e usam somente a biblioteca padrão do Python. O módulo não carrega pesos externos, credenciais, ferramentas ou instruções de outros projetos. Não há LLM ou chamada a uma API. Os nomes dos métodos não definem o transporte do agente.

## Contrato e limites dos dados

A função `classificar` recebe a etapa, as [linhas de evidência](../../extensions/local/analistas.py), os achados e, em Variação com [base histórica](../../packages/orchestration/consultas.py), as consultas e respostas. O coordenador deve validar os pareceres antes da classificação. A triagem verifica forma, referência, compatibilidade básica do motivo, duplicações e cobertura das respostas históricas. Não recalcula as regras de detecção nem descobre um achado omitido da lista principal.

- **Integridade** recebe as qualidades anterior e atual sem números. Usa o motivo e a qualidade anterior como atributos. O motivo precisa corresponder à situação atual. Uma falha de consulta permanece distinta de uma resposta sem valor.
- **Variação** só aceita pares de números conhecidos. Uma consulta usa o valor da base no lugar da referência anterior ausente ou com falha. A prioridade de quem deixou de ser zero é normal pela regra. Transições de zero e mudanças de sinal são categorias próprias, sem divisão. Para os outros pares, o segundo atributo é `100 × (atual − referência) / |referência|`, calculado com frações a partir da representação decimal, truncado em direção a zero e limitado ao intervalo de −100 a 100. Isso preserva o limite inclusivo de −70%. O modelo perde distinções entre magnitudes na região saturada.
- Há no máximo dez mil referências por despacho, somando consulta e lote principal. A referência opaca só serve para associar o resultado ao item. O retorno inclui unicamente `ref` e `prioridade`, em ordem de referência. A resposta histórica `sem_alerta` precisa constar na entrada e não gera sugestão. Uma mesma combinação de atributos usa a mesma estimativa dentro do despacho. O módulo não conserva essa memória entre chamadas.

## Origem e explicação das estimativas

O treinamento da extensão está identificado pelo SHA-256 `3898aafd1bf5e45b826d9c2c7694ec95b93fd4e0b4e6ea770d70e549f78c033e` do módulo. As duas tabelas agrupam exemplos repetidos e contam votos altos e normais separadamente. Integridade tem 56 exemplos, 28 de cada nível. Variação tem 64 exemplos, 25 altos e 39 normais. O módulo não lê os rótulos do verificador nem aprende automaticamente com as aprovações do projeto. A hipótese de prioridade foi compartilhada antes do ensaio. O conjunto de treino ficou fixo antes de consultar o gabarito independente.

**Bayes categórico.** O cálculo parte da frequência de cada classe. Multiplica essa frequência pelas verossimilhanças do motivo e do segundo atributo condicionadas à classe. Usa suavização de Laplace com uma ocorrência adicional por categoria. Em Variação há onze faixas numéricas obtidas pela divisão inteira por 20, além da categoria sem razão. Se o item estava sem valor e agora a consulta falhou, os pesos de Integridade estão na proporção 85 para 44. A estimativa de alta é 85/129. O método padrão sugere alta e o cauteloso sugere normal. A independência entre atributos é uma aproximação. Essa estimativa não mede risco comercial calibrado.

**Vizinhos.** A distância soma 20 por diferença categórica e a diferença absoluta em pontos percentuais quando os dois atributos são numéricos. Exemplos à mesma distância dividem proporcionalmente os lugares restantes. Um empate de votos resulta em prioridade normal. Na passagem de 200 para 58, a queda de 71% se aproxima de três exemplos com queda de 72%. Dois deles receberam prioridade alta. Com cinco vizinhos entram dois exemplos de queda de 65% com prioridade normal. A escolha de três vizinhos sugere alta e a de cinco sugere normal.

## Verificação

Os [11 testes específicos](../../tests/test_triagem.py) passaram em Python 3.12.10 no Windows em uma cópia temporária sem perfil pessoal. Incluem o limite de 70% e valores adjacentes, pares negativos, zeros, ponto flutuante extremo, empate entre vizinhos, alteração de identificador, recusa de entradas indevidas, respostas históricas e o limite de dez mil itens. Para repetir em uma cópia descartável do repositório com o ambiente isolado, execute o comando abaixo.

```powershell
python -E -s -B -S -m unittest -v tests.test_triagem
```

Os testes verificam o cálculo e o contrato. Os dados fictícios e o pequeno espaço de atributos não demonstram generalização para catálogos reais. Antes de sugerir uma política de operação, será necessário avaliar incidentes rotulados fora do treino, custo da revisão, falsos negativos e estabilidade por projeto.
