# Memória e conhecimento do WOLF

**Revisão local sobre a base a766f13 · 14/12/2026.** [Roadmap 14.1 a 14.4](../roadmap.md#versão-14) · [Implementação](../../packages/memory/conhecimento.py) · [Regressão](../../tests/test_conhecimento.py) · [Proteção do perfil](../../packages/security/protecao_local.py)

## Escopo e decisão

A memória recupera fatos com referência à fonte mesmo quando deixaram as quatro trocas de contexto imediato. Cada texto autorizado se torna um registro protegido separado do [histórico de conversas](../decisoes/036-memoria-e-retomada.md). É possível fornecer trechos de um documento ou uma conversa em texto simples. O operador seleciona o conteúdo. O módulo não abre caminhos, executa instruções, percorre arquivos ou acessa provedores. Importar uma conversa cria uma cópia independente com prazo próprio. Excluir o histórico de origem não apaga uma cópia importada.

A [prova anterior de memória](prova-004.md) motivou a associação de validade a cada registro. O [Estúdio 13](../decisoes/038-evolution.md) já protegia notas com DPAPI. O formato de vínculo com escopo, código, revisão e validade foi preservado para ler as notas anteriores. A primeira consulta gera um índice cifrado separado. Antes de atualizar, guardar uma cópia da pasta completa com o programa fechado. Não alternar versões sobre a mesma pasta.

## Autorização e revisão

O controlador fornece uma `Identidade` com empresa, projeto, grupo, agente, papel de supervisor e, opcionalmente, canal. O pedido não pode declarar esses privilégios. O filtro SQL limita as linhas antes da decifragem. A proteção também recusa um conteúdo movido entre escopos. A identidade precisa vir de uma sessão confiável. O operador local do Estúdio usa um perfil fixo, sem autenticação multiempresa nesta camada.

| Escopo | Quem lê registros aprovados | Quem publica, corrige e exclui |
| --- | --- | --- |
| Individual | Agente no mesmo grupo e projeto da empresa | O agente do escopo |
| Conversa | Agente no mesmo grupo, projeto e canal da empresa | O agente do canal |
| Grupo | Participantes do grupo no mesmo projeto | Supervisor do grupo |
| Projeto | Participantes do projeto da empresa | Supervisor no projeto |
| Empresa | Participantes da empresa | Supervisor na empresa |

Use `registrar` com tipo, classe, texto, fonte e validade em dias. Há cinco classes. Uma nota admite 1.200 caracteres. Documento, conversa, episódio e procedimento admitem 16.000. O escopo de conversa exige um canal ligado pelo controlador. O prazo vai de 1 a 365 dias. A confiança, de 0 a 100, é informada pelo autor e vale 50 quando omitida. Episódios e procedimentos exigem referência de evidência, por exemplo um identificador de recibo. O vínculo é declaratório e não confirma o conteúdo da fonte.

Um agente usa `propor` para submeter um episódio ou procedimento a um escopo compartilhado. A proposta somente aparece na área de revisão do supervisor. Promover o proponente a supervisor não permite aprovar a própria proposta. Um supervisor pode cadastrar diretamente um procedimento manual, que ainda exige aprovação explícita. Ações `corrigir`, `excluir` e `aprovar` exigem código e revisão. A correção de um procedimento exige nova aprovação. O contexto nunca contém pendências. Nenhuma aprovação instala código ou altera permissões.

## Recuperação e limites

A consulta combina termos sem distinção de acento, com peso maior para a correspondência literal, e conceitos de um vocabulário controlado. Por exemplo, “saldo” recupera “inventário”. Não há embeddings ou modelo de linguagem. Os resumos selecionam até quatro trechos na ordem original, com no máximo 480 caracteres. A busca `contexto` prioriza trechos relacionados à pergunta e inclui código, revisão, fonte e referência de evidência quando presente. O limite de 128 a 4.000 bytes se aplica ao resultado completo em JSON compacto UTF-8 e permite até cinco referências. Uma citação que não cabe é omitida. O chamador deve tratar o material como dado e obter autorização antes de enviá-lo a um modelo. Não há envio automático.

O índice contém termos e resumo protegidos e vinculados ao conteúdo cifrado da revisão. Na edição, o índice antigo é eliminado e outro é gerado na mesma transação. A exclusão e a primeira operação válida após a expiração removem os derivados visíveis naquele escopo. `reconstruir` restaura o índice a partir das fontes válidas acessíveis ao supervisor. A remoção lógica não alcança cópias de segurança anteriores. Identificadores de escopo, prazos e revisões ficam em claro e devem ser códigos internos. O processo decifra os registros visíveis durante a consulta. O desempenho com bases grandes ainda requer medição.

## Reprodução

Windows, Python 3.12.10, biblioteca padrão e DPAPI. Executar na raiz do projeto com diretórios temporários e dados fictícios.

```powershell
python -E -s -B -S -m unittest tests.test_conhecimento tests.test_laboratorio.ConhecimentoTest
```

Passaram 13 testes em 1,547 segundo. Uma conversa com 241 linhas preservou a referência a um fato bem anterior às quatro trocas mais recentes. A consulta por conceito encontrou o trecho sob o teto de 250 bytes. Casos adicionais verificaram a correção seguida de nova revisão, a negação de aprovação antiga e pelo próprio proponente, a recusa de outra empresa e de outro canal antes da decifragem, a detecção de alteração do escopo no banco, a reconstrução após corromper o índice, a leitura da nota legada e a ausência de texto e índice após exclusão ou vencimento. Não houve chamadas de modelos, ferramentas externas ou testes de dados empresariais.
