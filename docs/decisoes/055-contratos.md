# 055 · Contratos compartilhados e integração contínua

[Mapa do código](../estrutura.md) · [Roadmap](../roadmap.md) · [Verificações automáticas](../../.github/workflows/ci.yml)

A revisão [054](054-arquitetura.md) separou as pastas. Ainda era necessário carregar a fila para calcular a chave de um recibo, o módulo de cópia para conferir caminhos e a configuração de contas para controlar um processo do navegador. A etapa 055 remove essas dependências. A API é pública **entre módulos do WOLF**. Não há distribuição independente desses pacotes.

## Contratos

| Módulo | Funções | Compatibilidade |
| --- | --- | --- |
| [Identidade](../../packages/core/identidade.py) | `validar_identificador`, `chave_registro` | Mantém o alfabeto, os 32 caracteres e a representação JSON usada para calcular a chave dos registros. Alterações de serialização exigem migração. |
| [Caminhos](../../packages/core/caminhos.py) | `caminho_local`, `verificar_entrada` | O primeiro verifica os componentes e devolve o caminho absoluto. O segundo verifica uma única entrada. A validação não impede que outro processo troque o arquivo depois da conferência. |
| [Estado](../../packages/core/estado.py) | `conectar_estado`, `trava_rotinas` | O chamador fecha a conexão. O contexto da trava retorna um booleano e conserva o arquivo `WOLF-rotinas-lock.sqlite`. A espera aceita milissegundos inteiros de 0 a 2.147.483.647. |
| [Windows](../../packages/platforms/windows.py) | `isolar_processo` | Vincula o processo a um Job Object. Quem abriu o grupo chama a função de fechamento. Esse mecanismo controla o ciclo de vida dos processos e não restringe o acesso deles a arquivos ou à rede. |

Fila, rotinas, supervisão, VMs, custódia e telas usam esses contratos diretamente. Os módulos antigos deixaram de exportar os auxiliares privados substituídos. A [regressão](../../tests/test_contratos_core.py) verifica o vetor de identidade anterior, o tratamento dos arquivos auxiliares do SQLite, a disputa pela trava, a liberação após exceção e o encerramento do grupo Windows. Também restringe os imports dos quatro módulos.

## Integração contínua

A [matriz](../../.github/workflows/ci.yml) roda em pushes e propostas de mudança para a `main`, além da execução manual. Usa Python 3.12, permissões de leitura, ações oficiais fixadas por commit e dados sintéticos. Não publica ZIPs. Os trabalhos são independentes para que uma falha em um sistema preserve a evidência do outro.

- Windows e Linux verificam links e manifestos, Issue #1, arquitetura, contratos, fila, backup e distribuição.
- Windows exercita rotinas, supervisão, coordenação, controlador de VMs e atualização do Estúdio.
- Linux instala os [binários com hashes verificados](../../requirements-linux.txt) e exercita o Desktop, a proteção local e a pesquisa simulada.
- O [verificador](../../scripts/desktop/verificar_pacotes.py) compara inventários e hashes, extrai as fontes para uma pasta temporária, reconstrói os ZIPs de fontes e Linux e compara todos os bytes. Em seguida, executa testes na cópia extraída.

O fluxo cobre uma seleção de regressões. Ensaios com Docker, VMs gráficas, instalador com Python incorporado, clientes de IA reais e aceite humano ficam fora da matriz. Consulte o [guia de testes](../../tests/README.md) para a descoberta completa.

## Reprodução local

Execute na raiz. No Linux, use um ambiente virtual com as dependências de `requirements-linux.txt`.

```sh
python -IBS ensaios/verificar_estrutura.py
python -BS -m unittest tests.test_wolf_engine tests.test_arquitetura tests.test_contratos_core
python -IBS scripts/desktop/verificar_pacotes.py
```

Em Windows, com os [insumos locais](../instalacao-desktop.md#montagem), a instalação de teste passou pela atualização 054 para 055, reinstalação, reversão e remoção em perfil descartável. O formato de dados do Estúdio continua em 18. Para repetir, escolha um nome novo para o ZIP de destino.

```powershell
python -IBS scripts/desktop/empacotar.py WOLF-Desktop-055.zip
python -IBS ensaios/desktop/verificar.py WOLF-Desktop-054.zip WOLF-Desktop-055.zip
```

A próxima separação deve tratar os auxiliares de custódia ainda importados de `packages.memory.copia` e os contratos de despacho entre contas e orquestração. Essa mudança precisa preservar a verificação dos recibos e a recuperação de cobranças incertas.
