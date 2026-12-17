# Quanto o histórico acrescenta à revisão

**Ensaio local · 12/12/2026 · WOLF 0.6.0** · Revisão `c7f533f` com alterações locais.

A [avaliação anterior](../decisoes/005-revisao-local.md) deixou uma dúvida. Um alerta a mais aparece porque dois especialistas colaboram ou porque eles receberam uma versão a mais dos dados? Desta vez a mesma regra foi aplicada aos mesmos lotes com e sem coordenação.

**A informação adicional explicou o ganho observado.** A terceira versão permitiu identificar quatro incidentes a mais, ao custo de dois alertas indevidos adicionais. O controle simples e a dupla escolheram exatamente os mesmos identificadores para o mesmo conjunto de relatórios. A troca de mensagens oferece registro das solicitações e das respostas. Nesta amostra, a dupla levou mais tempo e não melhorou a seleção frente ao controle com o mesmo histórico.

## Desenho da comparação

O [ensaio](../../ensaios/avaliar_consultas.py) gera três CSV com dois campos, item e valor, e varia a ordem das linhas. A [fila](../../packages/orchestration/fila.py) importa, autoriza, processa e aprova os lotes histórico, anterior e atual em sequência. Eles têm 22, 23 e 23 linhas, respectivamente, num universo de 24 identificadores fictícios. Os CSV são removidos depois da coleta. Cada execução começa com uma restauração da mesma cópia do projeto, antes da primeira revisão. As aprovações de preparação são simuladas.

O verificador define doze incidentes a investigar. Apenas a função `pontuar` conhece essa classificação. Eles incluem mudanças pequenas, um item que desaparece e valores que voltam depois de uma ausência. Também há alterações legítimas de pelo menos 50%, um novo identificador e zeros estáveis. Todos os tratamentos comparam o lote anterior ao atual. Dois deles consultam também o histórico.

| Tratamento | Procedimento após a coleta |
| --- | --- |
| Regra direta | Lê os relatórios aprovados pela fila e percorre a união dos IDs. Destaca entrada, saída, valor atual ausente e mudanças numéricas de pelo menos 50%. Quando o valor anterior está ausente, usa o histórico se disponível. Um zero só recebe alerta numérico se o outro número for diferente. O código independe dos especialistas. |
| Dupla local | Abre e processa uma rodada da equipe publicada com Cadastro e Limiar, ambos no aplicativo e sem alternativa. Com histórico, [Integridade pede a conferência](../../packages/orchestration/consultas.py) e [Variação responde](../../extensions/local/analistas.py) sobre os pares numéricos disponíveis. As duas tentativas terminam confirmadas e a rodada aguarda supervisão. |

## Qualidade

Os números abaixo contam cada ID uma vez. Repetir a medição do tempo não amplia a amostra.

| Relatórios e tratamento | Acertos positivos | Alertas indevidos | Incidentes omitidos | Acertos negativos | Precisão | Sensibilidade |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Dois, regra direta | 5 | 2 | 7 | 10 | 71,4% | 41,7% |
| Dois, dupla | 5 | 2 | 7 | 10 | 71,4% | 41,7% |
| Três, regra direta | 9 | 4 | 3 | 8 | 69,2% | 75,0% |
| Três, dupla | 9 | 4 | 3 | 8 | 69,2% | 75,0% |

Dos 12 pedidos da dupla, dez tinham valor histórico. Seis geraram alertas e quatro terminaram sem alerta. Dois ficaram sem base numérica, um por valor ausente no histórico e outro por item fora do lote. A medição separa essa situação de uma resposta sem alerta.

Por exemplo, o item sintético `i14` tinha zero, depois ficou sem valor e voltou com quatro. A base permitiu destacá-lo. A variação legítima de 100 para 200 em `i19` também gerou alerta. Dos três incidentes sem alerta mesmo com a base, dois tiveram variações menores que o limiar e um não tinha referência numérica. Os três continuaram disponíveis em **Outras mudanças**. Nos dois fluxos com especialistas, o verificador conferiu que a diferença entre o conjunto inteiro de mudanças e os alertas corresponde à lista complementar. Das 21 mudanças, restaram 14 na lista complementar sem o histórico e oito com o histórico.

## Tempo observado

Windows, Python 3.12.10 e SQLite 3.49.1. Quatro repetições com ordem rotativa, cada tratamento ocupando cada posição uma vez. O cronômetro monotônico mede do primeiro acesso aos relatórios até a seleção ordenada dos alertas. Na dupla inclui abertura, reservas e gravação dos pareceres até a etapa de revisão humana. A regra direta não grava uma rodada. A coleta, a cópia, a restauração, a decisão humana e a pontuação ficam fora da medição.

| Tratamento | Tempos por execução em ms | Mediana em ms |
| --- | --- | ---: |
| Dois, regra direta | 81,950 · 93,189 · 125,128 · 129,654 | 109,158 |
| Dois, dupla | 155,206 · 154,930 · 225,142 · 265,005 | 190,174 |
| Três, regra direta | 99,062 · 104,081 · 135,842 · 170,787 | 119,962 |
| Três, dupla | 194,401 · 231,295 · 312,518 · 310,685 | 270,990 |

Há variação do tempo entre repetições. O custo adicional inclui as transações da fila e, no primeiro uso da base, a mudança de versão do índice. A diferença de tempo não isola o custo das mensagens.

## Reprodução e limites

Na raiz de uma cópia descartável com Python 3.12 e sem credenciais, execute os comandos separadamente.

```powershell
python -I -B -S ensaios/avaliar_consultas.py
python -E -s -B -S -m unittest -v tests.test_avaliar_consultas
```

Os três [testes](../../tests/test_avaliar_consultas.py) passaram. Um deles impede chamadas ao conector durante a comparação e confere os quatro quadros de erros. Os demais verificam os CSV e a recusa de identificadores repetidos ou externos. Não houve chamadas a serviços ou modelos.

Esta amostra pequena usa rótulos deliberados e muitos valores recuperados. Os CSV representam ausência, saída e número conhecido. Não simulam falha de rede. A comparação avalia Cadastro e Limiar, sem o modelo Robusto, com os três lotes em ordem conhecida e unidades comparáveis. Não há medida de produtividade humana nem de qualidade em clientes reais. Antes de ampliar o uso, vale medir a importância de cada omissão e o esforço de revisar alertas indevidos, sobretudo se a base for antiga ou a população tiver mudado.
