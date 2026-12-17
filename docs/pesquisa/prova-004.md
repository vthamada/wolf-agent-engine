# Trilha 004 · Expiração de memória e aprovação de versões

**Prova local de 12/12/2026.** A [decisão 002](../decisoes/002-fronteiras.md) separa os recibos de execução do contexto que pode expirar. O [ensaio](../../packages/missions/politicas.py) testa essa divisão e a aprovação explícita de uma competência sintética. Não carrega arquivos de terceiros nem executa instruções de skills.

## O que fica no SQLite

O chamador fornece a conexão e o escopo de organização e projeto. Ele controla a transação e deve confirmar também o expurgo feito por uma consulta de memória. Cada evidência usa uma referência única de tarefa, revisão e item, por exemplo `lote:v1:i05`. A referência, a qualidade do dado, o instante de registro e o prazo formam a memória de trabalho. O resumo devolve apenas contagens de `known`, `missing` e `failed`.

O prazo original permanece fixo após reenvios. A primeira leitura de memória ou resumo no prazo ou depois dele remove os quatro campos vencidos daquele escopo. Ficam o escopo e um SHA-256 da referência com o escopo para impedir que uma entrega repetida restaure o conteúdo expirado. Essa marca dura até descartar o banco. Ela não anonimiza identificadores previsíveis. O expurgo é lógico e depende da consulta e da confirmação da transação. Não há garantia de apagamento físico em disco.

Uma proposta de skill declara nenhuma ferramenta ou somente `read_item`. O resumo criptográfico do manifesto inclui a versão do formato, organização, projeto, nome, versão e ferramenta. A aprovação registra a versão e o resumo. Só o papel sintético `supervisor` pode aprovar ou reverter para uma versão já aprovada. Uma mudança no manifesto ativo impede o uso. Repetir uma aprovação antiga não desfaz uma reversão. A autorização definitiva da consulta cabe ao conector.

## Evidência

Em uma cópia descartável contendo só o módulo e [os testes](../../tests/test_politicas.py), com perfil temporário e ambiente sem credenciais, executar a partir da raiz da cópia.

```powershell
python -E -s -B -S -m unittest -v tests.test_politicas
```

Em Windows com Python 3.12.10 e SQLite 3.49.1, os sete testes passaram. Entre os casos verificados estão os seguintes.

| Condição | Resultado observado |
| --- | --- |
| Evidência gravada em 6 com duração 3, reenviada em 8 com duração 60 | Continuou vencendo em 9. Em 10, após reabrir o arquivo, só a nova revisão entrou na memória. |
| Mesma referência em dois projetos e duas organizações | Ao expirar o contexto de um projeto, os outros preservaram a própria qualidade. A tabela de recibos sintéticos não mudou. |
| Proposta de ferramenta proibida ou pedido de aprovação vindo de agente | Escrita, shell e curinga recusados. O pedido não mudou a versão ativa. |
| Duas versões aprovadas e manifesto da segunda alterado | O uso da segunda foi bloqueado. A reversão recuperou a primeira e preservou o histórico. |
| Descarte da transação do chamador | O registro de memória e a ativação pendentes desapareceram juntos. |

**Limites.** O teste confia na identidade, no papel e no relógio fornecidos pelo chamador. Ele não autentica supervisores, protege contra um operador que possa reescrever o banco inteiro nem valida a licença, a origem ou a integridade de um pacote real. O [estudo de Agent Skills](agent-skills.md) mantém esses requisitos para uma avaliação futura. O resumo é uma contagem determinística. Não houve avaliação de compressão por modelo ou de ganho de qualidade com instruções externas.
