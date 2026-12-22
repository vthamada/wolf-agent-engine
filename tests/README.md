# Testes automatizados

Execute os comandos na raiz do checkout com Python 3.12. Para o Linux, use o interpretador do [ambiente virtual](../docs/linux.md) e omita `-S` nas suítes que usam as dependências instaladas.

| Escopo | Comando |
| --- | --- |
| [Issue #1](../docs/estudo-001.md) · 12 testes com dados sintéticos | `python -B -S -m unittest -v tests.test_wolf_engine` |
| [Dependências e instaladores](test_arquitetura.py) | `python -B -S -m unittest tests.test_arquitetura` |
| [Contratos de custódia e distribuição](test_contratos056.py) | `python -BS -m unittest tests.test_contratos056` |
| Transferência e despacho no Windows | `python -BS -m unittest tests.test_custodia tests.test_custodia_org tests.test_despacho tests.test_implantacao` |
| Histórico e retomada de rotinas no Windows | `python -BS -m unittest tests.test_rotinas049 tests.test_vinculos050` e `python -IBS ensaios/desktop/verificar_limites.py --rotinas` |
| [Contratos internos](test_contratos_core.py) | `python -BS -m unittest tests.test_contratos_core` |
| [Reconstrução de pacotes](../scripts/desktop/verificar_pacotes.py) | `python -IBS scripts/desktop/verificar_pacotes.py` |
| Apenas um caso | `python -B -S -m unittest tests.test_wolf_engine.WolfEngineTest.test_cli_resume_and_replay` |
| Painel e controlador Linux sem exigir Docker | `python -B -S -m unittest tests.test_computador051 tests.test_desktop053 tests.test_convidado053 tests.test_pesquisa053` |
| Descoberta completa | `python -B -S -m unittest discover -s tests -t .` |

A suíte completa inclui testes específicos de plataforma. Alguns iniciam processos locais, servidores de teste em loopback e janelas temporárias. Confira os casos ignorados. As provas de Docker e de Tk são optativas. Os pré-requisitos e comandos constam na [decisão 053](../docs/decisoes/053-linux.md#reprodução).

## Convenções

- Crie módulos `tests/test_<assunto>.py`. Importe auxiliares com o prefixo `tests.` para que o comando por módulo e a descoberta carreguem o mesmo código.
- Calcule o caminho do projeto com `Path(__file__).resolve().parents[1]`. Um processo filho pode começar em uma pasta temporária.
- Use [fixtures](../fixtures/) sintéticas, perfis temporários e provedores simulados. Mantenha procedimentos com contas reais em [ensaios](../ensaios/README.md), fora da descoberta automática.
- A regressão independente do [Evolution](../packages/evolution/pesquisa.py) confere o SHA-256 das entradas antes de executá-las. Alterar o executor, a fixture ou a suíte da Issue #1 requer revisar o novo conteúdo e a soma fixada.
- Para reproduzir comandos de revisões anteriores, troque `unittest test_wolf_engine` por `unittest tests.test_wolf_engine` no checkout atual.
