# Retomada da conferência humana por achado

**Proposta · WOLF 0.9.0 · 12/12/2026**

A [triagem](painel-triagem.md) sugere prioridades. A [conferência](../../packages/orchestration/conferencia.py) registra uma escolha humana sobre cada achado. A pergunta deste ensaio é se o supervisor consegue distinguir uma marcação perdida antes do commit de uma escolha já gravada sem repetir os pareceres ou alterar as sugestões.

## Protocolo

O [roteiro](../../ensaios/cortes_conferencia.py) usa uma única rodada protegida com os catálogos [base](../../fixtures/catalogo-base.csv), [anterior](../../fixtures/catalogo-exemplo.csv) e [atual](../../fixtures/catalogo-revisao.csv) do kit. São 30 evidências sintéticas. Integridade usa ACP simulado e Bayes padrão. Variação usa um processo do WOLF e três vizinhos. A dupla produziu cinco achados, incluindo uma queda na consulta histórica de SKU-006. O supervisor incluiu SKU-011 manualmente, sem sugestão de modelo.

O [ambiente](../../ensaios/cortes_analise.py) monta o [aplicativo empacotado](../../scripts/empacotar.py), os roteiros e os três CSV em modo de leitura. Cada contêiner Linux usa um usuário sem privilégios, sem rede externa, com um núcleo e 128 MiB de memória. O mesmo volume descartável contém os dados nas sete execuções. As contas são de teste, com segredos efêmeros passados pela entrada padrão. Cada reinício exige nova autenticação. O relógio lógico avança de 0 a 6.

O processo recebe `SIGKILL` imediatamente antes ou depois de a transação do [histórico da rodada](../../packages/agents/analise.py) gravar o evento. O controlador externo exige saída 137, guarda o identificador anterior do pedido e compara um resumo SHA-256 das tentativas, consulta e sugestões. Um corte anterior ao commit preserva o pedido anterior para repetir a operação. Após o commit, o pedido deve mudar e qualquer reenvio com o identificador anterior deve ser recusado. O histórico da rodada determina o que foi gravado. Uma ação apenas iniciada na trilha de acesso não comprova a conclusão.

## Resultado em contêiner

A série de desenvolvimento usou Python 3.12.12, SQLite 3.46.1 e o aplicativo WOLF 0.9.0 de SHA-256 `97e3be560f44a48f5197ec32bdaa58583670a7d2fdaf956edb6ae682c90e8e0c`, anterior ao ajuste do aviso de compatibilidade no painel. Os seis cortes produziram código 137 nos limites previstos. A sétima execução terminou com código zero e o ambiente confirmou o descarte do volume. O resumo identifica apenas o aplicativo ensaiado nesta série.

| Corte | Operação interrompida | Estado encontrado ao reabrir |
| --- | --- | --- |
| 1 | Antes de marcar SKU-006 e SKU-007 como normais | Conferência ainda inativa. Nenhuma escolha parcial. |
| 2 | Depois da marcação em lote | Duas escolhas normais e quatro pendências. |
| 3 | Antes de corrigir SKU-006 para alta | Duas escolhas normais preservadas. |
| 4 | Depois da correção | Uma alta, uma normal e quatro pendências. |
| 5 | Antes da aprovação, após marcar os demais como altos | Cinco altas e uma normal. Rodada aberta para revisão. |
| 6 | Depois da aprovação | Uma aprovação, seis achados e uma tentativa de saldo. |

Ao fim, havia cinco prioridades altas, uma normal, zero pendências e zero divergências entre os cinco achados classificados automaticamente e suas últimas marcas humanas. O achado manual entrou na contagem de seis conferidos e ficou fora do cálculo de divergências. O verificador conferiu o responsável e o instante de cada decisão, as seis classificações da exportação e a unicidade da rodada. O operador não conseguiu marcar ou aprovar. O supervisor não conseguiu aprovar com pendências. As seis interrupções mantiveram os dois recibos e a resposta histórica. Nenhum modelo foi chamado de novo e não houve releitura da fonte. A integridade e as chaves estrangeiras do SQLite foram conferidas em cada processo.

## Reprodução

Use uma cópia local sem credenciais, Python 3.12 e a imagem Docker Linux já disponível conforme o identificador de [validar.py](../../ensaios/validar.py). Execute na raiz do projeto.

```powershell
python -I -B -S ensaios/cortes_conferencia.py
```

O teste cobre o formato 12 com uma equipe previamente publicada e decisões em sequência. Não mede concorrência entre supervisores, quebra de energia do armazenamento físico, desempenho em produção ou qualidade das classificações comerciais. Os cortes exercitam operações locais sem efeito externo. A [Issue #1](../estudo-001.md) tem cenários próprios para a coleta e o HTTP 429.
