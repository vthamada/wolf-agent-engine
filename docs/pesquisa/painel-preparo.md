# Acompanhar a preparação de uma sessão Hermes ACP

**WOLF 0.21.0 · 12/12/2026 · Ensaio local com transporte simulado**

Uma rodada pode estar ocupada mesmo antes de reservar a próxima tentativa. Na [janela de Revisões](../../apps/desktop/mesa.py), **Preparando** indica que o WOLF está abrindo a sessão. **Em execução** indica que a tentativa já foi reservada. O contador da rodada inclui as reservas de etapas anteriores.

## Como acompanhar

1. Abra **Revisões** em outra instância do projeto. Selecione a rodada e clique em **Abrir rodada**.
2. Confira o estado no título e no cartão do especialista. Durante o preparo e a execução, a consulta oferece **Atualizar** e **Fechar**. Não permite cancelar, resolver uma reserva ou escolher outra rota. Fechar a consulta mantém o processamento.
3. Use **Atualizar** para consultar a [fila](../../packages/orchestration/fila.py). A aba **Tentativas** só ganha uma linha quando há reserva. A janela que iniciou a operação mostra um indicador de atividade até o retorno.

A [projeção do turno](../../packages/orchestration/turnos.py) combina o estado persistido com a posse atual do par de relatórios. A sessão em preparo ainda não consome uma tentativa do especialista. Depois de uma interrupção, consulte a rodada novamente. Uma tentativa **Sem recibo** em rodada **Incerta** exige a [conferência da reserva](painel-disputa.md).

## Quando o preparo falha

A [mensagem da central](../../packages/core/execucao.py) identifica a fase e informa que a etapa não gastou uma tentativa. A janela consulta a rodada de novo, sem repetir a operação. **Processar** pode já ter confirmado Integridade quando o preparo de Variação falha. Confira a etapa, o saldo e o parecer anterior antes de tentar novamente.

Se houver uma [alternativa publicada](painel-rotas.md), a supervisão pode escolhê-la antes da primeira reserva da etapa. A pergunta começa em **Não**. A troca é irreversível nessa rodada e mantém o saldo. O operador precisa acionar o processamento para usar a nova rota. Uma interrupção do canal depois da reserva mantém o gasto e segue o tratamento de falha de execução.

## Evidências da janela

O [ensaio](../../ensaios/verificar_preparo.py) passou na primeira versão e voltou a passar nas duas rodadas com uma cópia temporária de `WOLF.pyzw` com SHA-256 `7b9854770e679b8e9231c773cd6d62b7a9163faf97df0765759562c3ce9b463d`. A base do repositório era `c7f533f` com alterações locais. Usamos Windows, Python 3.12.10, Tcl 8.6.15, SQLite 3.49.1 e três CSV sintéticos de [base](../../fixtures/catalogo-base.csv), [exemplo](../../fixtures/catalogo-exemplo.csv) e [revisão](../../fixtures/catalogo-revisao.csv).

| Ação observada | Resultado |
| --- | --- |
| Falha ao iniciar o canal de Integridade | A rodada continuou pronta com 0/2 tentativas e pedido inalterado. A mensagem identificou a fase. |
| Nova execução, com falha ao abrir a sessão de Variação | A janela mostrou 1/2 tentativas, Integridade confirmada e Variação pronta. O texto de erro do transporte ficou fora dos rótulos. |
| Recusar e depois aceitar a alternativa de Variação | A recusa preservou a rodada. A troca manteve o saldo de uma tentativa. O processamento local concluiu o segundo parecer sem alterar o primeiro recibo. A rodada chegou à revisão com cinco achados. |
| Segunda rodada, outro controlador pausado antes de autorizar o envio | A lista e o detalhe mostraram **Preparando**. Havia 0/2 tentativas e nenhum envio da rodada. |
| Autorizar o envio, mantendo a resposta suspensa | **Atualizar** mostrou **Em execução**, 1/2 tentativas e saldo de uma. A tentativa passou a **Confirmada** após liberar a resposta. |
| Perder o canal após a reserva de Variação | A segunda tentativa ficou com **Fluxo interrompido**, saldo zero e rodada bloqueada. A janela não ofereceu troca de provedor. |

As duas rodadas consumiram quatro reservas. Foram três envios ao transporte sintético e uma execução local. O conector de dados ficou bloqueado durante as revisões e não recebeu chamadas. Uma exceção genérica na atualização produziu o aviso padrão, sem exibir o texto original.

## Reprodução e limites

Na raiz do projeto, com Python 3.12 e Tk instalados, os comandos abaixo executam os [testes da mesa](../../tests/test_mesa.py), das [rotas](../../tests/test_painel_rotas.py), dos demais painéis relacionados e a prova em janela oculta. Passaram os 61 testes da seleção e as duas rodadas do ensaio.

```powershell
python -B -S -m unittest tests.test_mesa tests.test_painel_rotas tests.test_painel_times tests.test_painel_rodadas tests.test_painel_cobertura tests.test_painel_conferencia tests.test_painel_consultas
python -I -B -S ensaios/verificar_preparo.py
```

O ensaio usou um perfil temporário, um projeto aberto e o [canal de preparação](../../packages/agents/analise.py) com respostas determinísticas. As duas pausas ocorreram em outra instância da fila, em uma thread do mesmo processo. A janela real do Tk permaneceu oculta, com respostas programadas para os diálogos. A prova não iniciou o Hermes, Docker ou um serviço de rede. Não mediu latência, custo de modelo ou legibilidade em outras escalas de tela.
