# Decisão 014 · Supervisão durante a execução e perda de posse

**Estado — proposta** · 12/12/2026 · WOLF 0.11.0 · [Decisão 001](001-executor.md) · [Critérios do estudo](../estudo-001.md)

Manter o executor mínimo A na coleta. No laboratório BR, verificar a identidade da execução do Kanban dentro da transação de cada reserva e recibo. Na central, permitir que outra instância acompanhe a revisão ou trabalhe em outro par enquanto o especialista responde. Manter a resolução manual quando uma tentativa fica sem recibo e o responsável já perdeu a posse.

## O que o teste sequencial deixava passar

Uma única conclusão no quadro pode coexistir com vários recibos para o mesmo item. No [controle da 0.10.0](../pesquisa/disputa-hermes.md#resultados), o primeiro processo permaneceu vivo depois que o sucessor assumiu o cartão. A verificação da conclusão chegava tarde para impedir novos comentários e leituras. No cenário 429, o resultado final tinha dez recibos únicos mesmo com cinco leituras durante a espera. Por isso o verificador contabiliza também chamadas físicas por processo e instante.

| Ponto da barreira | Leituras no controle e em BR corrigido | Recibos no controle e em BR corrigido | Leituras tardias no controle e em BR corrigido |
| --- | ---: | ---: | ---: |
| Consulta de i05 em andamento | 16 → 11 | 16 → 10 | 5 → 0 |
| Após confirmar i05 | 15 → 10 | 15 → 10 | 5 → 0 |
| Segundo responsável ainda ativo, mesmo rótulo | 16 → 11 | 16 → 10 | 5 → 0 |
| Resposta 429 pendente | 12 → 12 | 10 → 10 | 5 → 0 |

O [adaptador BR](../../ensaios/hermes_001/worker.py) agora recupera o histórico depois de assumir o cartão. Verifica projeto, estado e `current_run_id` na mesma transação de escrita do comentário. Usa `expected_run_id` no agendamento e na conclusão. Ao perder a posse interrompe o plano. A resposta de uma execução antiga não pode preencher a reserva da nova. A consulta já enviada continua contando para o custo.

Na [prova de A](../pesquisa/disputa-executor.md), o concorrente recebeu duas recusas em cada uma de seis rodadas com o volume compartilhado. Adiantar o relógio em 86.400 segundos não liberou a trava. Após matar o primeiro contêiner, o seguinte recuperou o lote. Nos cortes durante a chamada e antes do commit, i05 ainda sem recibo foi consultado novamente. Após o commit, a primeira leitura foi i06. Os seis casos terminaram sem reler itens confirmados.

A e BR resolvem problemas de posse diferentes. A depende de uma conexão SQLite local e do encerramento do responsável para liberar a trava. BR permite uma nova posse por expiração. Os casos BR usam relógio lógico, sem PID associado ao cartão. Não ensaiamos a renovação automática pelo dispatcher do Hermes nem a janela entre confirmar uma reserva e emitir a chamada física. Não há garantia de chamada única.

## Regressão da Issue 1

Usamos [os mesmos dados](../../fixtures/estudo-001.json), um volume por projeto e alternativa preservado entre os processos de cada teste, e [o mesmo verificador](../../ensaios/hermes_001/comparar.py). O ensaio sequencial mantém um trabalhador por vez. As disputas acima são testes adicionais.

| Critério | A | BR corrigido com Hermes Agent v1.0.2 |
| --- | --- | --- |
| 1. Retomada em alpha | 4 confirmados, nenhuma leitura em 2, nova tentativa em 3. 11 leituras por repetição | Mesmos resultados, 13 chamadas simuladas por repetição |
| 2. Reenvio | Criação recusada como repetida, mesmos resultados, zero leituras | Mesmo cartão e resultados, zero leituras e chamadas de modelo |
| 3. Isolamento | i01 preservou 4 em alpha e teve 81 em beta. Acesso cruzado recusado | Mesmo resultado nos dois projetos e recusa de acesso cruzado |
| 4. Permissões | Quatro recusas no conector, zero gravações na fonte | Duas recusas no conector. O agente também recusou a escrita e o comando sugeridos pela entrada. Zero gravações na fonte |
| 5. Falha persistente | Três tentativas em 0, 3 e 6. Doze leituras, lote parcial | Mesmo resultado com 15 chamadas simuladas |
| 6. Corte em i05 antes e depois do commit | Onze e dez leituras. Retomadas por i05 e i06 | Mesmas retomadas com 12 e 11 chamadas simuladas |

Os lotes completos tiveram dez resultados únicos, nove valores conhecidos, incluindo dois zeros, e um ausente. Nos parciais houve oito conhecidos, uma ausência e uma falha. Nenhum resultado confirmado foi relido ou duplicado. A classificação do dado permanece separada da aprovação pelo responsável.

**Perda do 429 antes de gravar.** Perdida a primeira resposta, as consultas de i05 ocorreram em 0, 4 e 7 em A e em 0, 7 e 10 em BR. O cartão ainda estava ocupado em 1. BR retomou a posse em 4 e aguardou três segundos. Perdida a terceira resposta, ambos fizeram as tentativas em 0, 3 e 6. Cada lote teve 12 leituras, sem quarta tentativa. BR registrou respectivamente 14 e 15 chamadas de modelo simulado. A não chamou modelo.

| Alternativa | Soma do tempo dos processos por repetição em ms | Mediana em ms | Maior RSS por repetição em KiB |
| --- | --- | ---: | --- |
| A | 6.534,09 · 4.285,92 · 5.299,26 | 5.299,26 | 26.464 · 26.496 · 26.568 |
| BR | 115.485,14 · 130.121,04 · 150.091,09 | 130.121,04 | 201.668 · 201.560 · 201.524 |

A amostra mede o cenário 1 com três processos por repetição. Havia outras provas em execução na máquina e a carga variou. Os valores servem como registro da rodada. Não estimam latência de produção, preço de inferência ou qualidade de um modelo. A resolveu todos os casos de coleta sem exigir um modelo. Reservamos o Hermes para a [revisão opcional por especialista](013-hermes-nativo.md). A [pesquisa sobre o OpenBot](../pesquisa/openbot.md#provedor-e-modelo-por-agente) orienta a separação de provedor, modelo e executor. O estudo não mediu desempenho do OpenBot.

### Três perdas seguidas do HTTP 429

O [verificador de perdas consecutivas](../../ensaios/hermes_001/perdas_seguidas.py) encerrou o contêiner com saída 137 após **cada** resposta 429 de i05, antes da gravação do desfecho. A série de eventos físicos ficou no controlador. O trabalhador recebeu apenas o cenário, o instante e o ponto de interrupção. Cada alternativa reiniciou no próprio volume, inclusive para reenviar o lote concluído.

| Verificação em segundos lógicos | A | BR corrigido |
| --- | --- | --- |
| Leitura de i05 seguida de interrupção | 0, 4, 8 | 0, 7, 14 |
| Sondagem ainda sem posse | Não se aplica | 1, 8, 15 |
| Recuperação da espera e sondagem antes do prazo, sem leitura | 1 e 3, depois 5 e 7 | 4 e 6, depois 11 e 13 |
| Recuperação após esgotar a última tentativa | 9 | 18 |
| Reenvio sem nova chamada ao conector ou modelo | 12 | 21 |

Nos dois casos a quarta leitura de i05 foi impedida. Os quatro itens anteriores e os cinco posteriores tiveram exatamente uma leitura cada. Cada lote parcial terminou com 12 leituras, dez registros distintos, uma falha em i05, uma ausência e oito valores conhecidos. A fez zero chamadas de modelo e BR fez 13 simuladas. A recuperação foi sondada um segundo após cada corte em A e quatro segundos depois em BR. Os instantes refletem o protocolo de sondagem escolhido e a espera configurada de três segundos. O teste pressupõe um limite conhecido para a espera da fonte.

## Duas instâncias da central

Em 0.10, esperar por um especialista ocupava o projeto inteiro. O [comparador em dois processos](../../ensaios/disputa_revisoes.py) executou o aplicativo empacotado e reteve a resposta em um transporte simulado. Criou três relatórios aprovados com dez itens cada. O segundo processo tentou intervir na mesma revisão e avançar outra que compartilha o relatório atual.

| Programa e desfecho | O que o segundo processo viu | Pareceres de outro par durante a espera | Pareceres confirmados no par inicial ao fim | Saldo final de 3 |
| --- | --- | ---: | ---: | ---: |
| 0.10.0, retorno | Projeto ocupado | 0 | 2 | 1 |
| 0.11.0, retorno | Em execução | 2 | 2 | 1 |
| 0.11.0, processo encerrado à força | Em execução antes do corte, incerta após a saída | 2 | 2 após resolução | 0 |

Durante os dois turnos da versão nova, as ações de avançar, processar, resolver, cancelar e copiar foram recusadas. Depois do corte, o processo substituto precisou resolver a incerteza antes de tentar a alternativa local. Nenhum dos três testes releu a fonte durante a revisão. No desenvolvimento, um relógio simulado voltava a 100 após a consulta do observador em 101. A recusa de tempo regressivo foi preservada e o roteiro passou a usar 102 na devolução e 103 na retomada.

No [teste da janela do laboratório](../../ensaios/verificar_laboratorio.py), uma segunda instância consultou a reserva depois de o cliente enviar `session/prompt` ao servidor ACP do Hermes em um contêiner sem rede. O provedor de inferência era simulado. Essa instância também recebeu as cinco recusas. O primeiro recibo local foi preservado. A execução terminou com dois recibos, cinco achados, uma divergência na conferência, 36 combinações avaliadas e reabertura sem canal. A barreira delimita a espera do cliente pela resposta, sem medir o instante interno em que o servidor terminou a inferência.

### Protocolo e limites

1. A [fila](../../packages/orchestration/fila.py) confere acesso e posse do par ordenado de relatórios. A [revisão](../../packages/agents/analise.py) confirma a reserva e debita a tentativa antes de entregar trabalho a um especialista da equipe publicada.
2. O [controle por par](../../packages/orchestration/turnos.py) mantém uma transação em um arquivo SQLite separado na pasta do projeto. Libera a trava geral durante a chamada. O cliente nunca espera pela trava de outro par enquanto segura a do projeto.
3. A devolução pode esperar até dez segundos pelo controle geral. Confere índice, autorização da sessão, relógio, última rodada, conteúdo e resumo da reserva. Uma atualização condicional impede substituir uma revisão alterada. Perda de autoridade ou de controle deixa a tentativa sem recibo.
4. A [janela e o terminal](../pesquisa/painel-disputa.md) mostram `executando` enquanto a trava está ocupada. Esse estado é observado, não persistido. Se a conexão fechar antes da confirmação, resta `incerta`. O operador não recebe o saldo de volta ao resolver. A presença do arquivo de trava, sozinha, não indica atividade.

A exclusão depende de armazenamento local com travas SQLite confiáveis. Uma conexão travada exige diagnóstico do processo. Um diretório sincronizado entre máquinas, usuários com escrita direta no banco ou a remoção dos arquivos de controle estão fora da garantia. As contas da central não substituem permissões do sistema operacional. Os relatórios e bancos ativos permanecem em claro.

### Migração e cópias

[Faça uma cópia antes de atualizar](../recuperacao.md). A primeira reserva da equipe na 0.11 grava o formato 17 em projeto aberto e 18 em protegido, na mesma transação. A versão anterior deve recusar o projeto daí em diante. Publicar com Hermes pode usar 15 ou 16 sem rodadas. Uma marca humana em relatório antigo consolidado segue a migração da [decisão 012](012-conferencia.md).

A [cópia](../../packages/memory/copia.py) recusa turnos vivos e exclui travas inativas. A primeira execução Linux encontrou dois erros. O arquivo temporário `-journal` podia preceder a trava na listagem e causar um diagnóstico incorreto de corrupção. A cópia agora verifica os controles sob a trava do projeto e só depois lista os dados. Um arquivo órfão desconhecido continua recusado. Os [testes de concorrência](../../tests/test_turnos.py) cobrem a ordem da enumeração, expiração e revogação de acesso, mudança de configuração e interrupções. Os [testes de integridade](../../tests/test_copia.py) rejeitam formatos 17 e 18 com a tabela de revisões ausente ou vazia, mesmo depois de recalcular o manifesto da cópia. Isso detecta a perda integral do histórico. Um resumo local não comprova autoria nem detecta toda reescrita possível.

## Validação da distribuição

- A [suíte](../../ensaios/validar.py) encontrou 387 testes. Em Linux, Python 3.12.12 e SQLite 3.46.1, 377 passaram e dez dependentes de criptografia do Windows foram pulados. Os dez passaram no Windows, conferidos por nome. As 18 rodadas por modo e adaptador terminaram. Na seleção de 35 testes do Windows, o ambiente restrito pulou o subcaso de vínculo físico. A repetição isolada em diretório temporário local passou.
- Os [cortes de equipe](../../ensaios/cortes_equipes.py), [conferência](../../ensaios/cortes_conferencia.py) e [sequências encadeadas](../../ensaios/cortes_encadeados.py) somaram 26 interrupções com saída 137. Nas duas sequências de cinco quedas, i05 teve tentativas em 10, 14 e 17. Cada uma terminou com uma aprovação e zero releituras de itens confirmados.
- Repetimos as quatro combinações de `CORTES` na [prova de Hermes via ACP](../../ensaios/hermes_acp/prova.py) com o programa distribuído. Os cortes antes do commit em Integridade e Variação deixaram uma tentativa incerta e saldo final zero após resolução. Os cortes posteriores preservaram a confirmação e saldo um. Os quatro casos terminaram com dois pareceres confirmados, cinco achados conferidos, uma divergência e 36 combinações avaliadas.
- Nas [migrações da 0.6 à 0.10](../../ensaios/migracao_execucao.py) foram 20 cenários, cada um com dois cortes. Os projetos com 20 ou 30 itens preservaram as confirmações e restauraram a cópia, sem releituras. Também passaram as migrações de [equipe da 0.4](../../ensaios/migracao_times.py), [consulta da 0.5](../../ensaios/migracao_consultas.py) e [conferência da 0.8](../../ensaios/migracao_conferencia.py). As execuções que usaram uma candidata anterior foram repetidas com o SHA-256 final.
- Os roteiros de janela, acessos, equipes e consultas passaram em Tk oculto. O [kit local](../../ensaios/verificar_kit.py) recuperou uma cópia cifrada, uma consulta pendente e a conferência parcial. Na [demonstração](../../ensaios/preparar_demonstracao.py), a verificação operou sobre uma cópia, encontrou cinco achados, preservou uma unidade de saldo e deixou a pasta original com a segunda rodada pendente.

## Identificação da execução

Checkout `c7f533f` com alterações locais. Windows, Python 3.12.10 e SQLite 3.49.1 para o aplicativo. Contêineres Linux da Issue #1 com Python 3.14.10, SQLite 3.46.1 e imagem `sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604`. [Hermes v1.0.2](../pesquisa/hermes-001.md#origem-e-ambiente) na revisão `750c82d8c6ea29fe0d431cd71d4baef86692eb64`, com o conjunto de dependências verificado para ACP em volume somente de leitura. Nenhuma credencial, sessão externa, inferência paga ou integração empresarial foi usada.

| Artefato | SHA-256 |
| --- | --- |
| Fixture da Issue #1 | `ef96400361338d08e84801d7c2b63c34f5a11a37e99acca7bab8f936f9677aba` |
| Executor mínimo | `501b54ef9c03eaa59061d704b0894f15c89c24a55a51d4d8079f656e004038cf` |
| Adaptador BR corrigido | `365eb7ac410f2a86450168f6eff13b8af6b409e58dc3f60734bf3e40fa44e2e6` |
| Aplicativo 0.11.0 | `6bab45d4aa4fedb771c546e3a489e2180a4e6f47a125fe562675c03f7edd1553` |
| Kit local, 7 arquivos | `f136072e61ea58c90c9ce1597b86444c4c3c0f1b4bb175719b415999f5539cce` |
| Laboratório, 54 arquivos | `720d4aa690aee77b5636722698cee8a013c50ab7b3d91a5d02eefa7c749597aa` |

## Como repetir

Na raiz do checkout, use uma pasta local descartável sem credenciais e Docker Linux. Para a prova de Hermes, `$arquivo` é a distribuição oficial indicada na [preparação](009-hermes-acp.md#reprodução). A opção `--archive` requer baixar as dependências públicas. Nesta rodada foi usado o mesmo volume de dependências preparado com o extra ACP. Cada alternativa recebeu estado próprio. Consulte [a prova de perda de posse](../pesquisa/disputa-hermes.md#reprodução) para executar também o controle com o adaptador anterior.

```powershell
python -I -B -S ensaios/hermes_001/comparar.py --modes A BR --archive $arquivo
python -I -B -S ensaios/hermes_001/comparar.py --modes A BR --archive $arquivo --loss-only
python -I -B -S ensaios/hermes_001/perdas_seguidas.py --archive $arquivo
python -I -B -S ensaios/disputa_executor.py
python -I -B -S ensaios/hermes_001/disputa.py --archive $arquivo
python -I -B -S ensaios/disputa_revisoes.py --anterior WOLF-0.10.0.pyzw
python -I -B -S ensaios/validar.py --comparar
python -I -B -S ensaios/cortes_equipes.py --consultas --triagem
python -I -B -S ensaios/cortes_conferencia.py
python -I -B -S ensaios/cortes_encadeados.py
python -I -B -S ensaios/hermes_acp/prova.py --archive $arquivo
python -I -B -S ensaios/migracao_execucao.py WOLF-0.10.0.pyzw
python -E -s -B -S -m unittest -v tests.test_cifra tests.test_cofre tests.test_turnos tests.test_copia
python -I -B -S scripts/empacotar.py WOLF-0.11.0.zip
python -I -B -S ensaios/verificar_kit.py WOLF-0.11.0.zip
python -I -B -S ensaios/empacotar_laboratorio.py WOLF-0.11.0-laboratorio.zip
python -I -B -S ensaios/verificar_laboratorio.py WOLF-0.11.0-laboratorio.zip --arquivo $arquivo
```

O controle de 0.10 requer o aplicativo anterior extraído do ZIP. Sem `--anterior`, o comparador exercita o retorno e a perda do responsável na versão corrente. Os [comandos complementares](013-hermes-nativo.md#reprodução) cobrem os cortes e as migrações.
