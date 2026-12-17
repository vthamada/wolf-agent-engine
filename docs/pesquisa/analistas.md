# Especialistas locais em integridade e variação

**WOLF 0.3 · Prova sintética de 12/12/2026.** Quais revisões úteis dependem da comparação de duas versões aprovadas? A [triagem de catálogo](prova-010.md) recebe só a versão atual. O [comparador](comparacao.md) mostra todas as mudanças. Os [especialistas](../../ensaios/extensoes/analistas.py) filtram referências por regras ou estatística descritiva. Cada motivo indica algo a revisar. Nenhuma regra autoriza alterar a fonte.

## Contrato da análise

O controlador verifica a aprovação e o escopo, reúne os IDs das duas versões e cria referências de `r00001` a `r10000`. Uma chamada a `analisar(etapa, modelo, linhas)` recebe as cinco posições `[ref, qualidade_antes, valor_antes, qualidade_depois, valor_depois]`. A resposta contém apenas `ref` e `motivo` em ordem de referência, com no máximo um motivo por item. As entradas podem ser vazias ou esparsas. Referência repetida, modelo incompatível e linha fora do contrato invalidam a chamada inteira.

**Integridade.** Os dois valores chegam ocultos, inclusive quando conhecidos. A ordem de decisão é sair da versão, falhar na consulta atual ou estar sem valor na versão atual. Os códigos são `saiu`, `falhou` e `ausente`. O modelo `cobertura` termina aí. O modelo `cadastro` também inclui `entrou` para um ID novo com valor conhecido. Um ID novo com falha recebe só `falhou`. A qualidade `fora` significa que o ID não consta daquela versão. Um item fora das duas versões é inválido.

**Variação.** Esta etapa recebe somente pares de números conhecidos. Zero nas duas versões não gera alerta. Entrar em zero, sair de zero ou cruzar o sinal gera, respectivamente, `ficou_zero`, `deixou_zero` ou `mudou_sinal`. Esses casos ficam fora da distribuição usada para calcular o padrão do lote.

Nos demais pares, incluindo os estáveis, calcula-se `d = (atual − anterior) / |anterior|`. As frações usam a representação decimal dos números aceitos para preservar os limites de decisão.

| Modelo | Critério |
| --- | --- |
| `limiar` | Uma variação de magnitude igual ou superior a 50% gera `alta` ou `queda`. |
| `robusto` | Com menos de cinco pares elegíveis, aplica o limiar. A partir de cinco, usa a mediana das variações e a mediana das distâncias absolutas até ela (MAD). |

O modelo robusto exige uma variação de pelo menos 10% em magnitude e uma distância à mediana de pelo menos o maior entre dez pontos percentuais e 4,5 vezes o MAD. Emite `acima_padrao` ou `abaixo_padrao` conforme a posição em relação à mediana. Um aumento de 23% em um lote que costuma subir 60% pode ficar abaixo do padrão. O piso de dez pontos evita que um MAD igual a zero transforme qualquer ruído em alerta. Os cortes são hipóteses do ensaio e não foram calibrados com dados empresariais.

## Avaliação com gabarito separado

O [verificador](../../tests/test_analistas.py) criou três conjuntos de 27 referências. Em cada um, 15 movimentos foram definidos como habituais, quatro mudanças foram inseridas para revisão e oito casos cobriram zeros, sinal, entrada, saída, ausência e falha. Entre os oito casos, só o zero estável ficou fora da lista de revisão. As referências foram atribuídas após embaralhar as observações com semente fixa. Os modelos receberam apenas suas projeções. A triagem original recebeu somente os itens presentes na versão atual. O verificador reteve os rótulos para pontuar as respostas.

| Cenário | Variações habituais, repetidas três vezes | Quatro variações inseridas para revisão |
| --- | --- | --- |
| Estável | −2%, −1%, 0%, 1%, 2% | 18%, −34%, 75%, −70% |
| Movimento coletivo | 58%, 59%, 60%, 61%, 62% | 23%, 87%, 1%, −31% |
| Disperso | −40%, −20%, 0%, 20%, 40% | 27%, −29%, 70%, −75% |

Cada acerto significa que um ID esperado foi apontado uma vez. O gabarito tinha 33 referências para revisão entre 81. A avaliação de cobertura conta referências. Testes separados conferem os códigos dos motivos.

| Regra | Acertos | Falsos positivos | Omissões |
| --- | ---: | ---: | ---: |
| Triagem atual de um lote | 9 | 3 | 24 |
| Cobertura e limiar | 23 | 15 | 10 |
| Cobertura e robusto | 25 | 0 | 8 |
| Cadastro e limiar | 26 | 15 | 7 |
| Cadastro e robusto | 28 | 0 | 5 |

**Quando o modelo robusto ajudou.** No movimento coletivo, cadastro e limiar marcaram as 15 mudanças habituais como alertas indevidos. Cadastro e robusto evitaram esses alarmes e apontaram dez dos onze itens esperados. A mudança de 1% ficou fora por causa do piso absoluto.

**Quando o limiar ajudou.** No cenário disperso, o MAD elevado ocultou as quatro mudanças inseridas. Com cadastro, o limiar encontrou nove dos onze itens esperados e o robusto encontrou sete. Ambos tiveram zero falsos positivos nesse cenário. O modelo de cadastro ganhou um acerto por cenário porque o gabarito tratava cada nova entrada como revisável.

**Decisão proposta.** Usar cobertura para acompanhar a integridade de uma base e cadastro quando toda entrada nova exigir revisão. Manter o limiar disponível para lotes heterogêneos. O ganho sobre a triagem de um lote inclui acesso à versão anterior e uma definição diferente de revisão. A triagem original continua útil para verificar um zero já conhecido. Esta prova não mede desempenho comercial, inferência de IA, benefício de um provedor ou generalização dos cortes.

## Reprodução

Sete testes passaram em cópia temporária com Python 3.12.10, somente biblioteca padrão. Cada combinação usa duas funções puras, sem consultas à fonte, arquivos, rede ou modelo externo. O verificador em memória não mede o custo de abrir os relatórios persistidos ou iniciar um processo. Para reproduzir na raiz de uma cópia descartável sem credenciais, execute os comandos abaixo. Cada tupla mostra acertos, falsos positivos e omissões, nessa ordem.

```powershell
python -E -s -B -S -m unittest -v tests.test_analistas
python -E -s -B -S -c "from tests.test_analistas import avaliar; print(avaliar())"
```
