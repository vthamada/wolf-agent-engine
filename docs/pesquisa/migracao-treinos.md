# Migração de uma equipe treinada da 0.12.0 para a 0.13.0

**Ensaio sintético · 12/12/2026 · Windows.** O [verificador](../../ensaios/migracao_treinos.py) usa o aplicativo anterior empacotado e a [demonstração de treino](../../ensaios/preparar_treino.py). A pergunta é se os dois especialistas podem terminar a mesma revisão em versões diferentes, sem perder o vínculo ao treino nem repetir o trabalho confirmado.

## Resultado por projeto

| Evidência | Projeto aberto | Projeto protegido |
| --- | ---: | ---: |
| Formato original e após consultar as coletas e revisões na 0.13 | 21 | 22 |
| Formato após interrupção antes do commit da primeira reserva na 0.13 | 21 | 22 |
| Formato após interrupção depois do commit | 27 | 28 |
| Abertura com a 0.12 depois do commit | Recusada | Recusada |
| Relatórios e observações preservados | 9 e 255 | 9 e 255 |
| Treinos preservados | 1 | 1 |
| Achados da prova B aguardando conferência | 42 | 42 |
| Releituras e reclassificações de Integridade | 0 e 0 | 0 e 0 |
| Cópias restauradas | 2 comuns | 2 cifradas |

**Faça uma cópia antes da primeira reserva na 0.13.** A consulta aos registros preservou a versão do índice. O commit da reserva e a mudança de formato ocorreram juntos. O aplicativo anterior recusou o índice migrado sem modificar seus bytes. Ver [orientações para atualização e retorno](../recuperacao.md#atualizar-da-0120-para-a-0130).

## O que foi conferido

1. Em processo isolado, a 0.12 gerou nove arquivos fictícios pelo [roteiro sintético](../../ensaios/avaliar_treino.py), aprovou os nove relatórios e duas revisões e registrou um treino. Na prova B, só Integridade havia entregue o parecer, com Bayes padrão e treino 1. Restavam duas tentativas. O verificador removeu os nove CSV do diretório descartável e impediu novas importações ou chamadas ao conector. No segundo caso, a proteção foi ativada ainda na 0.12 com três contas locais fictícias e segredos temporários.
2. A 0.13 abriu a lista de revisões e examinou cada [coleta](../../packages/orchestration/coleta.py). Os totais de leituras, reservas, confirmações e itens coincidiram em cada relatório. Todos os registros estavam confirmados, sem pendências ou incertezas. A prova comparou os resumos dos relatórios inteiros exceto o relógio da consulta, as duas revisões aprovadas, o treino, as configurações da equipe e a primeira tentativa completa da prova B. O recibo de Integridade manteve a referência à 0.12 e o resumo do treino.
3. O controlador salvou e restaurou uma cópia de controle ainda no formato antigo. No projeto original, interrompeu dois processos em lados opostos do commit da [reserva de Variação](../../packages/agents/analise.py). As saídas 73 e 74 distinguem os dois cortes. Antes do commit, a 0.12 voltou a abrir o projeto e obteve a mesma rodada. Depois do commit, a 0.13 detectou uma tentativa incerta sem recibo e com uma unidade de saldo restante. O teste exigiu a recusa de processamento automático. No projeto protegido, o operador também foi impedido de resolver a incerteza.
4. Após resolução explícita pela supervisão, Variação concluiu a nova tentativa usando três vizinhos com treino 1 na 0.13. O saldo ficou em zero. Na cópia de controle sem interrupção, Variação concluiu com saldo um. Cada caminho fez um único despacho e uma única classificação de Variação. Os pedidos e respostas entre os especialistas e os 42 achados coincidiram. Nenhum achado recebeu decisão humana nessa etapa.
5. A segunda cópia, criada após a migração, restaurou a rodada completa com as mesmas tentativas e recibos. O teste conferiu a integridade do SQLite e as chaves estrangeiras do índice. No projeto protegido, exigiu a recusa de cópia aberta e de consulta sem autenticação após restaurar. A [validação da cópia](../../packages/memory/copia.py) pode refazer a agregação dos exemplos para verificar o treino. Essa verificação não executa novamente a classificação.

## Reprodução

Com Python 3.12 no Windows, use uma cópia descartável do repositório e indique o `WOLF.pyzw` extraído do kit 0.12.0. O verificador checa o SHA-256 antes de executar o aplicativo anterior e gera a 0.13 com o [empacotador local](../../scripts/empacotar.py).

```powershell
python -I -B -S ensaios/migracao_treinos.py .\WOLF-0.12.0\WOLF.pyzw
```

O controlador cria um diretório temporário exclusivo por projeto, inicializa os processos com um ambiente restrito e comunica os segredos descartáveis pela entrada padrão. Não há credenciais de serviço, acesso à empresa, inferência externa ou dependência de Docker. A prova exercita os dois aplicativos em processos separados, sem interação pela janela. Os cortes encerram processos, preservando o armazenamento local. Não simulam dano físico ou indisponibilidade do volume.

Base `c7f533f` com alterações locais. Windows, Python 3.12.10 e SQLite 3.49.1. A proteção das cópias usa Windows CNG.

| Artefato | SHA-256 |
| --- | --- |
| WOLF 0.12.0 | `6494ddbc74030f949a04935229eb6545b484f6937fb16ebc5f4ba9c412796945` |
| Candidata WOLF 0.13.0 usada na migração | `62d0eb2bd51d585847f6851be34b95070ac14960d43a2391e3c81a5964ca0874` |
| WOLF 0.13.0 final, ambos os projetos repetidos com os mesmos resultados | `b923762565142be0d6004e8b8c3a6b0b8a07ffbace0d91c47e0b2f2dab68f3ba` |
| Verificador | `63598f9a493111d6e126036b790a719763c183066379937d56bbbd89973132eb` |
| Gerador de demonstração | `ac25b29ff641b774dd769243475157ab9a4d606f93615e66cf0aaa8dfb3b3ebc` |
| Roteiro dos lotes | `5bb220a6eb4b5badcb63af068c73f30dfd7d1abe9084afc1f58768e1ef08fec7` |
