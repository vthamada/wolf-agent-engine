# Avaliação crítica do WOLF Estúdio 18

16/12/2026 · Revisão `38355fa625b6311c96ff1cd93df5e7ec5df22104` · [Roadmap](roadmap.md) · [Decisão 043](decisoes/043-estudio-18.md)

**Recomendação de engenharia.** Manter o Estúdio disponível para treinamento, experimentação individual e validação supervisionada com dados sintéticos. Adiar a liberação empresarial geral e qualquer escrita real. Antes de ampliar o catálogo, concluir uma missão de leitura com dois agentes sob as regras do projeto e demonstrar que ela sobrevive a falhas e à restauração.

Os 57 de 67 itens marcados medem entregas com escopos diferentes. A contagem mistura mecanismos, simulações e integrações. Uma única lacuna na restauração ou na autorização pode inviabilizar uma instalação inteira. As dez pendências do roadmap continuam válidas. Há também lacunas entre componentes já verificados separadamente.

## O que preservar

- O [executor mínimo](decisoes/001-executor.md) continua como proposta de referência. A reserva antes do acesso, o tratamento separado de zero, ausência e falha e a conciliação de tentativas incertas atacam riscos concretos. Preservar os [seis cenários](estudo-001.md) ao alterar o caminho de execução.
- A [prova individual de 14/12](pesquisa/retomada-assinaturas.md) registrou a recuperação de uma resposta tardia com três assinaturas. É uma boa base para coordenar especialistas. O recibo local comprova as ações registradas pelo WOLF. A cobrança externa requer evidência do provedor.
- Preservar os papéis distintos, as autorizações versionadas, a simulação de escritas e o bloqueio de uma nova tentativa incerta. Conservar as decisões de aceite e de promoção com pessoas independentes.

## Três verificações adicionais

### 1. A cópia protegida recusa a organização criada pela interface

**Impacto crítico para recuperação.** Com a [interface Empresa](../apps/studio/empresa_ui.py), instalei uma organização sintética com o projeto de administração. A exportação protegida funcionou. Após criar o projeto de trabalho na mesma raiz, as exportações dos dois projetos falharam em [custodia.py](../packages/security/custodia.py), linha 187, sem produzir arquivo. É uma proteção intencional do [formato de projeto único](pesquisa/custodia15.md). O fluxo normal da interface ultrapassa esse limite. A migração do Estúdio e o exercício de transferência sintético têm outras finalidades.

O diário de homologação fica ao lado dos projetos. A lista de arquivos de custódia não inclui esse diário nem sua tabela de liberações. O índice pode exigir um aceite que o destino não consegue consultar. Um bloqueio conservador é adequado, mas o gestor precisa conseguir restabelecer a operação.

**Aceite proposto para 20.4 e 22.2.** Fazer uma cópia consistente da organização com administração, dois projetos ativos, um livro comum, diários e liberações. Tratar reservas em curso explicitamente. Restaurar em pasta limpa e depois em outra estação autorizada. Conferir que custos não se multiplicaram, que cada projeto mantém sua trilha, que permissões antigas permanecem revogadas e que uma nova avaliação pode ser autorizada. Medir perda e tempo. Não remover a verificação de raiz exclusiva sem substituir a garantia de isolamento.

### 2. O percentual pode avançar sem a etapa menor ter sido liberada

**Impacto crítico para 22.4.** No [cenário de implantação](../tests/test_implantacao.py), dois operadores ativos e uma decisão aceita de 50% produziram alcance zero. Sem selecionar ninguém nessa etapa, preparei e concluí outra avaliação a 100%, com os papéis exigidos e uma nova data de avaliação. O supervisor conseguiu liberar os dois operadores. Foram feitas zero chamadas ao cliente. O teste respeitou as aprovações. A lacuna está na ausência de evidência de uso da etapa anterior.

