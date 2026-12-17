# Consumo de cota e retomada da decisão entre dois bancos

**Ensaio sintético · 12/12/2026 · WOLF 0.12.0 e 0.13.0.** Quando a supervisão resolve uma tentativa incerta, o banco da missão registra a decisão antes de a cota compartilhada liberar a vaga. O [verificador](../../ensaios/cortes_cota.py) interrompe essa passagem duas vezes. A pergunta é se concluir a decisão original exige esperar novamente ou consome outra intervenção. A [decisão 001](../decisoes/001-executor.md) trata dos demais cortes da coleta.

## Situação de controle

A [fila](../../packages/orchestration/fila.py) coordena o [executor](../../wolf_engine.py) e a [cota compartilhada](../../packages/missions/cotas.py). A fonte admite uma consulta de cada vez, com até 30 reservas em dez segundos. O projeto alpha tem duas missões independentes, `batch-01` e `outra`. Cada uma recebe os mesmos dez itens da [fixture da Issue #1](../../fixtures/estudo-001.json) sem ativar a falha HTTP. Neste caso, a espera de três segundos decorre da incerteza sobre uma leitura. A simulação usa relógio lógico em segundos.

| Instante | Operação e evidência |
| ---: | --- |
| 10 | O operador inicia a primeira missão. Quatro leituras chegam ao conector e têm resultado confirmado. Primeiro corte na reserva de i05, antes de chamar a fonte. |
| 11 | A segunda missão está pronta, mas não pode consultar. A supervisão reconcilia a reserva de i05 e registra a espera até 14. Segundo corte após gravar a missão e antes de confirmar a cota. |
| 12 | A supervisão repete a ação na fila reaberta. Terceiro corte no mesmo ponto. A vaga e o orçamento continuam comprometidos. |
| 13, 14 ou 16 | A supervisão volta a solicitar a reconciliação, agora antes, exatamente no instante ou após o prazo original. Quarto corte imediatamente depois de confirmar a cota. |
| Após a reabertura | O verificador testa a recusa de nova reconciliação, a espera de ambas as missões e a liberação no instante permitido. O operador conclui primeiro a segunda missão. A primeira retoma por i05, tentativa 2. A supervisão aprova as duas. |

No primeiro e no terceiro caso, a reserva existe apenas no banco da cota no instante do primeiro corte. No segundo, o executor também gravou a tentativa de i05. O primeiro projeto é aberto. Os outros dois usam contas fictícias de operador e supervisor, com nova autenticação após cada interrupção. O verificador testa recusa de acesso sem sessão e recusa de reconciliação e aprovação pelo operador.

O aplicativo 0.12.0 não expunha todos os pontos de corte. No processo desse controle o verificador envolve `Cotas.reservar` e `Cotas.confirmar` para interromper imediatamente após a admissão ou nos limites da confirmação. Os métodos originais continuam responsáveis pelos dados persistidos. Na versão atual o aplicativo chama o observador diretamente. Nos dois casos, a prova conta as invocações do conector separadamente das reservas e confere os bancos SQLite de missão e cota.

## Resultado

No controle 0.12.0, cada reenvio durante a reconciliação gravou outra decisão e deslocou o prazo. Três decisões ficaram na trilha de cada missão interrompida. Na 0.13.0 houve **uma decisão** por missão interrompida, sempre no instante 11. A tentativa originalmente reservada no instante 10 continuou consumida. Nenhuma consulta física foi enviada por ela.

| Ponto do primeiro corte | Confirmação da cota | Prazo na 0.12.0 | Retomada na 0.12.0 | Prazo na 0.13.0 | Retomada na 0.13.0 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Após admissão, antes de gravar a tentativa | 13 | 16 | 16 | 14 | 14 |
| Após gravar a tentativa, antes da chamada | 14 | 17 | 17 | 14 | 14 |
| Após admissão, antes de gravar a tentativa | 16 | 19 | 19 | 14 | 16 |

A [verificação da decisão já gravada](../../packages/orchestration/coleta.py) confere o instante, o prazo, a revisão e a última ação da supervisão. O registro da cota na 0.13.0 conservou o instante 11 e a espera até 14. Quando o fechamento ocorreu no instante 16, a fila liberou as consultas imediatamente. Depois de concluir a reconciliação, as duas versões recusaram uma solicitação adicional da supervisão e recusaram o recuo do relógio.

Por versão, os 12 cortes em 15 contêineres foram confirmados nos pontos esperados. A primeira missão teve 11 reservas e dez leituras. A segunda teve dez reservas e dez leituras. Em cada projeto, o saldo final foi nove unidades. As duas missões terminaram aprovadas uma vez cada, com todos os dez resultados por missão, incluindo dois zeros e um ausente. Nas duas passagens, **zero releituras de itens confirmados**. O controlador conferiu a integridade dos dois bancos de missão, do índice e da cota. Os dois volumes foram descartados, um ao fim de cada passagem.

Este cenário exercita um processo por vez e armazenamento local preservado. O controlador sabe que a chamada ainda não partiu porque produziu o corte e observou as invocações. A ausência de recibo por si só deixa a situação incerta para a aplicação. O ensaio não mede cobrança financeira, perda do disco, falha do host ou efeito remoto.

## Reprodução

Na raiz do checkout, use Python 3.12 e Docker Linux com a imagem da [suíte](../../ensaios/validar.py) já presente. Para o controle, extraia o aplicativo 0.12.0, confira o SHA-256 e forneça seu caminho local em `$anterior`.

```powershell
python -I -B -S ensaios/cortes_cota.py --controle $anterior
python -I -B -S ensaios/cortes_cota.py
```

Cada comando cria um único volume e o preserva nas 15 execuções, com uma pasta por caso. O controlador exige saída 137 em cada um dos quatro cortes e zero na quinta execução de cada caso. Confere a remoção do volume no final. O cliente usa configuração temporária e o daemon Linux local. Os contêineres não têm rede externa ou privilégios, executam com usuário 65534, sistema de arquivos raiz somente para leitura, uma CPU e 128 MiB. A montagem de leitura contém o aplicativo e o roteiro. As contas de teste recebem segredos descartáveis por entrada padrão.

Base local `c7f533f` com alterações. Python 3.12.12 e SQLite 3.46.1 no contêiner. Imagem `sha256:f3fa41d74a768c2fce8016b98c191ae8c1bacd8f1152870a3f9f87d350920b7c`.

| Artefato | SHA-256 |
| --- | --- |
| Controle 0.12.0 | `6494ddbc74030f949a04935229eb6545b484f6937fb16ebc5f4ba9c412796945` |
| Aplicativo 0.13.0 na primeira prova | `62d0eb2bd51d585847f6851be34b95070ac14960d43a2391e3c81a5964ca0874` |
| Aplicativo 0.13.0 na repetição com a exibição do prazo corrigida, mesmos resultados | `b923762565142be0d6004e8b8c3a6b0b8a07ffbace0d91c47e0b2f2dab68f3ba` |
| Verificador | `e4a5c4b6f9ceaddc277802b4f1ee8bb1c7b7a84afe2f1dfee582302df0f46abc` |
| Fixture | `ef96400361338d08e84801d7c2b63c34f5a11a37e99acca7bab8f936f9677aba` |
