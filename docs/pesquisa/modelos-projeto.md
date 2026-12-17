# Treino local por especialista a partir de decisões humanas

**Proposta · WOLF 0.12.0 · 12/12/2026.** Um projeto pode experimentar um critério de prioridade diferente da regra de impacto. O gestor escolhe uma rodada já aprovada, com uma prioridade humana por achado. O [coordenador de treinos](../../packages/orchestration/treinos.py) verifica a origem. A [extensão estatística](../../extensions/local/triagem.py) transforma os exemplos em contagens que ficam separadas por especialista. O projeto continua podendo usar os [métodos originais](modelos-triagem.md).

## O que o classificador aprende

A entrada é uma lista de grupos no formato `[motivo, atributo, altas, normais]`. Cada grupo tem ao menos um voto. O treino conserva decisões conflitantes. Por exemplo, `["ausente", "known", 1, 1]` representa dois casos em que um valor conhecido passou a faltar, com uma marca de cada prioridade. As referências identificam os achados na entrada e são descartadas na agregação. A lista de exemplos exclui identificadores de itens, valores brutos, texto, identidade dos operadores e sugestões automáticas.

| Etapa e observação | Atributo guardado |
| --- | --- |
| Integridade | Qualidade anterior. Uma ausência, uma consulta com falha e um item fora da versão têm categorias diferentes. |
| Variação sem zero ou mudança de sinal | Variação percentual sobre o módulo da referência, truncada em direção a zero e limitada entre −100 e 100. |
| Variação que deixou de ser zero ou mudou de sinal | Sinal do valor atual, `positivo` ou `negativo`. |
| Variação que chegou a zero | Sinal do valor anterior. |

O histórico só contribui com respostas que geraram um achado. As inclusões manuais do supervisor ficam fora das duas etapas. A função `exemplos` recebe as referências com marca alta de toda a rodada e associa apenas as da própria etapa. Entre os achados desta etapa, as referências restantes contam como normais. Isso exige que o chamador tenha verificado a conferência completa. O módulo de estatística, isoladamente, não distingue uma marca normal de um rótulo omitido.

A [detecção](../../extensions/local/analistas.py) permite alta ou queda a partir de 50% em módulo. O modelo robusto compara a variação com a mediana e exige pelo menos 10% em módulo. Um desvio acima da mediana pode ser uma queda. O validador aceita esse caso. Ele rejeita grupos repetidos, fora de ordem, de outra etapa, sem votos ou com atributos impossíveis, contagens negativas, booleanos e totais acima de dez mil. Validar intervalos não prova que um grupo veio do projeto autorizado. A origem e o pedido da revisão são conferidos pelo coordenador.

## Escolha e limites

Os dois níveis precisam ocorrer na etapa utilizada. Vizinhos exige no mínimo três ou cinco observações, conforme o perfil, mesmo quando várias compartilham atributos. Uma etapa vazia ou de classe única pode ser registrada junto de outra elegível. Escolher explicitamente um treino inadequado gera erro. A regra de impacto não aceita treino. Quando a equipe omite o treino, preservam-se as tabelas e a discretização da versão anterior.

Bayes usa as frequências da etapa e suavização de uma ocorrência por categoria. Para Variação, o segundo atributo tem onze faixas percentuais e duas categorias de sinal no modelo do projeto. O modelo original tem uma única categoria sem razão. Vizinhos distribui proporcionalmente os votos empatados na distância de corte. A inferência compartilha o cálculo entre atributos idênticos apenas dentro de uma chamada. Os métodos não atualizam as contagens com as próprias previsões.

Os rótulos podem reproduzir erros da supervisão, desbalanceamento de classes e preferências que mudam entre períodos. Agrupar elimina a identidade do item no modelo, mas uma categoria rara ainda pode revelar uma decisão. As contagens permanecem sujeitas às permissões e à proteção do projeto. Falsos negativos precisam ser medidos em relatórios separados antes de qualquer decisão de uso empresarial. A sugestão não aprova, descarta ou executa um achado.

