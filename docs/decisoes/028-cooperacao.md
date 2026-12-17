# Decisão 028 · Cooperação entre agentes com perfis simulados

**Estado — proposta** · 13/12/2026 · [Como experimentar](../guia-provedores.md#experimentar-a-cooperação) · [Controle de turnos](027-turnos.md) · [Executor da Issue #1](001-executor.md)

## O que foi validado

Dois especialistas locais concluíram uma rodada em etapas separadas. Integridade reconheceu uma falha recuperada e solicitou uma conferência. Variação recebeu o pedido e respondeu sem alerta. A segunda etapa pôde continuar após o encerramento do primeiro processo, sem refazer a coleta nem gastar outro turno de Integridade. Cada parecer confirmado consumiu um turno simulado do respectivo agente.

A pergunta é se o WOLF consegue repassar uma tarefa com informação suficiente, preservar as restrições de cada especialista e retomar pelo recibo. O ensaio não mede a qualidade de modelos externos. As [regras dos analistas](../../extensions/local/analistas.py) geram os pareceres. O [adaptador do piloto](../../packages/providers/dupla_ia.py) usa formatos mínimos inspirados nas saídas documentadas de [Claude Code](https://code.claude.com/docs/en/headless), [Antigravity](https://antigravity.google/docs/cli/headless/) e no evento de mensagem do Codex já estudado na [decisão 026](026-provedores.md). Não comprova compatibilidade integral com clientes reais. O validador de parecer usa as mesmas regras de cálculo. Os testes verificam também os valores esperados de forma independente.

## Evidência do lote

O [carregador do estudo](../../packages/missions/cenarios.py) verifica a revisão da entrada. O pacote exclui o gabarito. O [executor mínimo](../../wolf_engine.py) roda em três bancos temporários distintos, respeitando os prazos de 429 pelo relógio lógico. Cada cenário usa os mesmos dez itens de alpha, sem consultar beta. Os cenários simulam condições de disponibilidade, sem representar três datas reais.

| Papel na comparação | Cenário | Leituras | i05 | i06 |
| --- | --- | ---: | --- | --- |
| Base conhecida | Sem falha | 10 | 1 | Ausente |
| Resultado anterior | Falha permanente | 12 | Falha após três tentativas | Ausente |
| Resultado atual | Falha transitória | 11 | 1 | Ausente |

Integridade recebe referências e qualidades, com os valores ocultos. Entre os nove valores conhecidos do resultado atual, dois são zero. A referência r00006 continua ausente. A recuperação de r00005 gera a consulta. Variação recebe somente pares de números conhecidos. A comparação especial entre base e resultado atual usa 1 e 1 e permanece separada dos demais pares. A falta de resposta ao pedido invalida a entrega. Nenhuma decisão de negócio é tomada.

## Persistência e interrupções

A [reserva da etapa](../../packages/providers/ia.py) vincula pedido, revisão e agente no livro de custos. O WOLF grava a confirmação de consumo e o parecer estruturado na mesma transação. Guarda também a projeção numérica sintética necessária ao segundo agente. O painel não exibe essa projeção. Os registros não contêm sessões, credenciais ou conteúdo bruto dos clientes. A primeira reserva da dupla atualiza o formato para 3. Versões anteriores recusam o novo esquema.

Cada configuração aceita uma rodada. O primeiro passo exige dois perfis de assinatura com saldo simulado. Enquanto houver encaminhamento pendente, a simulação avulsa não pode gastar o último turno de Variação. Criar outra revisão arquiva a rodada pendente sem transferir o parecer. Uma reserva incerta exige conferência. Conciliar mantém o débito e não fornece o parecer ausente. A rodada bloqueada permanece disponível para consulta. Uma nova rodada exige nova revisão e saldo.

| Ponto do encerramento forçado | Resultado após abrir o mesmo banco |
| --- | --- |
| Entre atualizar o consumo e salvar o parecer, dentro da transação | A atualização foi revertida. Ficou uma reserva incerta. Após conciliar, Variação continuou impedida de avançar sem parecer |
| Após confirmar Integridade | O parecer reapareceu e Variação concluiu a comparação. A repetição de Integridade foi verificada com uma função que falharia se chamada |
| Após confirmar Variação | As duas etapas retornaram os recibos existentes. Permaneceram dois débitos simulados, sem repetir os especialistas |

O mesmo [ensaio de seis interrupções](../../ensaios/cortes_ia.py) repetiu os três casos do piloto 02. Uma reserva de API simulada conservou 116 milionésimos de dólar na conciliação, uma confirmação manteve 5 e a disputa de duas equipes por um único turno ficou com apenas um débito. São processos Windows. A comparação com Hermes em contêiner não foi repetida.

## Limites de cobrança

Em 13/12/2026, revisamos documentação pública. O [Claude Code](https://code.claude.com/docs/en/costs#check-your-usage-credits-spend) pode exibir em `/usage` o último resultado obtido em até 60 minutos quando a consulta falha. A indicação de assinatura em `auth status` não certifica que os créditos de uso estão desligados. O [Antigravity](https://antigravity.google/docs/cli/commands/usage/) permite consultar as cotas, e [Use AI Credits](https://antigravity.google/docs/cli/credits/) controla o uso adicional. Uma resposta positiva da consulta de cotas não comprova a configuração de excedentes.

Não encontramos nas interfaces verificadas uma prova automática suficiente de que as duas contas estão sem cobrança adicional. Novas inferências com Claude Code e Antigravity continuam bloqueadas. Nesta etapa não acessamos contas, não alteramos configurações dos clientes e não consumimos turnos contratados. Faltam comprovar modalidade e titularidade efetivas, ausência de excedentes, franquia atual e permissão de uso empresarial antes de conectar dados de uma missão.

## Reprodução

Windows com Python 3.12.10 e SQLite 3.49.1. Foram usadas cópias temporárias, ambiente de testes sem credenciais e Python sem pacotes de terceiros.

```powershell
python -E -s -B -S -m unittest tests.test_dupla_ia tests.test_ia tests.test_assinaturas tests.test_painel_ia tests.test_contratos_ia
python -E -s -B -S -m unittest tests.test_wolf_engine
python -I -B -S ensaios/cortes_ia.py
python -I -B -S scripts/empacotar_provedores.py WOLF-Provedores-03.zip
```

Passaram 54 testes do piloto e 12 do executor mínimo. A [suíte da dupla](../../tests/test_dupla_ia.py) inclui recusa por papel, troca de revisão, isolamento por equipe e projeto, ausência de resposta e separação dos saldos. Em janela Tk oculta, executamos as duas etapas, saímos e voltamos à tela entre elas e conferimos o histórico. Repetir ambas pelo terminal preservou dois recibos e zero consumo externo.

Numa cópia descartável do piloto 02, publicamos a revisão 4 com Integridade em Claude Code e Variação em Antigravity. A migração ao formato 3 preservou os três recibos anteriores, a política externa zerada e os arquivos de origem. A conferência de integridade do SQLite e das chaves estrangeiras passou. A pasta local entregue deixa os dois turnos simulados disponíveis para demonstração. O ZIP usa um projeto novo, sem histórico.
