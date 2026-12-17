# Recuperação de uma seleção de cem mudanças após queda do processo

**WOLF 0.16.0 · 12/12/2026 · proposta** · [Estudo 001](../estudo-001.md)

O [ensaio](../../ensaios/cortes_cobertura.py) interrompeu dez processos no mesmo volume. Na primeira seleção de cem itens, uma conexão SQLite independente viu zero inclusões antes do commit e cem depois. A segunda seleção, com um único item, elevou o total a 101. Cada seleção confirmada deixou uma conclusão de auditoria, independentemente do tamanho. As dez reaberturas preservaram o estado observado no corte.

## Preparação

O verificador conferiu os hashes dos catálogos [anterior](../../fixtures/catalogo-exemplo.csv) e [atual](../../fixtures/catalogo-revisao.csv) da [prova anterior](cortes-rodadas.md). Na cópia temporária do atual, acrescentou os itens `SKU-012` a `SKU-111`, todos com valor 1. Os dois relatórios aprovados somaram 120 leituras, dez no anterior e 110 no atual. Entre os 111 identificadores distintos, quatro permaneceram estáveis e 107 mudaram.

O operador usou duas versões da mesma equipe local. A primeira aplicou Cadastro via ACP simulado e Limiar em processo separado. Apontou 105 mudanças. O supervisor marcou os 101 itens novos como prioridade alta, os outros quatro como normais e aprovou a referência. A segunda usou Cobertura em processo separado e Limiar via ACP simulado. Os quatro achados comuns receberam prioridade normal. As 101 entradas novas ficaram de fora da segunda rodada.

A [cobertura](../../packages/orchestration/cobertura.py) apresentou também duas mudanças que nenhuma das equipes destacou. O valor de `SKU-001` passou de 4 a 5. O de `SKU-006` passou de ausente a 2, com variação numérica indefinida. Por isso, a segunda rodada ofereceu 103 mudanças para inclusão, enquanto a [comparação dos achados](../../packages/orchestration/rodadas.py) mostrou 101 prioridades altas ausentes. As duas mudanças sem alerta ficaram de fora por escolha do roteiro. A cobertura da referência permaneceu inalterada mesmo após a aprovação da segunda rodada.

## O que ficou gravado

O supervisor enviou os cem itens adicionais em ordem inversa e, na segunda seleção, `SKU-011`. A [revisão](../../packages/agents/analise.py) registrou cada inclusão como um evento individual, em ordem de referência interna dentro de cada lote. A [fila](../../packages/orchestration/fila.py) registrou a conclusão da operação na mesma transação. Depois das inclusões, o supervisor marcou os cem itens como normais na segunda rodada e conservou a alta de `SKU-011`. A escolha de prioridade na referência continuou independente.

Cada linha reúne dois cortes reais por `SIGKILL`, um antes e outro depois do commit. Os números acumulados mostram o estado visível antes e depois, conferido novamente na reabertura. A última coluna conta apenas conclusões de auditoria das ações submetidas a corte.

| Decisão na segunda rodada | Inclusões | Mudanças disponíveis | Prioridades pendentes | Conclusões |
| --- | ---: | ---: | ---: | ---: |
| Incluir cem | 0 → 100 | 103 → 3 | 0 → 100 | 0 → 1 |
| Incluir uma | 100 → 101 | 3 → 2 | 100 → 101 | 1 → 2 |
| Marcar cem como normais | 101 → 101 | 2 → 2 | 101 → 1 | 2 → 3 |
| Marcar uma como alta | 101 → 101 | 2 → 2 | 1 → 0 | 3 → 4 |
| Aprovar | 101 → 101 | 2 → 0 | 0 → 0 | 4 → 5 |

Antes de cada commit, a auditoria mostrou apenas o início daquela tentativa. O pedido permaneceu atual e permitiu reenviar a decisão. Após o commit, a auditoria mostrou início e conclusão. O pedido antigo foi recusado para a mesma ação, para a cobertura e para a comparação. A aprovação ficou bloqueada enquanto havia prioridades pendentes. Depois da aprovação, a rodada recusou nova inclusão e nova aprovação.

## Tentativas recusadas e verificações

O teste submeteu sete seleções inválidas. Duas tinham tamanho proibido, zero ou 101. Outras quatro combinavam 99 mudanças disponíveis com um achado automático, um item estável, um identificador inexistente ou uma repetição. A última combinava uma mudança disponível com outra já incluída. Após cada recusa, o pedido, os eventos e a projeção da segunda rodada permaneceram intactos e a auditoria não indicou sucesso. A conta de operador também não pôde enviar as decisões de supervisão.

Os dois relatórios conservaram as 120 leituras e uma consolidação cada. Cada rodada usou duas tentativas das três disponíveis. O saldo permaneceu em uma, com as quatro reservas e os quatro recibos verificáveis ao final. O verificador monitorou o conector, o importador de CSV, os despachos local e ACP e a triagem durante a retomada. Detectaria também chamadas cuja exceção fosse tratada pela aplicação. Não houve releitura nem nova tentativa automática. O índice SQLite passou nas verificações de integridade e chaves estrangeiras.

## Reprodução

Na raiz do repositório, com Python 3.12 e Docker Linux local, execute

```powershell
python -I -B -S ensaios/cortes_cobertura.py
```

O comando gera o [aplicativo](../../scripts/empacotar.py) em pasta temporária e usa a imagem da [suíte local](../../ensaios/validar.py) sem baixar dependências. Onze contêineres consecutivos usam a mesma imagem e um único volume descartável por execução do comando. Os dez primeiros saíram com código 137, o último com código zero. A rede externa ficou desativada, os arquivos de entrada foram montados para leitura e as contas sintéticas foram autenticadas novamente em cada reabertura. O verificador confirmou a remoção do volume.

| Identificação | Valor |
| --- | --- |
| Base com alterações locais | `c7f533f` |
| Ambiente nos contêineres | Python 3.12.12 e SQLite 3.46.1 |
| SHA-256 de `WOLF.pyzw` 0.16.0 | `83d87bb2d974eb1eef389b7d1ec1a08e99f98ffb898301b29c87a3ebd086966c` |
| SHA-256 do CSV ampliado com finais LF | `5924b72ada1a8325fa5002ca250648e26bce21368b4837ef3d9fae6911f25995` |
| SHA-256 de `cortes_cobertura.py` com finais LF | `437d7d2b735d54e42fe8a3130035beb9d0587ff40e4a14366a237565e77e8a0d` |

O ensaio cobre quedas do processo nos limites de cinco transações sobre o mesmo projeto protegido. Não mede falha física de disco, perda do volume, concorrência de dois supervisores, qualidade das prioridades escolhidas ou integração com serviços externos. É uma prova complementar da revisão local, separada dos seis cenários de coleta da Issue #1.