## Evidência numérica

No Windows, Python 3.12.10, os [15 testes específicos](../../tests/test_treino_modelos.py) e outros 48 testes de triagem, detecção, avaliação e integração passaram na mesma execução. O ensaio usa exemplos sintéticos. Testamos as seis transições que envolvem zero ou mudança de sinal com os dois sinais, os limites decimais adjacentes a 50%, números negativos, extremos finitos, cobertura histórica e as doze combinações válidas de Integridade. Em um teste funcional separado dos dados de treino, as quatro opções treinadas reproduziram as seis prioridades de uma política artificial que favorece aumentos. A regra de impacto favorecia quedas no conjunto escolhido. Esse contraste verifica que as previsões respondem ao treino. A política foi construída para essa demonstração.

Em Variação, o limite estrutural do validador é de 472 grupos. São 102 combinações para alta e queda, 364 para os dois desvios robustos e seis para zero ou sinal. Um único detector pode produzir um subconjunto. O [gerador de carga](../../tests/test_treino_modelos.py) usou duas séries de cinco mil referências com medianas opostas e todas as 370 combinações do robusto. Os 4.744 achados geraram 370 grupos em 9.653 bytes de JSON compacto. O teste contou 370 cálculos de vizinhança. A distância foi calculada contra 370 grupos por previsão distinta, sem expandir as contagens. Outra prova agrupou dez mil achados de Integridade em uma única linha.

| Operação em 10 mil referências | Mediana de cinco passagens, ms |
| --- | ---: |
| Extração dos exemplos | 194,94 |
| Bayes padrão com os dados distribuídos | 231,68 |
| Bayes padrão com os exemplos do projeto | 328,03 |
| Cinco vizinhos com os dados distribuídos | 219,31 |
| Cinco vizinhos com os exemplos do projeto | 371,71 |

A medição usou o relógio monotônico do Python, com carga variável na máquina. Inclui a conferência das entradas e a produção das sugestões. Exclui geração dos dados, detecção, banco, rede e tempo humano. O mesmo lote foi usado para extração e previsão apenas no teste de custo, sem calcular acurácia. O consumo de memória do processo não foi medido. Não houve chamadas de API ou modelos pagos.

## Como reproduzir

Base local `c7f533f` com alterações. SHA-256 da extensão `722357752000d6a82228a2d54a68b2b13f59290c320ec86b4162f6208009cfbc`. Na raiz de uma cópia temporária sem credenciais, com as pastas de perfil e temporários isoladas, use Python 3.12.

```powershell
python -E -s -B -S -X utf8 -m unittest -v tests.test_treino_modelos tests.test_triagem tests.test_analistas tests.test_avaliar_triagem tests.test_avaliacao tests.test_prioridades
@'
from tests.test_treino_modelos import carga, t
from time import perf_counter_ns
from statistics import median
import json, sys
print(sys.version.split()[0],sys.platform)
linhas, achados, opcoes = carga()
def medir(nome, funcao):
    tempos = []
    for _ in range(5):
        inicio = perf_counter_ns()
        saida = funcao()
        tempos.append(round((perf_counter_ns() - inicio) / 1e6, 2))
    print(nome, len(saida), tempos, median(tempos))
    return saida
treino = medir("extracao", lambda: t.exemplos("variacao", linhas, achados, {"r10000"}, **opcoes))
print(len(json.dumps(treino, separators=(",", ":")).encode()))
for escolha in ("bayes:padrao", "vizinhos:k5"):
    for fonte in (None, treino):
        nome = escolha + (" / sintetico" if fonte is None else " / projeto")
        medir(nome, lambda: t.classificar(escolha, "variacao", linhas, achados, treino=fonte, **opcoes))
'@ | python -E -s -B -S -X utf8 -
```

Consulte também a [prova de recuperação do treino](cortes-treino.md).
