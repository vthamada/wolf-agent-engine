# Trilha 003 · Pareceres de uma equipe sobre evidências aprovadas

**Prova local de 12/12/2026.** A [decisão 002](../decisoes/002-fronteiras.md#perfil-de-execução-por-agente) propõe perfis próprios e troca de responsável. O [estudo documental do OpenBot](openbot.md) motivou a distinção entre delegação e transferência. A [equipe sintética](../../packages/missions/equipe.py) testa essas duas operações com a biblioteca padrão. Os dois provedores e os dois modelos do ensaio são funções locais.

## O que um agente recebe

O controlador entrega à equipe um lote aprovado de uma só organização, projeto, tarefa e versão da fonte. A equipe separa as referências por qualidade do resultado. Uma consulta com falha segue ao técnico e uma resposta válida sem valor segue ao revisor de cadastro. O zero permanece conhecido. Os agentes conferem conjuntos de identificadores. Eles não recebem valores numéricos, texto livre, credenciais ou acesso à fonte.

| Agente | Provedor simulado | Modelo sintético | Escopo |
| --- | --- | --- | --- |
| `coordenador` | `direto` | `sim-a` | Delegar, transferir, cancelar e consolidar os dois pareceres |
| `tecnico` | `eventos` | `sim-b` | Falhas |
| `cadastro` | `direto` | `sim-b` | Ausências |
| `reserva` | `eventos` | `sim-a` | Etapa pendente que lhe for transferida |

O provedor direto retorna a lista completa. O outro emite referências e um evento final obrigatório. Os modelos invertem a ordem entre si para testar se a conferência independe da ordem de entrega. Cada mensagem guarda tipo, remetente, destino, etapa, revisão e referências. Uma resposta só passa com a lista exata de itens autorizados, sem duplicatas. As comunicações ficam no SQLite local.

## Comandos e dependências

Na raiz de uma cópia descartável sem credenciais, execute `python -E -s -B -S -m unittest -v tests.test_equipe`. Exemplo de integração com um estado aprovado da [missão sintética](../../packages/missions/fluxo.py), usando o diretório descartável fornecido pelo controlador.

```python
from packages.missions.equipe import Equipe

if estado["estado"] == "concluida":
    equipe = Equipe(
        pasta, estado["escopo"], estado["resultados"],
        perfis={"tecnico": {"provedor": "direto", "modelo": "sim-b"}},
        dependencias={"ausencias": ["falhas"]},
    )
    painel = equipe.ver()
    pedido = painel["etapas"]["falhas"]["pedido"]
    if painel["etapas"]["falhas"]["estado"] == "pronta" and painel["etapas"]["falhas"]["dono"] == "tecnico":
        equipe.agir("transferir", "falhas", "coordenador", pedido, destino="reserva")
    relatorio = equipe.executar()
```

Por padrão, as duas revisões podem começar de forma independente. No exemplo, a revisão de cadastro precisa do parecer técnico. A consolidação sempre aguarda os dois. Um ciclo ou a remoção de uma dependência obrigatória invalida o plano. Apenas os perfis definidos para a tarefa original são válidos na reabertura. Se os parâmetros opcionais forem omitidos, a equipe recupera a configuração persistida.

O controlador pode usar `agir("concluir", etapa, dono, pedido, referencias=ids)` para entregar uma resposta tipada ou `agir("cancelar", etapa, "coordenador", pedido)` para cancelar. A abertura da etapa e cada reatribuição mudam a revisão. Uma resposta anterior continua inválida mesmo que o agente reassuma a tarefa. O reenvio de uma confirmação idêntica preserva o histórico. Como ambos os pareceres são obrigatórios, cancelar uma revisão encerra o trabalho pendente e mantém os pareceres já confirmados. Uma transação SQLite reúne a alteração de proprietário, as mensagens e o progresso de cada comando.

## Comparação com a conferência determinística

Os nove [testes da equipe](../../tests/test_equipe.py) passaram em uma cópia descartável com Python 3.12.10 e SQLite 3.49.1. O lote do teste contém um valor zero e três referências para revisão. A conferência direta agrupa os identificadores por qualidade. A equipe consolida as respostas e compara os dois conjuntos com essa referência. A tabela mede somente a revisão posterior à coleta.

| Configuração | Falhas | Ausências | Consultas adicionais | Mensagens | Chamadas simuladas | Unidades fictícias |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Agrupamento determinístico | i05 | i06, i5000 | 0 | 0 | 0 | 0 |
| Equipe padrão | i05 | i06, i5000 | 0 | 4 | 3 | 4 |
| Técnico direto e cadastro dependente | i05 | i06, i5000 | 0 | 4 | 3 | 3 |

A [tabela de consumo local](../../packages/missions/revisao.py) atribui uma unidade ao provedor direto e duas ao de eventos. As contagens incluem respostas simuladas aceitas. Uma resposta manual não invoca o simulador. Fluxos interrompidos ou inválidos revertem a transação local. O teste também cobriu reabertura após reatribuição, cancelamento, entrega repetida, tentativa de enviar texto livre e pedidos de outros escopos.

**Decisão proposta.** Manter o agrupamento determinístico como padrão. O ensaio com equipe acrescentou registros explícitos de responsabilidade e quatro mensagens sem ganho na identificação dos itens. A separação pode ser útil quando revisões independentes exigirem responsáveis distintos. O controlador ainda é a autoridade para o escopo, a aprovação original e a identidade. O ensaio verifica somente o mecanismo de coordenação em SQLite com um escritor por vez. Não mede julgamento de um modelo, preço, autenticação, tomada de decisão humana ou entrega a um sistema externo.
