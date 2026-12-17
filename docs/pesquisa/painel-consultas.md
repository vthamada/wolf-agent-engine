# Consultas entre especialistas

**WOLF 0.6.0 · 12/12/2026 · Prova local com dados sintéticos.**

Quando o relatório anterior não trouxe um valor e ele reaparece no atual, uma comparação simples mostra a recuperação. Ela não indica o tamanho da variação desde a última medição conhecida. A [mesa de revisão](../../apps/desktop/mesa.py) permite escolher um terceiro relatório aprovado para essa conferência. O operador escolhe a referência. O WOLF não tenta adivinhar a ordem dos dados pela data de importação.

## Como conferir um valor recuperado

1. Em um projeto de teste, importe, processe e aprove o [catálogo de base](../../fixtures/catalogo-base.csv), o [anterior](../../fixtures/catalogo-exemplo.csv) e o [atual](../../fixtures/catalogo-revisao.csv). Publique uma [equipe](painel-times.md) com as regras Cobertura e Limiar.
2. Selecione o relatório atual, use **Comparar**, escolha o relatório anterior e clique em **Analisar em equipe**. A opção **Base histórica** aparece quando existe pelo menos outro relatório aprovado da mesma modalidade e do mesmo projeto. A seleção começa em **Sem base**, inclusive ao criar uma nova rodada.
3. Selecione a base e clique em **Criar revisão**. Confira a ordem, a série e a unidade dos três lotes antes de confirmar. **O primeiro uso de uma base altera o formato do projeto e exige o WOLF 0.6 ou posterior para reabri-lo.** Guarde uma [cópia](../recuperacao.md) antes de converter um projeto existente.
4. Clique em **Um passo**. A aba **Consultas** mostra o pedido de Integridade para que Variação confira o item recuperado. É possível fechar a mesa e reabrir a rodada em **Revisões**. A lista de rodadas distingue a base selecionada e o total de respostas recebidas sobre o total de pedidos. O denominador inclui também os casos sem referência numérica.
5. Clique em **Processar** e confira **Consultas** e **Achados**. No item `SKU-006`, o anterior é ausente. A base vale 8 e o atual vale 2. O alerta de queda compara 8 com 2. O relatório anterior permanece sem valor. Nos demais achados, um traço na coluna **Base** indica que a base histórica não entrou no cálculo.

## Como interpretar a resposta

| Situação | O que conferir |
| --- | --- |
| Pendente | O pedido tem referência numérica e aguarda a confirmação de Variação. |
| Respondida | A coluna **Resposta** indica o motivo do alerta ou **Sem alerta**. Ainda é preciso conferir as outras mudanças. |
| Sem referência | A base não contém um número para o item. A coluna **Base** diferencia ausência de valor, falha da consulta e item sem registro. Zero é uma referência válida. |
| Cancelada | A rodada foi cancelada antes de receber a resposta daquele pedido. |

As [consultas](../../packages/orchestration/consultas.py) são estruturadas. Integridade solicita a conferência das recuperações de valores ausentes ou com falha. Variação recebe apenas pares disponíveis e usa a regra da equipe. A referência permanece vinculada à rodada. As mensagens não dão acesso livre ao histórico, a ferramentas ou a provedores externos.

## Evidências e limites

Na cópia temporária no Windows com Python 3.12.10, SQLite 3.49.1 e Tk 8.6, passaram os cinco [testes novos do painel](../../tests/test_painel_consultas.py), os seis [testes anteriores da mesa](../../tests/test_mesa.py) e o [roteiro em janela oculta](../../ensaios/verificar_consultas.py). O roteiro gerou três CSVs sintéticos próprios e usou Integridade no aplicativo e Variação por ACP simulado. Recusar a confirmação preservou o par sem rodada. Após confirmar, o roteiro fechou e reabriu a mesa. Os cinco pedidos permaneceram iguais. Três receberam resposta, dois ficaram sem referência. As consultas acrescentaram dois alertas ao único alerta da comparação direta. O teste proibiu novas leituras no conector durante a revisão.

O mesmo roteiro aprovou a primeira rodada, cancelou a segunda com três pedidos pendentes e criou uma terceira sem base. O histórico da primeira ficou intacto. A lista mostrou 3/5, 0/5 e traços nas respectivas rodadas. O [cadastro de equipes](../../ensaios/verificar_times.py) e a [janela geral](../../ensaios/verificar_janela.py) passaram em processos separados.

Uma tentativa experimental de chamar esses dois últimos roteiros no mesmo interpretador, recriando a raiz Tk, encerrou com `Tcl_AsyncDelete`. A repetição com `gc.collect()` na thread principal após cada roteiro passou. Outra verificação manteve a mesma janela principal e executou 12 ciclos de abrir, atualizar e fechar a revisão, forçando a coleta no executor a cada ciclo. Os 12 passaram. A causa exata da primeira falha segue em aberto. Para reproduzir a execução validada, rode cada comando em seu próprio processo na raiz de uma cópia descartável sem credenciais.

```powershell
python -E -s -B -S -m unittest -v tests.test_mesa tests.test_painel_consultas
python -I -B -S ensaios/verificar_consultas.py
python -I -B -S ensaios/verificar_times.py
python -I -B -S ensaios/verificar_janela.py
```

O ensaio cobre os controles e o conteúdo da mesa. A quantidade de alertas deste exemplo não mede eficácia em bases empresariais. A contribuição do histórico deve ser distinguida da escolha de usar dois especialistas.
