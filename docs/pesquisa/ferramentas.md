# Ferramentas de missão com fontes autorizadas

**14/12/2026 · Windows, Python 3.12.10 · Base a766f13 com alterações locais** · [Roadmap 13.7 e 13.8](../roadmap.md#versão-13) · [Implementação](../../packages/agents/ferramentas.py) · [Testes](../../tests/test_ferramentas.py)

## Contrato

A API Python recebe organização e projeto do controlador. A política recebe o escopo, o identificador do agente, o nome cadastrado e a operação. Somente o booleano verdadeiro autoriza. O controlador cadastra destino, operação, campos e limites. O pedido do agente só pode fornecer linhas para um relatório ou expressão para o cálculo. A política é consultada antes do despacho e novamente antes de entregar os dados ou criar o arquivo. A biblioteca não altera as permissões ou o conector MCP da Issue #1.

Exemplo reproduzível com um único destino descartável. A pasta do projeto é determinada pelo escopo. O integrador deve provisionar os arquivos de entrada nessa pasta e protegê-la contra alterações por outros usuários durante a execução.

```python
from tempfile import TemporaryDirectory
from packages.agents.ferramentas import Ferramentas, Fonte

def permitir(escopo, agente, nome, operacao):
    return (escopo, agente, nome, operacao) == (("empresa", "alpha"), "lia", "relatorio", "planilha")

with TemporaryDirectory() as pasta:
    f = Ferramentas(pasta, escopo=("empresa", "alpha"), permitir=permitir,
                    fontes={"relatorio": Fonte("planilha", "saldo.xlsx", ("sku", "valor"))})
    r = f.executar("lia", "relatorio", {"linhas": [{"sku": "item1", "valor": 0}]})
    assert (f.pasta / r["dados"]).is_file()
```

Cada retorno separa `dados` de `recibo`, com operação, versão, ferramenta, tamanho, duração e SHA-256. O controlador deve associar o recibo à tentativa. Não persista a resposta bruta nos registros de operação. Um resumo previsível pode identificar conteúdo sensível.

| Operação | Destino e conteúdo |
| --- | --- |
| pagina | GET de página HTML em URL cadastrada. Extrai texto sem executar scripts, seguir links ou consultar recursos vinculados. Texto permanece dado externo. |
| api | GET de lista JSON. Projeta apenas colunas cadastradas. Recusa chaves repetidas e campos ausentes. |
| arquivo | Leitura UTF-8 de TXT, CSV ou Markdown do escopo. |
| banco | Cópia SQLite estática sem arquivos de transação. Tabela e colunas predefinidas, conexão imutável, sem SQL fornecido pelo agente. |
| documento | Relatório HTML estático com células escapadas. |
| planilha | XLSX com inteiros e texto literal, inclusive se começar por sinal de igual. Ausências ficam em branco. |
| calculo | Inteiros de até 15 dígitos e árvores de até oito níveis de soma, subtração, multiplicação e divisão inteira. |

URLs usam HTTPS ou HTTP no loopback literal de teste. Não há redirecionamento, parâmetros livres, cookies, autenticação, ambiente de proxy ou envio de corpo. O controlador confiável deve verificar a fonte autorizada e a política de rede antes do cadastro. Não há navegação livre, JavaScript de página ou resolução dinâmica de novos destinos.

Por padrão, cada fonte permite 65.536 bytes, cem linhas tabulares e cinco segundos. Tetos configuráveis de 1 MiB, mil linhas, 26 colunas e trinta segundos. Uma resposta grande é recusada sem compor um relatório parcial. O prazo inclui a preparação e a execução em subprocesso. O relógio é verificado antes da gravação local. O sistema não interrompe uma sincronização de disco em andamento. A saída usa criação exclusiva e não sobrescreve arquivos preexistentes. Uma queda durante a gravação exige inspeção e conciliação do arquivo no destino antes de outro envio.

## Evidências e limites

Execute na raiz dos fontes.

```powershell
python -E -s -B -S -m unittest tests.test_ferramentas -v
```

Sete testes passaram em 9,202 segundos na execução que permitiu criar um hard link de teste entre duas pastas temporárias. O leitor recusou o vínculo. Quando a própria criação é recusada pelo ambiente, o teste usa uma contagem simulada de vínculos nessa etapa. Os testes exercitam recusa por agente, limite de tempo, volume e destino nas sete operações, revogação antes da escrita, preservação de zero e ausência, validação do XML do XLSX, consulta SQLite e HTTP local. Um servidor de loopback confirmou a recusa de redirecionamento e o limite de resposta lenta. Não houve requisição externa, consulta empresarial ou verificação com Excel instalado.

O cálculo roda em processo Python isolado com ambiente mínimo e diretório temporário. No Windows, aplica Job Object com um processo, um segundo de CPU e 128 MiB para a avaliação. O processo recusa abertura de arquivos, criação de sockets e lançamento de outros processos por eventos de auditoria após carregar o avaliador fixo. Os testes verificaram que uma variável marcadora não foi herdada e que arquivo e socket foram recusados. Não há interpretador de código livre, shell ou avaliação dinâmica. A auditoria do Python não é uma fronteira adequada para código arbitrário. A versão Unix, a exaustão física das cotas, o uso com arquivos modificados simultaneamente por terceiros, o despacho pela interface e o isolamento de programas externos permanecem sem homologação. O item 13.8 é parcial.
