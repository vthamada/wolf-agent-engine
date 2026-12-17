# WOLF Evolution · Ciclo de melhoria de uma competência local

**14/12/2026 · Prova sintética** · [Implementação](../../packages/evolution/evolution.py) · [Testes](../../tests/test_evolution.py) · [Roadmap](../roadmap.md)

## Pergunta e alcance

É possível aprender uma regra por projeto, exigir evidência de ganho antes da ativação e recuperar a versão anterior quando o critério muda? O laboratório exercita esse ciclo com uma única competência declarativa, sem acesso a modelos, assinaturas, arquivos de clientes, serviços ou código gerado. A [prova de memória e promoção](prova-004.md) motivou a separação entre proposta, aprovação e reversão. A [decisão 015](../decisoes/015-treino.md) mostra como o ganho pode desaparecer quando o objetivo da revisão muda.

A competência sugere prioridade para revisão humana a partir do valor absoluto de uma diferença inteira. O limiar inicial é 18 unidades. Um valor ausente continua ausente, zero é conhecido e diferenças positivas e negativas com a mesma magnitude recebem a mesma prioridade. O exercício não modifica estoque, preço ou anúncio.

## Autonomia

O teto efetivo é o menor entre organização, projeto, grupo e agente. Cada limite vem do respectivo prefixo do escopo. Um escopo novo começa desativado. O papel de supervisor e o escopo são argumentos do chamador confiável, separados do pedido. O laboratório individual ainda precisa de um serviço autenticado de identidade para uso multiusuário.

| Nível | Capacidade exercitada |
| --- | --- |
| 0 · Desativada | A regra já ativa continua disponível para consulta. Não são admitidos novos exemplos ou experiências de evolução. |
| 1 · Observação | Registrar uma amostra fictícia e correções fornecidas pelo supervisor. |
| 2 · Recomendação | Gerar uma proposta de competência com versão, origem, limiar, autor, licença de uso sintético e resumo SHA-256. |
| 3 · Experimentação | Avaliar em casos separados. A ativação exige decisão explícita do supervisor. |
| 4 · Adaptação controlada | Se o supervisor habilitar a opção, permitir exclusivamente o ajuste previamente delimitado de 18 para 10 nesta regra sem permissões ou dependências. Outros limiares aprováveis continuam exigindo decisão humana. |
| 5 · Diagnóstico | Acrescentar uma recomendação de revisão de engenharia baseada nas métricas. Não executa alterações de código, pesquisas externas nem implantações. |

Uma redução no teto herdado invalida a autorização automática anterior, mesmo se esse teto voltar a subir depois. A reversão continua disponível ao supervisor em qualquer nível. Rejeição ou reversão desliga a ativação automática. Para criar uma nova candidata depois de ativar a competência, o piloto exige voltar à base previamente aprovada.

## Como reproduzir

No Windows com Python 3.12, a partir da raiz do repositório, executar o teste com armazenamento temporário.

```powershell
python -E -s -B -S -m unittest -v tests.test_evolution
```

Para exercitar o módulo pela interface Python, fornecer uma pasta existente reservada ao laboratório. Usar somente amostras sintéticas.

```python
from tempfile import TemporaryDirectory
from packages.evolution.evolution import NIVEIS, classificar, executar

with TemporaryDirectory() as pasta:
    e = executar(pasta, {"acao": "estado"})
    e = executar(pasta, dict(acao="configurar", versao=e["versao"],
                             niveis=dict.fromkeys(NIVEIS, 3), automatico=False),
                 supervisor=True)
    for acao in ("aprender", "avaliar", "aprovar", "monitorar"):
        e = executar(pasta, dict(acao=acao, versao=e["versao"]),
                     supervisor=acao == "aprovar")
    assert classificar(pasta, -11, versao=e["ativa"])["prioridade"]
    e = executar(pasta, dict(acao="monitorar", cenario="mudanca",
                             versao=e["versao"]), supervisor=True)
    assert e["ativa"] == 1
```

Cada alteração usa a revisão corrente de controle em `versao`. Para executar uma competência específica, `classificar` aceita a versão da competência em `ativa` e recusa uma versão substituída. A transação SQLite verifica o estado e grava a decisão antes de entregar a nova revisão. Se dois pedidos usam a mesma revisão, apenas o primeiro é admitido.

O supervisor pode registrar `feedback` com evidência opaca, diferença inteira e prioridade booleana. O identificador é resumido com o escopo. Repetir o mesmo julgamento não duplica a amostra. Alterar a prioridade invalida uma proposta em análise. Alterar a diferença exige outra evidência. O limite é de cem correções sintéticas por escopo.

## Métricas e resultados

O aprendiz compara limiares de 1 a 100. Minimiza primeiro os erros observados nas correções do supervisor e depois os erros no conjunto sintético de treino. Empates favorecem a menor mudança do limiar atual. O avaliador usa dez casos rotulados que o aprendiz não recebe. Para aceitar uma proposta exige mais acertos, nenhuma regressão, nenhuma prioridade omitida e custo simulado igual ou menor. Um ponto de custo representa uma comparação de valor, sem estimativa de fatura ou de latência.

| Cenário | Resultado verificado |
| --- | --- |
| Cinco exemplos de treino padrão | O limiar mudou de 18 para 10. Os acertos passaram de 6 para 10 em dez casos, com dez comparações em cada versão. |
| Treino com rótulos ruidosos | A avaliação encontrou regressão e recusou a candidata mesmo com nível 5 e adaptação automática habilitada. |
| Julgamentos de referência em 10 e 11 unidades | A candidata com limiar 11 passou na avaliação e continuou pendente de aprovação humana. |
| Mudança de critério no monitoramento | O ciclo voltou à versão 1 e desativou a adaptação automática. |
| Dois projetos da mesma organização | O segundo herdou o teto organizacional, sem acessar o histórico, exemplos ou versão do primeiro. |

O monitoramento acontece quando solicitado. O avaliador usa conjuntos pequenos e fixos, sujeitos a sobreajuste após experiências repetidas. A aprovação para uso empresarial exige critérios definidos por domínio, validação em outros períodos, separação real de papéis e auditoria independente.

## Persistência e limites

O arquivo `evolution.sqlite` guarda revisões, papel que decidiu, instante, configuração e exemplos sintéticos. O painel recebe os vinte eventos mais recentes do escopo. A exclusão pelo supervisor ou a expiração do lote, 30 dias após a primeira correção, remove exemplos e versões derivadas no próximo acesso válido. O ciclo volta à base, preserva a cronologia e desliga a adaptação automática. Cópias de segurança antigas não são modificadas. Os hashes detectam corrupção acidental e não protegem contra o administrador do banco. Os exemplos ficam em claro. Descartar a pasta temporária após a prova.

O resultado não valida treinamento de modelos proprietários, compartilhamento entre empresas, publicação de skills de terceiros, otimização monetária de provedores ou evolução do código em produção. Esses objetivos têm critérios próprios no [programa de estudos](../programa-de-estudos.md).
