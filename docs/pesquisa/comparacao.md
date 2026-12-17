# Comparação local de versões de catálogo

**Prova sintética de 12/12/2026.** A [conferência da trilha 005](prova-005.md) responde quais identificadores ficaram fora do relatório. Para saber o que mudou em um item que continua presente, o [comparador](../../packages/orchestration/comparacao.py) compara a qualidade e o valor de cada evidência em dois lotes aprovados.

## Como usar

Na [fila local](../../packages/orchestration/fila.py), selecione duas missões concluídas da mesma organização e projeto, com códigos distintos. A primeira é a referência anterior. A segunda é a versão que o operador deseja examinar. A ordem é explícita, sem inferência pelo nome ou pela data. Compare dois CSVs importados ou dois exemplos. Cada missão precisa ter uma única consolidação aprovada.

No [terminal](../uso-terminal.md), com a pasta do ensaio em `$p` e duas missões aprovadas com códigos `anterior` e `atual`, execute na raiz do projeto.

```powershell
$r = python -I -B -S wolf.py --pasta $p comparar anterior atual | ConvertFrom-Json
$r.contagens
$r.alteracoes | Format-Table item, tipo, antes, depois
```

O campo `total` conta os IDs distintos presentes em pelo menos uma versão. O campo `iguais` inclui os itens de mesma qualidade e valor, mesmo se a posição mudou. Cada ID alterado aparece uma vez em `alteracoes`, em ordem de identificador. A soma de `iguais` com as oito contagens deve ser igual a `total`.

| Tipo | Interpretação |
| --- | --- |
| `entrou` | ID encontrado apenas na versão atual. |
| `saiu` | ID encontrado apenas na versão anterior. |
| `ausente` | O ID permanece, mas a resposta atual é válida e sem valor. |
| `falhou` | O ID permanece e a consulta atual terminou com falha. |
| `recuperado` | Uma ausência ou falha anterior deu lugar a um valor conhecido, inclusive zero. |
| `ficou_zero` | Dois valores conhecidos, com passagem de um valor diferente de zero para zero. |
| `aumentou` ou `diminuiu` | Os dois valores são conhecidos e o novo valor, diferente de zero, é maior ou menor. |

Se a consulta passar de ausência para falha, os dois valores serão nulos e o tipo será `falhou`. Uma saída do lote também deixa `depois` nulo. O tipo `saiu` descreve somente a cobertura dos arquivos. As categorias de entrada e saída têm precedência sobre a qualidade. Para verificar se o único registro disponível era ausente ou falhou, consulte o recibo da respectiva missão. O comparador não atribui unidade comercial, não prescreve uma ação e não grava na fonte.

## Evidência e custo

Sete [testes](../../tests/test_comparacao.py) passaram em uma cópia descartável, com Python 3.12.10 e SQLite 3.49.1. Para repetir, use `python -E -s -B -S -m unittest -v tests.test_comparacao` na raiz do projeto, sem credenciais.

O conjunto controlado preservou os dez IDs e inverteu a ordem das linhas do segundo lote. A conferência de IDs encontrou zero omissões. A comparação detectou as seis mudanças previstas e conservou os quatro itens iguais, inclusive um zero, um valor numérico representado como decimal, uma ausência e uma falha.

| Item | Antes | Depois | Tipo |
| --- | --- | --- | --- |
| i01 | 1 | 2 | aumentou |
| i02 | 4 | 3 | diminuiu |
| i03 | 8 | 0 | ficou_zero |
| i04 | 0 | Ausente | ausente |
| i05 | 5 | Falha | falhou |
| i06 | Ausente | 0 | recuperado |

No ensaio integrado, dois CSVs fictícios passaram por autorização e aprovação. Cada missão fez duas consultas ao conector local. Após a aprovação, a comparação funcionou com chamadas ao importador, conector e revisor de modelo programadas para interromper o teste se ocorressem. A fila abriu os dois estados salvos e houve zero consultas adicionais à fonte, zero reimportações e zero chamadas de modelo. O módulo recebe os registros em memória. Para uma união com `n` itens, a ordenação custa `O(n log n)` e a memória adicional é proporcional a `n`. O teste com duas listas disjuntas de 5.000 itens retornou 10.000 alterações.

**Limites.** A fila fornece os dados aprovados e o escopo. A função isolada valida o contrato dos dicionários e não autentica a origem. O operador precisa verificar se os dois catálogos usam as mesmas unidades, semântica e identificadores estáveis. A igualdade numérica usa a representação do [importador](../../packages/core/arquivos.py), sem tolerância ou regra contábil. O ensaio não mediu ganho financeiro, latência em produção ou integridade de fontes externas.
