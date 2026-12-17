# Comparar os achados de duas rodadas

**WOLF 0.15.0 · 12/12/2026 · Dados sintéticos**

O [painel](../../apps/desktop/painel_rodadas.py) coloca duas revisões do mesmo par de relatórios lado a lado. A referência é uma rodada anterior aprovada. A candidata já deve ter os pareceres consolidados e estar sob revisão ou aprovada. A [fila](../../packages/orchestration/fila.py) valida os pedidos das duas rodadas antes de entregar a [comparação](../../packages/orchestration/rodadas.py). A comparação reaproveita os resultados registrados.

## Conferir uma mudança de equipe ou de base

1. Em **Revisões**, selecione a candidata. **Comparar rodadas** aparece quando há uma referência aprovada para o mesmo par. A primeira opção é a aprovação mais recente anterior à candidata. Para comparar com outra, mude **Referência aprovada**.
2. Em **Achados**, use **Só divergências** para localizar mudanças de cobertura, motivo, origem ou prioridade. **Altas ausentes** destaca itens que tiveram prioridade humana alta na referência e ficaram sem achado na candidata. Uma sugestão de prioridade alta pelo agente, por si só, não basta para entrar nesse filtro.
3. Use **Todos os achados** para consultar também os casos iguais. A lista reúne os achados de pelo menos uma das duas rodadas. Uma página mostra até cem itens. **Anterior** e **Próxima** mudam a página.
4. Selecione um item. O detalhe preserva o valor zero e distingue ausência, falha e item fora do relatório. Quando houve consulta histórica, indica também a base e seu valor. A coluna de prioridade de cada rodada apresenta a sugestão do especialista e a marca da supervisão, nessa ordem. Um travessão representa a falta daquela classificação.
5. Em **Equipes e consumo**, confira as versões das equipes, a base histórica, o provedor configurado e o efetivo de cada especialista, a regra e a triagem. O tempo soma apenas as tentativas medidas. **Sem medição** e **0 ms** têm significados diferentes. Os dados não permitem estimar o custo de APIs.

**Bases diferentes podem explicar a divergência.** Na [demonstração local](../../ensaios/preparar_demonstracao.py), a rodada 1 está aprovada. Conclua o processamento da rodada 2 e volte a **Revisões**. Na comparação, a candidata destaca a queda do SKU-006 com base no valor histórico 8. A primeira rodada não tinha essa base. Esse achado adicional não prova superioridade do provedor.

## Recuperar um achado omitido

Uma mudança ausente na candidata pode continuar disponível em **Outras mudanças**. Em projeto protegido, somente o supervisor pode usar **Incluir na rodada**. Confira o item e confirme. O WOLF registra uma inclusão manual, sem copiar o motivo do especialista, a sugestão ou a prioridade humana da referência. A aprovação permanece pendente. Para classificar ou desfazer a inclusão, use **Voltar às revisões → Abrir rodada** e siga o [guia de conferência](painel-conferencia.md).

Se o prazo venceu, renove a candidata na [mesa](../../apps/desktop/mesa.py). Se outra janela alterou a rodada, confira o estado atual em **Voltar às revisões** antes de tentar outra inclusão. A lista recarrega os pedidos e preserva a seleção da candidata. Uma rodada aprovada permite somente consulta.

## Verificação local

O [ensaio com Tk oculto](../../ensaios/verificar_rodadas.py) gerou três relatórios com 107 leituras, duas versões da equipe, três rodadas e contas descartáveis de gestão, auditoria e supervisão. A referência teve 103 achados e a candidata começou com um. O auditor consultou as duas páginas, trocou a referência aprovada e localizou uma alta ausente, sem permissão para incluir. O supervisor desistiu de uma confirmação, recebeu uma recusa após uma inclusão concorrente e então incluiu manualmente o item recuperado. A candidata terminou com três achados, as mesmas tentativas e sem aprovação. A referência permaneceu intacta.

A prova também conferiu prazo vencido e expiração da sessão durante a comparação. Ao expirar, a sessão perdeu acesso e a janela fechou sem exibir os resultados. Com Tk 8.6.15 a 96 DPI, o cabeçalho de Revisões com o botão de comparação solicitou 497 pixels de largura para 696 disponíveis na largura mínima. É uma medida do leiaute solicitado pelo Tk em janela oculta. A verificação visual em outras escalas permanece pendente.

Para repetir em uma cópia temporária com Python 3.12 e Tk, use

```powershell
python -E -s -B -S -m unittest tests.test_painel_rodadas tests.test_mesa tests.test_painel_consultas
python -I -B -S ensaios/verificar_rodadas.py
python -I -B -S ensaios/verificar_treino.py
```

Os [seis testes do painel](../../tests/test_painel_rodadas.py), os 24 testes de regressão e o roteiro de treino passaram no Windows. Os testes usaram somente dados sintéticos. O roteiro de comparação passou novamente em uma cópia temporária usando os módulos do `WOLF.pyzw` de SHA-256 `636ba400d67f4133a9140a665487df3630e209778082fe2192d924b7a9371be5`.

## Reabertura do exercício portátil 0.15.0

Para repetir a prova da 0.15.0, use as fontes e o ZIP originais daquela versão no Windows com Python e Tk. O [roteiro atual](../../ensaios/verificar_portatil.py) também confere a [cobertura da 0.16](../decisoes/019-cobertura.md#distribuição).

```powershell
python -I -B -S ensaios/verificar_portatil.py WOLF-0.15.0-portatil.zip
```

A prova confere o SHA-256 do ZIP (`4d606c6ede80b2922ed6ed638d58d70cdf336bc0901143d14190be09970ca869`), as 106 entradas do manifesto e a igualdade byte a byte de `programa/WOLF.pyzw` com o [aplicativo reconstruído](../../scripts/empacotar.py). Uma revisão que gere bytes diferentes exige nova validação. Do ZIP saem apenas o aplicativo e os dez arquivos sintéticos de `rodadas/dados`, em diretório temporário. Os dois processos usam o mesmo diretório e um perfil descartável.

Seguindo `rodadas/LEIA-ME.txt`, o primeiro processo abriu a rodada 3 em `local/teste`, conferiu dois recibos e consolidou os pareceres. A comparação com a rodada 1 mostrou seis divergências e duas altas ausentes. A confirmação simulada incluiu somente `i03`. O segundo processo reabriu a interface e conferiu os mesmos totais e registros.

- A candidata ficou em revisão com sete achados, cinco em comum com a referência. A união teve nove itens.
- A linha de `i03` manteve a marca alta somente na referência. Na candidata apareceu “Manual · Novo item”, sem sugestão ou marca humana. A diferença de origem preservou as seis divergências. Só `i04` permaneceu em Altas ausentes.
- Restou uma das três tentativas. Os dois recibos, as rodadas aprovadas e as 17 e 19 leituras das fontes permaneceram iguais. A revisão registrou zero novas leituras e zero chamadas externas.

O ensaio passou no Windows com o Tk oculto. Ele exercita botões, filtros e tabelas. A abertura pelos atalhos, a aparência em monitores físicos e uma interrupção abrupta durante gravação ficam fora desta prova.
