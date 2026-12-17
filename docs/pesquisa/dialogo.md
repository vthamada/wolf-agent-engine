# Conferência histórica entre Integridade e Variação

**WOLF 0.6.0 · 12/12/2026 · Base `c7f533f` com alterações locais · Trilhas 003, 005 e 008.**

Um item voltou a ter valor depois de uma ausência ou de uma consulta que falhou. O lote imediatamente anterior não permite calcular uma variação. A [coordenação da rodada](../../packages/orchestration/consultas.py) pode autorizar uma conferência contra um terceiro relatório aprovado. O objetivo é recuperar um sinal útil com as mesmas duas chamadas de especialistas e sem ampliar o acesso de Integridade aos valores.

## O que cada especialista recebe

1. **Integridade** vê apenas referências opacas e as qualidades anterior e atual. Devolve os achados normais e uma lista ordenada de pedidos para os casos `missing → known` e `failed → known`. Uma inclusão no catálogo, `fora → known`, segue a regra habitual do modelo selecionado.
2. **O coordenador** conserva a distinção entre ausência e falha e verifica quais pedidos têm um valor numérico na base autorizada. Os casos sem valor histórico ficam como `sem_base`. Para os demais, encaminha a referência e o par de valores conhecidos, incluindo zeros. O agente não escolhe arquivos, contas, projetos ou ferramentas.
3. **Variação** recebe os pares consecutivos e, em lista separada, os pares históricos. Aplica a mesma regra a cada conjunto de forma independente. Devolve os achados ordinários e uma resposta por pedido recebido, inclusive `sem_alerta` quando o critério não disparou. A resposta não leva consigo os valores. O supervisor conserva a decisão sobre o significado da mudança.

O [teste dos períodos](../../tests/test_dialogo.py) evidencia por que separar os dois cálculos. Em cinco pares consecutivos, quatro números permaneceram em 100 e um passou de 100 a 115. Em cinco pares históricos, quatro passaram de 100 a 160 e um passou de 100 a 145. A regra robusta assinalou 115 acima do padrão do primeiro grupo e 145 abaixo do segundo. Ao juntar as dez linhas, os dois sinais desapareceram. A diferença decorre da população usada na estatística. Um cálculo único que separasse os mesmos grupos também conseguiria esse resultado.

## Versão e validação da mensagem

O contrato dos [analistas](../../extensions/local/analistas.py) mantém o retorno em lista quando o chamador omite `consulta` ou passa `None`. Uma lista explícita ativa a versão 2 do conteúdo interno do WOLF. Em Integridade essa lista precisa estar vazia. Em Variação ela admite até 10.000 referências contando o lote principal, sem repetições ou interseção. Os valores devem ser inteiros de 64 bits com sinal ou números de ponto flutuante finitos. Booleanos são recusados.

| Transporte | Confirmação exigida |
| --- | --- |
| [Aplicativo e processo local](../../packages/providers/processo.py) | Na versão 2, o resultado contém `achados` e `pedidos` ou `respostas`, conforme a etapa. Quando há processo, a entrega identifica a versão e o SHA-256 do pedido completo, incluindo a consulta. |
| [ACP local](../../packages/providers/acp.py) | A [sessão ACP v1](acp-local.md) permanece igual. A mensagem de análise v2 fica dentro do bloco de texto de um único turno. O resultado precisa corresponder à sessão, ao pedido, ao modelo e aos dois conjuntos de pares. O cliente e o agente anunciam a versão do aplicativo. |

Nos três modos, o verificador repete o cálculo em memória antes de aceitar o resultado v2. Assim detecta referências fora de ordem, omissões, campos extras e até um motivo válido para o modelo, mas incompatível com os dados. O resumo criptográfico por si só não garante a correção do motivo. As regras do verificador são as mesmas usadas pelo agente. Um erro comum pode passar, por isso os testes também usam respostas esperadas independentes. A conferência mede a integridade do turno entre processos de confiança. Ela não autentica código externo.

## Evidência e custo

Em Windows com Python 3.12.10 e ambiente temporário sem credenciais, passaram os dez [testes novos](../../tests/test_dialogo.py) e os 24 testes de [analistas](../../tests/test_analistas.py), [processo](../../tests/test_processo.py) e [ACP](../../tests/test_acp.py), em 10,637 s. Houve recusa de versão incompatível, referência duplicada, resposta de outra consulta e omissão de resultado, inclusive quando nenhuma mudança merecia alerta. Os três modos devolveram o mesmo conteúdo no teste com 10.000 referências.

Para reproduzir em uma cópia descartável, com um diretório pessoal temporário e sem variáveis de credenciais, execute na raiz do projeto.

```powershell
python -E -s -S -B -m unittest -v tests.test_dialogo tests.test_analistas tests.test_processo tests.test_acp
```

Para medir o custo da mensagem, usei o lote sintético do teste `test_limite_compartilhado_de_dez_mil_referencias`. Todos os pares passaram de 1 para 0. Em v1, o conjunto inteiro entrou como lote principal. Em v2, as últimas 5.000 referências entraram como consulta histórica. Após cada medição conferi que havia 10.000 motivos `ficou_zero`, ordenados e sem repetição. O cronômetro cobriu o despacho de Variação e a validação do retorno, incluindo os processos temporários. A comparação não abrange a coleta, a consulta ao banco, o trabalho de Integridade ou a revisão humana.

| Execução | Mediana v1, ms | Mediana v2, ms | Intervalo v2, ms |
| --- | ---: | ---: | ---: |
| Aplicativo | 53,39 | 84,09 | 61,48 a 122,85 |
| Processo | 290,56 | 287,06 | 227,49 a 444,99 |
| ACP | 348,06 | 325,47 | 308,14 a 466,88 |

Uma primeira série de três rodadas sempre executou v1 antes de v2. Como houve variação substancial ao longo das rodadas, a tabela usa uma segunda série com seis rodadas e ordem alternada. A dispersão não sustenta uma vantagem de velocidade da v2 nos processos. O aplicativo teve o menor tempo observado. A validação extra da v2 tem custo mesmo sem outro processo.

```powershell
@'
from statistics import median
from time import perf_counter
from tests.test_dialogo import _despachar

dados = [[f"r{i:05d}", "known", 1, "known", 0] for i in range(1, 10001)]
principais, historicas = dados[:5000], dados[5000:]
tempos = {}
for rodada in range(6):
    for modo in ("local", "processo", "acp"):
        for versao in ((1, 2) if rodada % 2 == 0 else (2, 1)):
            linhas, consulta = (dados, None) if versao == 1 else (principais, historicas)
            inicio = perf_counter()
            r = _despachar(modo, "variacao", "limiar", linhas, consulta)
            ms = (perf_counter() - inicio) * 1000
            if versao == 2:
                assert len(r["achados"]) == len(r["respostas"]) == 5000
                r = r["achados"] + r["respostas"]
            assert r == [dict(ref=l[0], motivo="ficou_zero") for l in dados]
            tempos.setdefault((modo, versao), []).append(ms)
for k, ts in tempos.items():
    print(*k, [round(t, 2) for t in ts], round(median(ts), 2))
'@ | python -E -s -S -B -
```

**Limites.** O diálogo é uma solicitação estruturada por referência, com intermediação do coordenador. Não há conversas livres, descoberta de agentes, acesso a provedores reais ou transferência de permissões. O vínculo entre relatórios e rodada depende da central. A posição cronológica e a comparabilidade da base dependem do operador. Esta medição não estima tokens, preços ou qualidade de IA.
