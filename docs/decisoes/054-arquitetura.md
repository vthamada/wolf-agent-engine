# 054 · Separação do produto, dos ensaios e dos instaladores

[Roadmap](../roadmap.md) · [Mapa do código](../estrutura.md) · [Testes](../../tests/README.md)

Implementada no código `a63f777`, em 17/12/2026. A numeração 054 identifica a montagem de homologação. O Estúdio mantém o formato 18. A [decisão 001](001-executor.md) continua como proposta.

## Por que mudar

A versão anterior carregava módulos de missão, conectores e extensões de dentro de `ensaios/`. Processos filhos e empacotadores dependiam de caminhos diferentes para o mesmo módulo. Mover só os arquivos deixaria o checkout capaz de importar dependências ausentes no ZIP.

- [Aplicações](../../apps/) compõem a CLI, o Desktop e as telas do Estúdio. Catálogo de grupos, mensagens, serviço de execução e controles da fila piloto podem ser usados sem importar a interface. Os lançadores na raiz preservam os comandos de uso.
- [Pacotes](../../packages/), [integrações](../../integrations/) e [extensões](../../extensions/) não importam aplicações nem ensaios. O [executor mínimo](../../wolf_engine.py) continua independente e montável sozinho no laboratório. A separação é interna ao repositório. Os pacotes compartilham versão e ainda existem dependências entre domínios.
- A CLI seleciona módulos explicitamente. O Estúdio estende essa lista. Os inicializadores Python necessários ao ZIP são derivados dos caminhos e duplicatas interrompem a montagem. A [montagem comum](../../scripts/desktop/comum.py) entrega o mesmo PYZ e os avisos das licenças para Windows e Linux. O [gerenciador Windows](../../infrastructure/windows/gerenciar.py) continua instalado como `programa/gerenciar.py`.
- O atualizador exige exatamente um dos dois caminhos conhecidos para o módulo de versão. Um pacote com ambos é recusado. Ferramentas de migração continuam reconhecendo as versões antigas. Imports privados de `wolf_local` em scripts de terceiros precisam ser atualizados. Não há um segundo conjunto de módulos de compatibilidade dentro do produto.
- Em desenvolvimento, a identificação da instalação considera caminhos relativos e conteúdo dos módulos das quatro árvores. Em execução empacotada, vale o hash do PYZ. Uma troca de revisão pode exigir nova avaliação de implantação.

## Verificação

Windows x64, Python 3.12.10, SQLite 3.49.1 e Python incorporado 3.14.11. O ensaio da Issue #1 em Docker usou Python 3.12.12 e SQLite 3.46.1. Dados sintéticos, perfis temporários e clientes simulados. Os números abaixo se sobrepõem.

| Prova | Resultado |
| --- | --- |
| Descoberta e regressão por lotes | 1.143 testes identificados. 1.136 passaram no perfil Windows com Tk. Os três casos Docker e quatro Linux passaram em execuções específicas. Durante a mudança, processos já abertos tentaram resolver caminhos antigos. Os lotes afetados foram repetidos em novos processos. |
| [Fronteiras e distribuição](../../tests/test_arquitetura.py) | Quatro testes novos, incluindo inspeção estática dos imports e inspeção dos executáveis. A análise estática não cobre imports montados em tempo de execução. |
| [Contêiner reduzido](../../ensaios/validar.py) | 576 casos, 566 aprovados e dez dispensados nesse ambiente. |
| [Issue #1](../../ensaios/docker_001.py) | 12 testes e cortes reais. Antes do commit, retomada em i05. Depois, em i06. Perda de 429 com tentativas em 0, 4 e 8 e encerramento parcial no limite. |
| [Instalação Windows](../../ensaios/desktop/verificar.py) | 053 para 054, integridade, exclusão mútua, inicialização opcional, reinstalação, reversão e remoção. Um catálogo sintético aberto em 053, 054 e novamente 053 preservou uma tentativa, conversa, memória e fila. |
| [Linux](../../ensaios/desktop/verificar_linux.py) e fontes | Debian isolado com dependências locais. A partir das fontes extraídas, 85 testes passaram e oito foram dispensados. A reconstrução de fontes e Linux produziu bytes idênticos. |
| [Grupos](../../ensaios/validar_retomada.py) e [auxiliar](../../ensaios/validar_auxiliar.py) | 20 cortes síncronos e assíncronos sem repetir chamadas simuladas. Após retomar o auxiliar, ler o resultado manteve a contagem em seis. A interface empacotada passou pelo grupo misto e pela retomada com correção e consolidação. |
| [Computador](../../ensaios/desktop/verificar_limites.py) e [VM](../../ensaios/desktop/provar_retomada053.py) | Painel em tela estreita, isolamento e pausa. Dois discos recuperados após corte. O resultado confirmado permaneceu e a consulta incerta não foi reenviada. |

A cópia limpa de `git archive a63f777` reproduziu os três ZIPs byte a byte com os insumos locais verificados. Nela também passaram os 16 testes de arquitetura e do executor mínimo.

| Pacote local | SHA-256 |
| --- | --- |
| WOLF-Desktop-054.zip | `786e437bc53af8fdf30153ab95ee7a1b231bfb7fc952b68ec98a5c4e836572a5` |
| WOLF-Linux-054.zip | `5caba21a1d3fbc79b9a6c45a642c63e05b15d38899f6a809bb3c73e653cdfbab` |
| WOLF-Fontes-054.zip | `ca8c4d8add2e4103a10cf7e553db3eddcf6bba59a1b3a92976c0d6cc79573f2f` |

## Reprodução

Na raiz, use um perfil descartável e destinos novos. A montagem Windows precisa dos [insumos indicados no guia](../instalacao-desktop.md#montagem). As provas de VM dependem da [preparação local](../pesquisa/linux053.md). Os comandos de Docker usam imagens previamente verificadas.

```powershell
python -IBS ensaios/verificar_estrutura.py
python -BS -m unittest tests.test_arquitetura tests.test_wolf_engine
$env:WOLF_TESTAR_TK="1"
python -BS -m unittest discover -s tests -t .
$env:WOLF_TESTE_DOCKER_LOCAL="1"
python -BS -m unittest tests.test_estacao052 tests.test_ambientes051
python -IBS ensaios/docker_001.py
python -IBS ensaios/validar.py
python -IBS scripts/desktop/empacotar.py WOLF-Desktop-054.zip
python -IBS scripts/desktop/empacotar_linux.py WOLF-Linux-054.zip
python -IBS scripts/desktop/empacotar_fontes.py WOLF-Fontes-054.zip
python -IBS ensaios/desktop/verificar.py WOLF-Desktop-053.zip WOLF-Desktop-054.zip
python -IBS ensaios/desktop/verificar_linux.py WOLF-Linux-054.zip --vm
python -IBS ensaios/validar_distribuicao.py
python -IBS ensaios/validar_estudio.py --misto
python -IBS ensaios/validar_retomada.py
python -IBS ensaios/validar_auxiliar.py
python -IBS ensaios/desktop/verificar_limites.py --computador
python -IBS ensaios/desktop/verificar_limites.py --vm
python -IBS ensaios/desktop/provar_retomada053.py
```

A migração do piloto 12 exige o PYZ original verificado em `ensaios/validar_distribuicao.py --anterior`. As edições 13 a 17 exigem os ZIPs originais em `ensaios/validar_candidato.py`. Esses ciclos históricos não foram repetidos. A validação em contêiner não comprova o comportamento em uma segunda estação física. Assinatura de distribuição, publicação de binários, uso de provedores reais e aceite de produção ficam fora desta prova.
