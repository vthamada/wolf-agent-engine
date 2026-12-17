# Decisão 007 · Equipes reproduzíveis e recuperação de pareceres

**Estado — proposta** · 12/12/2026 · WOLF 0.5.0 · Base `c7f533f` com alterações locais.

## Pergunta e proposta

Como permitir que cada especialista use uma configuração diferente e conservar o limite da revisão se o programa parar entre a chamada e o recibo? A [versão anterior](006-acessos.md) já restringia as ações por conta e preservava pareceres confirmados. O operador escolhia as regras novamente em cada rodada. Antes de receber um parecer não havia registro durável do custo de solicitá-lo.

A proposta é publicar [equipes por projeto](../pesquisa/times.md) e registrar primeiro uma reserva por tentativa. A escolha de provedor por agente usa a [pesquisa funcional sobre o OpenBot](../pesquisa/openbot.md#provedor-e-modelo-por-agente) como referência. O contrato de sessão foi testado com o [cliente e o agente ACP locais](../pesquisa/acp-local.md). A implementação usa a biblioteca padrão do Python. Não se incorporaram código, interface, ativos ou prompts do OpenBot.

A [decisão 001](001-executor.md) continua em vigor. A coleta permanece sequencial. O mecanismo de equipes só analisa dois relatórios já aprovados. A troca de execução não interfere na espera nem na cota da fonte. O núcleo não conhece uma empresa ou um sistema de origem específico.

## O que o operador consegue verificar

- Sem catálogo, permanecem disponíveis as revisões com perfis definidos a cada rodada. A publicação da primeira equipe exige a versão 0.5 ou posterior para reabrir o projeto. Em projeto protegido, só o gestor publica. Em projeto aberto, o acesso depende das permissões da pasta.
- O [cadastro de equipes](../pesquisa/painel-times.md) publica Integridade e Variação em conjunto, com provedor, modelo, alternativa opcional, prazo e limite da rodada. A operação exige a versão observada ao iniciar a edição. Uma edição concorrente divergente não sobrescreve a mais recente.
- A [fila](../../packages/orchestration/fila.py) só permite iniciar outra rodada com uma publicação vigente. A [revisão](../../packages/agents/analise.py) já iniciada continua associada ao nome, versão e resumo anteriores. Progresso, versão e pedido são verificados na retomada e na recuperação de uma cópia. A implantação de uma atualização no software das regras ainda exige compatibilidade com os modelos históricos. Fixar uma versão de equipe não arquiva o código do programa.
- Antes de chamar o especialista, a [política de execução](../../packages/agents/roteamento.py) reserva uma tentativa em SQLite. O parecer e a baixa da reserva são confirmados juntos na segunda transação. A vez do próximo agente só começa depois dessa confirmação. A permissão de operação é verificada novamente antes das próximas etapas.
- **Revisões → Consumo** e o comando `consumo` contam reservas, recibos, falhas e incertezas para cada equipe, versão, especialista, forma de execução e regra. O tempo soma apenas tentativas com duração conhecida. O total de reservas é um limite conservador. Uma interrupção pode impedir que uma reserva chegue ao processo. Os indicadores não representam custo monetário, tokens ou chamadas faturadas.

## Regras de falha

| Ocorrência | Decisão |
| --- | --- |
| Primeiro prazo excedido, alternativa aprovada e saldo disponível | Trocar o modo de execução uma única vez e manter o mesmo modelo. Em modo passo a passo, aguardar o próximo comando. |
| Resposta inválida ou falha sem classificação | Bloquear e registrar a recusa. Não guardar a resposta nem trocar automaticamente. |
| Interrupção com reserva e sem recibo | Recusar novo despacho até o supervisor resolver a incerteza ou cancelar. Ao resolver, preservar a tentativa anterior e permitir outra apenas com saldo e limite. Usar a alternativa ou, na ausência dela, repetir o modo original após a decisão. |
| Tentativa esgotada ou saldo insuficiente para concluir os dois pareceres | Bloquear. O supervisor pode cancelar e o operador pode abrir uma nova rodada com outro orçamento. |
| Confirmação anterior à interrupção | Carregar o recibo e pular o especialista já concluído. |

A equipe dispõe de duas a quatro tentativas por rodada e no máximo duas por especialista. Há sempre uma vaga reservada para o segundo enquanto o primeiro não termina. Os três modos executam cálculos locais de leitura e não possuem ferramentas externas. A troca após um prazo expirado não se aplica automaticamente a operações remotas com custo ou efeitos incertos. Seria necessário um contrato próprio de recibos e reconciliação.

## Interrupções reais

O [ensaio das equipes](../../ensaios/cortes_equipes.py) usa o aplicativo empacotado, os dois catálogos do kit, contas sintéticas e o [ambiente descartável das revisões](../../ensaios/cortes_analise.py). Docker Linux, imagem `sha256:f3fa41d74a768c2fce8016b98c191ae8c1bacd8f1152870a3f9f87d350920b7c`, Python 3.12.12, SQLite 3.46.1, usuário 65534, uma CPU, 128 MiB, rede desabilitada e raiz somente leitura.

Os dois especialistas começaram com ACP. A alternativa da integridade foi o cálculo no aplicativo e a da variação foi um processo separado. O teto foi de três tentativas. Em cada caso o controlador verificou a saída 137, reabriu a mesma pasta no mesmo volume com outro contêiner, negou leitura sem sessão e publicou uma segunda versão de equipe antes de retomar a primeira.

| Momento do corte | Reservas ao voltar, integridade / variação | Chamadas ACP na retomada, integridade / variação | Trocas após supervisão em cada caso | Saldo final |
| --- | ---: | ---: | ---: | ---: |
| Antes de confirmar a reserva | 0 / 1 | 2 / 1 | 0 | 1 |
| Logo após confirmar a reserva | 1 / 2 | 1 / 0 | 1 | 0 |
| Após o agente retornar | 1 / 2 | 1 / 0 | 1 | 0 |
| Durante a gravação, antes do commit do recibo | 1 / 2 | 1 / 0 | 1 | 0 |
| Depois do commit do recibo | 1 / 2 | 1 / 0 | 0 | 1 |

Cada par de números refere-se a dois ensaios separados, um com corte na integridade e outro na variação. As dez execuções terminaram com dois pareceres, quatro achados e aprovação do supervisor. As 20 leituras originais permaneceram intactas. Os seis casos intermediários exigiram supervisão. Uma análise sem recibo pôde ser recalculada. Nenhum parecer confirmado foi repetido. Um resultado calculado antes do commit ainda pode se perder.

### Regressão no mesmo volume de cada caso

A série completa somou 42 interrupções com saída 137, incluindo as dez acima. Os tempos da fonte são simulados. Cada caso reutilizou o mesmo volume na retomada. Os scripts descartaram os volumes ao final dos ensaios.

| Ensaio | Cortes | Resultado observado |
| --- | ---: | --- |
| [Revisão sem equipe publicada](../../ensaios/cortes_analise.py) | 8 em projeto aberto e 8 em projeto protegido | Os dois especialistas, a consolidação e a aprovação foram interrompidos antes e depois do commit. A retomada pulou as etapas confirmadas e preservou os quatro achados. |
| [Central](../../ensaios/cortes_central.py) | 6 | Antes do commit de um item houve 11 leituras para dez itens. Depois do commit houve dez. Na falha 429 permanente com queda antes de gravar a resposta, as tentativas ocorreram nos instantes 0, 4 e 7. Com queda depois de gravar, ocorreram em 0, 3 e 6. Ambos os casos encerraram com resultado parcial e uma consolidação. |
| [Missão integrada](../../ensaios/cortes_missao.py) | 10 | Oito conclusões com uma consolidação cada. Em cada uma das duas rotas, o corte antes do recibo da revisão manteve a missão incerta, sem consolidar automaticamente. |

## Custo e escolha

Na [medição de três rodadas com 10.000 referências sintéticas](../pesquisa/acp-local.md), os três modos entregaram os mesmos 10.000 achados. As medianas no Windows foram 63,96 ms no aplicativo, 374,70 ms no processo separado e 505,48 ms por ACP. A comparação inclui inicialização e a conferência adicional do cliente ACP. O cálculo no aplicativo continua adequado para o menor tempo observado. O processo separado permite interromper um agente bloqueado. O modo ACP exercita as mensagens de sessão, seleção e validação do turno. Os dados não demonstram ganho de qualidade do modelo nem permitem estimar latências de IA.

## Como repetir

Use o repositório em cópia descartável sem credenciais e a imagem local definida em [validar.py](../../ensaios/validar.py). Execute cada comando separadamente. Para as três migrações, forneça os aplicativos das distribuições anteriores identificados pelos respectivos scripts.

```powershell
python -I -B -S ensaios/validar.py --comparar
python -I -B -S ensaios/cortes_equipes.py
python -I -B -S ensaios/cortes_analise.py --protegida
python -I -B -S ensaios/cortes_analise.py
python -I -B -S ensaios/cortes_central.py
python -I -B -S ensaios/cortes_missao.py
python -E -s -B -S -m unittest -v
python -I -B -S ensaios/verificar_janela.py
python -I -B -S ensaios/verificar_acessos.py
python -I -B -S ensaios/verificar_times.py
python -I -B -S scripts/empacotar.py WOLF-0.5.0.zip
python -I -B -S ensaios/verificar_kit.py WOLF-0.5.0.zip
python -I -B -S ensaios/migracao_local.py WOLF-0.2.0.pyzw
python -I -B -S ensaios/migracao_acessos.py WOLF-0.3.1.pyzw
python -I -B -S ensaios/migracao_times.py WOLF-0.4.0.pyzw
```

O [teste de roteamento](../../tests/test_roteamento.py) inclui a interrupção de um subprocesso com prazo real de um segundo, a retomada de um projeto com sessão vencida, consumo após troca de versão e bloqueio por resposta inválida. Os [testes do ACP](../../tests/test_acp.py) cobrem os quatro modelos, o pacote, o vínculo da sessão, alterações de mensagens, omissões e encerramento do agente. A suíte Linux registrou 215 testes, com 205 aprovados e dez específicos do Windows omitidos.

No Windows com Python 3.12.10 e SQLite 3.49.1, passaram os 215 testes em ambiente temporário. A validação gráfica com Tk incluiu a [janela](../../ensaios/verificar_janela.py), os [acessos](../../ensaios/verificar_acessos.py) e as [equipes](../../ensaios/verificar_times.py). O último roteiro conferiu a seleção da versão 3, a publicação concorrente da versão 4, as duas tentativas na versão original e o painel de consumo. O [teste de recuperação do ZIP](../../ensaios/verificar_kit.py) cifrou uma segunda cópia com um parecer confirmado, recuperou o mesmo pedido e equipe, terminou o segundo parecer e entregou quatro achados com uma tentativa de saldo.

A [migração da 0.2.0](../../ensaios/migracao_local.py) validou a abertura da fila original e da cópia restaurada. Na [migração da 0.3.1](../../ensaios/migracao_acessos.py), a primeira execução parou porque o ensaio exigia literalmente a versão 0.4.0. O teste passou a conferir a versão empacotada contra a do código em avaliação. A repetição preservou os 20 itens confirmados e executou apenas o especialista de variação na retomada. A [migração da 0.4.0](../../ensaios/migracao_times.py) manteve a rodada na equipe v1 mesmo após publicar v2. Das três tentativas disponíveis, cada especialista consumiu uma e sobrou uma. Nos dois últimos ensaios não houve releitura dos itens confirmados e as versões anteriores recusaram o índice atualizado.

| Distribuição Windows | SHA-256 |
| --- | --- |
| WOLF-0.5.0.zip | `49b40cbb0ffb86f630b6f7391accece5e4ddfc41a4f7e2d3a8fba0f51a0e7392` |
| WOLF.pyzw | `06d3f7c2dca2e7510fcd4a984c845b2e3c4627767dbbe5898f305062f7923294` |

## Limites desta entrega

O agente ACP é um processo local de confiança do próprio WOLF. O contrato de análise dentro das mensagens é específico deste ensaio. Não é um cliente universal. O teste não iniciou o Hermes por ACP, não executou OpenBot e não acessou provedores reais, contas pessoais ou a Nova Estrela. As opções chamadas de modelos são regras determinísticas. A pasta de trabalho continua em claro e a auditoria depende da integridade do computador. Identidade empresarial, isolamento de código de terceiros, efeitos e custo de ferramentas reais e avaliação de qualidade de modelos continuam em aberto.
