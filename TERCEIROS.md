# Dependências e distribuição

A [licença do projeto](LICENSE) cobre os arquivos de código próprios. Consulte também [NOTICE](NOTICE) e [MARCA.md](MARCA.md). A distribuição feita pelo projeto deve preservar avisos aplicáveis. Serviços, modelos e contas obedecem às condições de seus provedores.

| Componente | Uso nesta revisão | Licença ou condição |
| --- | --- | --- |
| [CPython 3.14.11](https://www.python.org/downloads/release/python-31411/) | Interpretador incorporado no pacote Windows x64 | PSF e componentes identificados no LICENSE.txt do interpretador. O arquivo original é preservado no pacote. |
| [cryptography 51.0.1](https://pypi.org/project/cryptography/51.0.1/) | Proteção local no Linux | Apache-2.0 ou BSD-3-Clause |
| [cffi 2.1.1](https://pypi.org/project/cffi/2.1.1/) | Dependência Linux | MIT-0 |
| [pycparser 3.12](https://pypi.org/project/pycparser/3.12/) | Dependência Linux | BSD-3-Clause |
| Chromium, Chrome, Edge, Docker e imagens Python | Ferramentas instaladas separadamente. O WOLF não inclui esses executáveis ou imagens. | Confira a distribuição, o licenciamento e os termos de uso da edição instalada. |
| Clientes oficiais, servidores de modelos e APIs | Instalações ou contas próprias do operador | Nenhum modelo, cliente, assinatura ou crédito incluído. |

Os três pacotes Linux são obtidos pelo usuário no ambiente virtual. A revisão 051 conferiu a expressão de licença nos metadados, os arquivos de licença e os hashes dos binários Linux x86_64 contra o PyPI. Os pacotes Linux distribuídos pelo WOLF não incorporam esses binários.

O catálogo de estudos não é uma lista de bibliotecas incorporadas. O OpenBot foi consultado como referência funcional. Os avisos e termos de projetos externos permanecem independentes. Antes de distribuir novos componentes, confira origem, versão, licença, dependências transitivas e avisos no artefato final.
