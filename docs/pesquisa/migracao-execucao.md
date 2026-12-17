# Migração de revisões com identificação do executor

**Proposta · 12/12/2026 · WOLF local 0.7.0**

Este registro descreve a transição para a versão 0.7.0. A [decisão 011](../decisoes/011-triagem.md) documenta as provas de atualização para a 0.8.0 e os dois eventos que exigem o novo formato.

## O que muda para quem opera a fila

Ao abrir um projeto da [versão 0.6.0](../decisoes/008-consultas.md), os pareceres antigos continuam válidos. As tentativas antigas conservam a informação que existia na origem. Por exemplo, `acp` identificava o transporte. Esse campo isolado não comprova qual programa executou a análise.

Guarde uma cópia antes de processar uma equipe na versão 0.7.0. A [primeira reserva identificada](../../packages/agents/analise.py) e a mudança de formato do projeto entram na mesma transação. A partir desse commit, o projeto requer a versão 0.7.0 ou uma versão compatível. A mudança vale mesmo que o processo termine antes de enviar a solicitação ao especialista. Use a cópia anterior em uma pasta separada para recuperar o estado anterior. A cópia não inclui operações posteriores à sua criação.

## Ensaio de migração

O [verificador](../../ensaios/migracao_execucao.py) abriu quatro projetos temporários. Cada projeto começou na 0.6.0 com os relatórios [anterior](../../fixtures/catalogo-exemplo.csv) e [atual](../../fixtures/catalogo-revisao.csv) aprovados, uma [equipe publicada](../../packages/agents/times.py) e o parecer de Integridade confirmado. Nos projetos com a [base histórica](../../fixtures/catalogo-base.csv), a pergunta sobre a queda de 8 para 2 do SKU-006 ficou pendente. Os arquivos de entrada temporários foram removidos após a importação. O teste interrompe a execução se o conector ou o importador voltar a ser chamado durante a migração.

| Projeto 0.6.0 | Índice após o corte antes do commit | Índice após o corte depois do commit | Cópia restaurada | Itens confirmados na origem | Releituras | Achados por caminho |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| Aberto, dois relatórios | 3 | 7 | Em pasta | 20 | 0 | 4 |
| Protegido, dois relatórios | 4 | 8 | Cifrada | 20 | 0 | 4 |
| Aberto, três relatórios | 5 | 7 | Em pasta | 30 | 0 | 5 |
| Protegido, três relatórios | 6 | 8 | Cifrada | 30 | 0 | 5 |

Foram oito encerramentos abruptos nos processos filhos do Windows. A abertura pela 0.7.0 preservou os bytes do índice antes da autenticação. Os cortes reutilizaram os mesmos bancos de cada cenário. As verificações de integridade e chaves estrangeiras do SQLite passaram.

1. **Antes do commit da reserva** o filho saiu com código 73. O processo seguinte reabriu a fila e o SQLite preservou o formato anterior. A 0.6.0 recuperou a mesma revisão, comparada por SHA-256 de seu conteúdo.
2. **Depois do commit da reserva** outro filho saiu com código 74. A 0.6.0 recusou o índice novo, deixando o arquivo inalterado. A revisão continha uma tentativa de Variação reservada e sem recibo. O bloqueio de `passo` e `processar` impediu novo envio automático. Nos dois projetos protegidos, só a supervisão pôde resolver a incerteza. O WOLF conservou o custo da reserva e usou o ACP local como alternativa autorizada. Restaram zero tentativas.
3. **Na cópia feita pela 0.7.0 antes da migração**, restaurada em outra pasta, Variação foi o único novo despacho. O processo local concluiu a revisão com uma tentativa restante. A [cópia cifrada](../../packages/security/cofre.py) exigiu nova autenticação na fila. Os dois caminhos terminaram com os mesmos achados e, quando aplicável, uma única resposta histórica. A primeira tentativa permaneceu idêntica à da 0.6.0.

As novas tentativas gravam executor, versão e [vínculos de reserva e recibo](../../packages/core/execucao.py). A tentativa interrompida conserva o vínculo da reserva e permanece sem recibo. As regras são determinísticas e o modelo de IA é nulo. O controle mostra como tratar um despacho incerto mesmo quando o verificador sabe que o processo caiu antes da chamada. Não houve troca com provedor de IA externo, teste de falta de energia ou execução concorrente.

## Versões verificadas

Windows 11, Python 3.12.10 e SQLite 3.49.1. Cada programa antigo foi conferido pelo SHA-256 do arquivo `WOLF.pyzw` antes de ser copiado para a pasta temporária. A série completa foi repetida contra o [aplicativo distribuído](../decisoes/010-execucao.md#distribuição-e-atualização). O SHA-256 de destino conferiu nos três roteiros.

| Origem | SHA-256 do aplicativo anterior | SHA-256 da versão 0.7.0 |
| --- | --- | --- |
| 0.4.0 | `80e776340820428f490eb4714ae3bd4ef541d01a21e98ba8385c22664c372ea3` | `14598e2fdd4572bf7645e423fa905da7e0a873144495899220d0d169d468d31a` |
| 0.5.0 | `06d3f7c2dca2e7510fcd4a984c845b2e3c4627767dbbe5898f305062f7923294` | `14598e2fdd4572bf7645e423fa905da7e0a873144495899220d0d169d468d31a` |
| 0.6.0 | `70970ca262a623d0067e54d761ac97d2b2bdd70e42cadc3980f6f49686536c78` | `14598e2fdd4572bf7645e423fa905da7e0a873144495899220d0d169d468d31a` |

A [migração da 0.4.0](../../ensaios/migracao_times.py) preservou quatro achados ao criar a equipe e ao publicar uma segunda versão. A [migração da 0.5.0](../../ensaios/migracao_consultas.py) preservou o índice 4 no corte anterior à reserva e impediu a abertura do índice 8 pela 0.5.0. A passagem da primeira rodada para a revisão com base acrescentou o quinto achado. Os dois roteiros mantiveram as confirmações sem repetir a coleta.

## Como reproduzir

Em Windows com suporte ao CNG, usar Python 3.12 e os três aplicativos originais das distribuições anteriores. Na raiz do checkout, informar como argumento o caminho local do arquivo correspondente. Os nomes abaixo são ilustrativos. Cada comando prepara uma cópia nova e descarta o próprio ambiente de teste ao sair.

```powershell
python -I -B -S ensaios/migracao_times.py WOLF-0.4.0.pyzw
python -I -B -S ensaios/migracao_consultas.py WOLF-0.5.0.pyzw
python -I -B -S ensaios/migracao_execucao.py WOLF-0.6.0.pyzw
```

Para atribuir resultados a uma distribuição específica, conferir se o SHA-256 impresso no fim da execução corresponde ao aplicativo extraído do ZIP dessa distribuição.
