# 051 · Computador, prévia Linux e distribuição do código

16/12/2026 · Homologação local sobre a base 1fc43bb. Esta decisão amplia a [050](050-rotinas.md). Os critérios da [Issue #1](001-executor.md) e os aceites do [roadmap](../roadmap.md) permanecem em vigor.

## Escopo aprovado

No Desktop individual, escolha um agente e abra **Computador**. A pessoa controla as ações. O vínculo ao perfil determina a qual sessão o pedido se refere. Ele não concede ao modelo acesso ao sistema operacional. O painel verifica origem, sessão e catálogo. Uma conta de sistema compartilhada por várias pessoas não é uma fronteira de segurança. **Pausar tudo** interrompe a assistência, cancela ações pendentes, pede a parada das análises e pausa as rotinas. A pessoa precisa fechar as janelas temporárias para descartar seus dados.

- **Navegação com login manual no Windows**. Até quatro perfis temporários separados, um por agente, por dez minutos. O túnel HTTPS aceita o domínio confirmado na porta 443. A assistência maximiza a janela. A pessoa pode retomar o controle e faz o login no navegador. O WOLF não lê a página autenticada nem digita, rola ou clica nela. Login com redirecionamento entre domínios pode falhar. O proxy não é um firewall. Protocolos externos, ações humanas e resíduos após encerramento abrupto exigem cuidado.
- **Controle de aplicativo no Windows**. O rascunho Win32 só recebe ações específicas após prévia e confirmação. Permite desfazer e limpar. A autorização vale 60 segundos, o texto tem até 4.000 caracteres e a sessão dura dez minutos. Não há teclado global, leitura da tela ou controle genérico de outras janelas.
- **Análise isolada**. O contêiner lê até 32 KiB e devolve estatísticas de sintaxe de Python via AST. Não executa o texto. A imagem local fixada e o cliente verificado são pré-requisitos. Não há download automático, rede ou pastas do host montadas. Raiz somente leitura, UID e GID 65534, sem capacidades, 0,5 CPU, 128 MiB e 16 processos. Não há VM persistente nem garantia de isolamento equivalente a uma segunda máquina. Em caso de limpeza incerta, confira o Docker antes de repetir. A deduplicação pelo identificador é limitada à instância ativa.

## Provas no Windows

| Prova | Observação |
| --- | --- |
| Portal HTTPS local, Edge 159.0.4402.55, OpenSSL 3.2.3 | Duas janelas receberam marcadores de sessão diferentes e os devolveram separadamente. O Windows confirmou a maximização da janela escolhida. A pausa devolveu as duas ao controle manual. Perfis removidos ao fechar. Certificado temporário restrito à prova. Nenhuma conta externa utilizada. |
| Rascunho | 32 confirmações concorrentes produziram um efeito. Com 16 leitores, dez medições da interrupção interna variaram entre 24,3 e 41,6 ms, mediana 39,3 ms. O intervalo não inclui clique, transporte HTTP ou atualização visual. |
| Docker Desktop 29.8.1 | Duas análises simultâneas para agentes distintos. Repetição concorrente de identificador em teste com 128 chamadas. Cancelamentos medidos em 1,875 s e 4,406 s com verificações. Nenhum contêiner da análise remanescente na conferência final. |
| Interface | Oito verificações do painel em Edge, incluindo larguras de 360 e 1.280 px, seleção de agente, pausa e análise. Sem chamadas de IA. Também passaram 25 verificações de rotinas, cinco do modo padrão e 13 da navegação anterior. |
| API local | Quatro testes HTTP com catálogo e aplicativos simulados cobrem modo empresarial, origem, chave, tamanho, duplicidade de campos, agente inválido e separação de rascunho e sessão. |
| Instalação | Teste descartável de atualização e reversão com 050.1 e 051.1, integridade, instalação simultânea bloqueada, reinstalação, inicialização opcional, recibo único e remoção. CPython incorporado 3.14.11. |

As baterias se sobrepõem. Na regressão de 131 casos, 129 passaram e dois exigiam Docker habilitado. A bateria específica com Docker habilitado passou nos 28 casos. Mais 36 testes de distribuição, atualização e memória e 55 de regressão do piloto, interface e executor passaram. A validação de distribuição verificou a cópia limpa e somas. A migração histórica do piloto 12 não foi repetida.

## Linux e código aberto

No Linux amd64, Python 3.12.12 em contêiner sem rede externa ou montagens, quatro testes do pacote cobriram proteção e adulteração do histórico, abertura sem segredo nos argumentos, retomada de rotina com recibo único e reabertura de conversa com um resultado confirmado. O subprocesso foi real e o servidor compatível com LM Studio foi simulado em loopback. O ambiente virtual foi criado com dependências verificadas por hash e instaladas sem rede. Consulte o [guia Linux](../linux.md) para preservar a chave AES-GCM e os dados separadamente.

Faltam desktop gráfico Linux, modelo local efetivo nesse sistema, autenticação de assinaturas e Docker nativo. A proteção da chave depende das permissões da conta. O histórico Windows continua vinculado à proteção do próprio Windows. Não há migração automática entre plataformas.

A [Apache 2.0](../../LICENSE) foi aplicada ao código próprio do núcleo e Desktop. O [texto oficial](https://www.apache.org/licenses/LICENSE-2.0) permite uso comercial sob suas condições. Serviços gerenciados, implantação e suporte são opções de receita. Outros também podem oferecer serviços. Os dois logotipos originais permanecem nas três distribuições oficiais, com [marca e arte reservadas](../../MARCA.md). Preserve [NOTICE](../../NOTICE) e confira [terceiros](../../TERCEIROS.md). O ZIP de fontes usa uma lista de arquivos permitidos, sem histórico Git, contas, modelos, estudos internos ou bases de operação. Este registro não autoriza publicar o histórico do repositório.

Uma cópia limpa dos 168 itens do ZIP de fontes reproduziu byte a byte o ZIP de fontes e o pacote Linux. O carregamento dos recursos do PYZ reconstruído passou. Na primeira execução conjunta houve três erros de teste no executor, incluindo expiração da espera pelo subprocesso do caso 429. A causa não foi isolada. A repetição em pasta nova com os limites originais passou nos 12 testes de executor e quatro de HTTP em 13,629 s. Repetir sob carga antes de considerar estável o tempo de inicialização.

## Reprodução

Em Windows com Python 3.12, navegador, imagem local e requisitos do [guia Windows](../instalacao-desktop.md), use destinos novos. No ensaio Linux, o verificador também exige a imagem local de teste fixada em [verificar_linux.py](../../ensaios/desktop/verificar_linux.py) e as dependências binárias em `.private/wheels051`. O comando de obtenção baixa apenas as dependências de desenvolvimento e exige acesso ao PyPI.

```powershell
python -B -S -m unittest tests.test_wolf_engine tests.test_computador051 tests.test_sessao051 tests.test_aplicativo051 tests.test_ambientes051
python -I -B -S ensaios/desktop/provar_sessao.py
python -I -B -S ensaios/desktop/verificar_limites.py --computador
$env:WOLF_TESTE_DOCKER_LOCAL='1'
python -B -S -m unittest tests.test_ambientes051 tests.test_sessao051 tests.test_aplicativo051
Remove-Item Env:WOLF_TESTE_DOCKER_LOCAL
python -I -B -S scripts/desktop/empacotar.py WOLF-Desktop-051.1.zip
python -I -B -S ensaios/desktop/verificar.py WOLF-Desktop-050.1.zip WOLF-Desktop-051.1.zip
python -I -B -S scripts/desktop/empacotar_linux.py WOLF-Linux-051.1.zip
python -m pip download --only-binary=:all: --platform manylinux_2_28_x86_64 --platform manylinux2014_x86_64 --python-version 3.12 --implementation cp --abi cp312 --abi abi3 --dest .private/wheels051 --require-hashes -r requirements-linux.txt
python -I -B -S ensaios/desktop/verificar_linux.py WOLF-Linux-051.1.zip
python -I -B -S scripts/desktop/empacotar_fontes.py WOLF-Fontes-051.1.zip
```

## Integridade das cópias locais

| Arquivo | SHA-256 |
| --- | --- |
| WOLF-Desktop-051.1.zip | `7738a25054e0c1a0543f28113cdd26f1d74638acdcfe1822d9dbbee487d9aee1` |
| WOLF-Linux-051.1.zip | `9f73e9cf8dfdf412de9e7733fd83d3307db80b5d23eafcdc9982e6cb266026fe` |
| WOLF-Fontes-051.1.zip | `cb69066dae73af21b3fe52ed3186665364a7d4372d2f08272c96cd7d60a39e10` |

As somas permitem comparar cópias. A distribuição pública, a assinatura de produção e a operação contínua em outra estação permanecem pendentes. Nenhuma assinatura de IA, conta empresarial ou serviço pago foi usado nesta prova.
