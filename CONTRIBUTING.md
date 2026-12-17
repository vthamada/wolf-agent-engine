# Como contribuir

Use Python 3.12, uma pasta local e dados descartáveis. No Linux, siga [o guia](docs/linux.md). No Windows, veja [o Desktop](docs/instalacao-desktop.md). Para entender o núcleo, comece com [a Issue #1](docs/estudo-001.md) e o [roadmap](docs/roadmap.md).

Consulte o [mapa do código](docs/estrutura.md) e o [guia de testes](tests/README.md) antes de escolher onde fazer a mudança.

1. Descreva o problema, o comportamento esperado e os sistemas afetados. Separe código comum de dependências de plataforma.
2. Acrescente testes sintéticos. Simule falhas entre reserva, execução e gravação. Verifique isolamento por projeto e agente, cancelamento e ausência de efeitos repetidos.
3. Execute `python -B -m unittest tests.test_wolf_engine`, os testes do módulo, `python -IBS ensaios/verificar_estrutura.py` e `git diff --check`. Informe plataforma, versão, testes pulados e limitações.
4. Remova dados locais, segredos, bancos, logs, históricos, nomes de clientes e caminhos pessoais. Para comunicação privada de uma falha, veja [SECURITY.md](SECURITY.md).
5. Envie alterações pequenas que você tenha direito de contribuir sob [Apache 2.0](LICENSE). Preserve os avisos e documente dependências, licenças e impactos de instalação.

Não inclua bibliotecas, modelos ou ativos de terceiros sem autorização compatível. Não execute homologação com contas reais como parte da regressão.
