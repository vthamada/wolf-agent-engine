# Retomada da análise de dois catálogos aprovados

**WOLF 0.3 · 12/12/2026 · Ensaio local em Docker.** A pergunta é se uma interrupção na gravação de um parecer, da consolidação ou da aprovação leva a novas consultas às fontes ou à repetição de trabalho já confirmado.

## Reprodução

Na raiz de uma cópia descartável, com Docker Linux e a imagem já presente, execute o [verificador](../../ensaios/cortes_analise.py).

```powershell
python -I -B -S ensaios/cortes_analise.py
python -I -B -S ensaios/cortes_analise.py --protegida
```

Na [versão 0.4.0](../decisoes/006-acessos.md) os dois comandos passaram com o aplicativo de SHA-256 `80e776340820428f490eb4714ae3bd4ef541d01a21e98ba8385c22664c372ea3`. O primeiro preserva os oito casos abertos. O segundo repete os cortes após ativar a proteção das missões de origem já aprovadas. Fornece as senhas sintéticas efêmeras somente pela entrada padrão do processo de teste, exige novo login após cada queda e confere a autoria do histórico completo. A rodada ficou com quatro eventos de execução e uma aprovação do supervisor. Nenhum dos dois ensaios interrompeu uma transação de criação de conta.

O verificador gera o [aplicativo](../../scripts/empacotar.py) em pasta temporária, confere os SHA-256 dos dois CSV sintéticos após normalizar as quebras de linha e monta somente o pacote, os CSV e o verificador em modo de leitura. Chama a API [Fila.analise](../../packages/orchestration/fila.py) a partir do zipapp. Não abre a interface gráfica.

- Base WOLF `c7f533f` com as alterações locais. A primeira série usou o aplicativo com SHA-256 `b975bc0b627f90174e71f83a3e507b983cf4136848d5f7258c96e6333dbe49d3`. Após a inclusão da lista de revisões e da verificação dos relatórios, repetimos os oito cortes com a versão 0.3.0 `e761add566aff984d36dbb4fffb174ebbf4ed91e850e88853fab060adffa7555`. Repetimos novamente com a [versão 0.3.1](../decisoes/005-revisao-local.md) `c342a9db99f419e7da08b3ef797716928daf5a29b227867d6b7868992ff15c96`. O resultado foi o mesmo nos oito casos de cada série.
- Docker Linux 29.8.1, Python 3.12.12 e SQLite 3.46.1. Imagem `sha256:f3fa41d74a768c2fce8016b98c191ae8c1bacd8f1152870a3f9f87d350920b7c`. Cada contêiner roda sem rede, com raiz somente leitura, usuário 65534, uma CPU, 128 MiB e limite de 32 processos.
- No instante 0, cada caso cria e aprova duas missões, uma por [catálogo inicial](../../fixtures/catalogo-exemplo.csv) e [revisão](../../fixtures/catalogo-revisao.csv). A análise é recusada até a aprovação dos dois lotes.
- O [coordenador](../../packages/agents/analise.py) usa integridade com cobertura no processo local e variação com o perfil robusto em [processo separado](processo.md). Os analistas recebem referências opacas. Antes do commit o corte ocorre após a instrução SQL e ainda dentro da transação. Depois do commit o corte ocorre ao sair da transação e antes de devolver o estado.
- O verificador encerra o processo com `SIGKILL`, exige saída 137 e o ponto exato da interrupção. No instante 1, um novo contêiner abre o mesmo diretório do mesmo volume. Os oito cenários têm diretórios independentes. O controlador mantém em memória o pedido da transição interrompida para distinguir uma revisão ainda vigente de uma já superada.

## Resultados

Os oito casos passaram em 16 contêineres. A contagem de etapas persistidas inclui os dois pareceres, a consolidação e a aprovação da análise, nessa ordem. O observador dos despachos acompanhou as chamadas reais aos analistas locais antes da queda e na retomada.

| Corte | Etapas persistidas ao reabrir | Analistas chamados na retomada | Aprovação após reabrir |
| --- | ---: | --- | --- |
| Antes de confirmar integridade | 0 | Integridade e variação | Necessária |
| Após confirmar integridade | 1 | Variação | Necessária |
| Antes de confirmar variação | 1 | Variação | Necessária |
| Após confirmar variação | 2 | Nenhum | Necessária |
| Antes de confirmar consolidação | 2 | Nenhum | Necessária |
| Após confirmar consolidação | 3 | Nenhum | Necessária |
| Antes de confirmar aprovação | 3 | Nenhum | Necessária |
| Após confirmar aprovação | 4 | Nenhum | Já persistida |

Cada caso terminou com dois pareceres, uma consolidação, uma aprovação e quatro achados sobre 11 identificadores distintos. Os valores conferidos foram ausência em SKU-005, saída de SKU-009 do lote, mudança para zero em SKU-003 e queda de 7 para 3 em SKU-007. A conferência incluiu a qualidade dos dois lados. O verificador recusou aprovação antecipada, exportação durante a revisão, pedido obsoleto e segunda aprovação. A leitura da rodada concluída e a repetição da criação preservaram o histórico e os achados.

Os dois lotes mantiveram dez leituras cada. Após a aprovação dos lotes, o teste bloqueou chamadas ao conector e nova importação dos arquivos para detectar qualquer tentativa de releitura. O índice passou em `PRAGMA integrity_check`, com uma única rodada no banco de cada cenário. O volume temporário foi removido e a ausência foi verificada.

**Limites.** Nenhum parecer confirmado foi recalculado. Quando o corte antecedeu o commit de um especialista, o cálculo desse especialista aconteceu duas vezes, com um único parecer persistido. A prova atribui a aprovação ao supervisor do roteiro sintético. A interrupção foi do processo coordenador após o retorno dos cálculos. Não simulamos perda de disco, encerramento durante o cálculo de um especialista, decisão de uma pessoa ou efeito em serviço externo.
