# Um turno do Hermes em contêiner por parecer

**Proposta · 12/12/2026 · WOLF 0.10.0 · Trilhas 002, 003, 005 e 006**

A [ponte do laboratório](../../ensaios/hermes_acp/ponte.py) permite que o WOLF peça um parecer ao servidor direto do Hermes com inferência simulada. A escolha do executor vem da equipe publicada. O laboratório fornece o canal na inicialização. Uma instalação sem o canal pode consultar o histórico de uma rodada, mas não cria um processo a partir do conteúdo do banco. A [revisão](../../packages/agents/analise.py) verifica a disponibilidade antes da reserva, confirma a entrega e conserva o orçamento.

A [decisão 009](../decisoes/009-hermes-acp.md) mediu a operação de dois contêineres intermediados pelo roteiro. Nesta ponte, o cliente ACP do WOLF se comunica diretamente com a entrada e a saída do processo Docker. A [decisão 013](../decisoes/013-hermes-nativo.md) documenta a escolha do Hermes por especialista na central. O [executor da Issue #1](../decisoes/001-executor.md) continua responsável pela coleta e pela retomada do HTTP 429.

## Condições de execução

1. O controlador prepara um volume descartável com o [procedimento do ensaio](../../ensaios/hermes_001/preparar.py) e o extra ACP. A [identificação da revisão e das licenças](hermes-acp-contrato.md) cobre o servidor direto do Hermes Agent v1.0.2, revisão `750c82d8c6ea29fe0d431cd71d4baef86692eb64`, e o SDK Python ACP 0.9.0. O preparo obtém dependências quando necessário. Uma chamada da ponte nunca instala pacotes.
2. `criar(runtime)` aceita nomes com o prefixo `wolf-estudo-001-` e 32 dígitos hexadecimais minúsculos. Exige o rótulo `wolf.study=001` na criação do canal e antes de cada turno. O rótulo verifica a associação ao estudo. A confiança nos arquivos do volume depende do preparo com resumos verificados e do controle do daemon local.
3. Cada chamada exige uma consulta histórica explícita. Uma lista vazia é válida. Os [analistas](../../extensions/local/analistas.py) validam as referências e os dados autorizados para a etapa. O bloco de pedido em JSON ASCII deve ocupar menos de 65.536 bytes. Uma sessão nova recebe uma única solicitação e o modelo `custom:synthetic`. Integridade trabalha com qualidades e referências internas. Variação trabalha com pares de números conhecidos.
4. O cliente Docker usa um diretório temporário privado e um endereço local explícito, o canal do Docker Desktop Linux no Windows ou o socket local no Linux. Não herda as variáveis de configuração, credenciais e contexto do Docker. Apenas dois arquivos com SHA-256 verificado são copiados e montados para leitura, o [servidor](../../ensaios/hermes_acp/servidor.py) e os analistas. O volume de dependências também é somente leitura. Dados do projeto, banco do WOLF e diretório pessoal ficam fora do contêiner.
5. O processo usa os [limites do roteiro](../../ensaios/hermes_acp/prova.py) e a [imagem fixada](../../ensaios/hermes_001/comparar.py). Rede externa e registro do Docker ficam desligados. A raiz é somente leitura. O usuário 65534 não recebe capacidades adicionais. O limite é uma CPU, 768 MiB, 64 processos e 128 MiB de temporários sem execução.

## Quando aceitar o parecer

O [cliente ACP](../../ensaios/hermes_acp/cliente.py) confere a negociação, a sessão, a correlação com o pedido e o resultado exato. A resposta requer `end_turn`, fim do canal sem bytes adicionais, saída de processo com código zero e uma única linha de auditoria de até 1.024 bytes. A linha precisa indicar um agente, um turno, uma chamada ao modelo, pico positivo de memória e zero ferramentas, cancelamentos, conexões monitoradas, bancos e processos auxiliares. Exige também a única tentativa de vinculação local recusada da [sondagem IPv6](../decisoes/009-hermes-acp.md#isolamento-observado).

A tentativa usa o prazo absoluto monotônico do [despacho ACP](../../packages/providers/acp.py). O vigia encerra o cliente Docker ao esgotar o tempo. O processo do servidor também recebe limite interno. Se for preciso encerrar um contêiner, a ponte só solicita o encerramento do ID completo que o cliente gravou no diretório temporário privado do turno. O descarte pode terminar depois do prazo. Uma indisponibilidade do daemon ainda pode impedir a confirmação da limpeza.

| Ocorrência | Conduta |
| --- | --- |
| Prazo esgotado antes do envio do pedido de análise | Pode usar a alternativa autorizada se houver orçamento para a etapa seguinte. |
| Prazo esgotado após iniciar o envio do pedido, perda do fim do turno ou fechamento anormal depois da entrega | Descartar o resultado e bloquear a repetição automática. |
| Omissão correlacionada das respostas esperadas à consulta | Registrar omissão e bloquear. |
| Modelo inesperado, pedido de ferramenta, cancelamento não solicitado ou auditoria divergente | Recusar a entrega. A ponte não encaminha ordens ou diagnósticos recebidos. |

A ponte não solicita cancelamento interativo. Os ensaios de cancelamento do [cliente e controlador anteriores](../decisoes/009-hermes-acp.md#resultado-das-interrupções) continuam separados. O monitor do servidor cobre os eventos Python especificados. O daemon, o executável do Docker e o preparo são parte da base confiável. Não houve avaliação de um daemon comprometido nem de inferência paga.

## Evidência e reprodução

Em uma cópia descartável no Windows com Python 3.12, passaram os 11 [testes de ponte](../../tests/test_ponte_hermes.py) com processos simulados. A bateria conjunta somou 29 testes, incluindo o [cliente](../../tests/test_cliente_hermes.py) e o [controlador](../../tests/test_prova_hermes.py). A prova isolou o ambiente, verificou montagens e simulou troca do rótulo, prazo nas quatro leituras do protocolo, falha no encerramento, identificador incompleto, conteúdo excedente, omissão e auditoria adulterada. Esses casos não executam o Docker.

```powershell
python -E -s -B -S -m unittest -v tests.test_ponte_hermes tests.test_cliente_hermes tests.test_prova_hermes
```

Na execução integrada do laboratório com servidor em contêiner, os dois turnos de verificação passaram com prazo de 60 segundos cada. Integridade, com a regra Cobertura, identificou uma ausência em 18,16 s. Variação, com a regra Robusto e uma consulta de 8 para 2, identificou uma queda em 15,70 s. Foi uma observação por etapa com cargas diferentes. Os números verificam apenas a viabilidade destes dois turnos dentro do prazo. Não permitem comparar desempenho entre agentes.

Para reproduzir os turnos em uma cópia descartável do repositório, use a distribuição do Hermes com o SHA-256 e a imagem da [reprodução da decisão 009](../decisoes/009-hermes-acp.md#reprodução). No mesmo daemon local, defina `arquivo` como o caminho do arquivo conferido em um objeto `Path`. A preparação abaixo precisa de acesso aos artefatos públicos das dependências. As sessões de execução ficam sem rede externa.

```python
from contextlib import ExitStack
from time import monotonic
from ensaios.hermes_001.comparar import prepare
from ensaios.hermes_acp.ponte import criar

with ExitStack() as stack:
    transportar = criar(prepare(stack, arquivo, acp=True))
    a = transportar("integridade", "cobertura",
                    [["r00001", "known", None, "missing", None]], monotonic() + 60, consulta=[])
    b = transportar("variacao", "robusto", [], monotonic() + 60,
                    consulta=[["r00001", "known", 8, "known", 2]])
    assert a == {"achados": [{"ref": "r00001", "motivo": "ausente"}], "pedidos": []}
    assert b == {"achados": [], "respostas": [{"ref": "r00001", "motivo": "queda"}]}
```

| Componente local | SHA-256 com quebras de linha LF |
| --- | --- |
| Ponte | `47262b8a31d2df098713a41d852919d11421718e1ecdca9c5311bc9d3e5834d5` |
| Cliente ACP | `aa54b819490c14268d859f9302465b61e0663947a145c4995bd112529d2004ae` |
| Servidor isolado | `f82647916d55f86e1a88c2249a1a068e7369bed4d053116f54b6d5677b0798d9` |
| Analistas | `8f3a0d04f715b4c30b4e06f8f3dc17d73bdb42de2c0672156ff7a31977d8b7cf` |
