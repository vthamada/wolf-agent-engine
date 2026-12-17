# Aceite do piloto e conferência manual · revisão 048

Base `9b846dc`. Este complemento do [diário de homologação](pesquisa/homologacao16.md) cobre 19.3, 21.4 e E21 do [roadmap](roadmap.md). A edição individual e um exercício de treinamento não produzem aceite empresarial.

## Percurso do operador

No Estúdio, use o diário da organização e do projeto protegidos. O gestor prepara a etapa e define as metas. O operador inicia a observação e registra as etapas abaixo, uma de cada vez. O relógio da fila mede o intervalo desde o último registro, incluindo pausas. Ao reabrir, leia a versão atual e prossiga na primeira etapa ausente.

| Ordem | Etapa | Evidência observável |
| --- | --- | --- |
| 1 | `responsavel` | Identificar quem responde pela missão. |
| 2 | `fonte` | Distinguir a origem dos dados, o horário e o limite da leitura. |
| 3 | `tentativa` | Interpretar uma tentativa interrompida ou em espera. |
| 4 | `retomada` | Conferir o recibo e indicar a próxima ação segura. |
| 5 | `decisao` | Indicar se o piloto deve prosseguir, ser corrigido ou ser interrompido. |

Pelo terminal, após `iniciar`, envie um pedido por etapa. Informe `acao` igual a `passo`, a `versao` atual, `etapa`, `erros` observados e `dificuldade` como booleano. Só na última etapa inclua `decisao` com `prosseguir`, `corrigir` ou `interromper`. A conclusão agregada por `concluir` continua disponível no treinamento. A auditoria empresarial exige sequência completa, soma dos tempos e erros consistente, dificuldades correspondentes e indicação final explícita.

## Conferência independente

1. O responsável inicia a contagem no relatório HTML privado, confere as linhas contra a Olist e salva a avaliação. O relógio monotônico mede segundos completos. Um saldo ausente continua inconclusivo. Uma divergência identificada manualmente em linha sem previsão impede declarar aceite, ainda que exista outro acerto.
2. O auditor importa HTML e JSON com a soma do relatório validada por via independente. A prévia e a gravação empresariais rejeitam instante de revisão posterior ao segundo corrente. O verificador recalcula os indicadores e rejeita estado de linha desconhecido. O tempo manual precisa ser positivo para declarar aceite. Custo desconhecido permanece sem valor e impede o aceite. Informe zero somente quando medido.
3. Com autorização explícita, o Evolution recebe apenas pares de classificações conclusivas. A decisão de interromper do operador ou do responsável, a conferência pendente, o tempo ausente ou zero e a falta de pares conclusivos impedem a execução. A recomendação ainda exige as condições de cobertura, classes, ganho e omissões do diário. A regra ativa permanece inalterada.
4. O supervisor consulta as pendências antes da decisão. A origem humana, a qualidade da evidência, a validade do custo e a atualidade das leituras continuam sujeitas à conferência independente. Uma data declarada no JSON não comprova quem avaliou.

## Verificação

Em Windows com Python 3.12.10, passaram quatro casos de [conferência](../tests/test_empresa.py) e [triagem](../tests/test_triagem15.py) e três novos casos do [diário](../tests/test_homologacao16.py) em ambiente descartável. Os últimos cobriram a recusa de conclusão agregada empresarial, a data futura na prévia e na gravação e o bloqueio do ensaio por interrupção ou tempo zero. O JavaScript do HTML foi exercitado em Node com controles isolados. O salvamento de aceite foi recusado com tempo zero e com divergência sem previsão. A revisão com tempo medido, uma linha correta e outra inconclusiva pôde ser salva. A meta de cobertura continua sendo aplicada no diário.

```powershell
python -B -S -m unittest tests.test_empresa.ConferenciaTeste tests.test_triagem15 tests.test_homologacao16 tests.test_diario_ui tests.test_implantacao tests.test_custodia_org
node --check apps/studio/web/homologacao.js
```

Não houve acesso ao relatório privado, consulta de estoque, avaliação de operador real, cobrança ou promoção de regra nesta regressão. Os três itens permanecem abertos até existir a evidência correspondente.
