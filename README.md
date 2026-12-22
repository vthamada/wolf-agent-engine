# WOLF Agent Engine

O WOLF coordena agentes de IA que podem trabalhar sozinhos ou em grupo. Cada agente tem instruções, ferramentas, permissões e um provedor configurável. O executor registra o progresso para retomar tarefas depois de uma interrupção.

**[Desktop 056.2 em homologação](docs/decisoes/056-custodia-despacho.md)** · [Windows](docs/instalacao-desktop.md) · [Linux x86_64 em prévia](docs/linux.md) · [Documentação](docs/README.md) · [Roadmap](docs/roadmap.md)

## Começar pelo Desktop

Os guias de instalação acima cobrem os pacotes de cada sistema. Para executar o código-fonte no **Windows x64**, use Python 3.12 e Edge ou Chrome. Abra o terminal na raiz de uma cópia local fora de pastas sincronizadas e execute o comando abaixo.

```powershell
python -I -B -S estudio.py --desktop
```

No **Linux**, prepare o [ambiente virtual](docs/linux.md) antes de executar `.venv/bin/python -I -B estudio.py --desktop`.

1. Em **Agentes**, configure um [modelo local, assinatura ou API](docs/modelos-http.md). Confira a conta e a forma de cobrança antes de enviar uma mensagem.
2. Inicie uma conversa ou crie um grupo. Em grupos mistos, um modelo remoto pode receber resultados de um modelo local.
3. Para experimentar sem configurar um modelo, abra **Rotinas** e crie um lembrete.

A [máquina virtual Linux por agente](docs/decisoes/053-linux.md) é opcional. Requer Docker e preparação local. Ao reabrir, o painel recupera os dados confirmados de notas, cálculos e leituras. Os processos do sistema convidado reiniciam.

## Escolher o fluxo

| Objetivo | Onde começar |
| --- | --- |
| Configurar agentes, grupos, modelos e custos | [Desktop](docs/instalacao-desktop.md) e [provedores](docs/modelos-http.md) |
| Avaliar missões empresariais, aprovações e Evolution | [Estúdio 18](docs/guia-estudio.md) e [pendências de homologação](docs/roadmap.md) |
| Entender a retomada do executor | [Estudo 001](docs/estudo-001.md), [testes](tests/test_wolf_engine.py) e [decisão proposta](docs/decisoes/001-executor.md) |
| Explorar versões anteriores ou reproduzir ensaios | [Histórico](docs/historico.md), [decisões](docs/decisoes/README.md) e [pesquisa](docs/pesquisa/README.md) |

## Desenvolver

Comece pela regressão da Issue #1. Ela usa dados sintéticos, sem conta, Docker ou provedor externo.

```sh
python -B -S -m unittest -v tests.test_wolf_engine
```

O [mapa do código](docs/estrutura.md) indica onde alterar cada parte. Veja também o [guia de testes](tests/README.md), as [orientações para contribuição](CONTRIBUTING.md) e a [política de segurança](SECURITY.md).

## Licença

O código próprio do núcleo e do Desktop usa [Apache 2.0](LICENSE). A [marca e os logotipos](MARCA.md) permanecem reservados. Consulte os [avisos](NOTICE) e as [condições de terceiros](TERCEIROS.md).
