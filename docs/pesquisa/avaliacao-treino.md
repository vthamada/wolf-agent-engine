# Treino por projeto em relatórios inéditos

**Proposta · 12/12/2026 · Ensaios locais do WOLF 0.12.0.** A pergunta é se as escolhas de supervisão em uma revisão ajudam a ordenar achados de outra. O [roteiro](../../ensaios/avaliar_treino.py) usa a [fila](../../packages/orchestration/fila.py), com equipes publicadas, e o [registro de treinos](../../packages/orchestration/treinos.py) do aplicativo.

**Recomendação.** Mantenha o treino opcional e vinculado ao critério da equipe. Nos lotes de confirmação, o Bayes padrão treinado para expansão acertou 84 de 84 prioridades. Quando o critério passou a ser impacto, as mesmas sugestões acertaram 24 de 84. A regra de impacto acertou todas sob esse segundo critério. Se a intenção da supervisão mudar, reavalie a configuração em casos ainda não usados pela equipe antes de publicar outra versão.

## Desenho

Cada lote reúne **três relatórios CSV** com base histórica, período anterior e período atual. Os códigos dos relatórios e os identificadores são disjuntos entre lotes. Dentro de cada lote, os mesmos identificadores permitem comparar os períodos. Cada lote usa 45 identificadores sintéticos, 18 achados de Integridade e 24 de Variação. Das sete consultas históricas, seis geram achados. Os três casos sem alerta são zero estável, pequena variação direta e pequena variação histórica.

- **Preparação.** Publicamos Integridade com a regra `cadastro` e Variação com `limiar`. Em uma revisão sem sugestões, o verificador marcou 42 prioridades fictícias, aprovou a rodada e registrou um treino. Houve 6 altas e 12 normais em Integridade, 7 altas e 17 normais em Variação. A fila foi reaberta antes de usar o treino.
- **Provas A e B.** Dois lotes com escalas, percentuais e ordens de IDs diferentes avaliaram os mesmos métodos. Estes casos revelaram uma limitação dos atributos e foram repetidos após a correção. Servem para diagnóstico e regressão.
- **Confirmação C e D.** Após a correção, fixamos separadamente 18 novos percentuais de alta e 18 de queda por ordenação SHA-256, excluindo os percentuais da origem, A e B na mesma direção. A seleção usou os primeiros 18 de cada lista, sem consultar os resultados. Mantivemos o treino, os critérios e os métodos. A composição dos tipos de transição continua a mesma.
- **Isolamento do gabarito.** Os arquivos enviados à fila contêm apenas item e valor. O verificador mantém as classes de avaliação fora do aplicativo. Cada configuração produz dois recibos, sem novas leituras da fonte. O roteiro confere os achados, pedidos e respostas, guarda as sugestões em memória e cancela a rodada já consolidada para testar a escolha seguinte sem registrar prioridades de prova. Ao reabrir a fila, confere as versões, os recibos e as contagens de leitura. Nenhuma rodada de prova alimenta o treino.

O verificador calcula dois gabaritos diretamente sobre as transições sintéticas, sem chamar o classificador. **Expansão** prioriza a entrada de identificadores, mesmo sem valor, a passagem de zero ou negativo para positivo e o aumento de pelo menos 80% sobre uma origem positiva. **Impacto** prioriza a saída ou perda de um valor antes conhecido, a passagem de um valor não nulo para zero, a mudança de sinal e a queda de pelo menos 70% do módulo anterior. É o controle da [regra original](avaliacao-triagem.md) no recorte de CSV. Não há erro de conector entre os tipos de entrada do arquivo.

A mudança de critério é uma simulação. As duas colunas avaliam **as mesmas sugestões** contra decisões diferentes. São 84 observações por par de lotes. Pontuar duas vezes ou publicar mais versões da equipe não aumenta a amostra.

## Como ler os resultados

