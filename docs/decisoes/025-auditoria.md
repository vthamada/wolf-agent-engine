# Decisão 025 · Auditoria de uma revisão interrompida

**Estado — proposta** · 13/12/2026 · Central 0.22.0 · [Issue #1](001-executor.md)

## Qual pergunta a trilha deve responder

Se uma janela fechar após o parecer, outra pessoa consegue distinguir o trabalho já gravado das etapas que ainda faltam? Na [disputa da 0.21](../pesquisa/disputa-preparo.md), encerrar o controlador após o segundo parecer preservou os dois recibos, mas deixou apenas `iniciada` para **Um passo**. Repetimos os cinco casos com a 0.21.0 antes da alteração. O defeito estava na conclusão da auditoria. A retomada já preservava os resultados.

## Proposta

Manter a [fila](../../packages/orchestration/fila.py) como responsável por autenticar e identificar o comando. O número `@N` vem da sequência de início no índice protegido. O início é confirmado antes de atuar. Os registros seguintes de reserva, parecer e consolidação levam também `#rodada`. O histórico antigo fica intacto. Não há migração de tabela, serviço auxiliar ou varredura de reparo ao abrir a pasta.

A [revisão](../../packages/agents/analise.py) informa ao controlador apenas instante, rodada, evento, etapa e estado projetado. A atualização da rodada, a anotação da etapa e, quando cabível, o fim do comando compartilham a mesma transação. A [tela de acessos](../../apps/desktop/operadores.py) distingue **Sem desfecho**, **Reservada**, **Registrado** e **Finalizado**. [Como conferir e retomar](../guia-local.md#conferir-um-comando-interrompido).

- **Criar ou reiniciar** conclui na gravação da rodada. Reabrir uma criação idêntica pode terminar sem alterar a rodada.
- **Um passo** conclui na gravação do desfecho da etapa. A reserva ainda exige resposta ou resolução posterior.
- **Processar** continua se houver etapa pronta, inclusive uma alternativa após falha. O último evento pode consolidar a revisão ou registrar um impedimento. Uma tentativa falha recebe `erro` mesmo quando o comando chega ao seu fim. A supervisão decide sobre a revisão em outra operação.
- Um erro antes do commit desfaz também as anotações dessa transação. Uma exceção posterior não acrescenta erro contraditório a um comando concluído. Revogar uma sessão ainda impede a confirmação. Para o mesmo usuário, par e segundo, outra tentativa concorrente tem um número próprio.

## Dez interrupções de Processar

O [ensaio](../../ensaios/cortes_auditoria.py) usou o aplicativo empacotado no Windows com Python 3.12.10 e SQLite 3.49.1. Cada caso partiu de uma cópia fechada do mesmo projeto sintético. Uma segunda conexão observou o último commit, o ensaio encerrou o processo com `Popen.kill()` e outro operador reabriu o mesmo volume. Conferimos a integridade do SQLite, as chaves estrangeiras, a trilha e o resumo da rodada. A integridade usou o executor local. A variação usou o transporte de teste do Hermes em memória.

| Corte | Etapas gravadas na trilha | Estado ao reabrir | Chamadas antes da queda | Chamadas na retomada | Comando original finalizado |
| --- | ---: | --- | ---: | ---: | --- |
| Antes de reservar integridade | 0 | pronta | 0 | 2 | não |
| Após reservar integridade | 1 | incerta | 0 | 2 | não |
| Antes de gravar o primeiro parecer | 1 | incerta | 1 | 2 | não |
| Após gravar o primeiro parecer | 2 | pronta | 1 | 1 | não |
| Antes de reservar variação | 2 | pronta | 1 | 1 | não |
| Após reservar variação | 3 | incerta | 1 | 1 | não |
| Antes de gravar o segundo parecer | 3 | incerta | 2 | 1 | não |
| Após gravar o segundo parecer | 4 | pronta | 2 | 0 | não |
| Antes de consolidar | 4 | pronta | 2 | 0 | não |
| Após consolidar | 5 | revisão | 2 | 0 | sim |

As dez rodadas chegaram à aprovação com dois pareceres e cinco achados cada. Nenhuma releitura de fonte e nenhuma repetição de parecer confirmado. Em quatro reservas incertas foi preciso conferir a tentativa, resolver a incerteza e gastar o saldo adicional. Em duas delas a resposta já tinha chegado ao processo e foi perdida antes do commit. Houve outra chamada autorizada nesses dois casos. Isso delimita a garantia de retomada.

## Cinco disputas de Um passo

Na [prova de duas janelas](../../ensaios/disputa_preparo.py), o corte no preparo deixou apenas o início e preservou o saldo de duas tentativas. Após a reserva, uma ficou disponível e a outra ficou incerta. Depois de confirmar, a trilha já tinha início, reserva, parecer e conclusão. Restou somente consolidar, sem nova chamada. Revogar a sessão no preparo ou na resposta produziu uma recusa e preservou, respectivamente, zero ou uma reserva do segundo agente. Nenhuma das cinco retomadas consultou a fonte.

## Restauração e regressão

Na [migração com a janela Tk](../../ensaios/migracao_auditoria.py), dois processos saíram com código 77 logo após o segundo parecer, um com a 0.21.0 e outro com a 0.22.0. Na reabertura pela 0.22, os dois históricos conservaram os recibos e exigiram apenas consolidar. Na origem antiga, **Um passo** manteve só o início. Na origem nova, passou a mostrar também o desfecho. Conferimos a tabela, a atualização, a seleção do registro e a volta ao menu em uma janela oculta com Tk 8.6. O ensaio não mediu a legibilidade em outras escalas de tela.

Repetimos três interrupções no Windows com a opção `--copia`. Após recuperar o índice no volume original, um gestor fez uma cópia cifrada e a restaurou em outra pasta. Nenhuma sessão veio junto. O operador precisou entrar novamente. Após o primeiro parecer, restou uma chamada. Antes de gravar o segundo, a tentativa ficou incerta e a supervisão precisou intervir antes da chamada adicional. Após consolidar, nenhuma chamada foi necessária. A cópia preservou a trilha e o resumo da rodada. Retomar na pasta restaurada manteve a revisão original inalterada.

Na [troca de aplicativo](../../ensaios/compatibilidade_lote.py) da 0.21 para a 0.22, a coleta terminou com dez resultados distintos, onze leituras e nenhuma releitura de confirmado. As duas versões reabriram o índice 25 com dois recibos e duas inclusões. A revisão do executor de pareceres permaneceu 0.13.0.

A suíte do [validador](../../ensaios/validar.py) descobriu 576 testes. O contêiner Linux passou em 566 e pulou os dez que exigem Windows CNG. A execução nativa de 27 casos passou nos dez restantes e repetiu 17. As 18 rodadas de comparação integrada completaram onze leituras cada. Na edição portátil, conferimos o [MCP](../../ensaios/verificar_mcp.py), o [guia, os hashes dos arquivos, as rodadas, a troca de provedor e a recuperação por recibo](../../ensaios/verificar_portatil.py). O laboratório é um pacote separado.

## Regressão da Issue #1

Com a mesma [entrada sintética](../../fixtures/estudo-001.json) e o mesmo [contrato de aceite](001-executor.md#seis-critérios-sob-o-mesmo-contrato), o executor mínimo A e o Kanban BR passaram nos seis cenários. BR usa [Hermes Agent v1.0.2](../pesquisa/hermes-001.md), o adaptador WOLF com reserva antecipada e inferência simulada. A imagem usou Python 3.14.10 e SQLite 3.46.1. Cada processo de teste rodou sem rede e reabriu o volume do próprio projeto.

| Cenário | A | BR |
| --- | --- | --- |
| 429 transitório, três rodadas | 4 confirmados, espera até 3, 11 leituras, zero chamadas de modelo | Mesmos prazos e resultados, 13 chamadas simuladas por rodada |
| Reenvio | 0 leituras adicionais | 0 leituras e 0 chamadas de modelo adicionais |
| Isolamento | i01 com 4 em alpha e 81 em beta | Mesmos valores em volumes separados |
| Ferramentas | 4 recusas pelo conector | 2 recusas pelo conector e 2 pelo agente |
| 429 persistente | 12 leituras, falha em i05 e ausência em i06 | Mesmas 12 leituras, 15 chamadas simuladas |
| Corte antes e depois do commit | 11 leituras ao retomar em i05 e 10 ao retomar em i06 | Mesma sequência, 12 e 11 chamadas simuladas, respectivamente |

O [comparador](../../ensaios/hermes_001/comparar.py) verificou dez resultados únicos por lote e nenhuma repetição de item confirmado. Ao perder apenas o primeiro 429, os instantes de tentativa de i05 foram 0, 4 e 7 em A e 0, 7 e 10 em BR. Ao perder apenas o terceiro, ambos ficaram em 0, 3 e 6. Perdendo [as três respostas](../../ensaios/hermes_001/perdas_seguidas.py), A tentou em 0, 4 e 8 e terminou em 9. BR tentou em 0, 7 e 14 e terminou em 18. A posse temporária do cartão ainda impediu uma retomada imediata. Os reenvios em 12 e 21, respectivamente, preservaram o resultado parcial sem nova chamada. São instantes lógicos.

Na sequência transitória, as medianas da soma dos tempos internos dos três processos por lote foram 1.359,04 ms em A e 45.469,59 ms em BR. Os maiores picos observados por processo foram 26.436 e 203.776 KiB. Houve carga concorrente variável, os modos rodaram em momentos distintos e a medição exclui iniciar o contêiner e instalar dependências. O ensaio permite contar as chamadas dispensadas por A. O tempo observado não prevê latência ou preço de inferência em produção.

## Custo e limites

Com dois pareceres de equipe sem falhas, **Processar** escreve cinco linhas adicionais na trilha, sem novos commits. A vista dos últimos cem eventos passa a cobrir menos comandos. O número é local ao projeto e à história da cópia. Duas cópias que evoluem separadas podem reutilizar números. Não há garantia contra alteração direta do arquivo por quem controla a pasta, falha física do disco, perda de energia ou execução distribuída. Projetos abertos continuam sem trilha de contas.

## Reprodução

Na raiz do checkout baseado em `c7f533f`, com as alterações locais da 0.22.0, execute em Windows com Python 3.12. Os ensaios de contêiner exigem as imagens locais usadas na [decisão 001](001-executor.md).

```powershell
python -I -B -S ensaios/disputa_preparo.py
python -I -B -S ensaios/cortes_auditoria.py
python -I -B -S ensaios/cortes_auditoria.py --copia
python -I -B -S ensaios/migracao_auditoria.py .\WOLF-0.21.0.pyzw --janela
python -I -B -S ensaios/compatibilidade_lote.py .\WOLF-0.21.0.pyzw
python -I -B -S ensaios/validar.py --comparar
python -I -B -S ensaios/verificar_portatil.py .\WOLF-0.22.0-portatil.zip
python -I -B -S ensaios/verificar_mcp.py --sha256 6516f7fb2d1476630ed8eb60ebb3fb7a287a409a26f658f901c760221802b240
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes A BR
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes A BR --loss-only
python -I -B -S ensaios/hermes_001/perdas_seguidas.py --archive $arquivo
```

Para os três últimos comandos, prepare [o arquivo verificado do Hermes](../pesquisa/hermes-001.md#reprodução). A série registrada usou A separadamente e reutilizou para BR a mesma instalação temporária com o extra ACP, via `--runtime`. A preparação baixou as dependências previstas no arquivo de versões e conferiu os hashes. Os comandos com `--archive` recriam a instalação. Nenhum pacote distribuído inclui o código do Hermes.

## Conferência da distribuição

| Artefato | SHA-256 |
| --- | --- |
| `WOLF-0.22.0-coleta.zip` | `62ea68f519749e9c39acd86eee76d5af9ef56d424a9838b94ee2ee6371821d11` |
| `WOLF-0.22.0-laboratorio.zip` | `7a1edd7b9087aae921ac57b25b14413dec6408534ddf16d9195214118f136a2d` |
| `WOLF-0.22.0-lote.zip` | `ba22ba68bc78248fcd9eb351052e2fc1b4f8706b848b0c5e25eb68d39447136a` |
| `WOLF-0.22.0-portatil.zip` | `c8cb4be422c4f36f37f67a30d55e665e7461922bcdb23e6af122a8390aa5ff45` |
| `WOLF-0.22.0-treino.zip` | `d55f86189d8c52a29148409d1419c6c0132a5321cc4bb3ab7c817f2fd1747589` |
| `WOLF-0.22.0.pyzw` | `6516f7fb2d1476630ed8eb60ebb3fb7a287a409a26f658f901c760221802b240` |
| `WOLF-0.22.0.zip` | `e97d5fd3e87f55898a62a04e5d9e8866961f955a96c484ce61e836bc61013003` |

Para conferir também os fontes, use o manifesto externo e o [verificador](../../ensaios/verificar_entrega.py). Na raiz do checkout, execute `python -I -B -S ensaios/verificar_entrega.py $pasta --sha256 $resumo` com a pasta da entrega e o SHA-256 do manifesto obtido separadamente. Os exemplos contêm estado de preparação e podem mudar de hash em uma nova montagem.
