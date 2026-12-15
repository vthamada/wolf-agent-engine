# Estudo 001 · Escopo da chave de criação no Kanban do Hermes

**Evidência parcial de SQL, 11/12/2026.** Com uma tarefa ativa de alpha em uma tabela compartilhada, repetir a chave sem projeto para beta devolveu o identificador de alpha. O mesmo SQL distinguiu os projetos quando a chave incluiu o projeto ou quando cada um usou sua própria base. A consulta, isoladamente, não autoriza o acesso a um registro.

## Recorte e condições

- **Código revisado.** Hermes Agent v1.0.2, commit [`750c82d8c6ea29fe0d431cd71d4baef86692eb64`](https://github.com/NousResearch/hermes-agent/commit/750c82d8c6ea29fe0d431cd71d4baef86692eb64). O arquivo [`hermes_cli/kanban_db.py`](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db.py) tem SHA-256 `77c7d73d4c791d6d1a6f787b183349e6cb164c0db4b1a5fa8eb335af40d2f56e` e objeto Git `a2d337774b868f194f93f445f844ecc9c4b8d814`. Este recorte difere da revisão inicial em [referências](../referencias.md). A [licença do Hermes](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/LICENSE) acompanha a origem. O ensaio não distribui o arquivo ou suas consultas.
- **Leitura estática.** A [tabela de tarefas](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db.py#L779-L884) contém `project_id`, `tenant` e `idempotency_key`. O [trecho de criação](https://github.com/NousResearch/hermes-agent/blob/750c82d8c6ea29fe0d431cd71d4baef86692eb64/hermes_cli/kanban_db.py#L1183-L1198) resolve o vínculo do projeto antes de consultar pela chave. O SELECT recebe um único parâmetro, elimina tarefas arquivadas e seleciona uma tarefa pela ordem decrescente de criação.
- **Teste executado.** [Ensaio descartável](../../ensaios/kanban_sql.py) em Windows, Python 3.12.10 e SQLite 3.49.1. A verificação do hash precede `ast.parse` e `ast.literal_eval`. Somente o primeiro CREATE TABLE e o SELECT de idempotência foram extraídos. A preparação local insere linhas sintéticas em bases `:memory:` sem extensões. Cada cenário abre e fecha uma conexão própria. Nenhum código Python do Hermes foi importado ou executado. Sem rede, perfis, sessões, chaves de serviço ou chamadas a modelo durante o ensaio.

## Reprodução

Na raiz do repositório, use PowerShell 7 e uma cópia local do arquivo indicado, com os bytes originais da revisão. Ajuste apenas o caminho em `$fonte`. A [fixture sintética](../../fixtures/estudo-001.json) é projetada antes de iniciar o processo, excluindo resultados esperados e cenários de falha. O teste usa somente as identidades dos projetos, a tarefa `batch-01` e a versão `v1`. As chaves são listas serializadas em JSON com tarefa e versão, precedidas pelo projeto na variante com escopo.

```powershell
$fonte = '../fontes-wolf/recorte-hermes/hermes_cli/kanban_db.py'
$casos = Get-Content -Raw -Encoding utf8 fixtures/estudo-001.json | ConvertFrom-Json
$entrada = $casos | Select-Object format_version,synthetic,project_a,project_b | ConvertTo-Json -Depth 6 -Compress
$entrada | python -I -S -B ensaios/kanban_sql.py $fonte
```

O script escreve os identificadores em JSON e sai com código zero quando reproduz as oito observações. O verificador interno compara os identificadores após a execução. `null` significa ausência de linha.

| Cenário | Linhas preparadas e consulta | Observado |
| --- | --- | --- |
| `shared_alpha_then_beta` | Apenas alpha ativa. Duas buscas iguais na mesma base, representando alpha e depois beta. | `t-a`, `t-a` |
| `scoped_before_beta` | Apenas alpha ativa. Busca pela chave de beta. | `null` |
| `scoped_alpha_then_beta` | Uma linha por projeto. Busca pelas respectivas chaves com escopo. | `t-a`, `t-b` |
| `separate_alpha` | Base de alpha, chave comum. | `t-a` |
| `separate_beta_empty` | Base de beta vazia, mesma chave. | `null` |
| `separate_beta` | Base de beta com sua tarefa, mesma chave. | `t-b` |
| `latest_active` | Mesma chave em duas tarefas ativas, beta criada depois de alpha, e uma terceira arquivada ainda mais recente. | `t-b` |
| `archived_only` | Apenas uma tarefa arquivada com a chave consultada. | `null` |

Duas execuções produziram os mesmos resultados. Dois controles negativos saíram com código 1 antes da abertura da base, um com arquivo de origem de hash divergente e outro com o JSON integral no lugar da projeção.

## Consequência para a decisão 001

A fronteira de um quadro compartilhado foi modelada por uma conexão e uma tabela. O SQL recebe somente a chave. Nenhuma sessão autenticada de beta tentou ler dados de alpha. O teste não avaliou criação concorrente, seleção do banco pelo Hermes, permissões do quadro, validação de projeto, isolamento de perfis, retomada, custo operacional ou confirmação por item. A existência de uma colisão nessa configuração sintética não demonstra vazamento no Hermes completo. A alternativa B continua **inconclusiva** nos seis testes do [estudo 001](../estudo-001.md).

**Proposta.** Derivar a chave de criação no núcleo com identidade de projeto confiável, tarefa e versão da fonte. Manter a identidade do item no registro de progresso e validar o projeto no conector mesmo diante de chave forjada. Na futura prova do Hermes, observar qual quadro e conexão são efetivamente selecionados, reenviar a mesma tarefa em dois projetos e conferir também o acesso aos dados e os contadores do conector. A escolha de armazenamento externo continua condicionada a uma lacuna observada na execução completa.