**Acertos** soma classes altas e normais corretas. **FP** são falsos positivos, **FN** são falsos negativos. **Topo** mostra quantas altas do gabarito aparecem entre os dez primeiros lugares de cada lote, na ordem dos lotes indicada, após trazer prioridades altas para o começo sem desfazer empates. A ordem original não atribui classes. O traço indica que o indicador de classificação não se aplica.

Os perfis com um único método usam a mesma escolha nos dois especialistas. **Dupla** usa Bayes padrão em Integridade e três vizinhos em Variação. A indicação de treino distingue exemplos do projeto dos exemplos sintéticos fornecidos pelo aplicativo. A prova verifica item a item se ativar o treino em somente um especialista mantém as sugestões do outro.

### Diagnóstico e repetição nos lotes A e B

São 25 altas em expansão e 29 em impacto. A tabela usa a versão que distingue a direção da mudança de sinal.

| Escolha por especialista | Expansão acertos | FP | FN | Topo | Impacto acertos | FP | FN | Topo |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ordem original | — | — | — | 4 + 3 | — | — | — | 6 + 3 |
| Regra de impacto | 34 | 27 | 23 | 1 + 1 | 84 | 0 | 0 | 10 + 10 |
| Bayes padrão | 30 | 31 | 23 | 1 + 0 | 80 | 4 | 0 | 10 + 9 |
| Bayes padrão treinado | 84 | 0 | 0 | 10 + 10 | 34 | 23 | 27 | 1 + 0 |
| Bayes cauteloso | 39 | 22 | 23 | 1 + 1 | 79 | 0 | 5 | 10 + 10 |
| Bayes cauteloso treinado | 80 | 0 | 4 | 10 + 9 | 34 | 21 | 29 | 0 + 1 |
| Vizinhos K3 | 33 | 28 | 23 | 1 + 1 | 83 | 1 | 0 | 10 + 10 |
| Vizinhos K3 treinado | 80 | 4 | 0 | 9 + 9 | 30 | 27 | 27 | 1 + 0 |
| Vizinhos K5 | 37 | 24 | 23 | 1 + 1 | 81 | 0 | 3 | 10 + 10 |
| Vizinhos K5 treinado | 76 | 4 | 4 | 9 + 8 | 30 | 25 | 29 | 0 + 0 |
| Dupla | 33 | 28 | 23 | 1 + 1 | 83 | 1 | 0 | 10 + 10 |
| Dupla com treino em Integridade | 57 | 16 | 11 | 7 + 7 | 59 | 13 | 12 | 4 + 4 |
| Dupla com treino em Variação | 56 | 16 | 12 | 3 + 3 | 54 | 15 | 15 | 7 + 6 |
| Dupla com treino em ambos | 80 | 4 | 0 | 9 + 9 | 30 | 27 | 27 | 1 + 0 |

Na dupla sem treino, Integridade acertou 12 de 36 e Variação 21 de 48 em expansão. Com treino só em Integridade, os acertos passaram a 36 e 21. Com treino só em Variação, foram 12 e 44. Treinando ambos, foram 36 e 44. A dupla treinada incluiu nove prioridades altas nos dez primeiros lugares de cada lote. O Bayes cauteloso treinado cometeu quatro omissões mesmo acertando 19 dos 20 lugares no topo. Por esse motivo, a posição inicial na fila e a cobertura de todas as prioridades precisam ser medidas separadamente.

### O que mudou no classificador

Na primeira candidata, sair do zero para um número positivo ou negativo tinha a mesma representação. As duas direções da troca de sinal também coincidiam. Em ambos os pares havia uma prioridade alta e outra normal por lote sob expansão. Dois erros eram inevitáveis por lote para qualquer classificação determinística baseada apenas naqueles atributos. O teto era 80 de 84.

A [revisão dos atributos](../../extensions/local/triagem.py) passou a distinguir a direção nessas transições para treinos do projeto. O exercício de impacto com os exemplos fornecidos pelo aplicativo continua disponível. Os 672 campos numéricos dos perfis sem treino coincidiram com o controle da versão 0.11.0. Os atributos novos foram avaliados na mesma amostra e em seguida nos lotes C e D.

