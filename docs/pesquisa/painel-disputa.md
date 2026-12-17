# Como acompanhar uma revisão em andamento

**WOLF 0.11.0 · 12/12/2026 · Ensaio local com dados sintéticos**

Quando um especialista demora a responder, como saber se é seguro resolver uma reserva sem recibo? A [fila](../../packages/orchestration/fila.py) verifica se o executor ainda detém o [controle do par de relatórios](../../packages/orchestration/turnos.py). A [janela](../../apps/desktop/mesa.py) permite acompanhar o trabalho de outra instância no mesmo projeto.

## Consultar antes de intervir

1. Abra **Revisões** e selecione a rodada vigente. Entre em **Abrir rodada → Tentativas**.
2. Confira a etapa, o executor e o resultado da tentativa mais recente. **Em execução** indica que o executor mantém o controle daquele par. A janela oferece **Atualizar** e **Fechar**. Fechar a consulta preserva a execução.
3. Use **Atualizar** para conferir o próximo resultado. O estado reflete a última consulta. A janela que iniciou o processamento continua ocupada até receber a resposta.

| Estado da rodada | Resultado da tentativa | Próximo passo |
| --- | --- | --- |
| `executando` | Em execução | Aguarde e atualize. A reserva já consumiu uma unidade. |
| `incerta` | Sem recibo | Confira o histórico. A supervisão pode resolver a reserva ou cancelar a rodada. |
| `pronta` após resolver | Incerta | O custo anterior permanece. Se houver saldo e tentativa disponível, confira o próximo executor antes de processar. |
| `revisao` após confirmar e consolidar | Confirmada | Confira os pareceres e as pendências antes de aprovar. |

O [terminal](../../apps/cli/cli.py) permite consultar a mesma revisão. No exemplo, `$pasta` aponta para a pasta de estado do ensaio, no projeto padrão, e a rodada vigente já tem uma reserva.

```powershell
python -I -B -S wolf.py --pasta $pasta revisoes
$r = python -I -B -S wolf.py --pasta $pasta analise exemplo revisao | ConvertFrom-Json
$reserva = $r.tentativas[-1].reserva
python -I -B -S wolf.py --pasta $pasta conferir-tentativa exemplo revisao --rodada $r.rodada --codigo $reserva
```

Enquanto faltar o recibo, o desfecho registrado continua `reservada`. Consulte também `estado_rodada` para distinguir `executando` de `incerta`. Se outra instância já estiver executando o par, uma tentativa de resolver, cancelar ou processar retorna código 4. Consulte novamente antes de qualquer decisão.

## Compatibilidade

Guarde uma [cópia](../recuperacao.md) antes da primeira reserva de equipe com o WOLF 0.11. A [publicação com Hermes](../../packages/agents/times.py) já exige 0.10 e usa os formatos 15 ou 16 nos projetos anteriores. A [primeira reserva de equipe](../../packages/agents/analise.py) no WOLF 0.11 atualiza esses projetos para 17 ou 18, inclusive quando o próximo passo é local. Para reabri-los, use 0.11 ou posterior.

## Evidência e limites

Windows, Python 3.12.10, SQLite 3.49.1 e Tk 8.6. Cópia temporária da revisão `c7f533f` com as alterações locais do WOLF 0.11.0. Os 35 [testes de interface e terminal](../../tests/test_mesa.py) da seleção abaixo e os dois roteiros de janela oculta passaram.

```powershell
python -E -s -B -S -m unittest tests.test_mesa tests.test_cli_local tests.test_painel_times tests.test_painel_consultas
python -I -B -S ensaios/verificar_times.py
python -I -B -S ensaios/verificar_consultas.py
```

O [roteiro de equipes](../../ensaios/verificar_times.py) usa duas instâncias da fila no mesmo processo. Uma aguarda a resposta de Variação. A outra consulta a lista e a rodada em uma janela Tk oculta. Os relatórios vêm dos arquivos [catalogo-base.csv](../../fixtures/catalogo-base.csv), [catalogo-exemplo.csv](../../fixtures/catalogo-exemplo.csv) e [catalogo-revisao.csv](../../fixtures/catalogo-revisao.csv). O canal Hermes é uma função em memória.

| Rodada | Intervenção | Resultado observado |
| --- | --- | --- |
| 1 | Liberação da resposta simulada | A janela exibiu os dois pareceres após atualizar e permitiu aprovar. Restou uma de três unidades. |
| 2 | Exceção em `apos_retorno`, antes do recibo de Variação | A reserva ficou sem recibo. Após a supervisão resolver, a alternativa local concluiu a etapa com o saldo restante. Integridade permaneceu confirmada. |

Houve uma chamada ao transporte simulado por rodada. Na segunda, a sequência final foi `confirmada`, `incerta`, `confirmada`, com saldo zero. O [roteiro de consultas](../../ensaios/verificar_consultas.py) conferiu também o aviso antes da primeira reserva. A inspeção automatizada cobriu os textos, tabelas e comandos dos controles ocultos. A interrupção foi simulada dentro do processo, sem derrubar contêiner, usar rede ou chamar um provedor externo.

Em uma verificação adicional, mantivemos **Integridade** em espera no transporte simulado durante um único passo. Oito invocações do terminal abriram processos independentes sobre a mesma pasta. As três consultas acima indicaram `executando`. As ações `resolver`, `cancelar` e `processar` com o pedido vigente retornaram 4. Após liberar a resposta, `conferir-tentativa` confirmou o recibo da mesma reserva e `analise` mostrou saldo de duas das três unidades.
