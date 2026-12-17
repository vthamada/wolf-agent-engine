# 052 · Navegação autenticada, aplicativos e estação por agente

16/12/2026 · Homologação local sobre a revisão b7c6b50. A [decisão 051](051-computador.md) e os critérios da [Issue #1](001-executor.md) permanecem como referência. A primeira tela de uso é **Computador** no [Desktop Windows](../instalacao-desktop.md).

## Decisão

O [estudo dos repositórios](../pesquisa/navegadores052.md) distingue o controlador do Browser Use 1.0.12 e o mecanismo de interação do Playwright. Aproveitamos do primeiro o ciclo de observar, escolher apenas a próxima ação autorizada e conferir o resultado. Para uma tarefa que cabe em quatro passos conhecidos, o WOLF resolve esse ciclo sem inferência, nuvem ou conta de IA. Nenhum código do Browser Use foi incorporado.

Integramos Playwright Core 1.66.0 estável, com Node.js instalado separadamente, ao pacote Windows. A revisão de desenvolvimento estudada foi 1.67.0-next. O [adaptador](../../packages/browser/roteiro052.cjs) usa o Chromium instalado, com sandbox, contexto novo, bloqueio de service workers e verificação de links por função, visibilidade e endereço. O [controlador Python](../../packages/browser/roteiro052.py) verifica a soma SHA-512 do arquivo npm tanto na montagem quanto antes da execução. O arquivo original contém LICENSE, NOTICE e ThirdPartyNotices.txt. O [inventário](../../TERCEIROS.md) registra os componentes.

O login é feito pela pessoa. Um perfil temporário por roteiro, processo separado, proxy para o domínio confirmado, canal privado com o processo e 600 segundos por sessão. Enquanto a pessoa faz login, o próprio portal pode executar scripts e enviar formulários. Evite páginas de origem duvidosa. Depois de confirmar o plano, a leitura tenta um GET por destino aprovado, verifica o tipo HTML, bloqueia redirecionamentos e não executa scripts no documento entregue. Um link duplicado, destino diferente, senha solicitada ou HTTP 429 encerra o plano. Há um máximo de 55 segundos para a execução. O retorno é a contagem de etapas e o resultado da busca por um único título visível. O controlador não recebe uma cópia do documento, senha ou cookies.

**Limites da garantia.** Uma requisição GET pode mudar o estado de sistemas que não respeitam a semântica de leitura. O portal pode expirar a conta sem mostrar sinais reconhecíveis. A trava de reenvio protege uma sessão viva. Uma interrupção é tratada como incerta e o WOLF não reproduz a sessão. O painel não mantém recibo durável do site após queda total, não gerencia o tempo de espera entre duas sessões distintas e não substitui o executor da Issue #1. O navegador não é uma fronteira de segurança do sistema operacional. Uma queda abrupta pode deixar resíduos temporários. Nenhuma conta externa foi homologada.

## Controle e persistência

- O [leitor paginado](../../packages/computer/controle052.py) cria um processo Win32 e verifica sessão, revisão, identidade do processo, janela e recibo a cada atualização. Ele recebe texto simples em memória. O controle não alcança outros aplicativos ou janelas do usuário.
- A [estação](../../packages/computer/estacao052.py) mantém um volume Docker por instalação e agente. Cada operação cria um contêiner de curta duração sem rede, com raiz somente leitura, UID 65534, 0,5 CPU, 128 MiB e 16 processos. A nota de até 1.000 bytes é cifrada no host. Versão e identificador da ação são gravados juntos no SQLite do volume. Uma revisão obsoleta ou resposta incerta exige leitura do estado antes de nova decisão.
- O serviço depende da chave e do identificador da instalação e da administração confiável do Docker. Não há replicação, exclusão automática de volume, desktop remoto ou execução de comandos arbitrários. Uma conta do Windows com acesso ao Docker não é um ambiente multiusuário hostil. Rotinas e modelos continuam sem permissão implícita para usar a tela.

A [prova de virtualização](../pesquisa/vm052.md) confirmou dois discos distintos em quatro partidas QEMU com emulação por software. O programa convidado de 512 bytes incrementou um contador por disco, A1, B1, A2 e B2. As dependências Debian permaneceram privadas. Os volumes de laboratório foram removidos. O experimento não inclui sistema operacional convidado ou interface gráfica, nem faz parte da distribuição.

## Verificações

| Prova | Resultado observado |
| --- | --- |
| Edge 159.0.4402.55, Node 25.9.0, HTTPS local | Prova em desenvolvimento e repetição com os módulos do PYZ e o Python embarcado. Duas identidades sintéticas com cookie HttpOnly, duas páginas cada e uma leitura por etapa. Nenhum cruzamento detectado. A repetição do pedido foi recusada. Link ambíguo não foi consultado. Redirecionamento, formulário de senha e 429 pararam o roteiro. Interrupção durante uma leitura lenta produziu resultado incerto. |
| Limpeza | Um ensaio encontrou resíduo na desmontagem do perfil. Aumentamos a janela para liberação dos arquivos pelo Windows. A repetição confirmou ausência dos diretórios do ensaio ao terminar. Certificado privado somente no teste. |
| Leitor | Oito casos passaram com CPython 3.12 e com o 3.14.11 incorporado. 32 confirmações concorrentes produziram um zoom. Dez medições internas sob carga ficaram entre 16 e 47 ms, mediana de 31 ms. Uma medição posterior deu 63 ms. Não são tempos do clique até a parada observável. |
| Docker Desktop 29.8.1 | Dois volumes de teste distintos. Saída do Python Linux antes do commit manteve a versão 1. Queda do cliente WOLF após commit e antes de processar o retorno recuperou a versão 2. Reenviar a mesma ação não criou a versão 3. Volumes do teste removidos. |
| Painel | 15 verificações funcionais no Edge em 360 e 1.280 px com dois agentes e nenhuma chamada ao modelo. Duas execuções anteriores excederam o tempo em etapas diferentes. Os pontos de verificação foram separados. A causa dos atrasos permanece em investigação. |
| Regressão | 95 testes de aplicação, 92 passaram e três de Docker ficaram desativados nessa bateria. O teste específico de reinício da estação foi executado separadamente com Docker habilitado. |
| Distribuição | Instalação, integridade, exclusão mútua, atualização de 051.1, reinstalação, reversão, remoção e leitura nativa no pacote Windows. Quatro provas no pacote Linux em contêiner, com servidor de IA simulado. Sem prova gráfica Linux. |

### Correção 052.1 e latência

Antes da correção, apenas 8 de 40 consultas de estado simultâneas terminaram com sucesso em cinco rodadas. A instrumentação identificou WorkerBusy na trava exclusiva usada ao conferir o catálogo. A revisão 052.1 serializa a conferência e tenta novamente somente a leitura local do catálogo por até três segundos em caso de disputa. Expirado o prazo, a ação é recusada. O teste HTTP verifica que a ferramenta não é repetida e que uma autorização indisponível impede o envio.

No Edge, as 40 consultas passaram após a correção. Cada rodada iniciou oito consultas, acionou **Pausar tudo** por clique programático e mediu até o painel mostrar a opção de retomar o leitor. Tempos de 510, 547, 534, 588 e 565 ms, mediana de 547 ms. Esse intervalo inclui fila HTTP e mudança do DOM. Não mede o tempo até cessar todo e qualquer efeito externo. O teste da interface confirmou a página e o zoom após a pausa. Não foi definida meta de latência de produção.

O ZIP final 052.1, com 177 itens nas fontes, reproduziu os três pacotes com as mesmas somas no ambiente de desenvolvimento. Na cópia limpa, 34 testes passaram e um de Docker ficou desativado. A homologação do roteiro foi repetida com Python 3.14.11 e os módulos do PYZ extraídos do instalador 052.1, usando apenas o servidor HTTPS de teste do checkout. Os dois perfis, os bloqueios, o cancelamento e a remoção dos perfis passaram. A pausa interna na consulta lenta levou 5,8 ms nessa execução. O pacote Linux passou nos quatro testes em contêiner. A instalação do Windows continua sem assinatura de produção.

## Reprodução

Use uma estação de desenvolvimento Windows com Git para Windows e OpenSSL, Edge, Python 3.12 e Node. Consulte os [pré-requisitos e a montagem](../instalacao-desktop.md) antes de usar o Docker ou o Playwright. O ensaio HTTPS usa somente o loopback. A prova Linux requer a imagem e os pacotes locais descritos na [051](051-computador.md).

```powershell
python -BS -m unittest tests.test_computador051 tests.test_roteiro052 tests.test_controle052 tests.test_estacao052 tests.test_sessao051 tests.test_ambientes051 tests.test_aplicativo051 tests.test_wolf_engine tests.test_navegacao050 tests.test_protecao_local tests.test_desktop tests.test_estudio
python -IBS ensaios/desktop/provar_roteiro.py
python -IBS ensaios/desktop/verificar_limites.py --computador
$env:WOLF_TESTE_DOCKER_LOCAL='1'
python -BS -m unittest tests.test_estacao052
Remove-Item Env:WOLF_TESTE_DOCKER_LOCAL
python -IBS scripts/desktop/empacotar.py WOLF-Desktop-052.1.zip
python -IBS scripts/desktop/empacotar_linux.py WOLF-Linux-052.1.zip
python -IBS scripts/desktop/empacotar_fontes.py WOLF-Fontes-052.1.zip
python -IBS ensaios/desktop/verificar.py WOLF-Desktop-051.1.zip WOLF-Desktop-052.1.zip
python -IBS ensaios/desktop/verificar_linux.py WOLF-Linux-052.1.zip
```

| Pacote local | SHA-256 |
| --- | --- |
| WOLF-Desktop-052.1.zip | `2ca90bca0d495009cd51e41ce0b00a6c82bfc0b2a2a1d6bfb4c131a4383169d5` |
| WOLF-Linux-052.1.zip | `85661b28a9abc28eed9c9d3c2ef894922649c9e7038c0f7d014fe63723d366c5` |
| WOLF-Fontes-052.1.zip | `2213cd33ccc64f07f67bcc06d04d02cd77397aa372b589ed22eca883d10b907e` |

Acompanhe os próximos aceites no [roadmap](../roadmap.md). Não houve ativação permanente de serviço nem publicação externa.