| Estimador treinado nos dois especialistas | A e B antes, acertos em expansão | A e B depois, acertos em expansão |
| --- | ---: | ---: |
| Bayes padrão | 80 | 84 |
| Bayes cauteloso | 80 | 80 |
| Vizinhos K3 | 76 | 80 |
| Vizinhos K5 | 76 | 76 |

### Confirmação nos lotes C e D

Há 31 altas em expansão e 33 em impacto. Os percentuais foram definidos depois do diagnóstico e antes de rodar esta confirmação.

| Escolha por especialista | Expansão acertos | FP | FN | Topo | Impacto acertos | FP | FN | Topo |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ordem original | — | — | — | 3 + 4 | — | — | — | 4 + 3 |
| Regra de impacto | 24 | 31 | 29 | 1 + 0 | 84 | 0 | 0 | 10 + 10 |
| Bayes padrão | 22 | 33 | 29 | 1 + 0 | 82 | 2 | 0 | 9 + 10 |
| Bayes padrão treinado | 84 | 0 | 0 | 10 + 10 | 24 | 29 | 31 | 1 + 0 |
| Bayes cauteloso | 26 | 29 | 29 | 1 + 0 | 82 | 0 | 2 | 10 + 10 |
| Bayes cauteloso treinado | 80 | 0 | 4 | 10 + 10 | 24 | 27 | 33 | 0 + 0 |
| Vizinhos K3 | 24 | 31 | 29 | 1 + 0 | 84 | 0 | 0 | 10 + 10 |
| Vizinhos K3 treinado | 84 | 0 | 0 | 10 + 10 | 24 | 29 | 31 | 1 + 0 |
| Vizinhos K5 | 24 | 31 | 29 | 1 + 0 | 84 | 0 | 0 | 10 + 10 |
| Vizinhos K5 treinado | 80 | 0 | 4 | 10 + 10 | 24 | 27 | 33 | 0 + 0 |
| Dupla | 24 | 31 | 29 | 1 + 0 | 84 | 0 | 0 | 10 + 10 |
| Dupla com treino em Integridade | 48 | 19 | 17 | 7 + 6 | 60 | 12 | 12 | 4 + 4 |
| Dupla com treino em Variação | 60 | 12 | 12 | 4 + 4 | 48 | 17 | 19 | 7 + 6 |
| Dupla com treino em ambos | 84 | 0 | 0 | 10 + 10 | 24 | 29 | 31 | 1 + 0 |

## Limites e decisão de uso

O limiar fictício de 80% coincide com uma fronteira de faixa do Bayes. Essa escolha facilita o problema. Os cenários repetem categorias do treino e a discretização pode reduzir percentuais diferentes ao mesmo atributo. Um conjunto humano pode apresentar conflitos de avaliação, ruído e critérios ausentes dos atributos. A prova mede generalização dentro de uma família sintética estreita. Não mede decisões humanas reais, ganho financeiro, validade para outros projetos ou vantagem geral sobre outros sistemas.

A [avaliação pela central](../../packages/orchestration/avaliacao.py) usa conferências aprovadas. Este ensaio mantém os gabaritos de prova externos e mede o que cada equipe realmente sugeriu na fila. Não houve inferência externa, credencial, consulta a empresa ou decisão de negócio. Uma regra conhecida e estável continua sendo o controle mais direto. Um treino só merece ser adotado se aumentar a utilidade da fila em um lote novo sem agravar omissões críticas. Monitorar falsos negativos mesmo quando o topo está completo.

## Reprodução

Na raiz de uma cópia descartável sem credenciais, com Python 3.12, execute em processos independentes. A opção `--controle` usa apenas as sete configurações sem treino de projeto. A série completa executa 14 configurações por lote, 28 rodadas de prova e uma de preparação.

```powershell
python -I -B -S ensaios/avaliar_treino.py --controle
python -I -B -S ensaios/avaliar_treino.py
```

Para C e D, o comando abaixo troca somente os lotes de prova em memória. A origem fica intacta.

