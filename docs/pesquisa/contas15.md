# Contas, limites e prova local de modelo

**14/12/2026** · Base `94a411d` e alterações desta entrega · [Roadmap 18](../roadmap.md#versão-18) · [Vínculos](../../packages/providers/contas.py) · [Livro](../../packages/providers/consumo.py) · [Testes](../../tests/test_contas.py)

## Acesso por agente

O controlador usa o projeto já protegido pelo [cadastro empresarial](../../packages/enterprise/empresa.py). Toda operação revalida a sessão do índice. O vínculo é exclusivo por organização, projeto, grupo e agente. O operador registra apenas uma referência opaca da conta e a impressão de uma identidade pseudonimizada. O supervisor confere os dados da conta em canal independente e registra uma evidência da conferência. A aprovação dura até 31 dias. A alteração ou suspensão de uma das duas identidades invalida seu uso. Não salve senha, token, e-mail ou extrato no pedido.

Exemplo no PowerShell, com uma pasta já provisionada e operadores fictícios. A senha é solicitada no terminal. No ambiente de teste substitua os valores de identidade e evidência por digestos SHA-256 de dados sintéticos independentes e a validade por um instante Unix futuro.

```powershell
python -I -B -S WOLF-Estudio.pyz contas diagnostico
python -I -B -S WOLF-Estudio.pyz contas executar .\projetos empresa alpha leo proposta.json
python -I -B -S WOLF-Estudio.pyz contas executar .\projetos empresa alpha iris revisao.json
python -I -B -S WOLF-Estudio.pyz contas executar .\projetos empresa alpha leo estado.json
```

Pedido do operador em `proposta.json`

```json
{"acao":"propor","grupo":"equipe","agente":"lia","versao":0,
 "rota":{"provedor":"codex","modelo":"modelo-a","conta":"ref-0123456789abcdef",
         "modalidade":"assinatura","capacidade":4,"qualidade":90,"dados":"publicos"},
 "identidade":"<digest da identidade opaca>","validade":0}
```

Pedido do supervisor em `revisao.json`

```json
{"acao":"atestar","grupo":"equipe","agente":"lia","versao":1,
 "prova":{"conta":"ref-0123456789abcdef","modelo":"modelo-a","provedor":"codex",
          "modalidade":"assinatura","identidade":"<mesmo digest da identidade opaca>",
          "disponivel":true,"modalidade_validada":true},
 "evidencia":"<digest da evidência independente>"}
```

Consulta em `estado.json` com `{"acao":"estado","grupo":"equipe","agente":"lia"}`. Para revogar, o supervisor envia `{"acao":"revogar","grupo":"equipe","agente":"lia","versao":2}`, ajustando a versão consultada.

O digest da identidade deve ser calculado pelo controlador confiável a partir do identificador estável do provedor, com pseudonimização segregada por organização. A revisão humana atesta a titularidade. O software não comprova sozinho a autenticidade do documento. A autorização armazenada é distinta da disponibilidade atual. Antes de reservar e antes de despachar, `Contas(fila, verificar=sonda)` exige a sessão do titular e consulta a sonda confiável de metadados. Ela deve devolver exatamente os campos de `prova` e recusar eventual modalidade incompatível. A integração não aceita essa sonda pelo pedido de um agente. Sem sonda o despacho é negado, mesmo se a conta estiver aprovada. As quatro modalidades de [Rota](consumo.md) são separadas. O vínculo admite apenas uma rota.

O diagnóstico básico da CLI verifica apenas os executáveis. Em pedidos de proposta e revisão com sessão autenticada, substitua respectivamente `identidade` e `prova` por `"consultar_cliente":true` para usar o cliente oficial. O controlador `Contas.assinaturas(fila)` repete a consulta no momento da reserva e do despacho. O supervisor precisa verificar de forma independente o titular e a autorização de uso. O modo automático de conferência local requer a mesma conta ativa nas duas verificações. O digest vincula a referência, o provedor, a organização, o projeto e o identificador fornecido pelo cliente. É um pseudônimo e deve permanecer protegido.

A sondagem em 14/12 obteve do cliente oficial nove modelos no Codex, três aliases no Claude Code e onze modelos no Antigravity. Os dois primeiros entregaram identidade e modalidade sem registrar o identificador. O Antigravity não comprova titularidade do plano e não recebe autorização automática. A primeira verificação em ambiente restrito foi inconclusiva para dois clientes. Após repetir fora dele, uma tentativa teve erro de permissão ao limpar a pasta temporária do Antigravity. A repetição terminou sem erro. Não houve envio para inferência pelas assinaturas. A disponibilidade de um alias do Claude não comprova franquia. Falta conectar estas políticas ao envio das conversas, validar o uso comercial e confirmar os saldos reais.

A edição anterior do Estúdio não lê um livro com a nova tabela de vínculos. Teste em cópia integral fechada antes de atualizar. A primeira proposta ativa o esquema 2. Não restaure por cima de recibos posteriores.

## Franquias e consumo

Um controlador confiável por organização mantém o livro na raiz dos projetos. Reserve o projeto administrativo `administracao` à equipe que gerencia os limites da organização. O acesso direto aos bancos ou a capacidade de criar projetos na raiz equivalem à administração do sistema e devem ficar restritos pelo sistema operacional. O gestor envia `{"acao":"limitar","periodo":"mes","turnos":20}`. Na administração aplica o limite global obrigatório. Em qualquer outro projeto o controlador adiciona o próprio escopo. São aceitos `tokens`, `micros` e os filtros do [livro](consumo.md). O gestor ou o auditor consulta, por exemplo, `{"acao":"consumo","filtro":{"grupo":"equipe","agente":"lia","missao":"lote"}}`.

A consulta é uma fotografia transacional dos três períodos em UTC. Cada saldo usa o consumo de todo o escopo da regra, inclusive outras equipes e dispositivos. O saldo efetivo leva o menor valor entre as regras cujos filtros estão contidos na consulta. Inclua todas as dimensões para ver todas as restrições relevantes. Apenas a reserva e a revalidação no despacho decidem se uma chamada cabe nos limites. A franquia externa permanece desconhecida. O custo medido, a estimativa, o número de tentativas sem medição e os valores desconhecidos são distintos. Não disponibilize o SQLite em pasta sincronizada ou compartilhada entre máquinas.

No Windows com Python 3.12, `python -E -s -B -S -m unittest tests.test_contas tests.test_consumo` executou 13 testes em 11,720 s. Cada um dos três períodos permitiu uma única reserva na disputa entre dois grupos com identificadores de dispositivo diferentes no mesmo host. Foram conferidos os sete filtros, a virada dos períodos, a perda de autorização entre reserva e despacho e a recusa de conta, modelo, identidade ou modalidade incompatíveis. A confirmação entre dois dispositivos físicos requer uma instância central acessível a ambos.

## Modelo local

O teste verificou o executável Ollama 0.40.22 para Windows com assinatura válida e SHA-256 `617acbf666264a4cce56b068280261f3e21eda9cc8983dee124c3a2791c6d00f`. O [catálogo oficial do Qwen3 4B Instruct](https://ollama.com/library/qwen3:4b-instruct) identifica o manifesto `0edcdef34593` e a licença Apache 2.0. O invólucro local `6214d088d384` inclui o manifesto original `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`. Foram conferidos os digestos das quatro camadas originais, inclusive licença, e da configuração. A prova usa somente cópias desses arquivos e o manifesto original. O [código do Ollama](https://github.com/ollama/ollama/blob/main/LICENSE) indica MIT. Não houve redistribuição. O [controle de nuvem do Ollama](https://github.com/ollama/ollama/blob/main/envconfig/config.go) foi desativado com `OLLAMA_NO_CLOUD=1`. Os links de implementação em main são referências móveis.

```powershell
python -I -B -S WOLF-Estudio.pyz contas provar-ollama $diretorioDeModelos $executavel --sha256 617acbf666264a4cce56b068280261f3e21eda9cc8983dee124c3a2791c6d00f
```

Use caminhos absolutos conferidos. Esse comando optativo inicia um servidor temporário somente em loopback, com perfil descartável, CPU, sem download e com término do grupo de processos ao sair. A primeira tentativa no ambiente restrito expirou ao consultar a versão. A prova foi repetida com execução local autorizada. Nenhum perfil de assinaturas foi aberto.

| Caso sintético e esperado | Soma direta | Ollama | Tokens de entrada e saída | Critério de inteiro exato |
| --- | ---: | ---: | ---: | --- |
| 12 + 7 − 3 − 2 = 14 | 4.200 ns | 12.073,5 ms | 36 e 3 | Apenas soma direta |
| 9 − 4 − 5 = 0 | 8.400 ns | 1.277,3 ms | 33 e 3 | Apenas soma direta |
| 5 − 8 = −3 | 2.000 ns | 1.183,6 ms | 31 e 3 | Apenas soma direta |

O contrato exige que o texto da resposta, retirados espaços nas extremidades, seja o inteiro esperado. As respostas foram descartadas. Os dados não permitem distinguir erro aritmético de erro de formato. Foram três casos distintos, uma execução por entrada, com carregamento na primeira chamada do modelo. A mediana da soma foi 4.200 ns, a da chamada HTTP local 1.277,3 ms. O tempo de preparação do perfil e cópia dos arquivos ficou fora dessas medições. Custo de API externa nulo no ensaio local, energia e infraestrutura sem medição. Recomenda-se o cálculo direto para esta tarefa. O teste não mede qualidade geral de conversação.

O pacote Python do Hermes Agent indicou 0.7.0 pelos metadados de instalação. O perfil pessoal não foi aberto. O ensaio não validou o Hermes como executor nem o acesso a APIs comerciais, custos, licenças ou condições de outros modelos.
