# Recuperação do treino e da primeira previsão em um volume local

**Ensaio sintético · 12/12/2026 · WOLF 0.12.0.** A [prova de recuperação](../../ensaios/cortes_treino.py) verifica duas transações diferentes. A primeira vincula um treino à conferência aprovada. A segunda confirma o parecer de Integridade com a sugestão de prioridade daquele treino. A [decisão 001](../decisoes/001-executor.md) continua sendo a referência para interrupções durante a coleta.

## Procedimento

O controlador empacota o aplicativo uma vez e cria um único volume de dados para quatro projetos. Cada projeto usa cinco contêineres sucessivos no mesmo volume. O próprio processo termina com `SIGKILL` em quatro pontos controlados. Cada corte exige a saída 137 e o identificador da etapa esperada. O último contêiner precisa sair com código zero. A cada reabertura o verificador consulta a versão do índice, a integridade do SQLite e as chaves estrangeiras.

Os quatro CSV sintéticos são criados dentro do volume. Cada projeto recebe 26 observações, distribuídas em dois pares de relatórios com sete e seis itens. Os arquivos CSV são removidos após a importação e aprovação. O primeiro par gera uma conferência com duas prioridades altas e três normais. O segundo usa outros identificadores e valores. A prova recusa qualquer nova leitura do conector ou abertura de CSV após a preparação. Nos projetos protegidos, gestor, operador e supervisor recebem contas fictícias distintas e autenticam-se novamente em cada processo. Os segredos descartáveis circulam apenas pelo canal de entrada.

| Ponto do corte | Evidência exigida no processo seguinte |
| --- | --- |
| Antes do commit do treino | A tabela de treinos ainda não existe, o formato anterior permanece e a revisão aprovada conserva o mesmo pedido. |
| Depois do commit do treino | Há um treino com número 1 e instante da segunda tentativa. Reenviar a solicitação devolve o mesmo registro sem extrair os exemplos outra vez. |
| Antes do commit do primeiro recibo de Integridade | A reserva existe, com uma das três unidades consumida e nenhuma confirmação. O pedido de continuação é recusado até a supervisão resolver a incerteza. |
| Depois do commit do recibo da nova tentativa de Integridade | A segunda reserva tem recibo. A retomada executa e classifica apenas Variação. A primeira tentativa permanece incerta e debitada. |

O verificador escolhe Bayes padrão em Integridade e três vizinhos em Variação. Os dois usam o treino do respectivo projeto. Ele confere o número e o resumo do treino nas três reservas e nos dois recibos. A última retomada preserva as duas primeiras tentativas, conclui os dois pareceres e permite aprovar a rodada com cinco achados classificados. O saldo final é zero. A [descrição dos classificadores](modelos-projeto.md) explica as condições de uso de cada método.

## Resultado

A passagem final levou **215,433 s** no relógio do host, do início do controlador à confirmação do descarte do volume. Os 16 cortes retornaram o código 137 nos pontos esperados. Os quatro processos finais saíram com código zero. Foram preservadas 104 observações, com quatro treinos e oito pareceres confirmados ao todo, sem releitura de itens nem repetição de parecer confirmado.

| Projeto | Índice antes do treino | Após o treino | Após publicar a equipe treinada | Releituras de itens | Treinos | Pareceres confirmados |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Aberto com equipe publicada | 19 | 21 | 21 | 0 | 1 | 2 |
| Protegido com equipe publicada | 20 | 22 | 22 | 0 | 1 | 2 |
| Aberto sem equipe publicada | 13 | 23 | 21 | 0 | 1 | 2 |
| Protegido sem equipe publicada | 14 | 24 | 22 | 0 | 1 | 2 |

Houve 16 interrupções em 20 contêineres por passagem. Cada projeto manteve 26 observações confirmadas. O treino guardou uma prioridade alta e uma normal de Integridade, e uma alta e duas normais de Variação. Em cada projeto, foi necessário calcular Integridade novamente uma vez porque a primeira resposta chegou ao processo e o respectivo recibo se perdeu antes do commit. Após confirmar o recibo, nenhuma nova execução de Integridade ocorreu.

O ensaio cobre encerramento abrupto de processo em armazenamento local que permanece acessível. Não simula perda de energia no host, dano físico, múltiplos gravadores simultâneos, inferência remota ou implantação. A repetição de uma resposta sem recibo pode ter custo. A decisão de resolver a tentativa é uma ação explícita da supervisão, simulada pelo roteiro.

A passagem final já inclui as correções de validação do histórico e de proteção contra uso de fontes indiretas do treino. Cada projeto desta prova gera apenas um treino. Os cenários de histórico danificado e de reutilização de uma fonte de treino anterior em uma cadeia de treinos têm [testes separados](../../tests/test_treinos.py).

## Reprodução

Na raiz de uma cópia de trabalho local, com Python 3.12, Docker Linux e a imagem indicada em [validar.py](../../ensaios/validar.py) já disponível, execute

```powershell
python -I -B -S ensaios/cortes_treino.py
```

O cliente acessa somente o daemon local com configuração temporária. A montagem de leitura contém o arquivo do aplicativo e o roteiro de corte. Cada contêiner usa o usuário 65534, uma CPU, 128 MiB de limite, rede desativada e sistema de arquivos raiz somente para leitura. O verificador usa um novo volume por passagem, remove o volume ao terminar e exige confirmação da remoção. Não há dependência do laboratório Hermes ou acesso a contas externas.

Base local `c7f533f` com alterações. Python 3.12.12 e SQLite 3.46.1 no contêiner. Imagem `sha256:f3fa41d74a768c2fce8016b98c191ae8c1bacd8f1152870a3f9f87d350920b7c`.

| Artefato | SHA-256 |
| --- | --- |
| Aplicativo na passagem final | `6494ddbc74030f949a04935229eb6545b484f6937fb16ebc5f4ba9c412796945` |
| Controlador `ensaios/cortes_treino.py` | `52f42a926b1a5554c9b230d37ba9838ac182830e2f860919d5a65af03d91cf44` |
| Aplicativo nas duas passagens preparatórias | `1801d506240e6703941540ce451af30815eb1a54d094aedcbcf81f6fb1e99968` |

O controlador imprime o resumo do aplicativo a cada execução. Todos os pontos de interrupção, códigos de saída e resultados por projeto da passagem final coincidiram com os da passagem anterior.
