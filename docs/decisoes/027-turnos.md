# Decisão 027 · Limites independentes para as assinaturas

**Estado — proposta** · 13/12/2026 · [Piloto anterior](026-provedores.md) · [Como operar](../guia-provedores.md)

## Problema e decisão

O piloto 01 tinha dois contadores e um único limite por agente. Aumentar a capacidade de simulação podia permitir uma nova chamada real. Duas equipes podiam também disputar a mesma franquia sem um teto comum. No piloto 02, a configuração de simulação não concede turnos reais. O projeto começa com teto real zero, inclusive quando o banco vem do piloto anterior.

A administração pode [definir três limites acumulados](../../packages/providers/ia.py) em **Turnos reais**, ou pelo comando `limitar`. O primeiro vale para o projeto inteiro. Os outros dois valem para Integridade e Variação na equipe selecionada. A política exige o número atual da configuração e da política compartilhada. Uma edição concorrente torna a proposta desatualizada. A política recebe um novo número e não apaga versões anteriores. Salvar outra revisão de perfil desativa os limites daquela equipe até nova autorização.

Um pedido real só pode começar se a política for a atual, o perfil for Codex, houver saldo no projeto e no agente e nenhuma prova real estiver incerta no projeto. A disponibilidade local é o menor dos dois saldos. O WOLF verifica a franquia do cliente individual e grava a reserva e a referência da política em uma só transação antes de chamar o modelo. A trava do projeto dura até a confirmação. Uma queda libera a trava e mantém a reserva. Reabrir o mesmo pedido na mesma configuração recupera o recibo. Uma tentativa incerta requer conferência. O terminal continua exigindo autorização de um turno para cada novo pedido.

A [tela](../../apps/desktop/painel_ia.py) e o comando `consumo` agrupam todas as provas reais por equipe, agente e provedor. As somas de tokens abrangem apenas medições conhecidas e têm ao lado a contagem de tentativas sem medição. O histórico detalhado de cada equipe limita a exibição a cem registros, com as reservas em aberto primeiro. Os limites e o consolidado usam o livro inteiro.

## Clientes e cobrança

Consulta documental em 13/12/2026. A etapa de diagnóstico individual autorizada foi separada dos testes locais. Usamos o comando `clientes` do [piloto](../../homologar.py), sem iniciar inferência, inserir chaves, alterar planos ou executar missões. As versões de referência são as [levantadas na etapa 026](026-provedores.md). O diagnóstico não fixa a versão do executável.

| Cliente | Resultado | O que ainda impede homologar uso empresarial |
| --- | --- | --- |
| Codex | A consulta de franquia com ChatGPT respondeu. O teto externo local continuou bloqueado | Não houve nova prova. O livro local não comprova a cobrança nem vincula o titular entre estações |
| Claude Code | A consulta de autenticação identificou uma assinatura | [Créditos adicionais](https://support.claude.com/en/articles/12429409-manage-usage-credits-for-paid-claude-plans) podem gerar cobrança separada. A identificação da assinatura não prova que estão desativados. Conferir as [condições de integração e autenticação individual](https://code.claude.com/docs/en/legal-and-compliance) |
| Antigravity | A consulta oficial de uso respondeu com sucesso depois de corrigir o leitor | Não comprova modelo liberado, modalidade paga ou [créditos extras desativados](https://antigravity.google/docs/cli/credits/). Os [termos, seção 6](https://antigravity.google/terms/) permitem o cliente oficial em interfaces suportadas e restringem uso como intermediário de inferência e compartilhamento de benefícios individuais |

O [leitor](../../packages/providers/assinaturas.py) exigia `success` em minúsculas. O [comando de consulta](https://antigravity.google/docs/cli/commands/usage/) usa o [formato JSON da CLI](https://antigravity.google/docs/cli/headless/#json), que documenta `SUCCESS`. Agora também exigimos saída bem-sucedida do processo, ausência de erro e texto não vazio. O conteúdo é descartado. O diagnóstico positivo não abre as rotas de inferência de Claude ou Google. O uso da assinatura continua restrito ao titular. O [estudo do OpenBot](../pesquisa/openbot-planos.md) trata da distinção entre provedor, executor e conta.

## Evidência

Windows, Python 3.12.10, SQLite 3.49.1. Em cópias temporárias com ambiente isolado, sem clientes externos nos testes, executamos os seguintes comandos a partir dos fontes.

```powershell
python -E -s -B -S -m unittest tests.test_ia tests.test_assinaturas tests.test_painel_ia tests.test_contratos_ia
python -E -s -B -S -m unittest tests.test_wolf_engine
python -I -B -S ensaios/cortes_ia.py
python -I -B -S scripts/empacotar_provedores.py WOLF-Provedores-02.zip
```

- Passaram 44 testes do piloto e 12 do [executor mínimo](../../tests/test_wolf_engine.py), incluindo retomada, confirmação e perda da resposta 429. Não repetimos a comparação com Hermes em contêiner.
- Nos [três cortes de processo](../../ensaios/cortes_ia.py), a simulação de API preservou a reserva de 116 milionésimos de dólar ou o débito confirmado de 5, conforme o ponto da interrupção. Na terceira prova, duas equipes tinham acesso ao último turno local. O processo que reservou foi encerrado durante a resposta simulada. A concorrente não usou o turno antes da queda, na reabertura nem após a conciliação. O livro ficou com um único débito.
- A [migração sintética](../../tests/test_ia.py) usou 105 registros. Uma reserva incerta anterior a 104 outros registros permaneceu visível. Uma escrita recusada preservou o formato 1. Após a atualização válida, as 105 linhas permaneceram e a conciliação completou quatro débitos sem renovar saldo.
- Repetimos a migração sobre uma cópia do histórico do piloto 01, com tetos reais explicitamente zerados. Os três recibos foram preservados, com uma confirmação de 9.876 tokens de entrada e 5 de saída e duas conciliações sem medição. O formato 2 recusou o leitor anterior. As verificações de integridade e chaves estrangeiras passaram. Os hashes dos arquivos de origem permaneceram iguais. A atualização de formato ocorre na primeira gravação bem-sucedida. Faça uma cópia integral antes de atualizar.
- Em janela Tk oculta no pacote limpo, testamos a navegação entre as telas, o salvamento de uma política zerada, a atualização de versão e o histórico de duas simulações repetidas. A distribuição não contém contas ou bancos.

## Limites da decisão

Um teto comum ao projeto não coordena projetos diferentes, restaurações, cópias paralelas ou outros dispositivos que usem a mesma conta. A política local mede tentativas. A cobrança e a franquia efetiva ainda dependem do fornecedor. O demonstrativo de cobrança não foi conciliado. Não usar estes controles para disponibilizar uma assinatura individual a terceiros. O piloto não habilita transporte de API, processamento empresarial ou troca automática para outra modalidade.
