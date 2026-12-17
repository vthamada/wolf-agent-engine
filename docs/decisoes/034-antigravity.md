# Decisão 034 · Antigravity na coordenação de grupos

**Estado — proposta** · 14/12/2026 · [Guia de uso](../guia-estudio.md#coordenar-com-o-antigravity) · [Primeiro grupo misto](033-grupo-misto.md) · [Estudo 001](001-executor.md)

## Decisão e alcance

O piloto 08 reservava a última revisão para o Antigravity por uma escolha do WOLF. No 09, o agente pode atender sozinho, fazer a primeira proposta, escolher um colega para continuar, receber uma entrega ou concluir. O [Conselho novo](../../packages/agents/catalogo_grupos.py) mantém a ordem Lia, Caio e Nina. A menção `@Nina` ou o seletor escolhe a origem. Em Automático começa o primeiro perfil habilitado com saldo. Grupos antigos preservam os direitos e as instruções anteriores.

A autonomia começa com o envio do titular. A coordenação é sequencial. Um agente pode escolher um destinatário por vez, e a próxima decisão cabe a esse destinatário. O [controlador](../../packages/agents/livre.py) exige Enviar na origem, Receber no destino, participação no grupo, autorização, saldo e ausência de participação anterior no pedido. O operador define tetos individuais, total e por envio. Oito perfis é o máximo. Não há execução em segundo plano, distribuição simultânea, retorno automático ao coordenador ou reenvio em caso de dúvida.

## Cliente oficial e formato da decisão

A [seção 6 dos termos do Google](https://antigravity.google/terms/) contempla interfaces de terceiros, uso do cliente oficial sem interface gráfica e personalização pelos recursos suportados. Restringe a reutilização de credenciais fora do cliente, o compartilhamento da assinatura e o uso do cliente como um intermediário de inferência bruta. Interpretamos o escopo desta prova como uma tarefa completa do titular com o próprio agente do Antigravity. A documentação consultada em 14/12/2026 não certifica o WOLF. Permanecem os limites de uso individual da [decisão 033](033-grupo-misto.md).

O [adaptador](../../packages/providers/antigravity.py) cria um [agente principal personalizado](https://antigravity.google/docs/subagents/) em um perfil temporário e usa `agy --agent wolf` com a [interface oficial em fluxo JSON](https://antigravity.google/docs/cli/headless/). A entrada padrão leva um pedido, o nome e o papel do agente, até quatro trocas próprias no canal, a entrega imediatamente anterior e uma lista fechada de posições elegíveis. Nenhum trecho da conversa configura argumentos ou arquivos do cliente.

Na primeira prova individual com `--json-schema`, o cliente 1.5.30 indicou sucesso e quatro turnos internos sem entregar o campo estruturado esperado. O WOLF reteve a reserva para conferência e não encaminhou nem repetiu o pedido. O consumo dessa tentativa separada ficou indeterminado. O diretório era descartável.

A versão seguinte dispensa essa opção. Sem destinatários, a resposta é apenas texto. Com destinatários, só um objeto JSON completo com `texto` e `proximo` é aceito. A posição inteira zero encerra. Chaves repetidas, campos extras, posições indisponíveis, modelo ou agente divergente, eventos de ferramentas e contagem diferente de um turno impedem a confirmação. A reserva em SQLite precede a chamada. O WOLF exige conferência manual quando o desfecho fica incerto.

O cliente recuperou o login pelo próprio mecanismo, sem copiar arquivos de credenciais. Usamos diretórios temporários, zero extensões, [permissões estritas](https://antigravity.google/docs/settings/), negativas de acesso e créditos adicionais do Google desativados na sessão. As duas janelas Gemini precisavam de mais de 10% de franquia restante. Mesmo com a lista de ferramentas configurada vazia, o diagnóstico inicial anunciou 60 ferramentas. Não observamos eventos de uso nas respostas reais. A verificação posterior dos eventos não garante isolamento preventivo do sistema operacional. Manter somente dados sintéticos.

## Prova real com o formato corrigido

Windows, Python 3.12.10 e um novo catálogo temporário. O titular confirmou as condições de conta pessoal Google sem projeto Cloud e uso adicional desativado no Claude. Selecionamos Nina como origem de uma única solicitação de grupo. Ela tinha duas opções de encaminhamento e escolheu Lia. Lia encaminhou a Caio, que concluiu. A checagem encontrou o numeral 16 nos três resultados para o saldo de 12 + 7 − 3. Não avaliamos a justificativa completa de cada modelo. Em outro canal, a pergunta individual sobre cinco bicicletas produziu um único resultado com o numeral 10.

| Etapa | Cliente e modelo | Entrada | Saída | Próxima etapa |
| --- | --- | ---: | ---: | --- |
| Nina no Conselho | Antigravity 1.5.30 · gemini-4-hydrogen-low | 732 | 253 | Lia |
| Lia | Claude Code 2.1.332 · sonnet, identificado como claude-sonnet-5-5 | 1.644 | 161 | Caio |
| Caio | Codex 0.177.4 · gpt-6-luna | 10.012 | 29 | Fim |
| Nina individual | Antigravity 1.5.30 · gemini-4-hydrogen-low | 631 | 121 | Fim |
| Total confirmado | 4 tentativas | 13.019 | 564 | 0 pendências |

A reabertura confirmou os quatro recibos. A busca por um marcador da pergunta do grupo nos arquivos do catálogo foi negativa. O total soma medições dos clientes, incluindo cache informado pelo Claude, e exclui a tentativa inconclusiva anterior. Não fornecemos chaves de API nem compramos créditos. Não conciliamos faturas. Os tetos limitam tentativas do WOLF, não o número de passos internos ou o consumo exato do fornecedor.

Para repetir, siga o [guia](../guia-estudio.md#reunir-três-provedores-no-grupo-conselho) com um turno para cada perfil e três no grupo. Para a conversa individual seguinte, reative a assinatura no canal de Nina com teto acumulado dois para ela, quatro no total e um por envio. A decisão pode mudar em nova execução, que consome franquia.

## Testes locais sem inferência

O ambiente de testes Python usou cópias temporárias e variáveis filtradas. O [validador de interface](../../ensaios/validar_estudio.py) substituiu os clientes. As capturas representam essa simulação.

```powershell
python -E -s -B -S -m unittest tests.test_misto tests.test_claude tests.test_antigravity tests.test_livre tests.test_conversas_ui tests.test_grupos_ui tests.test_estudio tests.test_mesa_ui tests.test_wolf_engine tests.test_dupla_ia tests.test_ia tests.test_painel_ia tests.test_contratos_ia tests.test_assinaturas
python -I -B -S ensaios/validar_estudio.py
python -I -B -S ensaios/validar_estudio.py --conversas
python -I -B -S ensaios/validar_estudio.py --livre
python -I -B -S ensaios/validar_estudio.py --misto
```

Passaram 147 testes Python em 219,103 segundos, incluindo [validação do cliente](../../tests/test_antigravity.py), [início automático, delegação e revogação de permissão](../../tests/test_misto.py). No Edge 159.0.4402.55 e Node.js 25.9.0 passaram 92 verificações do percurso completo, 22 do exemplo, 17 da conversa livre e 17 do grupo misto. Há sobreposição entre percursos.

Na prova de continuidade, o pacote 08 criou um Conselho e três recibos simulados. O pacote 09 reabriu o mesmo catálogo e preservou as permissões restritas. Após editar as instruções e permissões de Nina e habilitar o recebimento de Lia, a nova cadeia começou por Nina. A reabertura mostrou seis tentativas e nenhuma pendência. SHA-256 do aplicativo 09 testado no navegador · `391d6b62796cdd049ea5bf50f30bebfc81c01149ee15fd9a16de49bfbe0f862e`.
