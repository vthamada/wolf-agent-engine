# Recuperação do Hermes e comparação em Docker

14/12/2026 · Windows · base WOLF `4e09d36` e [prova de soma](../../ensaios/hermes_001/soma.py) · [Decisão 001](../decisoes/001-executor.md)

## Instalação Windows

O diagnóstico da [edição 15](executor15.md) foi reproduzido. O executável instalado pelo pip continuava registrado como editável e apontava para uma árvore que deixou de existir. O registro não continha o commit anterior. Usamos a [revisão oficial 99ff375](https://github.com/NousResearch/hermes-agent/tree/99ff375f7a313daed08c13a6981fac353e78733c) anterior mais próxima do horário de instalação encontrado. A versão declarada é a mesma, 0.7.0, com licença MIT. A equivalência exata da árvore antiga é desconhecida.

1. Verificamos o comentário do tar da origem, a raiz, o tipo dos membros, a licença e o `pyproject.toml`. SHA-256 do arquivo de origem `2bd1cef1067a28d172f746f0d196bb6bf49893a20717a51c87c36407ac9f0007`. Mantivemos a árvore nova fora do repositório e do perfil Hermes.
2. Copiamos os artefatos da instalação anterior listados no RECORD para uma cópia local de segurança. No Python 3.12.10, com setuptools 75.9.1 e wheel 0.44.0, usamos `python -I -m pip install --no-index --no-deps --no-build-isolation --no-cache-dir --disable-pip-version-check --editable $fonte`. Os lançadores referenciam essa pasta. Ela precisa permanecer no disco. A cópia anterior contém os lançadores quebrados e seus metadados, sem o código perdido.
3. O ACP não tinha o módulo opcional. Conferimos a distribuição de agent-client-protocol 0.9.0, Apache 2.0, contra o [uv.lock](https://github.com/NousResearch/hermes-agent/blob/99ff375f7a313daed08c13a6981fac353e78733c/uv.lock), SHA-256 `06911500b51d8cb69112544e2be01fc5e7db39ef88fecbc3848c5c6f194798ee`. Instalamos só essa wheel, sem resolver ou atualizar dependências.
4. O carregamento de [memory_tool](https://github.com/NousResearch/hermes-agent/blob/99ff375f7a313daed08c13a6981fac353e78733c/tools/memory_tool.py) falhava na importação de fcntl. Guardamos o arquivo original. A adaptação local usa msvcrt.locking de um byte desde a posição zero do arquivo de trava no Windows, com liberação em finally. Mantém flock em Unix. SHA-256 anterior `5c0dfaff18451cc46f4b509a40dca5b4d1f54d0bcca825e9298ee1ec4a495112`, atual `eac7dc70afb46e20f3d4731abb41d6cb754bafdc9d41d4cfdaeb32f904e5392d`. Uma atualização de fonte pode substituir a adaptação.

Em ambientes temporários, com diretórios de usuário redirecionados e variáveis selecionadas sem credenciais, passaram `hermes --version`, `hermes --help`, `hermes chat --help`, importação de AIAgent, seis incrementos concorrentes com três threads, gravação e releitura de uma memória sintética. O ACP precisa manter o canal aberto até receber a resposta. Com entrada fechada imediatamente o processo saiu antes da resposta. Mantendo o pipe aberto, `hermes-acp` confirmou initialize com identificador 1, protocolo 1 e terminou com código 0. Sem sessão real de chat ou teste de inferência no Windows. O perfil pessoal ficou fora do ensaio. O Estúdio não incorpora essa instalação.

## Docker e retomada

O Docker Desktop estava parado. Iniciamos com `docker desktop start --timeout 150`. Engine Linux 29.8.1, Python 3.14.10, SQLite 3.46.1, imagem e limites do [ambiente](../../ensaios/hermes_001/ambiente.py). O [Hermes v1.0.2](https://github.com/NousResearch/hermes-agent/tree/750c82d8c6ea29fe0d431cd71d4baef86692eb64) desta prova é separado da instalação Windows. O [preparo](../../ensaios/hermes_001/preparar.py) valida o tar SHA-256 `59492b2b1db24563ed8597791d257ff09f4eb88da4789284d1061c919efed119` e os artefatos de dependências. Rede somente para obtenção dos arquivos. Execução como usuário sem privilégios, raiz somente leitura, uma CPU, 768 MiB, sem rede externa, sem credenciais, mesmo volume do projeto entre os cortes, gabarito no controlador.

| Cenário sintético | A, executor mínimo | BR, Kanban com reserva prévia |
| --- | --- | --- |
| 429 transitório e retomada | 11 leituras, 0 chamadas de modelo | 11 leituras, 13 chamadas simuladas |
| Isolamento de Beta | 1 leitura válida, 4 recusas no conector | 1 leitura válida, 2 recusas no conector. Escrita e shell ausentes do agente |
| Reenvio da tarefa concluída | 0 leituras, 0 chamadas | 0 leituras, 0 chamadas |
| 429 permanente | 12 leituras, parcial | 12 leituras, parcial |
| Corte antes do commit do quinto item | 11 leituras, retoma no quinto | 11 leituras, retoma no quinto |
| Corte após o commit | 10 leituras, retoma no sexto | 10 leituras, retoma no sexto |

As seis verificações passaram em cada caminho com os [mesmos dados](../../fixtures/estudo-001.json). Nenhum item confirmado foi relido ou duplicado. No primeiro caso, em três repetições, a mediana da soma dos tempos internos foi 1.221,76 ms para A e 32.752,53 ms para BR. Os maiores picos foram 26.444 e 203.300 KiB. Incluem inicialização dos processos Python e excluem preparação dos volumes e partida do Docker. A carga da estação varia.

No corte adicional antes de gravar o primeiro 429, A tentou nos segundos virtuais 0, 4 e 7. BR tentou em 0, 7 e 10 após recuperar a posse. Quando se perdeu o último 429, ambos tentaram em 0, 3 e 6. Os quatro ensaios terminaram parciais, sem quarta tentativa, com 12 leituras e intervalo mínimo de três segundos. A espera de recuperação é configurada pela prova. Um Retry-After desconhecido perdido no corte não pode ser reconstruído.

## Cálculo com ferramenta

O agente real da versão 1.0.2 teve somente a ferramenta somar. O simulador prescreveu a chamada e devolveu o resultado lido da ferramenta, sem acesso ao gabarito pelo modelo. Conferimos três respostas corretas, 14, 0 e −3. Cada uma exigiu uma operação e dois turnos simulados. Tempos de 7.546,56 ms, 162,71 ms e 134,19 ms incluindo criação do agente no mesmo processo após os imports. Na [referência anterior](executor15.md) a soma direta acertou três de três com mediana de 3.300 ns. O modelo local livre e com esquema errou os três em cada formato. A prova do Hermes mede orquestração dirigida. Não mede a capacidade de um modelo escolher a ferramenta, nem permite comparar as latências como se fossem da mesma execução. Sem gasto de API ou assinatura. Energia e infraestrutura sem medição.

## Reprodução

Na raiz, com a imagem e o tar da [prova original](hermes-001.md), informe em `$arquivo` o caminho do tar 1.0.2.

```powershell
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes A BR
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes A BR --loss-only
python -I -B -S ensaios/hermes_001/soma.py $arquivo
```

Na execução registrada, os dois últimos comandos compartilharam o volume de dependências somente leitura usando `--runtime` e `soma.testar`. O controlador retirou os volumes descartáveis ao sair. Manter A como padrão e a soma determinística para cálculos exatos. Não houve habilitação de integrações pagas, escrita em canais ou mudança de inicialização automática.