O [diário](../packages/enterprise/homologacao.py), linhas 79–89 e 239–251, exige percentual crescente após o aceite. A [liberação](../packages/enterprise/implantacao.py) verifica a seleção da etapa corrente. Os anexos têm resumos criptográficos, mas a aferição de disponibilidade, perda e tempo é declarada. A revisão declarada pelo gestor é comparada com a da solicitação. Esse controle sozinho não identifica o executável em uso.

**Aceite proposto.** Recusar ampliação sem liberação anterior, atividade observada da população selecionada, janela de avaliação acordada e decisão sobre os incidentes. Vincular a evidência à versão efetivamente instalada e ao público da etapa. Prever um procedimento explícito para projeto de um operador, pois qualquer alcance inicial inferior a 100% arredonda para zero. Verificar também suspensão, reavaliação e reversão.

### 3. O saldo em tokens controla a admissão

**Impacto alto para 18.2.** Com teto mensal e reserva de dez tokens, o cliente substituído retornou treze tokens de entrada e sete de saída. O [despacho](../packages/orchestration/despacho.py) confirmou vinte. O saldo disponível foi a zero e a próxima solicitação foi recusada. O cliente foi chamado uma vez. Esse comportamento está [documentado](pesquisa/despacho16.md) e é importante para definir o que se promete à empresa. Não houve cobrança real no teste.

**Aceite proposto.** Expor o excesso de dez separadamente do saldo zero. Mostrar por rota quais limites o provedor consegue impor antes da chamada. Quando a política exigir limite rígido, recusar as rotas que não o garantam. Preservar o consumo real e o custo desconhecido. Demonstrar disputa por saldo entre estações usando uma autoridade única e confrontar extratos quando disponíveis.

## A principal lacuna do produto

| Caminho atual | Capacidade demonstrada | Integração pendente |
| --- | --- | --- |
| [Conversas](../packages/agents/livre.py) e [coordenação](../packages/agents/coordenacao.py) | Especialistas com modelos diferentes, histórico e correção. O pedido de conversa livre exclui uso de ferramentas. | Executar o grupo sob a sessão, as ferramentas, o livro e a suspensão da organização. |
| [Despacho protegido](../packages/orchestration/despacho.py) | Um turno de texto declarado público, com titular, aprovação, limite e recibo. Codex e Claude Code. | Coordenar dependências, recuperar respostas em andamento e controlar a projeção dos dados. Declarar um texto público não valida o teor do texto. |
| [Serviço](../packages/orchestration/servico.py) e [operação](../packages/enterprise/operacao.py) | Agendas, tentativas e recuperação. Sem fonte local injetada o serviço chama uma simulação com plano e valores predeterminados. | Executar o plano da missão real com os mesmos recibos e autorizações da interface. |
| [Conhecimento](pesquisa/conhecimento.md), skills e [MCP](../integrations/mcp/missao_mcp.py) | Há módulos de revisão, recuperação e leitura sintética. | Mostrar ao operador, na própria missão, qual conhecimento autorizado, versão de skill e ferramenta deram origem a cada conclusão. Verificar revogação antes de usar o conteúdo. |
| [Evolution](../packages/enterprise/homologacao.py) e [Nova Estrela](decisoes/040-estudio-15.md) | Houve leitura empresarial limitada em 14/12 e ensaio sem ganho da candidata. A referência observada tinha apenas uma classe. | Conferência humana, exemplos de divergência e avaliação independente. Sem esses dados, não é possível estimar a capacidade de detectar divergências. |

O aplicativo empacotado inclui 22 entradas sob `ensaios/`. Em particular, [fila.py](../packages/orchestration/fila.py) importa cenários e contratos de missão dessa árvore, e a homologação importa a triagem da Olist. Extrair os contratos estáveis para módulos de produto, separar simuladores de adaptadores e registrar a extensão comercial por projeto. O nome do diretório por si só não determina a qualidade do código. O risco está em tornar o cenário de demonstração uma dependência da operação normal.

## Ordem proposta para o próximo ciclo

