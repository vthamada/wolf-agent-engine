# Retomada entre o WOLF 0.13.0 e o 0.14.0

**Prova local de 12/12/2026 · Windows · Python 3.12.10 · SQLite 3.49.1**

O [ensaio](../../ensaios/compatibilidade_lote.py) retomou uma coleta e uma rodada de especialistas da versão 0.13.0 com o aplicativo 0.14.0. Em seguida as duas versões conseguiram conferir as reservas e os recibos no mesmo projeto, sem consultar as fontes nem repetir os pareceres.

## Versões verificadas

| Aplicativo | SHA-256 do arquivo executado |
| --- | --- |
| 0.13.0 da distribuição Windows | `b923762565142be0d6004e8b8c3a6b0b8a07ffbace0d91c47e0b2f2dab68f3ba` |
| 0.14.0 gerado por [aplicativo()](../../scripts/empacotar.py) | `069fd15c6799a68c504a3f51e290df122706f443b4ed6f9538cee6a538071e1d` |

O pacote anterior usava a versão do aplicativo para identificar os executores locais. O atual separa [a revisão dos especialistas](../../packages/core/__init__.py) da versão do aplicativo. A [identidade gravada na reserva](../../packages/core/execucao.py) continua em 0.13.0 para os dois especialistas deste teste. A prova verifica também o recibo novo pelo código da versão anterior.

## Quatro processos, um projeto descartável

Cada processo importou os módulos do seu arquivo `.pyzw` em modo isolado. As pastas pessoais e temporárias apontavam para a pasta descartável. O teste usou os [itens sintéticos do estudo 001](../../fixtures/estudo-001.json) e duas cópias de catálogos [antes](../../fixtures/catalogo-exemplo.csv) e [depois](../../fixtures/catalogo-revisao.csv). As cópias foram removidas após a importação. As aprovações dos dois catálogos foram simuladas pelo roteiro para permitir a análise.

| Processo | Resultado observado |
| --- | --- |
| 0.13.0 prepara | No instante lógico 100, `batch-01` tinha quatro resultados confirmados e um HTTP 429 em `i05`, com retorno previsto para 103. A equipe produziu o primeiro parecer de Integridade pelo ACP local. Restaram duas das três tentativas. |
| 0.14.0 retoma | O [lote](../../packages/orchestration/lote.py) com espera zero recusou o avanço no instante 102. Em 103 consultou somente `i05` pela segunda vez e `i06` a `i10` pela primeira vez. O total da missão foi de onze leituras e dez resultados distintos. O zero de `i02` e a ausência de valor em `i06` mantiveram classificações diferentes. A revisão dos catálogos executou apenas Variação em processo local e consolidou quatro achados. Restou uma tentativa. |
| 0.13.0 confere | A versão anterior reconheceu as duas reservas e os dois recibos, inclusive o de Variação criado na 0.14.0. O relatório da coleta aguardava aprovação e a análise aguardava revisão. |
| 0.14.0 confere | A reabertura reproduziu os mesmos resultados, tentativas, equipe e rodada. A origem dos dados continuou indisponível para novas consultas. |

A cada etapa o verificador conferiu a versão 25 do índice do projeto e executou `integrity_check` e `foreign_key_check` no SQLite. Nas duas últimas etapas, o arquivo do índice permaneceu idêntico byte a byte. O teste também comparou os resumos SHA-256 das projeções do projeto e bloqueou chamadas ao conector, à importação e aos dois canais de despacho durante as conferências.

## Como repetir

Na raiz de uma cópia descartável do repositório, com o arquivo anterior disponível localmente, execute o comando abaixo. Ajuste o segundo caminho para indicar o pacote 0.13.0. O roteiro verifica seu SHA-256 antes de carregá-lo e mostra o SHA-256 da versão nova ao terminar.

```powershell
python -I -B -S ensaios/compatibilidade_lote.py .\WOLF-0.13.0.pyzw
```

O resultado cobre um projeto sem contas locais, no índice 25, com uso sequencial dos aplicativos e relógio controlado. Não comprova compatibilidade com todos os índices, escrita concorrente entre versões, provedores externos ou atualização de projetos reais. A coleta e a análise permaneceram pendentes de decisão humana.
