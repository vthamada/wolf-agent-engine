# 022 · Recuperar uma leitura sintética antes de repetir a consulta

**Estado** · proposta · 12/12/2026 · WOLF 0.19.0 · Base `c7f533f` com alterações locais.

## Decisão proposta

Manter o [executor mínimo](../../wolf_engine.py) para a coleta e oferecer uma decisão explícita em **Coleta → Recuperar leitura**. Se o processo cair depois de validar a resposta e antes de confirmar a tentativa, a [central](../../packages/orchestration/fila.py) pode verificar o desfecho já gravado pela cota e pela trilha. A fonte sintética imutável permite recuperar o valor. Na [comparação com a 0.18](../pesquisa/avaliacao-recuperacao.md), a intervenção evitou nove consultas em quinze reaberturas. O operador continua responsável por processar o restante e a aprovação do relatório segue separada.

| O que persistiu na interrupção | Como proceder |
| --- | --- |
| Só a reserva ou uma cota pendente | Sem evidência suficiente para preencher o resultado. Inspecionar a cota e, se necessário, reconciliar antes de prosseguir. |
| Cota confirmada e leitura em trilha, última tentativa ainda reservada | Conferir item, tentativa, resposta e prazo. A supervisão pode recuperar a leitura sem gastar outra tentativa. |
| Resultado já confirmado | Prosseguir a partir do próximo item. Uma decisão duplicada é recusada. |
| Evidências incompatíveis | Parar e conferir o projeto ou uma cópia anterior. Não reconstruir valores por aproximação. |

A recuperação é opcional. [Processar e Um passo](../pesquisa/painel-recuperacao.md) solicitam confirmação adicional no detalhe individual quando a leitura é recuperável. A opção padrão é desistir. Em lote, pelo terminal ou por chamada direta, examine a coleta antes de avançar. Continuar normalmente pode repetir a consulta que ainda não tinha resultado confirmado. Projetos abertos dispensam conta. Em projetos protegidos somente a supervisão pode recuperar.

## Validação e persistência

A [inspeção](../../packages/orchestration/coleta.py) confere o resumo da fonte, a ordem dos resultados anteriores, a validade da missão e a correspondência entre tentativa, evento e [cota](../../packages/missions/cotas.py). O comprovante vincula a observação àquela revisão do pedido. A fila refaz as verificações sob trava, exige a política de consulta ativa e recusa pedidos vencidos, cancelados, consumidos ou de outra partição. O resumo SHA-256 não autentica usuários nem protege contra alguém que controle toda a pasta.

- Um resultado `known` conserva o valor da projeção, inclusive zero. Um `missing` permanece sem valor. A gravação usa a mesma tentativa.
- Um 429 preserva o horário original de nova tentativa. No terceiro, o item termina com `failed` e valor nulo. A cota continua bloqueando a consulta seguinte até o prazo da fonte.
- A [trilha](../../packages/missions/fluxo.py) registra a decisão, o item, a tentativa, o desfecho e a espera. O comprovante e o valor ficam fora desse evento. O débito na cota já existe e permanece intacto.

