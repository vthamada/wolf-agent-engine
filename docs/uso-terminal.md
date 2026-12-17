# Operar o WOLF 0.22.0 pelo terminal

Na saída de `auditoria`, o alvo `exemplo/revisao@42` vincula o início e o desfecho do comando 42 no projeto protegido. O alvo `exemplo/revisao#1@42` identifica suas etapas na primeira rodada. Uma linha `parecer_variacao` com resultado `erro` pode ser seguida de uma nova reserva para a alternativa autorizada. Confira a [trilha por comando](guia-local.md#conferir-um-comando-interrompido) antes de repetir uma ação.

Use Python 3.12 na raiz de uma cópia descartável sem credenciais. O [terminal](../wolf_local/cli.py) opera uma fila SQLite na pasta indicada. O comando mcp recebe várias consultas enquanto a entrada estiver aberta. Os demais terminam após uma operação. O estado sobrevive à saída do processo enquanto a pasta for preservada. Use somente os [exemplos sintéticos](../fixtures/estudo-001.json) ou um CSV fictício. Não há conexão a sistemas empresariais ou provedores externos.

**O terminal comum não ativa o Hermes.** Em equipes publicadas por aqui, use `local`, `processo` ou `acp`. A opção `acp` executa o agente simulado do WOLF. Para experimentar o servidor Hermes com inferência simulada, use **Abrir laboratorio.cmd** no laboratório separado, descrito no [guia do laboratório](guia-laboratorio.md). Cada sessão usa um projeto temporário e deixa os dados do kit comum intactos.

## Consultar um exemplo por MCP

Com o **ZIP portátil** extraído, abra **Consultar lote por MCP.cmd**. Compare o resultado com a seleção de `batch-01` em **Abrir lote.cmd**. Antes de processar o lote, apenas i01 a i04 têm resultado. i02 já vale zero. O atalho funciona novamente após a retomada. A ausência de i06 só fica visível depois da confirmação. O cliente solicita o pedido atual pelo comando `ver`, que registra a passagem do tempo na fila. Ele executa o canal MCP em outro processo e descarta as mensagens ao sair.

### Cliente mínimo em PowerShell

Na raiz do portátil, o bloco a seguir consulta apenas o andamento da missão do exemplo. Uma nova execução de `ver` é necessária após mudar a revisão. No checkout, substitua o programa por `wolf.py` e a pasta pela fila de exemplos sintéticos que você já criou.

```powershell
$wolf = @('-I', '-B', '-S', 'programa/WOLF.pyzw', '--pasta', 'lote/dados', '--projeto', 'alpha')
$estado = python @wolf ver batch-01 | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or !$estado.pedido) { throw 'Missão indisponível' }
$meta = @{
    'io.modelcontextprotocol/protocolVersion' = '2026-07-28'
    'io.modelcontextprotocol/clientCapabilities' = @{}
}
$consulta = @{
    jsonrpc = '2.0'
    id = 1
    method = 'tools/call'
    params = @{ _meta = $meta; name = 'wolf_mission_status'; arguments = @{} }
}
$linha = $consulta | ConvertTo-Json -Compress -Depth 6
$resposta = $linha | python @wolf mcp batch-01 --pedido $estado.pedido | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $resposta.error -or $resposta.result.isError -ne $false) {
    throw 'Confira o projeto, o pedido e o prazo'
}
$resposta.result.structuredContent
```

Para consultar um resultado, use `name = 'wolf_confirmed_item'` e `arguments = @{ item = 'i02' }`. A ferramenta retorna `quality = known` e `value = 0` no exercício. Um item sem registro final ainda está indisponível. Um item confirmado com `missing` recebeu uma resposta sem dado. Um item `failed` esgotou as tentativas. Os dois últimos têm valor nulo. Essas categorias são independentes da aprovação do relatório.

O processo aceita uma mensagem JSON-RPC UTF-8 por linha. Informe os metadados em toda requisição, inclusive em `server/discover` e `tools/list`. Feche a entrada para encerrar. A autorização vale por até cinco minutos, enquanto a missão, seu prazo, o projeto aberto e o pedido permanecerem válidos. Há limite de 128 linhas de até 16 KiB incluindo a quebra. Projetos protegidos, senhas, CSV e escrita ficam de fora. O resumo do pedido vincula uma revisão, sem substituir as permissões do sistema operacional. Mantenha a pasta privada e use apenas processos locais confiáveis. Veja a [decisão 020](decisoes/020-mcp.md).

## Recuperar por recibo e processar em lote

Execute na raiz de uma extração nova da edição portátil, com a janela fechada. O exemplo serve para `local/recibos`. As missões `arquivo` e `reserva` estão interrompidas após a validação das respostas. Antes de recuperar, `planejar-lote` deve mostrar as duas fora da seleção. O operador pode iniciar o lote depois que a supervisão tiver resolvido as leituras. O projeto de demonstração é aberto.

```powershell
& {
    $wolf = @('-I', '-B', '-S', 'programa/WOLF.pyzw', '--pasta', 'recibos/dados',
              '--organizacao', 'local', '--projeto', 'recibos')
    $alvos = @{ reserva = 'antes_cota'; arquivo = 'arquivo' }
    $pedidos = @()
    foreach ($codigo in @('reserva', 'arquivo')) {
        $c = python @wolf coleta $codigo | ConvertFrom-Json
        if ($LASTEXITCODE -ne 0 -or !$c.pedido -or !$c.recuperavel.comprovante -or
            $c.recuperavel.origem -ne $alvos[$codigo]) { throw 'Confira os recibos da demonstracao' }
        $s = python @wolf recuperar-leitura $codigo --pedido $c.pedido --comprovante $c.recuperavel.comprovante | ConvertFrom-Json
        if ($LASTEXITCODE -ne 0 -or !$s.pedido -or $s.pedido -eq $c.pedido -or
            $s.leituras -ne $c.leituras) { throw 'Confira a decisao antes de continuar' }
        $pedidos += @('--missao', $codigo, $s.pedido)
    }
    $cota = python @wolf cotas | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or $cota.pendentes -ne 0) { throw 'Confira a cota' }
    $lote = python @wolf executar-lote @pedidos --espera 15 | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or $lote.motivo -ne 'concluida' -or
        $lote.missoes.Count -ne 2) { throw 'Confira a selecao' }
    $totais = @{ arquivo = 10; reserva = 11 }
    foreach ($m in $lote.missoes) {
        if ($m.confirmados -ne 10 -or $m.leituras -ne $totais[$m.codigo] -or
            $m.estado -ne 'aprovacao') { throw 'Confira o relatorio' }
    }
    $lote.missoes | Format-Table codigo,estado,confirmados,leituras
}
```

Um pedido recebido antes da gravação do recibo fica obsoleto. Se a confirmação for interrompida, consulte novamente a missão. Não guarde comprovantes nem valores em arquivos de log. O [guia](guia-local.md#retomar-por-recibo) explica a mesma operação pela janela.

## Recuperar uma leitura

Na raiz de uma extração nova do portátil, mantenha a janela de recuperação fechada. O exemplo altera apenas a missão `zero` em `local/leituras`. Primeiro confira a última leitura registrada, o número da tentativa e o resumo do pedido. A confirmação usa o comprovante dessa mesma tentativa. Um pedido antigo ou um comprovante de outra missão impedem a recuperação.

```powershell
& {
    $wolf = @('-I', '-B', '-S', 'programa/WOLF.pyzw', '--pasta', 'recuperacao/dados',
              '--organizacao', 'local', '--projeto', 'leituras')
    $antes = python @wolf coleta zero | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or !$antes.pedido -or !$antes.recuperavel.comprovante -or
        $antes.recuperavel.item -ne 'i02' -or $antes.recuperavel.numero -ne 1 -or
        $antes.recuperavel.leitura -ne 'known' -or $antes.confirmados -ne 1 -or
        $antes.leituras -ne 2) { throw 'Confira a coleta ou use uma nova extracao' }
    $s = python @wolf recuperar-leitura zero --pedido $antes.pedido --comprovante $antes.recuperavel.comprovante | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or !$s.pedido -or $s.pedido -eq $antes.pedido -or
        $s.leituras -ne 2 -or $s.resultados.Count -ne 2 -or $s.resultados[1].item -ne 'i02' -or
        $s.resultados[1].quality -ne 'known' -or $s.resultados[1].value -ne 0) {
        throw 'Confira a recuperacao antes de continuar'
    }
    $fim = python @wolf processar zero --pedido $s.pedido | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or $fim.estado -ne 'aprovacao' -or $fim.leituras -ne 10 -or
        $fim.resultados.Count -ne 10) { throw 'Confira o relatorio' }
    $fim | Format-List estado,leituras
    $fim.resultados[1] | Format-List item,quality,value
}
```

A autorização do relatório continua pendente. Em `ausente`, espere `missing` em i06. Em `limite`, recuperar a resposta 429 de i05 mantém a tentativa consumida e o prazo original. Antes de liberar outra leitura, confira `proximo` e o estado atual. Sem comprovante, consulte o [guia de recuperação](recuperacao.md) e a situação da cota.

## Redirecionar antes da reserva

Na raiz do **ZIP portátil recém-extraído**, abra o PowerShell com a janela de Provedores fechada. Guarde o ZIP original. A primeira troca confirmada atualiza o índice SQLite do projeto inteiro e exige WOLF 0.18 ou posterior. Em outro projeto, faça uma [cópia](recuperacao.md) antes de trocar.

O exercício usa a equipe `dupla` e os três relatórios sintéticos aprovados de `local/rotas`. Integridade já emitiu um parecer local e deixou uma consulta à base histórica para Variação. O bloco a seguir altera apenas a rodada 1 desse exemplo.

1. Confira o primeiro recibo e a alternativa publicada para Variação, de `acp` simulado para `local`.
2. Registre a troca com o pedido atual. O WOLF emite outro pedido e preserva o recibo e o saldo.
3. Processe o restante com o novo pedido. Confira o primeiro recibo novamente e examine as duas tentativas.

```powershell
& {
    $wolf = @('-I', '-B', '-S', 'programa/WOLF.pyzw', '--pasta', 'provedores/dados',
              '--organizacao', 'local', '--projeto', 'rotas')
    $antes = python @wolf analise exemplo revisao --rodada 1 | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or !$antes.pedido -or $antes.estado -ne 'pronta' -or
        $antes.equipe -ne 'dupla' -or $antes.teto -ne 2 -or $antes.saldo -ne 1 -or
        $antes.tentativas.Count -ne 1 -or $antes.tentativas[0].etapa -ne 'integridade' -or
        $antes.tentativas[0].estado -ne 'confirmada' -or !$antes.tentativas[0].recibo -or
        $antes.alternativa_disponivel.etapa -ne 'variacao' -or
        $antes.alternativa_disponivel.de -ne 'acp' -or $antes.alternativa_disponivel.para -ne 'local') {
        throw 'Confira a rodada ou extraia o portátil em uma pasta nova.'
    }
    $recibo = $antes.tentativas[0].recibo
    $troca = python @wolf analise exemplo revisao redirecionar --rodada 1 --etapa variacao --pedido $antes.pedido | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or !$troca.pedido -or $troca.pedido -eq $antes.pedido -or
        $troca.proximo_provedor -ne 'local' -or $troca.perfis.variacao.provedor -ne 'acp' -or
        $troca.saldo -ne 1 -or $troca.tentativas[0].recibo -ne $recibo) {
        throw 'Confira a troca antes de processar.'
    }
    $fim = python @wolf analise exemplo revisao processar --pedido $troca.pedido | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or $fim.estado -ne 'revisao' -or $fim.saldo -ne 0 -or
        $fim.tentativas.Count -ne 2 -or $fim.tentativas[0].recibo -ne $recibo -or
        $fim.tentativas[1].etapa -ne 'variacao' -or $fim.tentativas[1].provedor -ne 'local' -or
        $fim.tentativas[1].estado -ne 'confirmada' -or $fim.leituras -ne 0) {
        throw 'Confira as tentativas e o estado da revisão.'
    }
    $prova = python @wolf conferir-tentativa exemplo revisao --rodada 1 --codigo $recibo | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or $prova.tipo -ne 'recibo' -or $prova.numero -ne 1 -or
        $prova.etapa -ne 'integridade' -or $prova.desfecho -ne 'confirmada') {
        throw 'O primeiro recibo não foi confirmado.'
    }
    $fim.redirecionamentos | Format-Table etapa, de, para
    $fim.tentativas | Format-Table numero, etapa, provedor, estado
    $fim | Select-Object estado, pareceres, teto, saldo, leituras
}
```

O resultado esperado é `revisao`, com dois pareceres locais confirmados e zero novas leituras. A aprovação continua pendente. O saldo conta as tentativas restantes da rodada. Cada reserva consome uma tentativa, mesmo que o processo caia antes do recibo. A troca preserva a configuração publicada e só vale para a etapa indicada, antes de sua primeira reserva. Se o processo parar, consulte `analise exemplo revisao --rodada 1` no mesmo projeto antes de agir. O [ensaio de interrupção](pesquisa/cortes-rotas.md) mostra os estados antes e depois do commit.

Este exercício usa um projeto aberto. Em um projeto protegido, o supervisor decide a troca e o operador processa a rodada. Informe `--usuario NOME` antes do subcomando com a conta correspondente. O pedido identifica a revisão e fica obsoleto após a decisão. A autorização depende da conta e do papel.

## Contas locais opcionais

Por padrão, o projeto é aberto. Em uma pasta descartável, execute os comandos abaixo separadamente para experimentar [contas por projeto](pesquisa/acesso.md). **Ativar a proteção é irreversível pela aplicação.** Em projetos protegidos, as [cópias](recuperacao.md) exigem Windows com CNG. Preserve a versão anterior antes de ativar. Use nomes de teste e senhas descartáveis de pelo menos 15 caracteres e até 256 bytes em UTF-8.

```powershell
$raiz = Join-Path ([IO.Path]::GetTempPath()) ("wolf-perfis-" + [guid]::NewGuid().ToString("N"))
python -I -B -S wolf.py --pasta $raiz proteger gestor
python -I -B -S wolf.py --pasta $raiz --usuario gestor operador criar coleta --papel operador
python -I -B -S wolf.py --pasta $raiz --usuario gestor operador criar decisao --papel supervisor
python -I -B -S wolf.py --pasta $raiz --usuario gestor operador criar leitura --papel auditor
python -I -B -S wolf.py --pasta $raiz --usuario gestor operadores
$m = python -I -B -S wolf.py --pasta $raiz --usuario coleta nova lote --fonte nenhuma | ConvertFrom-Json
$m = python -I -B -S wolf.py --pasta $raiz --usuario decisao agir lote autorizar --pedido $m.pedido | ConvertFrom-Json
$m = python -I -B -S wolf.py --pasta $raiz --usuario coleta processar lote --pedido $m.pedido | ConvertFrom-Json
$m.resultados
python -I -B -S wolf.py --pasta $raiz --usuario decisao agir lote aprovar --pedido $m.pedido
python -I -B -S wolf.py --pasta $raiz --usuario leitura auditoria
```

Confira a entrada antes de autorizar e os resultados antes de aprovar. O terminal pede a senha a cada invocação e recusa a leitura quando não consegue ocultá-la. Nunca passe senhas como argumento. Use `operador senha NOME` para trocar sua senha. O gestor também pode redefinir a de outra conta, executar `operador suspender NOME` ou `operador reativar NOME`. A consulta `auditoria` mostra os últimos 100 registros de acesso e operação. Os demais exemplos seguem no modo aberto.

## Primeira missão em PowerShell

Crie uma pasta de ensaio e um exemplo sem falha. Guarde a mesma pasta nas chamadas seguintes. Acione cada bloco separadamente para poder conferir as informações antes de autorizar ou aprovar.

```powershell
$p = Join-Path ([IO.Path]::GetTempPath()) ("wolf-" + [guid]::NewGuid().ToString("N"))
$m = python -I -B -S wolf.py --pasta $p nova lote --fonte nenhuma | ConvertFrom-Json
$m | Select-Object codigo, escopo, estado, acoes, pedido
```

O estado inicial é `autorizacao`. Ao autorizar a consulta, o lote passa a `pronta`. A identificação da revisão é o campo `pedido` exibido, com 64 caracteres. O número `revisao` serve para acompanhamento.

```powershell
$m = python -I -B -S wolf.py --pasta $p agir lote autorizar --pedido $m.pedido | ConvertFrom-Json
$m | Select-Object estado, revisao, acoes
```

Processe as etapas liberadas e examine o relatório. Neste exemplo, espere dez leituras, dois zeros e uma ausência. A execução para em `aprovacao`.

```powershell
$m = python -I -B -S wolf.py --pasta $p processar lote --pedido $m.pedido | ConvertFrom-Json
$m | Select-Object estado, coleta, leituras, validade, acoes
$m.resultados | Format-Table
```

Se o relatório estiver correto, aprove a revisão examinada. A aprovação vence em até cinco minutos, limitada pelo prazo da missão. Se vencer, use `agir lote renovar` com o pedido atual e confira a nova revisão. Se ocorrer uma recusa, consulte `ver lote` antes de decidir novamente.

```powershell
$m = python -I -B -S wolf.py --pasta $p agir lote aprovar --pedido $m.pedido | ConvertFrom-Json
$m.propostas | Format-Table
```

Para salvar a confirmação e a triagem em um novo arquivo CSV, use uma missão concluída. A exportação recusa arquivos existentes.

```powershell
$saida = Join-Path $p "resumo.csv"
python -I -B -S wolf.py --pasta $p exportar lote $saida
```

## Conferir tentativas de coleta

Use a mesma pasta e o código da missão. Em projetos protegidos, inclua `--usuario` antes do subcomando. A consulta é permitida aos papéis com acesso de leitura.

```powershell
$c = python -I -B -S wolf.py --pasta $p coleta lote | ConvertFrom-Json
$c | Select-Object codigo,total,reservas,leituras,confirmados,incertas,pendentes,proximo
$c.tentativas | Format-Table item,numero,inicio,reserva,leitura,resultado,proximo,cota,situacao
```

Uma reserva da cota pode anteceder o registro da tentativa no executor. Nesse caso, `reserva` é falso. Uma leitura nula indica falta de observação pelo conector. O filtro de ausência de valor é `resultado = missing`. Apenas a tentativa final recebe a qualidade do resultado. Uma falha por esgotamento pode ocorrer mesmo sem leituras observadas.

Se o processo parar após confirmar o HTTP 429 no SQLite e antes de atualizar a missão, o resumo de `coleta` recupera o prazo da tentativa ainda repetível. Em `ver`, aguarde a ação `avancar`. O último 429 pode impor uma espera à fonte mesmo quando o item já esgotou o limite. Confira `cotas` para consultar esse bloqueio.

Se houver uma cota pendente, primeiro consulte o campo `recuperavel` de `coleta`. Com recibo, use `recuperar-leitura`. Sem recibo, a supervisão pode verificar a ação disponível com `ver` e executar `agir lote reconciliar_cota --pedido` com o pedido vigente. Uma interrupção depois de registrada a decisão preserva o prazo original. Veja a [prova de recuperação](pesquisa/cortes-cota.md).

## Fila, retomada e escopo

Informe `--pasta`, `--organizacao` e `--projeto` antes do subcomando. A pasta é obrigatória no terminal. Os dois identificadores assumem `local` e `alpha` por padrão. Para recuperar uma missão em outro processo, reutilize os três parâmetros. Identificadores de organização, projeto e missão começam com letra minúscula sem acento ou algarismo, aceitam hífen e têm até 32 caracteres.

| Comando após as opções globais | Função |
| --- | --- |
| `listar` | Exibe a fila do projeto por prioridade, criação e código. |
| `nova tarefa --prioridade 1 --depende lote` | Cria uma missão cujo início exige a conclusão de `lote`. A prioridade vai de 1 a 3. O padrão é 2. |
| `ver tarefa` | Mostra o pedido vigente, possíveis ações, responsável, restrições, evidências e histórico. |
| `agir tarefa ACAO --pedido PEDIDO` | Executa uma das ações de `acoes` na revisão indicada. |
| `processar tarefa --pedido PEDIDO` | Avança as etapas já autorizadas até uma espera ou intervenção. |
| `planejar-lote` | Lista códigos, pedidos e disponibilidade para formar uma seleção. |
| `executar-lote --missao tarefa PEDIDO --espera 15` | Processa em primeiro plano. Repita `--missao` para incluir outras missões da mesma fila. |
| `rodada` | Avança uma etapa de cada missão elegível. Não autoriza consultas nem aprova relatórios. |
| `cotas` | Exibe consumo, saldo, reservas pendentes e bloqueios da fonte de exemplos do projeto. |
| `comparar anterior atual` | Compara dois relatórios aprovados da mesma modalidade sem consultar a fonte. |
| `revisoes` | Lista pares e rodadas do projeto, com as pendentes primeiro e o pedido de cada revisão. |
| `cobertura anterior atual 3` | Lista as mudanças e os achados até a rodada 3. Veja o [roteiro da cobertura](#conferir-a-cobertura-das-mudanças). |
| `comparar-rodadas anterior atual 1 3` | Compara os achados da referência 1 com a candidata 3. |
| `analise anterior atual` | Mostra a última rodada do par ou `null` se ela ainda não existir. Use `--rodada 1` para uma consulta histórica. |
| `copiar destino` | Guarda o projeto atual em um diretório novo de uma pasta local existente. |
| `restaurar origem` | Recupera uma cópia em uma nova raiz, indicada em `--pasta`, com a mesma organização e projeto. |
| `nova --ajuda` | Mostra as opções de criação. Cada subcomando aceita `--ajuda`. |

Em `nova`, a fonte padrão `transitoria` interrompe a primeira consulta a i05 do exemplo alpha. A opção `--fonte permanente` mantém a falha nas três tentativas. Em `espera`, consulte `proximo` e `relogio` em segundos Unix. Retome só quando `avancar` estiver disponível. Ações como `pausar`, `retomar`, `transferir`, `reconciliar`, `reconciliar_cota`, `cancelar` e `expirar` dependem do estado. Consulte o [controle de cotas](pesquisa/cotas.md) antes de reconciliar um resultado incerto.

O prazo padrão da missão é sete dias. Ajuste-o com `--duracao` em segundos. Os perfis de triagem `qualidade` e `disponibilidade` só ordenam [propostas de revisão](pesquisa/prova-010.md). O controlador recusa outra entrada sob o mesmo código.

### Avançar as missões escolhidas

Os comandos abaixo usam o ZIP avulso. No [pacote portátil](historico.md#abrir-no-windows), execute na raiz e substitua `WOLF.pyzw --pasta dados` por `programa/WOLF.pyzw --pasta lote/dados`.

Na pasta extraída da [demonstração de lote](pesquisa/demonstracao-lote.md), feche a janela e consulte a fila. Em projeto protegido, informe `--usuario` com a conta do operador antes de cada subcomando.

```powershell
$plano = python -I -B -S WOLF.pyzw --pasta dados planejar-lote | ConvertFrom-Json
$plano | Format-Table codigo, estado, elegivel, confirmados, total, proximo
```

Confira a disponibilidade e escolha somente as duas missões do exercício.

```powershell
$a = $plano | Where-Object { $_.codigo -eq 'batch-01' -and $_.elegivel }
$b = $plano | Where-Object { $_.codigo -eq 'catalogo' -and $_.elegivel }
if ($a -and $b) {
    $r = python -I -B -S WOLF.pyzw --pasta dados executar-lote --missao batch-01 $a.pedido --missao catalogo $b.pedido --espera 15 | ConvertFrom-Json
    $r.motivo
    $r.missoes | Format-Table codigo, estado, confirmados, leituras, passos
}
```

A seleção aceita de uma a cem missões diferentes. O limite de espera é de 0 a 300 segundos, com padrão zero. O limite vale para o tempo ocioso da execução inteira. O tempo das etapas e eventuais atrasos do sistema podem aumentar a duração total. `concluida` indica que o processamento chegou à aprovação pendente. Examine os resultados antes da decisão. Uma falha de leitura também pode estar confirmada.

Em `limite`, aguarde o próximo horário ou faça nova seleção com espera. Em `alterada`, `interrompida` ou `bloqueada`, consulte a fila e resolva as pendências antes de selecionar de novo. Um pedido obsoleto na entrada recusa o conjunto inteiro. Durante o trabalho, ações já confirmadas permanecem gravadas. Após fechar o terminal, confira o histórico de coleta e refaça a seleção. As missões adicionadas depois do início ficam de fora.

## Importar um catálogo fictício

```powershell
python -I -B -S wolf.py --pasta $p importar catalogo fixtures/catalogo-exemplo.csv --perfil disponibilidade
```

O [CSV de exemplo](../fixtures/catalogo-exemplo.csv) ilustra o formato UTF-8 com duas colunas. Aceitam-se cabeçalhos `item,valor` e `item;valor`. Com ponto e vírgula, a parte decimal aceita vírgula. Um valor vazio é ausente e zero permanece conhecido. O limite é de 1 MB e 5.000 itens únicos. O identificador começa por letra ASCII ou dígito e permite ponto, sublinhado e hífen, até 64 caracteres. A importação usa o caminho determinístico e mantém a entrada na pasta de estado. A equipe simulada fica indisponível para esses lotes.

Para comparar, importe também o [segundo catálogo](../fixtures/catalogo-revisao.csv) como `revisao`. Autorize, processe, confira e aprove cada lote como no primeiro exemplo, usando os respectivos códigos e pedidos. O comparador encontra sete mudanças e quatro itens iguais. A [cópia do projeto](recuperacao.md) pode ser validada repetindo a consulta na nova pasta.

```powershell
python -I -B -S wolf.py --pasta $p comparar catalogo revisao
$copia = "$p-copia"
$destino = "$p-restaurado"
python -I -B -S wolf.py --pasta $p copiar $copia
python -I -B -S wolf.py --pasta $destino restaurar $copia
python -I -B -S wolf.py --pasta $destino comparar catalogo revisao
```

## Revisão local de dois relatórios

Com os lotes `catalogo` e `revisao` já aprovados na mesma pasta, crie uma rodada. As regras são escolhidas por especialista. A execução pode ocorrer no aplicativo (`local`) ou em outro processo temporário (`processo`). A [mesa de revisão](pesquisa/mesa.md) e o terminal usam os mesmos controles.

```powershell
$r = python -I -B -S wolf.py --pasta $p analise catalogo revisao criar --integridade local cobertura --variacao processo robusto | ConvertFrom-Json
$r = python -I -B -S wolf.py --pasta $p analise catalogo revisao passo --pedido $r.pedido | ConvertFrom-Json
python -I -B -S wolf.py --pasta $p revisoes
$r = python -I -B -S wolf.py --pasta $p analise catalogo revisao processar --pedido $r.pedido | ConvertFrom-Json
$r.achados | Format-Table
```

Confira também `$r.outras_mudancas`. Para incluir manualmente, por exemplo, o item que recuperou um valor, use o bloco opcional abaixo. Para desfazer, use `retirar` com o pedido atualizado da rodada. Os pareceres automáticos permanecem registrados.

```powershell
$r = python -I -B -S wolf.py --pasta $p analise catalogo revisao incluir --item SKU-006 --pedido $r.pedido | ConvertFrom-Json
$r.achados | Format-Table
```

Depois da conferência, aprove a revisão se estiver correta. O pedido muda a cada etapa. Se o prazo de cinco minutos expirar, use `renovar` no lugar de `aprovar` e confira a resposta antes de aprovar. Para encerrar sem aprovação use `cancelar`.

```powershell
$r = python -I -B -S wolf.py --pasta $p analise catalogo revisao aprovar --pedido $r.pedido | ConvertFrom-Json
python -I -B -S wolf.py --pasta $p analise catalogo revisao exportar --rodada $r.rodada --pedido $r.pedido --destino (Join-Path $p "parecer.csv")
```

Uma nova rodada preserva as anteriores. Com a combinação abaixo, a integridade destaca também SKU-011, novo no catálogo. Para retomar uma rodada interrompida, consulte `analise catalogo revisao` e use o pedido vigente com `processar`. Apenas rodadas encerradas admitem `reiniciar`.

```powershell
python -I -B -S wolf.py --pasta $p analise catalogo revisao reiniciar --pedido $r.pedido --integridade processo cadastro --variacao local limiar
python -I -B -S wolf.py --pasta $p analise catalogo revisao --rodada 1
```

## Comparar rodadas gravadas

Na edição portátil 0.16, feche a janela do exercício **Abrir rodadas** e use o PowerShell na raiz extraída. A terceira rodada já tem dois pareceres confirmados. O primeiro bloco confere o estado e termina a consolidação pendente.

```powershell
$wol = @('-I', '-B', '-S', 'programa/WOLF.pyzw', '--pasta', 'rodadas/dados', '--projeto', 'teste')
$c = python @wol analise anterior atual --rodada 3 | ConvertFrom-Json
if ($c.estado -eq 'pronta' -and $c.pareceres -eq 2) {
    $c = python @wol analise anterior atual processar --pedido $c.pedido | ConvertFrom-Json
}
```

No segundo bloco, confira o par de relatórios, a referência aprovada 1 e a candidata 3. Os identificadores opcionais recusam alterações entre a consulta e a comparação.

```powershell
$a = python @wol analise anterior atual --rodada 1 | ConvertFrom-Json
$r = python @wol comparar-rodadas anterior atual 1 3 --pedido-referencia $a.pedido --pedido-candidata $c.pedido | ConvertFrom-Json
$r.resumo
$r.linhas | Where-Object alta_ausente | Format-Table item, qualidade_antes, qualidade_depois, depois, incluivel
$r.referencia.provedores
$r.candidata.provedores
```

A referência precisa estar aprovada e vir antes da candidata. A candidata pode estar em revisão ou aprovada. Em `sem_achado` entram todos os itens sem alerta nas duas rodadas, inclusive os estáveis. `mesma_base` indica igualdade dos códigos de base histórica, inclusive quando nenhuma rodada usa base. Se os códigos diferirem, o histórico disponível pode ter mudado.

O exercício simula a entrada programada de i04. Se a decisão for recuperar somente i03, o comando de inclusão é `python @wol analise anterior atual incluir --item i03 --pedido $r.candidata.pedido`. A inclusão é manual e não classifica nem aprova o achado. Consulte a candidata de novo para obter o pedido atual. Se o prazo venceu, confira a rodada e use `renovar` com o pedido vigente. No projeto protegido, informe `--usuario` antes do subcomando. Somente a supervisão pode decidir.

## Conferir a cobertura das mudanças

No PowerShell, use a raiz de uma cópia nova da edição portátil 0.16. Feche as janelas do exercício antes de iniciar. Este roteiro usa apenas dados sintéticos. A primeira etapa consolida a rodada 3 se ela ainda estiver pronta. Ela já tem os dois pareceres.

```powershell
$wol = @('-I', '-B', '-S', 'programa/WOLF.pyzw', '--pasta', 'rodadas/dados', '--projeto', 'teste')
$c = python @wol analise anterior atual --rodada 3 | ConvertFrom-Json
if ($c.estado -eq 'pronta' -and $c.pareceres -eq 2) {
    $c = python @wol analise anterior atual processar --pedido $c.pedido | ConvertFrom-Json
}
$cob = python @wol cobertura anterior atual 3 --pedido $c.pedido | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Confira a rodada antes de seguir.' }
$cob.resumo
$cob.linhas | Where-Object situacao -eq 'sem_alerta' | Format-Table item, motivo, antes, depois, variacao, incluivel
```

Em vinte itens há doze mudanças, das quais três sem nenhum alerta até esta rodada. Cada linha traz um `historico` dos achados da rodada escolhida e das aprovadas anteriores do mesmo par. As rodadas canceladas ou posteriores não contam. As quatro situações são exclusivas.

| Situação | O que ocorreu |
| --- | --- |
| `sem_alerta` | Nunca foi incluída nas rodadas consideradas. |
| `anterior` | Só aparece nos achados de rodadas anteriores. |
| `manual` | Foi incluída manualmente na rodada escolhida. |
| `automatica` | Foi sinalizada por um agente na rodada escolhida. |

Em `variacao`, um valor nulo indica que a subtração não está disponível. Confira as qualidades de origem e destino. O painel e o terminal exibem somente mudanças. A lista de achados pode incluir uma ausência repetida que não constitui mudança.

Neste exercício, a queda de i08 e a recuperação de i09 precisam de conferência. O aumento de i12 estava previsto. Confira as três linhas antes de aplicar a seleção abaixo. O pedido vincula a confirmação à rodada observada. Em projetos protegidos, use uma conta de supervisão com `--usuario` antes do subcomando.

```powershell
$selecionados = @($cob.linhas | Where-Object { $_.item -in @('i08','i09') -and $_.incluivel })
if ($selecionados.Count -ne 2) { throw 'Confira as inclusoes, a validade e o pedido da rodada.' }
$nova = python @wol analise anterior atual incluir-lote --item i08 --item i09 --pedido $cob.pedido | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Reabra a rodada antes de repetir a selecao.' }
$depois = python @wol cobertura anterior atual 3 --pedido $nova.pedido | ConvertFrom-Json
$depois.resumo
$depois.linhas | Where-Object situacao -eq 'sem_alerta' | Select-Object item
```

O comando aceita de um a cem identificadores distintos com `--item` repetido. Uma linha indisponível, um pedido obsoleto ou uma autorização vencida impedem a inclusão de toda a seleção. Se houver uma interrupção, consulte a cobertura de novo sem o pedido antigo. O resultado esperado no exercício é uma rodada ainda em revisão com duas inclusões manuais, uma mudança sem alerta e saldo de uma tentativa. Para desfazer uma inclusão, desmarque primeiro a prioridade que já tiver sido atribuída e use `retirar` com um item e o pedido vigente.

## Publicar uma equipe de revisão

O [catálogo do projeto](pesquisa/times.md) é opcional. **Depois da primeira publicação, as novas rodadas exigem uma equipe vigente e o índice exige WOLF 0.5 ou posterior.** Faça uma cópia antes de testar em uma fila existente. Em projeto protegido, acrescente `--usuario NOME` antes do comando. O gestor publica, o operador cria e processa, o supervisor resolve uma tentativa incerta e aprova ou cancela. Em projeto aberto, os mesmos comandos funcionam sem essas contas.

**Antes de atualizar da 0.12.0 ou anterior, guarde uma cópia, feche a versão antiga e restaure em pasta vazia.** Ler o histórico ou conferir um recibo preserva o formato. Em `passo` ou `processar`, a primeira reserva de equipe pela 0.13.0 exige essa versão ou posterior, com qualquer provedor. Sem treino, o índice passa a 25 em projeto aberto ou 26 em protegido. Com treino, passa a 27 ou 28, respectivamente. Só publicar uma equipe com Hermes no laboratório exige ao menos a 0.10.0 (15 ou 16). A primeira marca humana em uma rodada antiga já consolidada, sem nova reserva, continua exigindo no mínimo a 0.9. Consulte os [formatos do índice e as orientações de retomada](recuperacao.md#atualizar-da-0120-para-a-0130).

O exemplo usa a pasta restaurada `$destino` criada antes da primeira revisão, com os relatórios `catalogo` e `revisao` já aprovados. Os quatro campos de cada especialista são o modo de execução, a regra, a alternativa e o prazo em segundos. Use `nenhuma` para dispensar a alternativa. O prazo permitido é de 1 a 60 segundos. A versão zero indica uma equipe nova. Para editar, consulte `equipes` e informe a versão exibida como base.

```powershell
$t = python -I -B -S wolf.py --pasta $destino publicar-equipe dupla --versao 0 --teto 3 --integridade acp cobertura local 15 --variacao processo robusto local 15 --triagem-integridade bayes:padrao --triagem-variacao vizinhos:k3 | ConvertFrom-Json
python -I -B -S wolf.py --pasta $destino equipes
$r = python -I -B -S wolf.py --pasta $destino analise catalogo revisao criar --equipe dupla --versao $t.versao | ConvertFrom-Json
$r = python -I -B -S wolf.py --pasta $destino analise catalogo revisao processar --pedido $r.pedido | ConvertFrom-Json
$r.tentativas | Format-Table
python -I -B -S wolf.py --pasta $destino triagem catalogo revisao --rodada $r.rodada
python -I -B -S wolf.py --pasta $destino conferir-tentativa catalogo revisao --rodada $r.rodada --codigo ($r.tentativas[0].recibo)
$r.achados | Format-Table
python -I -B -S wolf.py --pasta $destino consumo
```

A [triagem dos achados](pesquisa/painel-triagem.md) aceita `regra:impacto`, `bayes:padrao`, `bayes:cauteloso`, `vizinhos:k3` ou `vizinhos:k5` independentemente para cada especialista. Omitir a opção na publicação desliga a classificação daquela etapa na nova versão. `triagem` mostra primeiro as prioridades altas da rodada sem recalcular o parecer nem alterar o pedido. Revise também os achados normais e os sem classificação. O perfil da missão de coleta continua separado dessa escolha.

Use `criar` para a primeira revisão. Após o encerramento, use `reiniciar --pedido PEDIDO --equipe dupla --versao VERSAO`. Se já houver uma rodada em andamento, consulte o par sem ação e use o `pedido` mais recente. A equipe e o orçamento dessa rodada ficam fixos. Para aguardar entre as tentativas, use `passo` em lugar de `processar`.

### Congelar um treino local

Guarde uma cópia antes de criar o primeiro treino. A operação exige WOLF 0.12 ou posterior. A revisão escolhida deve estar aprovada com todas as prioridades registradas. O exemplo usa a rodada 1 do par `exemplo` e `revisao`. Ajuste os códigos se necessário. Em projeto protegido, informe o gestor com `--usuario` antes de `treinar` e `publicar-equipe`.

```powershell
$r = python -I -B -S wolf.py --pasta $destino analise exemplo revisao --rodada 1 | ConvertFrom-Json
$t = python -I -B -S wolf.py --pasta $destino treinar exemplo revisao --rodada 1 --pedido $r.pedido | ConvertFrom-Json
python -I -B -S wolf.py --pasta $destino treinos
```

Verifique se Variação tem pelo menos uma prioridade alta e uma normal em `$t.etapas.variacao`. Nesse caso, publique uma equipe que use Bayes com exemplos do projeto apenas em Variação. A regra de impacto em Integridade continua independente de treino.

```powershell
python -I -B -S wolf.py --pasta $destino publicar-equipe treinada --versao 0 --teto 3 --integridade local cobertura nenhuma 15 --variacao local limiar nenhuma 15 --triagem-integridade regra:impacto --triagem-variacao bayes:padrao --treino-variacao $t.treino
```

A opção correspondente de Integridade é `--treino-integridade`. Omitir o número usa os exemplos padrão do método escolhido. Selecione [outros relatórios](pesquisa/painel-treino.md) para a previsão. A conferência de uma tentativa identifica o número e o resumo do treino. O arquivo CSV de uma rodada treinada inclui ambos.

### Consultar um turno em outra janela

Enquanto o especialista de uma equipe publicada trabalha, abra outro PowerShell na raiz da mesma versão do WOLF. Defina `$destino` com o caminho absoluto da mesma pasta local. Mantenha a organização e o projeto da primeira janela. Em projeto protegido, use `--usuario NOME` antes do comando.

```powershell
python -I -B -S wolf.py --pasta $destino revisoes
python -I -B -S wolf.py --pasta $destino analise catalogo revisao
```

- Em `executando`, a tentativa aparece como `reservada` até haver um resultado. Outra janela pode trabalhar em outro par de relatórios no mesmo projeto. O par em execução recusa alterações, inclusive `resolver` e `cancelar`. O projeto recusa cópias enquanto houver qualquer turno ativo. Se a operação indicar ocupação (código 4), consulte a rodada de novo.
- Em `incerta`, o turno liberou o par sem recibo. Confira o estado da rodada após uma queda, se a sessão expirar ou for revogada antes da entrega, ou se o WOLF não recuperar a trava do projeto em 10 segundos para gravar o resultado. O supervisor pode usar `analise catalogo revisao resolver --pedido PEDIDO` ou cancelar a revisão. Resolver conserva o gasto e não chama outro agente. O operador consulta novamente o par e só retoma se o estado for `pronta`.
- O estado `bloqueada` expõe `impedimento`. O supervisor pode cancelar. A próxima rodada exige outro pedido e pode usar outra equipe. Uma resposta inválida impede troca automática.
- `consumo` agrupa as reservas por equipe, versão, especialista, provedor, regra, executor, revisão, modelo de IA e método de triagem. `desfechos` conta cada tipo de resultado. `triagens` separa os estados da classificação. `sem_recibo` inclui as reservas pendentes, encerradas como incertas ou canceladas sem resultado. `duracao_ms` é a soma das `medidas` disponíveis. Com zero medições, o valor é `null`. Os números não são preços ou tokens de IA.

A conferência verifica o código completo de 64 caracteres em uma rodada explícita do projeto autorizado. Use `reserva` no lugar de `recibo` se o parecer ainda não voltou. `tem_recibo` indica se o WOLF registrou um resultado, inclusive falha. Confira `desfecho` antes de considerar o parecer confirmado. A conferência não reenvia a solicitação. Tentativas antigas sem esses campos continuam disponíveis em `analise`.

Se uma cópia incluir tentativas de `hermes-acp`, o histórico e os recibos podem ser consultados sem canal. O campo `modelo_ia` identifica `custom:synthetic` e `triagem` registra o método local quando configurado. Se `proximo_provedor` for `hermes`, o terminal recusa a execução antes de debitar outra tentativa. Ler ou restaurar o projeto não concede acesso ao laboratório.

`turno_cancelado`, `interrompida`, `omitida` e `rejeitada` bloqueiam a rodada. `tempo` permite usar a alternativa configurada se ainda houver saldo para as outras etapas. O [guia da central](guia-local.md#quando-uma-tentativa-falha) detalha a intervenção do supervisor.

## Solicitar uma conferência histórica

Para experimentar a [consulta entre especialistas](pesquisa/dialogo.md), use a pasta `$destino` do exemplo anterior. Confira a revisão pendente e, se estiver correta, aprove-a. Importe o [catálogo histórico](../fixtures/catalogo-base.csv) como `base`, autorize e processe. Verifique o relatório antes de aprová-lo. O exemplo pressupõe um projeto aberto e equipe `dupla` publicada na versão 1.

```powershell
$r = python -I -B -S wolf.py --pasta $destino analise catalogo revisao aprovar --pedido $r.pedido | ConvertFrom-Json
$b = python -I -B -S wolf.py --pasta $destino importar base fixtures/catalogo-base.csv | ConvertFrom-Json
$b = python -I -B -S wolf.py --pasta $destino agir base autorizar --pedido $b.pedido | ConvertFrom-Json
$b = python -I -B -S wolf.py --pasta $destino processar base --pedido $b.pedido | ConvertFrom-Json
$b.resultados | Format-Table
```

O comando `bases` lista possíveis referências aprovadas, do mesmo projeto e modalidade. A ordem de importação pode diferir da ordem observada na origem. Confira as unidades e a ordem **base → catalogo → revisao**. Faça uma cópia antes da próxima etapa. O uso de `--base` exige ao menos a versão 0.6 e conserva qualquer exigência de versão mais recente.

```powershell
python -I -B -S wolf.py --pasta $destino agir base aprovar --pedido $b.pedido
python -I -B -S wolf.py --pasta $destino bases catalogo revisao
$r = python -I -B -S wolf.py --pasta $destino analise catalogo revisao reiniciar --pedido $r.pedido --equipe dupla --versao 1 --base base | ConvertFrom-Json
$r = python -I -B -S wolf.py --pasta $destino analise catalogo revisao passo --pedido $r.pedido | ConvertFrom-Json
$r.consultas | Format-Table
$r = python -I -B -S wolf.py --pasta $destino analise catalogo revisao processar --pedido $r.pedido | ConvertFrom-Json
$r.consultas | Format-Table
$r.achados | Format-Table
```

Use `--base` só em `criar` ou `reiniciar` com equipe e versão. O pedido do SKU-006 passa de `pendente` a `respondida`, com motivo `queda`. Na exportação aprovada, as colunas adicionais `base` e `valor_base` registram a referência dos alertas históricos. O valor anterior continua vazio e a qualidade continua `missing`. Omitir a base em uma nova rodada restabelece a comparação de apenas dois relatórios.

## Conferir cada achado e avaliar a triagem

O exemplo continua a revisão com base acima. O supervisor atribui prioridades fictícias aos cinco achados. Use o pedido atualizado de cada resposta. Em projeto protegido, indique a conta apropriada com `--usuario` antes do comando.

```powershell
$r = python -I -B -S wolf.py --pasta $destino analise catalogo revisao marcar-alta --item SKU-003 --item SKU-005 --item SKU-009 --pedido $r.pedido | ConvertFrom-Json
$r.conferencia
$r = python -I -B -S wolf.py --pasta $destino analise catalogo revisao marcar-normal --item SKU-006 --item SKU-007 --pedido $r.pedido | ConvertFrom-Json
$r.achados | Format-Table item, prioridade, prioridade_humana, conferido_em
```

A primeira marcação ativa a conferência obrigatória de todos os achados desta rodada. Para corrigir, use a outra prioridade ou `desmarcar --item SKU-006` com o pedido atual. Uma alteração em lote exige IDs distintos, já presentes nos achados e com mudança efetiva de prioridade. Se um deles for inválido, nada do lote é aplicado. Uma nova inclusão manual também precisa de decisão. Se o prazo vencer, use `renovar` e confira o novo pedido.

Após verificar as marcações, aprove a rodada. A avaliação aceita o número de uma rodada conferida e aprovada, inclusive após iniciar uma nova revisão. O limite escolhe quantos achados entram na contagem do topo. O padrão no terminal é dez.

```powershell
$r = python -I -B -S wolf.py --pasta $destino analise catalogo revisao aprovar --pedido $r.pedido | ConvertFrom-Json
$medidas = python -I -B -S wolf.py --pasta $destino avaliar-triagem catalogo revisao --rodada $r.rodada --limite 3 | ConvertFrom-Json
$medidas.original
$medidas.registrada
$medidas.combinacoes | Format-Table integridade, variacao, altas_no_topo, acertos_altas, falsos_positivos, falsos_negativos, altas_sem_classe, falhas
```

No exemplo, o SKU-006 recebe prioridade humana normal mesmo com sugestão alta. A [avaliação](pesquisa/avaliacao-supervisao.md) separa erros de classificação, itens sem sugestão e falhas dos métodos. A exportação aprovada conserva a sugestão e acrescenta `prioridade_humana`. Os dados de autoria permanecem no projeto.

## Examinar uma equipe simulada

Os parâmetros da revisão durante a missão e os perfis da equipe posterior são independentes. Para comparar uma revisão delegada com a conferência direta, crie outro exemplo.

```powershell
python -I -B -S wolf.py --pasta $p nova equipe-a --fonte nenhuma --modo delegado --provedor direto --alternativa eventos --falha tardia --teto 3 --agente tecnico eventos sim-a --agente cadastro direto sim-b
```

Os modos são `deterministico`, `central` e `delegado`. As opções `--adaptador`, `--provedor` e `--alternativa` aceitam `direto` e `eventos`. A opção `--teto` limita a revisão da missão a até três [unidades fictícias](pesquisa/prova-005.md). A opção repetível `--agente` define nome, provedor e modelo para a [equipe](pesquisa/equipe.md). Os nomes permitidos são `coordenador`, `tecnico`, `cadastro` e `reserva`. Os modelos são `sim-a` e `sim-b`.

A missão `lote` já aprovada no primeiro exemplo permite inspecionar a equipe padrão e transferir a revisão de ausências. Use o pedido **da etapa**, que muda a cada reatribuição.

```powershell
$e = python -I -B -S wolf.py --pasta $p equipe lote | ConvertFrom-Json
$e.etapas.ausencias
```

```powershell
$e = python -I -B -S wolf.py --pasta $p equipe lote transferir ausencias --destino reserva --pedido $e.etapas.ausencias.pedido | ConvertFrom-Json
$e.mensagens | Format-Table
```

Para encerrar uma etapa pronta, use `equipe lote concluir ETAPA --pedido PEDIDO`. As etapas são `falhas`, `ausencias` e `consolidacao`. A última só abre após as duas respostas. Cancelar uma etapa obrigatória com `equipe lote cancelar ETAPA --pedido PEDIDO` encerra a revisão pendente e mantém os pareceres recebidos.

## Saída e verificação

O código 0 indica sucesso do comando, inclusive se a missão ainda aguarda uma ação. O terminal emite um valor JSON por chamada bem-sucedida. As falhas usam a saída de erro sem reproduzir argumentos ou caminhos. O código 2 indica comando ou dados inválidos, 3 uma recusa e 4 arquivo já existente, indisponibilidade ou inconsistência local.

Os [testes do terminal](../tests/test_cli_local.py) e de [autorização](../tests/test_governanca.py) chamam a API sem carregar a janela. Execute `python -E -s -B -S -m unittest -v tests.test_cli_local tests.test_governanca` na cópia descartável. O teste de senhas simula o prompt interativo. A identificação de revisão protege contra pedidos desatualizados. O controle de acesso à pasta continua necessário em ambos os modos.