```powershell
@'
from pathlib import Path
import sys
sys.path.insert(0, str(Path.cwd()))
from hashlib import sha256
import json
from ensaios import avaliar_treino as prova

def percentuais(coluna, teto):
    usados = {x for lote in prova.LOTES for x in lote[coluna]}
    candidatos = set(range(50, teto + 1)) - usados
    def chave(x):
        return sha256(f"wolf-015:{coluna}:{x}".encode("ascii")).digest()
    return sorted(candidatos, key=chave)[:18]

a, q = percentuais(3, 200), percentuais(4, 99)
assert len(a) == len(q) == 18
prova.LOTES = (prova.LOTES[0], ("prova-c", 17, 17, a[:9], q[:9]),
               ("prova-d", 19, 23, a[9:], q[9:]))
print(json.dumps(prova.executar(), ensure_ascii=True))
'@ | python -I -B -S -
```

No JSON, `lotes[0]` e `lotes[1]` correspondem aos dois lotes da série. Some `total.acertos`, `total.fp` e `total.fn` do mesmo método e critério. Leia `total.topo` separadamente para cada lote. Os campos de Integridade e Variação medem também o topo interno de cada especialista. Eles não devem ser somados para reconstruir o topo geral.

### Identificação das medições

Base do checkout `c7f533f` com alterações locais. No Windows, Python 3.12.10 e SQLite 3.49.1, o verificador rodou contra o aplicativo empacotado em processo isolado com pasta temporária. No Linux, Python 3.12.12 e SQLite 3.46.1, executamos somente o verificador e os módulos permitidos pelo [gerador de pacote](../../scripts/empacotar.py), sem rede, em imagem `sha256:f3fa41d74a768c2fce8016b98c191ae8c1bacd8f1152870a3f9f87d350920b7c`. Os 1.344 campos numéricos por série coincidiram entre plataformas, inclusive na confirmação. Cada série completa fornece 2 lotes × 2 gabaritos × 14 configurações × 3 recortes × 8 campos. São comparações de saídas, não observações independentes.

**Repetição após conferir o histórico dos treinos.** A última execução usou o mesmo `WOLF.pyzw` nas duas plataformas, com SHA-256 verificado. A e B reproduziram as 1.344 medidas anteriores. C e D reproduziram outras 1.344. O teste de qualidade usa um único treino aprovado em cada série. Para cobrir também as cadeias de origem, executamos no Windows dois [testes adicionais](../../tests/test_treinos.py) com esse aplicativo. A revisão recusou relatórios usados por um treino antecessor, inclusive uma base renomeada e reordenada. A recusa continuou válida após restaurar a cópia. Ao alterar o histórico de uma origem, o sistema recusou a consulta de equipes e treinos e impediu a reserva seguinte.

| Artefato | SHA-256 |
| --- | --- |
| [Verificador](../../ensaios/avaliar_treino.py) usado nas duas séries | `5bb220a6eb4b5badcb63af068c73f30dfd7d1abe9084afc1f58768e1ef08fec7` |
| Aplicativo 0.11.0, controle sem treino de projeto | `6bab45d4aa4fedb771c546e3a489e2180a4e6f47a125fe562675c03f7edd1553` |
| Aplicativo 0.12.0, diagnóstico A e B | `427234ec84058252143e6c1e3d1bd59e26722606c70a3efcacdcf735c18ec166` |
| Aplicativo 0.12.0, repetição A e B | `2560ad5b2d10131edc6f5dc71610b1e1e91e2d43196f5980695f59c4ffd2fd0c` |
| Aplicativo 0.12.0, confirmação C e D | `1801d506240e6703941540ce451af30815eb1a54d094aedcbcf81f6fb1e99968` |
| Aplicativo 0.12.0, nova verificação das duas séries e do histórico | `6494ddbc74030f949a04935229eb6545b484f6937fb16ebc5f4ba9c412796945` |
| Classificador com distinção de sinal na repetição e confirmação | `722357752000d6a82228a2d54a68b2b13f59290c320ec86b4162f6208009cfbc` |
