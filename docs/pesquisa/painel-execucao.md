# Quem recebeu cada tentativa

**WOLF 0.7.0 · 12/12/2026 · Dados sintéticos**

Em uma [revisão por equipe](painel-times.md), a regra determina o cálculo e o modo define como o WOLF envia o pedido. Dois agentes que usaram ACP podem ter executores diferentes. O [ensaio com o Hermes](../decisoes/009-hermes-acp.md) mostrou por que essa distinção importa ao conferir o histórico.

Guarde uma [cópia do projeto](../recuperacao.md) antes da primeira tentativa de uma equipe publicada no WOLF 0.7. A gravação da primeira reserva identificada atualiza o formato do projeto. Para reabri-lo, use o WOLF 0.7 ou posterior. Tentativas anteriores continuam visíveis com **Não registrado** na coluna **Executor**.

## Conferir uma tentativa

1. Abra **Revisões**, selecione a rodada vigente e clique em **Abrir rodada → Tentativas**.
2. Selecione uma linha. Confira o executor, a revisão completa e o modelo de IA indicado pelo registro. **Sem modelo de IA** identifica os cálculos locais. **Hermes ACP** e `custom:synthetic` pertencem ao ensaio com inferência simulada. A janela não oferece ativação de provedores externos.
3. Confira **Resultado** antes de decidir. Os identificadores abreviados de reserva e recibo ajudam a localizar a tentativa. A reserva é gravada antes do despacho. Um recibo pode registrar uma falha. A confirmação de um parecer exige o resultado **Confirmada**.

| Resultado | Interpretação |
| --- | --- |
| Sem recibo | Há uma reserva pendente. A supervisão deve conferir a tentativa antes de resolver a incerteza ou cancelar a rodada. |
| Incerta | A reserva foi encerrada sem confirmação do resultado. Seu custo continua no saldo consumido. |
| Rodada cancelada | A rodada foi cancelada enquanto havia uma reserva pendente. |
| Prazo excedido | Confira saldo, limite de tentativas e alternativa configurada para a etapa. |
| Recusada | O parecer não foi aceito. Registros antigos não permitem identificar a causa específica. |
| Resposta omitida | O executor devolveu apenas parte do resultado solicitado. |
| Fluxo interrompido | O processo ou o canal terminou sem confirmação íntegra. |
| Turno cancelado | O executor confirmou o cancelamento do turno. A rodada continua bloqueada até uma decisão. |

## Conferir o consumo

Em **Revisões → Consumo**, selecione uma linha para ver quantas tentativas tiveram cada resultado. O [agrupamento](../../packages/agents/roteamento.py) separa a equipe e sua versão, a etapa, o modo, a regra e a identificação do executor. A soma do tempo cobre somente as tentativas medidas. O traço indica duração desconhecida. Uma duração medida abaixo de um milissegundo pode aparecer como **0 ms**.

## Verificação

Os [testes da mesa](../../tests/test_mesa.py) cobrem a apresentação de registros antigos, a revisão do executor, o aviso de mudança de formato, a distinção entre cancelamentos e a reserva sem recibo. A bateria conjunta com os testes dos painéis de equipes e consultas passou em uma pasta temporária no Windows, com 21 casos sem interface gráfica. O [roteiro Tk](../../ensaios/verificar_consultas.py) passou com a janela oculta. Ele verificou a seleção de cada linha e a distribuição de cinco tentativas entre dois executores. Também passaram os roteiros de equipes, acessos e janela principal. O ensaio de demonstração usa outra base e inicia com uma rodada já concluída.

```powershell
python -E -B -S -s -m unittest -v tests.test_mesa tests.test_painel_times tests.test_painel_consultas
python -I -B -S ensaios/verificar_consultas.py
```
