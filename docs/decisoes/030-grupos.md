# Decisão 030 · Agentes personalizados e grupos

**Estado — proposta** · 14/12/2026 · [Guia de operação](../guia-estudio.md#montar-um-grupo-e-acompanhar-as-entregas) · [Estúdio](029-estudio.md)

## Pergunta e escolha

Como permitir que o operador monte equipes sem conceder acesso a um serviço externo ou mudar o contrato da [conferência em dupla](028-cooperacao.md)?

A dupla original exige as duas chaves fixas em [times.py](../../packages/agents/times.py). O Estúdio preserva a configuração e as cotas dessa dupla. Para os grupos personalizados, o [catálogo](../../packages/agents/catalogo_grupos.py) mantém identidades próprias e permite que o mesmo agente participe de vários grupos do piloto. O limite é individual e acumulado. Um grupo é uma sequência ordenada de dois a oito agentes distintos, sem ciclos. O operador decide quando avançar.

O nome e o visual identificam o agente. O modelo seleciona uma regra em [analistas.py](../../extensions/local/analistas.py). O provedor seleciona o formato local de resposta em [dupla_ia.py](../../packages/providers/dupla_ia.py). As instruções são texto declarativo e a diretiva `[detalhes]` inclui referências sintéticas no resumo. O controle de execução usa listas explícitas de ferramentas, modelos e permissões. O texto não autoriza operações.

## Interação e isolamento

- O primeiro agente precisa de permissão de leitura. A coleta usa os três cenários locais de alpha, com a mesma entrada da dupla original. As etapas seguintes reutilizam os dados da rodada.
- Quem envia e quem recebe precisam de autorizações complementares. O catálogo verifica as permissões e os limites das etapas restantes antes de registrar um novo turno. A revogação de envio interrompe a próxima entrega mesmo após o parecer do remetente.
- Integridade trabalha com qualidades e referências opacas. Ao receber seu pedido, Variação procura o par recuperado e responde usando a base de comparação. O navegador recebe o resumo e a identidade, sem os pares numéricos do grupo.
- Outras sequências são permitidas. Cada etapa considera o total de achados da anterior. Apenas a passagem de Integridade para Variação resolve pedidos de comparação. Não há negociação livre, comunicação entre grupos nem delegação automática.
- A [Mesa](../../apps/studio/mesa_ui.py) aceita apenas o piloto sintético. O [cliente](../../apps/studio/web/grupos.js) não pode indicar um caminho de banco, credencial, URL ou comando. A autenticação da janela e os limites do transporte continuam no [servidor do Estúdio](../../estudio.py).

## Persistência e custos

O catálogo fica em um SQLite separado na pasta do projeto. A chave do passo reúne grupo, rodada e posição. A atualização confere a versão do catálogo, grava o parecer e registra o perfil usado na mesma transação. O consumo é a contagem de passos confirmados por agente. Uma versão antiga exige atualizar a tela e conferir o estado. A trava é conservadora e uma mudança em outro grupo também pode invalidar a versão.

Uma interrupção antes do commit pode exigir repetir cálculo local. A retomada de um passo confirmado reutiliza o lote. O marcador `.grupos.sqlite.v1` detecta a ausência do banco quando o marcador foi preservado. Faça cópia da pasta inteira com o programa fechado. A demonstração não oferece proteção contra alteração deliberada dos arquivos locais.

A edição de perfil vale para as próximas execuções. A consulta histórica mostra os dados da época e lê as últimas vinte rodadas com recibos. Depois de uma execução, iniciar nova rodada é necessário para trocar a composição. O histórico anterior permanece no banco. Não há conversão de saldo, franquia externa ou inferência real.

## Reprodução

Em 14/12/2026 passaram 90 testes em cópia temporária e, após a inclusão do cenário de oito agentes, os 11 testes do catálogo passaram em nova execução. São 91 testes locais distintos. A sequência de oito utilizou os quatro modelos, com um recibo e um débito por agente. Dois envios concorrentes do mesmo pedido produziram um único recibo. A falha antes do commit preservou o saldo.

No Edge, passaram 72 verificações, incluindo 23 de largura. A primeira tentativa de executar um grupo de três ficou bloqueada enquanto o terceiro integrante estava sem permissão de recebimento. Após corrigir o perfil, recarregar a tela preservou o parecer do primeiro agente. O segundo respondeu ao pedido de comparação e o terceiro concluiu a rodada. O histórico permaneceu acessível após iniciar outra rodada e a tela de custos mostrou um turno por participante. A visualização estreita foi emulada em desktop.

Em uma cópia descartável no Windows com Python 3.12, Edge e Node com WebSocket nativo, use nomes de destino novos.

```powershell
python -E -s -B -S -m unittest tests.test_grupos_ui tests.test_estudio tests.test_mesa_ui tests.test_wolf_engine tests.test_dupla_ia tests.test_ia tests.test_painel_ia tests.test_contratos_ia tests.test_assinaturas
python -I -B -S ensaios/validar_estudio.py --capturas capturas-grupos
python -I -B -S scripts/empacotar_estudio.py WOLF-Estudio-05.zip
```

Os [testes do catálogo](../../tests/test_grupos_ui.py) cobrem autorização por chamada direta, mudança de perfil, gasto em dois grupos, concorrência, reabertura e uma exceção injetada antes do commit. O [roteiro do navegador](../../ensaios/estudio.cjs) exercita o pacote em uma janela temporária. A falha injetada não simula perda de energia. O ensaio não mede o custo de uma inferência real.
