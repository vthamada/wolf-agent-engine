# Decisão 048 · Critérios para liberar a operação

Proposta de 16/12/2026 sobre `9b846dc`. Escopo Windows x64, Python 3.12.10, Node 25.9.0 e navegador local com perfil temporário. O [roadmap](../roadmap.md) mantém 57 de 67 itens verificados. A decisão 001 permanece proposta e os seis critérios da Issue #1 foram preservados.

## O que mudou e o que falta comprovar

| Item | Evidência desta revisão | Condição ainda aberta |
| --- | --- | --- |
| 17.3 | [Três cortes de processo](../continuidade-048.md) na vigência do último sinal. A reserva voltou à fila. Um início sem confirmação ficou incerto. O recibo confirmado foi preservado. | Realizar o [procedimento de reinício do Windows](../continuidade-047.md) em janela autorizada. Conferir também a recuperação das agendas do Estúdio. |
| 18.1 | No Desktop, o agente de API exige a mesma revisão de conexão que o usuário conferiu. A troca de configuração bloqueia a reserva até novo vínculo. As três assinaturas retornaram referências locais de conta. | Verificar autorização de uso empresarial por titular e modalidade. A revisão de conexão não identifica o titular de uma chave. O Antigravity pessoal continua fora do despacho empresarial. |
| 18.2 | [Cotas de API por período](../modelos-http.md), medição das assinaturas e disputa pelo último débito no mesmo perfil. | Confrontar as medições com extratos e fazer a disputa por um controlador central a partir de dispositivos distintos. O Desktop aplica os limites no perfil Windows. Não compartilhar o SQLite por sincronização de arquivos. |
| 18.4 | Mesmo pedido público no Qwen local, direto e pelo Hermes com transporte adaptado. | Expandir a comparação por tarefa, validar as condições da versão distribuída e homologar cada API com credencial, preço e teto autorizados. |
| 19.3 | O [diário](../aceite-048.md) exige as cinco etapas, indicação explícita e coerência de erros, dificuldades e duração. A conclusão agregada continua disponível em treino. | Percurso feito por operadores reais, com registro das dificuldades. |
| 20.4 | [Prova de restauração](../recuperacao-048.md) sem publicação. Verificação do livro, filas, auditoria e permissões, recusa após vencimento ou perda de recibo. | Restaurar a organização em outra estação Windows autorizada e comparar o resultado com os objetivos de perda e recuperação. |
| 21.4 | O verificador recusa aceite sem tempo positivo e revisão futura. O custo desconhecido continua pendente. | Conferência manual da Nova Estrela e decisão do responsável. A Olist é a referência cadastral. A comparação automática não mede tempo ou erro humano. |
| 22.3 | Painel de sinal, nova tentativa de leitura durante gravações concorrentes, interrupções de processos e falta de espaço injetada durante restauração. | Definir plantão, capacidade, disponibilidade, perda e tempo toleráveis. Medir esses indicadores em ambiente operacional e testar resposta a incidentes. |
| 22.4 | A [implantação](../../packages/enterprise/implantacao.py) informa ao gestor, supervisor e auditor a cobertura dos operadores com uso confirmado e o total de recibos pendentes e incertos no projeto. O servidor revalida o livro ao ampliar. | Assinatura de distribuição, suporte e treinamento reais, [liberação gradual](../rollout-047.md), observação e aceite da organização. |
| E21 | O [ensaio da regra](../aceite-048.md) exige decisão compatível, tempo positivo e pares conclusivos. Interromper o piloto impede o ensaio. | Referência humana autorizada e avaliação independente com cobertura e classes suficientes. Nenhuma regra ativa mudou. |

## Provedores e custos

A consulta real de catálogo do Desktop identificou nove opções no Codex, três no Claude Code e onze no Antigravity. Os clientes forneceram, respectivamente, uma janela de franquia, nenhuma medição percentual e duas janelas. As consultas não geraram respostas de IA. Os percentuais são apresentados na consulta, sem persistir o identificador pessoal no catálogo. O saldo disponível no provedor pode mudar. O vínculo pelo login não substitui a verificação da modalidade e de cobranças extras.

A revisão de conexão de cada agente de API é conferida antes de enviar. O [controle](../../packages/providers/config_modelos.py) verifica limites por dia, semana e mês UTC com uma reserva por recibo dentro de transação de escrita. Reservas antigas sem data contam em todos os períodos. O menor saldo vale, inclusive zero. Há uma verificação prévia do custo em chamadas da coordenação paralela, incluindo uma correção possível. Cada geração reserva individualmente. Não há garantia de que um grupo terá saldo até o fim se outra execução consumir a mesma cota.

O [teste em seis processos](../../ensaios/disputa_api048.py) autorizou uma reserva, recusou cinco e recuperou a mesma chave em novo processo sem outro débito. O ensaio usou um perfil separado e nenhuma chamada de geração. Os testes também cobriram virada UTC, recuo do relógio, revisão alterada, migração e orçamento insuficiente para uma rodada. O limite de chamadas não representa teto monetário. Não houve ativação de API comercial.

## Hermes com modelo local

O [ensaio](../../ensaios/comparar_hermes_local.py) usou a instalação Windows do [Hermes 0.7.0, revisão 99ff375](../pesquisa/hermes16.md), incluindo a adaptação registrada para Windows. O Docker Desktop estava sem o serviço Linux disponível. Não foi iniciado um serviço persistente. A prova desta revisão usou processos com perfis temporários, ambiente reduzido e restrição dos eventos de rede Python a loopback. Esse isolamento é parcial. Os ensaios de contêiner anteriores com a versão 1.0.2 têm escopo distinto.

