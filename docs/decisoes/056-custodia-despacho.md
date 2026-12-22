# 056 · Custódia, despacho e preparação da distribuição

## Decisão

- A [custódia](../../packages/security/custodia.py) coordena a transferência. O [inventário](../../packages/memory/inventario.py) confere caminhos, catálogo e integridade da fila. A [cópia](../../packages/memory/copia.py) mantém autorização e publicação. O [cofre](../../packages/security/cofre.py) trata o formato cifrado. A [prova de estação](../../packages/security/estacao.py) independe do ensaio de recuperação.
- Conhecimento, equipes, conversas, operadores e consumo tratam seus próprios registros. A conversão exige SQLite em memória, área temporária em memória e nenhum anexo. A restauração invalida credenciais e autorizações anteriores. A transferência para outra estação física segue pendente de prova independente.
- O [despacho](../../packages/orchestration/despacho.py) orquestra o pedido. O [livro](../../packages/providers/recibos.py) controla a identidade, a reserva, a conferência do titular e a recuperação. O [transporte](../../packages/providers/transporte.py) usa o cliente da assinatura vinculada, Codex ou Claude Code. A revisão mantém os demais provedores nos fluxos onde já eram aceitos.
- Só o commit de `enviada` permite a transmissão. O cliente revalida a identidade após a sonda e antes de transmitir. Uma exceção tratada marca incerteza. Uma queda abrupta pode deixar o recibo em `enviada`. Em ambos os casos, a repetição do pedido recupera o registro sem nova chamada. É preciso conciliar com a evidência do provedor para determinar o consumo. A consulta continua sujeita à autorização.

## Gerar uma candidata local

Execute no checkout confiável do commit desejado, com Python 3.12 ou superior, Git e os arquivos de Python incorporado e Playwright indicados no [empacotador Windows](../../scripts/desktop/empacotar.py) e no [roteiro](../../packages/browser/roteiro052.py) em `.private`. As duas entradas têm hashes fixados. Escolha um destino novo em uma pasta local privada existente.

```sh
python -IBS scripts/desktop/preparar_distribuicao.py 056.2 .private/distribuicao-056.2
python -IBS scripts/desktop/preparar_distribuicao.py 056.2 .private/distribuicao-056.2 --verificar DIGEST_CONFIAVEL
```

O [preparador](../../scripts/desktop/preparar_distribuicao.py) usa o conteúdo do commit HEAD, excluindo alterações locais. Ele monta os três ZIPs duas vezes, a partir do Git e da exportação de fontes, compara os bytes, valida os inventários e exige o mesmo aplicativo em Windows e Linux. O diretório final contém apenas os ZIPs, `manifesto.json` e `SHA256SUMS`. O manifesto registra commit, versão, tamanho, hash e condição de homologação sem assinatura. A reprodução vale para a mesma cadeia de ferramentas.

## Antes de abrir

Substitua `DIGEST_CONFIAVEL` pelo SHA-256 do próprio arquivo `SHA256SUMS`, recebido por canal independente. O verificador precisa vir de uma instalação confiável. Para conferência manual, compare primeiro o digest da lista e depois o do ZIP escolhido com a linha correspondente. No Windows use `Get-FileHash .\SHA256SUMS` e `Get-FileHash .\WOLF-Desktop-056.2.zip`. No Linux use `sha256sum SHA256SUMS` e, com o conjunto completo, `sha256sum -c SHA256SUMS`. Pare se houver divergência.

A lista sozinha não autentica o autor. A publicação ainda exige revisão de direitos e avisos, assinatura de distribuição, canal confiável, teste em máquinas de destino e aceite dos critérios do [roadmap](../roadmap.md). O fluxo de CI não publica instaladores nem envia dados a clientes de IA.

## Regressões

Os [contratos](../../tests/test_contratos056.py) cobrem anexos, caminhos, limites entre módulos, seleção do cliente e integridade externa. Os testes de [despacho](../../tests/test_despacho.py), [implantação](../../tests/test_implantacao.py), [custódia](../../tests/test_custodia.py) e [organização](../../tests/test_custodia_org.py) usam dados sintéticos. Os comandos estão no [guia de testes](../../tests/README.md).

## Revisão 056.1

Na disputa por orçamento entre oito trabalhadores, o SQLite podia remover o journal entre duas consultas de metadados. O livro agora confere tipo e quantidade de links com uma única leitura sem seguir referências. A [regressão](../../tests/test_consumo.py) simula o desaparecimento e exige recusa de hard links e diretórios.

O [histórico de rotinas](../../packages/orchestration/rotinas.py) consulta até 100 recibos cifrados da rotina selecionada. A projeção local mostra horário, resultado, duração e tokens informados por resposta. A leitura rejeita versões defasadas e lacunas na sequência. Ela não envia conteúdo a modelos, não retoma o executor e não concilia ocorrências. O painel mantém a classificação de registros antigos como anterior, sem inferir estados que a versão original não gravou.

## Revisão 056.2

Na [prova de continuidade](../../tests/test_continuidade048.py) com três processos, a abertura do painel retornou `SQLITE_BUSY` durante a configuração da conexão. A [consulta do painel](../../packages/orchestration/servico.py) agora trata a disputa no limite existente de três tentativas. A tentativa seguinte reabre a conexão e revalida o projeto. Erro de I/O ou sem código é propagado imediatamente. Falha persistente permanece visível. Essa repetição não abrange o envio ao provedor.

Na [prova local de grupo](../../ensaios/desktop/provar_rotina.py) com Ollama e Qwen3 4B Instruct, o processo foi encerrado depois do primeiro parecer. Duas inicializações do supervisor preservaram o parecer e o mesmo recibo. Houve um aviso no grupo e nenhum nos canais individuais. O histórico reproduziu as duas medições, 163 e 240 tokens de entrada, 81 e 72 de saída. A prova usa perfis descartáveis e o modo sem nuvem. Ela verifica recibos locais e não audita cobranças externas.
