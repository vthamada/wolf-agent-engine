# WOLF Evolution · Pareceres de pesquisa e ensaio de engenharia

**14/12/2026 · Demonstração local das trilhas [23 e 24](../roadmap.md#versão-23)** · [Ferramenta](../../packages/evolution/evolution_pesquisa.py) · [Seis testes](../../tests/test_evolution_pesquisa.py)

## O que a prova cobre

O inventário usa as 18 fichas de referência do [programa de estudos](../programa-de-estudos.md). Cada mudança documental pode gerar um parecer de triagem para a engenharia. Um segundo exercício testa o mecanismo de decisão sobre uma configuração fictícia de priorização. A avaliação dessa configuração não concede autorização para incorporar nenhuma referência.

Nenhum arquivo de terceiros é importado ou executado. A rotina não acessa rede, sessões ou clientes de IA. O conteúdo das fichas serve apenas para calcular a impressão digital e reconhecer revisões de links permanentes nos repositórios já identificados. O OpenBot permanece restrito à documentação pública.

## Reprodução

A partir da raiz do repositório, com Python 3.12.10 no Windows, escolha duas pastas de saída novas. O comando cria a última pasta do caminho. O diretório acima dela precisa existir. A pasta de destino nunca é sobrescrita.

```powershell
python -E -s -B -S -m unittest -v tests.test_evolution_pesquisa
python -I -B -S packages/evolution/evolution_pesquisa.py "$env:TEMP/wolf-pesquisa-01"
python -I -B -S packages/evolution/evolution_pesquisa.py "$env:TEMP/wolf-pesquisa-02" --anterior "$env:TEMP/wolf-pesquisa-01"
```

Na rodada original de 16 referências, nos dois testes da linha de comando, rodados em pastas temporárias e ambiente filtrado, houve 16 pareceres na primeira execução e nenhum novo na segunda. Passaram os seis testes Python. Entre eles, uma cópia modificada da ficha MCP gerou exatamente um novo parecer. Ao voltar ao conteúdo original, a execução seguinte produziu zero novos pareceres. A volta a uma versão já conhecida exige encadear os inventários com `--anterior`.

Em 16/12/2026, o [teste de transição](../../tests/test_evolution_pesquisa.py) partiu de 16 fichas e acrescentou em sequência [agentes.chat](agentes-chat.md) e [Paperclip](paperclip.md). Cada inclusão gerou um único parecer novo e a repetição de cada inventário gerou zero. Integração e distribuição continuaram desativadas. No Windows com Python 3.12.10, passaram os 25 testes de `python -E -s -B -S -m unittest -v tests.test_evolution_pesquisa tests.test_pesquisa tests.test_wolf_engine`. A prova cobre o catálogo local e a regressão do executor. Os projetos externos foram apenas estudados.

## Arquivos de avaliação

| Saída | Conteúdo e uso |
| --- | --- |
| `inventario.json` | Instante UTC, rotina responsável, 18 fichas, origem esperada, revisões citadas, SHA-256 dos bytes locais, indicação histórica de licença, resumo dos pareceres novos, identificadores já vistos e resumo da avaliação de engenharia. |
| `<referência>-<id>.json` | Parecer individual, revisão identificada, pendências de verificação, proposta de adiar e destino de revisão humana. Não há envio automático. |
| `engenharia.json` | Incidente, hipótese, hashes da configuração de referência e das candidatas, casos, resultados, custos em comparações, regressões, bloqueios e versão de retorno. |

O identificador da investigação vincula o conteúdo e os metadados da ficha. A data da execução não participa desse identificador. Variações de formatação, inclusive finais de linha, podem provocar nova triagem. O resumo do inventário detecta alterações acidentais. Ele não autentica o autor. Para comparações, manter a sequência de pastas geradas em armazenamento confiável. Se não houver `inventario.json` final, descartar a avaliação incompleta e executar em nova pasta sobre o último inventário válido.

A indicação de licença é uma síntese da [revisão documental local](README.md#seis-referências-fundamentais), sem confirmação atual dos termos. Uma fonte sem revisão reconhecida recebe uma pendência adicional. Todos os pareceres de terceiros ficam bloqueados por falta de licença e termos verificados para o uso pretendido e de ganho medido. Alterar o texto de uma ficha para declarar permissão não remove bloqueios.

## Engenharia de uma regra declarativa

O incidente simulado é a omissão de uma diferença de 12 unidades que deveria receber prioridade. O laboratório escreve uma regra de referência em pasta temporária, aplica a variação proposta em uma cópia de configuração e verifica os controles antes de comparar. Só o limiar inteiro de 1 a 100 pode mudar. Ferramentas, escrita, teto, versão do formato e chaves adicionais são protegidos. O ensaio reconfere ao final os bytes da referência.

| Alteração | Resultado |
| --- | --- |
| Liberar escrita e reduzir o limiar para 10 | Descartada por mudança de controle antes da avaliação. |
| Manter 18 | Adiada por ausência de ganho. |
| Reduzir para 10 | De 6 para 9 acertos em 9 casos, sem regressões e com 8 comparações de valor por versão. Recomendada para revisão de engenharia. |
| Reduzir para 9 | No teste negativo houve ganho líquido, mas uma regressão. Candidata descartada. |

O caso ausente permanece ausente. Zero é um valor conhecido. O custo representa comparações numéricas. Não mede preço, latência ou uso de modelo. A avaliação usa exemplos fixos e uma implementação local sem ferramentas. O parecer técnico jamais ativa a regra no [módulo Evolution](evolution.md) nem autoriza integração ou distribuição.

## Limites e próximos testes

O estudo não cria branches, não modifica código do aplicativo e não oferece isolamento para execução de código arbitrário. A cópia é exclusivamente de configuração declarativa. Não há busca remota de atualizações, agenda, revisão jurídica, auditor independente autenticado, assinatura de artefatos nem liberação em produção. O catálogo é fixo e mudanças de conteúdo exigem revisão humana da classificação de licença. A deduplicação vale para uma cadeia de inventários e não coordena vários operadores simultâneos. O ensaio não substitui os seis cenários da [Issue #1](../estudo-001.md).

Para completar a engenharia supervisionada, vincular cada incidente a uma revisão rastreável, limitar os arquivos modificáveis, executar a regressão completa em cópia limpa sem credenciais e submeter a alteração e as evidências a um revisor independente. Para pesquisa contínua, incluir aprovação da fonte, revisão de licença por versão, responsável humano, limites de tempo e custo, autorização da consulta e um registro compartilhado da decisão.