Para um projeto protegido, o início da ação fica na auditoria antes da decisão. O SQLite anexa o índice à conexão da missão. Uma transação `BEGIN IMMEDIATE` atualiza a tentativa e grava o resultado quando aplicável, a decisão e a conclusão da auditoria. Os bancos locais usam `synchronous=FULL` e a operação exige `journal_mode=DELETE`. A documentação de [ATTACH](https://www.sqlite.org/lang_attach.html) descreve as condições para confirmação conjunta e a de [commit em múltiplos arquivos](https://www.sqlite.org/atomiccommit.html) descreve os diários envolvidos. A cota é lida sob o controle do projeto e fica fora dessa gravação. Não houve migração de esquema.

**Cópias após término abrupto.** A 0.18 rejeitou as quinze tentativas de cópia imediatamente após o corte. O [procedimento de cópia](../../packages/memory/copia.py) agora reconhece os diários residuais da missão e de suas travas apenas nos locais previstos. Deixa o SQLite conferir o banco associado sob trava exclusiva. A cópia inclui os bancos e exclui esses arquivos auxiliares. Arquivos estranhos continuam impedindo a cópia. As quinze restaurações na 0.19 preservaram a coleta, o comprovante e a cota. Veja [como atualizar](../recuperacao.md#atualizar-da-018-para-a-019).

## Regressão da Issue 1

Os seis cenários de A foram repetidos com a [entrada original](../../fixtures/estudo-001.json) em contêineres Linux sem rede, no mesmo volume por caso, com Python 3.14.10 e SQLite 3.46.1. Conferimos contra os fontes da 0.18 o executor, a entrada e os cinco arquivos de `ensaios/hermes_001` usados na comparação. Os sete eram idênticos. Os números de BR abaixo vêm da [série com reserva antecipada no Kanban](001-executor.md#seis-critérios-sob-o-mesmo-contrato). Nesta edição, a nova execução do Hermes foi a de revisão por ACP.

| Critério | A nesta execução | BR na série anterior |
| --- | --- | --- |
| Retomada transitória | Três rodadas de 11 leituras, zero chamadas de modelo e nenhuma releitura de confirmado | 11 leituras e 13 chamadas simuladas por rodada |
| Reenvio | Nenhuma nova consulta ou chamada de modelo | Mesmo cartão e nenhuma chamada adicional |
| Isolamento | Beta leu 81 em uma consulta e alpha preservou 4 | Mesmos valores em escopos separados |
| Permissões | Quatro recusas no conector, incluindo escrita e leitura cruzada | Duas recusas no conector e duas pelo agente |
| Falha persistente | Três tentativas de i05, 12 leituras e lote parcial | Mesmas leituras e 15 chamadas simuladas |
| Cortes na confirmação de i05 | Antes do commit, nova leitura de i05 e 11 no total. Depois, retomou em i06 e somou dez | Mesma sequência, com 12 e 11 chamadas simuladas |

Na perda do primeiro 429 antes do registro da resposta, A chamou i05 nos instantes lógicos 0, 4 e 7. Na [perda das três respostas](../../ensaios/hermes_001/perdas_seguidas.py), os instantes foram 0, 4 e 8. A perda apenas da última produziu 0, 3 e 6. As três séries terminaram com 12 leituras, sem quarta tentativa. O executor isolado depende da reserva conservadora. A decisão desta versão só está disponível na central, em uma janela posterior à persistência de evidências da resposta.

## Efeito da intervenção

Nos [22 cortes com SIGKILL](../pesquisa/cortes-leitura.md) em um volume descartável, a supervisão recuperou sete leituras. Cinco lotes concluídos produziram 50 resultados únicos e 53 leituras. Nenhum confirmado foi relido. No sexto caso, a queda antes do envio deixou quatro confirmações e uma reserva pendente. A recuperação foi recusada. Os 429 permanentes foram consultados em 0, 3 e 6. O item seguinte só avançou em 9.

Os [15 pares de cópias fechadas](../pesquisa/avaliacao-recuperacao.md) partiram do mesmo estado da 0.18 dentro de cada par. Houve 93 consultas após reabrir na 0.18 e 84 na 0.19, com totais de 168 e 159 contando também as chamadas anteriores à queda. A diferença veio de nove respostas válidas ainda sem resultado confirmado. No 429 transitório, o segundo envio ocorreu no segundo 3 em vez de 4. O número de tentativas não mudou. Mesmo com mediana menor por cenário, a 0.19 demorou mais em cinco pares e um deles levou 11,398 s. A medição exclui o tempo humano e não permite prometer ganho de latência ou de custo comercial.

### Dois supervisores com o mesmo pedido

A [prova de disputa](../../ensaios/disputa_leitura.py) usou duas contas de supervisão em processos independentes no Windows. A primeira parou numa barreira antes ou depois do commit. A segunda tinha consultado a mesma revisão e tentou confirmá-la durante a pausa. Nas quatro combinações, a trava recusou a segunda instância. Depois de liberar a primeira, o comportamento dependeu da gravação.

| Barreira | Primeira instância continuou | Primeira instância encerrada à força |
| --- | --- | --- |
| Antes do commit | A primeira confirmou | A segunda retomou a leitura ainda pendente e confirmou |
| Depois do commit | A primeira já havia confirmado | A confirmação da primeira sobreviveu |

Em cada projeto houve uma única decisão na trilha e uma única conclusão na auditoria, pelo mesmo supervisor. A cota ficou intacta e o reenvio foi recusado. Um operador terminou cada coleta com dez resultados distintos em dez leituras, preservando o zero de i02. As verificações de integridade e de chaves estrangeiras passaram. Essa prova cobre disputa local com duas instâncias cooperantes e encerra processos nas fronteiras da transação. Perda de energia, corrupção de disco, armazenamento em rede e interrupção durante o commit físico continuam fora da medição.

## Evidências do pacote

| Verificação | Resultado observado |
| --- | --- |
| [Suíte Linux](../../ensaios/validar.py) com Python 3.12.12 e SQLite 3.46.1 | 537 testes passaram. Dez dependentes do Windows foram omitidos. As 18 comparações de modos fizeram 11 leituras cada. |
| Windows com Python 3.12.10 e SQLite 3.49.1 | 54 testes passaram nos módulos de recuperação de leitura, painel, coleta, cifra, cofre e cópia. Os nomes completos incluem os dez omitidos em Linux. Cobertura conjunta de **547 testes distintos**. |
| [Janela de recuperação](../../ensaios/verificar_recuperacao.py) | Zero, ausência, 429 transitório e permanente terminaram com 10, 10, 11 e 12 leituras. A expiração da sessão durante a confirmação impediu a decisão. |
| [Portátil](../../ensaios/empacotar_portatil.py) | 139 arquivos e 99 bancos SQLite. Os oito atalhos de janela abriram as pastas esperadas. O atalho MCP leu quatro e depois dez confirmações. A central sem exemplos permaneceu vazia. |
| [Terminal](../uso-terminal.md#recuperar-uma-leitura) | Em cópias do portátil, foram executados os exemplos de recuperação, MCP, troca de provedor, cobertura e comparação de rodadas. O exemplo de recuperação exibiu i02 com qualidade conhecida e valor zero após dez leituras. |
| [Triagem](../../ensaios/verificar_triagem_integrada.py) e [concorrência de revisões](../../ensaios/disputa_revisoes.py) | 144 revisões, 36 combinações, quatro ordens e nenhum reenvio ou repetição de inferência. O segundo par avançou enquanto cinco operações sobre o par ocupado foram recusadas. |
| [MCP](../../ensaios/verificar_mcp.py) | Conferidos escopo por projeto, negação de CSV, mudança do pedido, limites de mensagem, 429, zero, ausência e falha persistente. |
| [Compatibilidade](../../ensaios/compatibilidade_lote.py) | Em cada versão de 0.13 a 0.18, a 0.19 retomou o projeto e preservou as confirmações. Dez resultados em 11 leituras, dois recibos e duas inclusões. As duas versões reabriram o índice 25 sem troca de provedor. |
| [Execução](../../ensaios/migracao_execucao.py) e [treinos](../../ensaios/migracao_treinos.py) desde a 0.12 | Dois cortes por projeto em quatro migrações de execução e duas de treino. As primeiras preservaram 20 ou 30 confirmações. Cada treino preservou 255 confirmações e 42 achados. Cópias restauradas sem releituras. |

No [laboratório](../guia-laboratorio.md) usamos o servidor ACP do Hermes v1.0.2, revisão `750c82d8c6ea29fe0d431cd71d4baef86692eb64`, com inferência simulada. O Hermes desempenhou Variação e Integridade em rodadas distintas. O [verificador](../../ensaios/verificar_laboratorio.py) conferiu as cinco recusas durante a posse do turno e os cinco achados comuns. Na terceira rodada, a restauração sem o canal preservou o recibo do Hermes. A alternativa local publicada respondeu à consulta e concluiu os mesmos cinco achados com duas reservas ao todo e zero releituras.

As janelas foram testadas com Tk oculto e respostas programadas. Faltam testes de legibilidade em equipamentos distintos. A [referência do OpenBot](001-executor.md#como-os-agentes-trabalham-juntos) permanece documental. As provas não medem superioridade geral sobre outros projetos. Não houve acesso a provedores comerciais, dados empresariais ou sistemas de produção. Aplicar este mecanismo a uma fonte mutável exigiria evidência durável do conteúdo de cada resposta e uma política separada de retenção. Um recibo de sucesso isolado seria insuficiente. O fluxo de recuperação também exclui os arquivos CSV.

## Reprodução

Use um ambiente descartável. A [decisão 001](001-executor.md#reprodução-ambiente-e-consumo) descreve a entrada e as versões de A e BR. Os testes de contêiner requerem Docker Linux. A prova de janela requer Windows, Python 3.12 com Tk e permissão para abrir janelas ocultas. Execute na raiz do checkout, apontando as variáveis de caminho para os pacotes locais verificados. A opção `--obter` prepara a distribuição pública verificada do Hermes no laboratório separado. O ensaio de inferência é isolado.

```powershell
$candidata = '8b91182e838f633299364db1530cb01c66dc90ca5eb76576d397a71d680e2553'
$anterior = '.\WOLF-0.18.0.pyzw'
$portatil = '.\WOLF-0.19.0-portatil.zip'
$laboratorio = '.\WOLF-0.19.0-laboratorio.zip'
python -I -B -S ensaios/validar.py --comparar
python -E -s -B -S -m unittest -v tests.test_recuperar_leitura tests.test_painel_coleta tests.test_coleta tests.test_cifra tests.test_cofre tests.test_copia
python -I -B -S ensaios/cortes_leitura.py
python -I -B -S ensaios/disputa_leitura.py
python -I -B -S ensaios/avaliar_recuperacao.py $anterior --sha256 $candidata
python -I -B -S ensaios/verificar_recuperacao.py
python -I -B -S ensaios/compatibilidade_lote.py $anterior
python -I -B -S ensaios/verificar_mcp.py --sha256 $candidata
python -I -B -S ensaios/verificar_triagem_integrada.py --sha256 $candidata
python -I -B -S ensaios/disputa_revisoes.py
python -I -B -S ensaios/verificar_portatil.py $portatil
python -I -B -S ensaios/verificar_laboratorio.py $laboratorio --obter
```

### Conferência da distribuição

| Arquivo | SHA-256 |
| --- | --- |
| `WOLF-0.19.0-coleta.zip` | `8f5276ed91ac2e3ad9b842662e92f3294164ba64bb8ab377d2e3f86d1fc0ad2f` |
| `WOLF-0.19.0-laboratorio.zip` | `13d6f50bcec7d2e266c0cf85e9daef274298e961bee1713fbbe237f1dcd28c59` |
| `WOLF-0.19.0-lote.zip` | `5091850e9473b5e8dfeefadbc2a01524443e4aa40304416af8da1338722668e2` |
| `WOLF-0.19.0-portatil.zip` | `3ee2842408ef8dfd1dafe7d77a06fd5af26b0d9916034998fcebe49bd465b50f` |
| `WOLF-0.19.0-treino.zip` | `b2ac76dc02699da9c13668efcb77c6b57e05a183f6db6db6183f268dd491fcdd` |
| `WOLF-0.19.0.pyzw` | `8b91182e838f633299364db1530cb01c66dc90ca5eb76576d397a71d680e2553` |
| `WOLF-0.19.0.zip` | `079e6652a1e01e06ca12af9df5d8543e47c35dce1f863585730430785d3ab1f3` |

O [verificador da entrega](../../ensaios/verificar_entrega.py) confere o manifesto, os oito arquivos incluindo os fontes, o aplicativo dentro dos exemplos e a reconstrução dos kits comum e de laboratório. Execute `python -I -B -S ensaios/verificar_entrega.py $pasta --sha256 $resumo` com o resumo do manifesto recebido separadamente. Os exemplos contêm estado gerado durante a preparação. Uma nova geração desses exemplos pode produzir outros resumos. O manifesto fica fora do arquivo de fontes para evitar dependência circular.