1. **Recuperação e liberação.** Transformar os casos 1 e 2 em regressões obrigatórias. Concluir a prova física de 17.3. Comparar tempos de recuperação e perdas com metas aceitas. Uma segunda estação continua necessária para a prova final de 20.4.
2. **Uma missão completa.** No mesmo projeto protegido, iniciar por texto, executar leitura autorizada, distribuir tarefas a dois especialistas, corrigir e consolidar. Mostrar fonte, horário, incertezas, recibos, consumo e próxima decisão numa tela. Cortar o processo antes e depois da confirmação. A retomada deve preservar o que já terminou. Começar com dados sintéticos. Manter as conversas individuais separadas e identificar claramente o modo em uso.
3. **Contas e limites.** Validar titular e elegibilidade empresarial em 18.1, resolver o caso 3 e conciliar medições em 18.2. Manter Antigravity fora da rota protegida enquanto faltarem comprovações. Tratar a API comercial de 18.4 como opcional para o piloto por assinatura. Registrar separadamente as condições para encerrar esse item. Manter cálculo determinístico para quantidades exatas.
4. **Valor empresarial.** Para 19.3 e 21.4, observar o operador e comparar a mesma amostra com a referência da Olist, até cem variantes autorizadas, em leitura. Registrar cobertura por fonte, omissões, falsos positivos, inconclusivos, tempo humano e custo conhecido ou desconhecido. Separar divergência de estoque de erro de classificação. Não enviar os dados empresariais aos modelos. Manter E21 sem promoção até medir ganho com referência humana.
5. **Operação assistida.** Para 22.3 e 22.4, definir plantão, evidência de recebimento de alerta, suporte e interrupção. Testar sem a tela aberta. Exigir assinatura institucional antes da distribuição operacional e comprovar recuperação da versão anterior. Liberar a ampliação apenas após observação do grupo menor.

## Evidências e limites desta avaliação

Windows, Python 3.12, SQLite local, perfis temporários e clientes simulados. A árvore de trabalho estava limpa no início. Conferi os seis arquivos do inventário da edição 18 e reconstruí o PYZ com o mesmo SHA-256. A [seleção da distribuição](../ensaios/liberar_estudio.py) lista 41 módulos de teste entre 108 arquivos `test*.py` da raiz. São 308 funções de teste nessa seleção. A contagem de arquivos não equivale à cobertura de código. Conversas livres, coordenação, alguns clientes, cifra e cópia são exemplos fora dessa lista. Recomendo uma matriz por capacidade que torne explícitos os testes obrigatórios do pacote e os ensaios separados.

Nesta revisão, 51 testes do primeiro grupo e 74 do segundo passaram. Um teste de vínculo físico do segundo grupo foi ignorado pelo ambiente restrito e passou na repetição isolada no Windows. A [seleção de cenários complementares](../ensaios/avaliar_estudio18.py) reproduz os comportamentos atuais em diretórios descartáveis. Inverter as expectativas desses cenários à medida que os contratos forem corrigidos.

```powershell
python -E -s -B -S -m unittest tests.test_wolf_engine tests.test_implantacao tests.test_continuidade tests.test_custodia tests.test_despacho tests.test_servico
python -E -s -B -S -m unittest tests.test_livre tests.test_coordenacao tests.test_misto tests.test_cifra tests.test_protecao_local tests.test_claude tests.test_antigravity tests.test_copia
python -E -s -B -S -m unittest tests.test_copia.TestCopia.test_arquivo_estranho_e_vinculo_fisico
python -I -B -S ensaios/avaliar_estudio18.py
```

Os 308 testes de distribuição e as 319 verificações no navegador pertencem à entrega anterior. Esta avaliação não repetiu a distribuição completa, o Docker, as assinaturas reais nem as consultas comerciais. A consulta local do exercício de 17.3 ainda indicava espera pelo reinício em 16/12. Não houve validação de outra máquina, implantação, aceite humano ou alteração dos critérios da Issue 1.
