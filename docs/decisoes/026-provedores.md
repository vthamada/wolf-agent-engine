# Decisão 026 · Assinaturas por agente e controle de consumo

**Estado — proposta** · 13/12/2026 · [Guia do piloto](../guia-provedores.md) · [Estudo documental do OpenBot](../pesquisa/openbot-planos.md)

**Atualização.** Esta decisão registra o piloto 01. O [piloto 02](027-turnos.md) separa os tetos de simulação e de execução real, consolida equipes e corrige o diagnóstico do Antigravity.

## Decisão

Manter o [executor mínimo na coleta](001-executor.md). Configurar por especialista uma rota e um teto em um piloto separado da central 0.22.0. Usar a assinatura somente em prova individual expressa, com pergunta fixa. O objetivo é verificar acesso, contabilização e recuperação antes de conectar missões. A autorização recebida priorizou assinaturas. Não houve autorização de compra, uso de saldo de API ou pagamento de excedentes.

O [perfil de agente do OpenBot](https://github.com/nightly-labs/openbot/blob/daf3f2913890c9f0f3c8d8f09fd4e30f30ad3aba/docs/architecture/agents.md#L1386-L1414) distingue provedor, modelo e, conforme o executor, conta. [Hermes pode executar por ACP](https://github.com/nightly-labs/openbot/blob/daf3f2913890c9f0f3c8d8f09fd4e30f30ad3aba/README.md#L307-L316). Ainda é preciso identificar quem atende e cobra dentro do Hermes. Adotamos a configuração independente e a separação entre franquia e custo, sem importar código do OpenBot, credenciais ou mecanismos de troca automática. A seleção de conta e modelo por assinatura continua no cliente oficial. Uma alteração de conta no cliente pode mudar o pagador. A versão atual não certifica vínculo entre agente e titular.

## Evidência da prova individual

Separada dos ensaios da Issue #1, em Windows com Python 3.12.10 e SQLite 3.49.1. Usamos dados sintéticos e o cliente instalado do titular. Nenhum arquivo de missão, CSV ou conversa foi incluído na pergunta. O painel só simula. A execução externa usou o terminal. A central publicada não ganhou nova dependência.

| Cliente | Evidência observada | Limite |
| --- | --- | --- |
| Codex 0.177.4 | ChatGPT identificado e franquia disponível no diagnóstico. Uma resposta conferida entre três pedidos | Apenas titular e pergunta fixa. Sem contrato empresarial verificado |
| Claude Code 2.1.332 | Diagnóstico identificou autenticação por assinatura | Sem inferência. [Condições da Anthropic](https://code.claude.com/docs/en/legal-and-compliance) exigem distinguir o cliente individual de um produto que intermedeia o acesso |
| Antigravity 1.5.27 | Cliente instalado. O diagnóstico integrado não confirmou a disponibilidade | Sem inferência. Verificar [plano e excedentes](https://antigravity.google/docs/plans/). Para conta individual, considerar a [mudança do Gemini CLI](https://developers.google.com/gemini-code-assist/docs/deprecations/code-assist-individuals) |

| Revisão | Agente no Codex | Resultado | Débito local | Tokens de entrada / saída |
| --- | --- | --- | ---: | --- |
| 1 | Integridade | Recibo não confirmado. Reserva encerrada por conciliação | 1 turno | Desconhecidos |
| 2 | Variação | Cliente terminou, mas o leitor rejeitou evento anterior ao turno. Reserva encerrada por conciliação | 1 turno | Desconhecidos |
| 3 | Variação | Confirmou a redução de 8 para 2 | 1 turno | 9.876 / 5 |

A revisão 2 trocou Variação de Claude Code para Codex. Para testar a correção, elevamos o teto local de Variação de um para dois turnos na revisão 3, mantendo o primeiro débito. A escolha foi do executor do piloto. O limite de Integridade ficou em um. Restaram zero turnos externos em ambos, sem reservas abertas. O mesmo pedido confirmado devolveu o recibo com a chamada e o diagnóstico substituídos por funções que falhariam se invocadas. Outro pedido foi recusado por falta de saldo local.

O [leitor de eventos](../../packages/providers/assinaturas.py) tolera o item de erro não fatal de inicialização antes de começar o turno, sem severidade ou marcado como aviso. Exige término válido, uso positivo e uma única resposta. Recusa ferramentas, erro durante o turno e sequência incompleta. Ver [eventos da CLI](https://github.com/openai/codex/blob/main/codex-rs/exec/src/exec_events.rs#L326-L339). Não se atribuiu retroativamente sucesso às duas reservas anteriores. A contagem observada inclui o contexto que o cliente reportou. Uma pergunta curta não garante poucos tokens.

O [modo não interativo](https://developers.openai.com/codex/noninteractive) e a [consulta de limites](https://developers.openai.com/codex/app-server) são independentes. Antes de reservar, verificamos acesso ChatGPT individual, ausência de bloqueio e de créditos disponíveis ou ilimitados, e uso inferior a 90% em cada janela informada. A margem de 10% é uma escolha local. A consulta pode envelhecer antes do envio. O processo efêmero recebe a pergunta em pasta temporária, com ambiente filtrado, provedor OpenAI, login ChatGPT e ferramentas restritas. Depende da instalação e da sessão do titular. O WOLF não captura a credencial. Não foi auditado o armazenamento interno do cliente.

Três débitos locais representam três tentativas tratadas conservadoramente. O custo em USD permanece desconhecido. Não houve chave ou chamada às APIs pagas do catálogo. Não fizemos conciliação com extrato, compra de créditos ou rateio de mensalidade. [ChatGPT e a plataforma de API têm faturamentos separados](https://help.openai.com/en/articles/9039756-billing-settings-in-chatgpt-vs-platform). Ver também [franquias e créditos do Codex](https://developers.openai.com/codex/pricing).

## Orçamento e falhas

O [livro de custos](../../packages/providers/ia.py) fica em SQLite por organização e projeto e referencia a versão e a impressão digital da equipe. O teto de turnos é acumulado por equipe e agente, com contadores independentes para simulação e execução externa. Trocar de provedor não recompõe o saldo. O teto de API é simultaneamente por agente e comum ao projeto. Zero bloqueia. A revisão da configuração protege contra duas janelas com valores divergentes.

Uma trava por projeto serializa prova e conciliação. A reserva é confirmada em disco antes da inferência. Uma resposta válida tem consumo, inclusive quando a resposta diverge da esperada. Sem recibo válido, o agente fica bloqueado até conciliação pelo valor reservado. Uma interrupção não dispara repetição. A marca de inicialização impede recriar um livro removido isoladamente. Cópias do projeto, exclusão de toda a raiz e restauração antiga ficam fora dessa garantia. A base da central e o livro têm transações distintas. Uma mudança de equipe ou perda de acesso antes da confirmação pode deixar uma reserva incerta.

Os [contratos de API](../../packages/providers/contratos_ia.py) só produzem e conferem objetos locais. Referências de texto padrão consultadas em 13/12/2026. Preços em USD por milhão de tokens. Reservas e medidas em milionésimos de dólar, com arredondamento para cima por pedido.

| Referência | Entrada | Saída | Reserva para 512 + 128 | Simulação com 24 + 4 |
| --- | ---: | ---: | ---: | ---: |
| [GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna) | 0,10 | 0,50 | 116 | 5 |
| [Claude Haiku 4.5](https://platform.claude.com/docs/en/models/haiku-4-5/overview) | 1,00 | 5,00 | 1.152 | 44 |
| [Gemini 3.5 Flash-Lite](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite) | 0,30 | 2,50 | 474 | 18 |

A reserva foi calculada para as entradas fictícias. Não limita tokens enviados pelo cliente de assinatura. Os contratos simulados excluem cache cobrável, ferramentas e modalidades especiais. Não demonstram compatibilidade com contas ou respostas reais. Antes de ligar APIs, conferir novamente versões, limites, parcelas adicionais e preços.

## Reprodução local

Na raiz dos fontes, em ambiente descartável sem credenciais, execute os comandos abaixo. Nenhum inicia um modelo real.

```powershell
python -E -s -B -S -m unittest tests.test_ia tests.test_assinaturas tests.test_painel_ia tests.test_contratos_ia
python -I -B -S ensaios/cortes_ia.py
python -I -B -S scripts/empacotar_provedores.py WOLF-Provedores-01.zip
```

Passaram 38 testes em cópia temporária isolada. Os [dois cortes de processo](../../ensaios/cortes_ia.py) mantiveram o mesmo armazenamento em cada caso. Após reservar, ficaram 116 unidades incertas, debitadas na conciliação. Após confirmar, o débito continuou em 5. Em ambos, uma segunda execução e a conciliação concorrente foram bloqueadas com o primeiro processo vivo. Reabrir o pedido deixou um só registro. Foram processos Windows com transporte simulado. Não repetimos os seis cenários em contêiner nesta etapa.

O pacote limpo abriu os dois seletores e o histórico em janela Tk oculta, recusou a prova sem confirmação e preservou dois registros após repetir as duas simulações. Não inclui dados do piloto. Para conferir o resultado da prova externa use a pasta original da homologação conforme o [guia](../guia-provedores.md).

## Condições para avançar

Manter bloqueado o uso compartilhado até verificar titularidade, política de dados, permissões de cada fornecedor, teto consolidado entre equipes e dispositivos, tratamento de excedentes e reconciliação com extrato. Validar a restauração conjunta do livro e do projeto, a identidade da conta efetiva e os limites por período antes de conectar uma missão empresarial. A prova atual não autoriza dados da Nova Estrela, operação recorrente nem publicação.
