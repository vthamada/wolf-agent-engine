# Retomada de uma seleção de missões após seis interrupções

**Reprodução com a 0.20.0.** A tabela abaixo preserva os resultados da 0.14. O [roteiro atual](../../ensaios/cortes_lote.py) exige conferir a segunda resposta 429 em **Coleta**. O prazo já registrado na cota continua em 6 e o último bloqueio termina em 9. A [decisão 023](../decisoes/023-recibo-leitura.md#conferência-do-pacote) detalha o novo resultado.

**Issue #1 · WOLF 0.14.0 · 12/12/2026 · ensaio sintético.** A [fila local](../../packages/orchestration/fila.py) retomou as missões selecionadas após três quedas em cada cenário. As leituras e os resultados finais coincidiram com os respectivos controles contínuos. **Nenhum item confirmado foi relido ou duplicado.** A conclusão do lote deixou as missões aguardando aprovação humana.

## O que foi medido

O [verificador](../../ensaios/cortes_lote.py) usa os dez itens de `alpha` da [fixture do estudo 001](../../fixtures/estudo-001.json). Na falha transitória, a missão `batch-01` divide a cota com `outra`, que recebe os mesmos itens sem falha. Os pedidos são fornecidos em ordem inversa à prioridade. Na falha persistente, apenas `batch-01` é selecionada. Em ambos os casos, uma nova missão autorizada, `posterior`, tem prioridade superior às selecionadas. Ela permanece pronta com zero reservas e zero leituras.

| Cenário | Execução | Leituras | Resultados | Tentativas de i05 em `batch-01` | Fim |
| --- | --- | ---: | ---: | --- | ---: |
| 429 transitório | Contínua | 21 | 20 | 0 e 3 | 3 |
| 429 transitório | Três cortes | 21 | 20 | 0 e 3 | 5 |
| 429 persistente | Contínua | 12 | 10 | 0, 3 e 6 | 9 |
| 429 persistente | Três cortes | 12 | 10 | 0, 3 e 7 | 10 |

Os instantes estão em segundos do relógio lógico. Cada missão selecionada preservou dois zeros e um dado ausente em `i06`. No cenário persistente, `i05` ficou com qualidade `failed` após o terceiro 429. Não houve quarta tentativa. Cada missão selecionada passou por uma autorização e uma consolidação, sem chamar um provedor de IA.

## Fronteiras de interrupção

| Cenário | Queda | Reabertura | Evidência observada |
| --- | ---: | ---: | --- |
| Ambos | 1 | 2 | Durante a espera pelo primeiro 429, quatro resultados e cinco leituras. Com espera permitida de zero segundos, o lote devolveu `limite` sem executar etapas. A nova consulta a `i05` só ocorreu em 3. |
| Transitório | 3 | 4 | Após o commit da segunda tentativa de `i05`, cinco resultados e seis leituras. A próxima consulta foi `i06`. |
| Transitório | 4 | 5 | Após dez resultados de `batch-01`, antes do novo passo de `outra`. A próxima consulta foi `i01` de `outra`. |
| Persistente | 3 | 4 | O segundo 429 chegou à cota com prazo 6. A missão ainda tinha uma reserva sem desfecho. A recuperação conservou a tentativa consumida e aplicou três segundos de espera desde a reabertura, até 7. |
| Persistente | 8 | 9 | Após o terceiro 429, a missão já tinha cinco resultados. O bloqueio compartilhado permaneceu até 10, quando a consulta de `i06` foi liberada. |

O processo recebe `SIGKILL` num ponto controlado. O contêiner seguinte abre o mesmo volume. O operador simulado consulta o [plano](../../packages/orchestration/lote.py) e reapresenta os pedidos atuais apenas para os códigos da seleção original. Um pedido anterior à autorização e o reenvio após a consolidação foram recusados. A seleção exige nova ação do operador a cada reabertura.

## Como conferir

Na raiz do checkout, com Python 3.12 e a imagem Linux da [suíte](../../ensaios/validar.py) já disponível no Docker local, execute

```powershell
python -I -B -S ensaios/cortes_lote.py
```

O controlador monta somente o [aplicativo empacotado](../../scripts/empacotar.py) e a sonda. Os resultados esperados permanecem no host. Cada contêiner roda como usuário 65534, sem rede externa, com raiz somente para leitura, uma CPU e 128 MiB. Os controles contínuos e os dois roteiros interrompidos usam pastas distintas no mesmo volume. O verificador exige saída 137 nos seis cortes e zero nos quatro encerramentos normais. Ele confere o descarte do volume ao final.

A sonda registra a entrada no [conector](../../wolf_engine.py) antes de cada consulta. O controlador compara a sequência completa de missão, item, tentativa e instante com o roteiro esperado. A cada corte, reabertura e encerramento, conexões de leitura verificam a integridade e as chaves estrangeiras no índice, na [cota](../../packages/missions/cotas.py) e em cada banco de missão. Os recibos, as tentativas e o resumo criptográfico dos resultados precisam coincidir entre a queda e a reabertura. A comparação de cada resultado inclui missão, item, qualidade e valor.

Esta evidência complementa a [decisão 001](../decisoes/001-executor.md) e os [cortes de reconciliação de cota](cortes-cota.md). O ensaio usa um processo por vez, tempo simulado e armazenamento preservado. Não mede tempo real de rede, falha do disco, concorrência entre máquinas ou efeitos remotos.

Base local `c7f533f` com alterações. Python 3.12.10 no host. Python 3.12.12 e SQLite 3.46.1 no contêiner. A prova foi repetida depois do ajuste de elegibilidade na espera por cota. Os dois pacotes produziram os mesmos resultados nesta matriz. O verificador normaliza apenas os finais de linha da fixture para calcular a soma de referência. A leitura do arquivo em LF e CRLF produziu dados idênticos, e uma alteração do identificador `i05` foi recusada.

| Artefato | SHA-256 |
| --- | --- |
| Imagem Linux | `f3fa41d74a768c2fce8016b98c191ae8c1bacd8f1152870a3f9f87d350920b7c` |
| WOLF.pyzw na primeira prova | `6e67d7e96138c612940f4cf8f2a6ec52cb034e174ef356992504d8d29565f588` |
| WOLF.pyzw após o ajuste de elegibilidade | `069fd15c6799a68c504a3f51e290df122706f443b4ed6f9538cee6a538071e1d` |
| Verificador da repetição final | `770ffd33c2bd450984a2c1396dca200961258b8c157b098689f48edfd08eb2c1` |
| Fixture original com CRLF | `ef96400361338d08e84801d7c2b63c34f5a11a37e99acca7bab8f936f9677aba` |
| Entrada sem gabarito no aplicativo | `b8a67de9b60d65192f94c925bc1d93676c7a920fdc08859c4034f5abba1b6897` |