O mesmo pedido público solicitou a primeira ação em caso de chamada incerta. O modelo foi o [Qwen3 4B Instruct no Ollama](../pesquisa/contas15.md#modelo-local). O [transporte do Desktop](../../packages/providers/modelos_http.py) usou o mesmo formato, limite de saída e temperatura. No Hermes, a classe local desativa a persona e as ferramentas e encaminha o pedido pela função de geração do WOLF. O conteúdo veio do modelo real. O adaptador converteu a resposta local para o tipo esperado pelo executor.

| Rota | Acerto | Tokens de entrada / saída | Tempo observado |
| --- | ---: | ---: | ---: |
| WOLF direto | 1/1 | 122 / 16 | 32,36 s |
| Hermes com transporte WOLF | 1/1 | 122 / 16 | 30,50 s |

As primeiras tentativas com o Hermes revelaram uma dependência do PATH no ambiente temporário e o uso da interface de streaming mesmo sem consumidor. Uma execução não passou pelo medidor do adaptador e ficou fora da tabela. O ensaio final cobre ambos os pontos de entrada e fecha o cliente padrão antes de rodar a tarefa. Os tempos incluem a preparação do agente no caminho Hermes. Carga inicial e ordem podem afetar a medição. Um acerto por rota não sustenta uma escolha de desempenho. Mantemos o executor atual. Não foi apurado custo elétrico ou monetário. Os modelos e o Hermes não acompanham a distribuição.

## Reprodução local

Os lotes abaixo têm sobreposição. Passaram 20 testes de continuidade, 30 de homologação e recuperação durante o desenvolvimento, 72 de implantação e regressão e 82 do Desktop, clientes e grupos na última passagem. Três testes adicionais de custódia passaram em lote próprio. Os testes isolados usam dados descartáveis. As validações reais de clientes e do modelo local estão identificadas acima.

```powershell
python -B -S -m unittest tests.test_continuidade048 tests.test_servico tests.test_continuidade
python -B -S -m unittest tests.test_homologacao16 tests.test_empresa.ConferenciaTeste tests.test_triagem15 tests.test_diario_ui tests.test_implantacao tests.test_custodia_org
python -B -S -m unittest tests.test_implantacao tests.test_wolf_engine tests.test_antigravity tests.test_livre tests.test_misto tests.test_consumo tests.test_contratos_ia
python -B -S -m unittest tests.test_desktop tests.test_livre tests.test_coordenacao tests.test_misto tests.test_memoria_livre tests.test_grupos_ui tests.test_antigravity
python -I -B -S ensaios/disputa_api048.py
python -I -B -S ensaios/desktop/verificar_limites.py
python -B -S -m tests.test_implantacao
python -I -B -S ensaios/validar_estudio.py --empresa
```

Para repetir a comparação local, use a instalação indicada, a pasta de ensaios `.private` fora do Git e o Ollama já ativo em loopback com o modelo instalado.

```powershell
python -I -B -S ensaios/comparar_hermes_local.py direto
python -I -B -S ensaios/comparar_hermes_local.py hermes
```

## Pacotes candidatos

O teste do Desktop verificou o formulário em larguras de 390 e 1.200 pixels, salvou os limites com zero disponível, vinculou um agente e confirmou zero tentativas. A prova de implantação passou em 320 e 1.440 pixels. O navegador verificou organização protegida, perfis, diário, custos, aprovações e reversão em uma cópia. O Desktop inicia vazio. O Estúdio inclui a área de simulação e a Central empresarial separada.

```powershell
python -I -B -S scripts/desktop/empacotar.py WOLF-Desktop-048.zip
python -I -B -S ensaios/desktop/verificar.py WOLF-Desktop-047.zip WOLF-Desktop-048.zip
python -I -B -S scripts/empacotar_estudio.py WOLF-Estudio-048.zip
```

A montagem exige arquivos de destino novos. A integridade dos manifestos e a igualdade do PYZ nos dois pacotes foram verificadas. O ciclo de instalação no perfil temporário cobriu instalação, base ocupada, atualização, reinstalação, reversão e remoção. Uma cópia privada da segunda tarefa da [revisão 047](047-producao.md) foi reaberta com o Python 3.14.11 e o PYZ do novo ZIP. Foram recuperadas oito respostas distintas, oito tentativas acumuladas e zero pendências, com o envio bloqueado. Nenhum perfil foi anexado ao ZIP.

| Artefato local | SHA-256 |
| --- | --- |
| WOLF-Desktop-048.zip | `d6e2fe48e09fb5e83f6165d9d0527a890c9c63dc50f1727fbf4fbed74761ced1` |
| WOLF-Estudio-048.zip | `9a8370e8c6828392b58e27d75ac2edf078281940d6f6783aac98aa229c20dd58` |
| WOLF-Estudio.pyz | `c1d076629603bc7944b6ceb62fdac94e9119320d1ddacb02afc0b99d9046eb98` |

Os hashes permitem conferir integridade. Os pacotes estão sem assinatura de distribuição e não foram publicados. A reversão do lançador preserva os dados e não restaura controles ausentes em versões anteriores. Suspenda o uso de APIs pagas antes de reverter.
