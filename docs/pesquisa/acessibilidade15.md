# Navegação e acessibilidade do Estúdio 15

**14/12/2026 · Base 94a411d · Windows, Edge em perfil temporário, Python 3.12.10 e Node local**
[Roadmap 19](../roadmap.md#versão-19) · [Interface](../../apps/studio/web/app.js) · [Estilos](../../apps/studio/web/estilo.css) · [Evolution](../../apps/studio/web/laboratorio.js) · [Verificações](../../ensaios/estudio.cjs)

O menu identifica a página atual e o estado expandido ou recolhido de cada painel. O conteúdo principal tem nome acessível. As abas do Evolution recuperam o foco ao trocar de área. Trocar o tema mantém o foco no botão. Se uma nova renderização remover o controle ativo, o foco volta ao conteúdo quando o navegador perder o alvo. O foco fica visível nos campos de edição. Os estilos aceitam preferência por movimento reduzido e cores forçadas.

Antes, a mensagem de falha de conexão podia ficar atrás de um diálogo modal. Agora o painel de reconexão passa para o próprio diálogo. O botão **Verificar conexão** consulta a presença local. Em caso de sucesso, o usuário recebe a confirmação de que nenhuma ação foi reenviada. O botão de fechar recebe o foco. Fora de um diálogo, o foco volta à ação de consulta ou ao conteúdo.

## Procedimento

```powershell
python -I -B -S ensaios/validar_estudio.py
python -I -B -S ensaios/validar_estudio.py --conversas
python -I -B -S ensaios/validar_estudio.py --livre
python -I -B -S ensaios/validar_estudio.py --misto
python -I -B -S ensaios/validar_estudio.py --evolution
```

O [validador](../../ensaios/validar_estudio.py) monta o aplicativo e substitui os três clientes. Cada execução usa dados sintéticos e uma pasta temporária independente. O ensaio usa eventos de teclado do navegador para abrir o menu com Enter, fechá-lo com Esc, verificar o foco, abrir a busca por Ctrl K e alternar o tema. A desconexão simulada na busca deve exibir um aviso dentro do diálogo e permitir reconexão por teclado. O caso Evolution também verifica a recuperação da tela pendente sem retransmitir a operação.

O ensaio verifica nove pares de cores em cada tema. Para as combinações selecionadas de texto e fundo, exige razão de contraste de pelo menos 4,5 para 1. Nas telas compactas, verifica a largura do documento, das áreas de rolagem principal, do cabeçalho de missão, dos controles inferiores e dos diálogos abertos em 320 e 390 pixels. As verificações cobrem o fluxo principal, conversas, conversa livre, coordenação mista e Evolution. O conjunto também percorre janelas de 1280 e 1440 pixels no fluxo principal.

## Evidências

| Percurso | Verificações com sucesso | Montagem |
| --- | ---: | --- |
| Principal | 109 | A |
| Conversas | 35 | A |
| Livre | 31 | A |
| Misto | 59 | A |
| Evolution | 44 | B |

Montagem A · SHA-256 do aplicativo `9c39a9bf5ad8d7fdddc64685a310c2493c8e14be6e0f30f2bf7fbcd305bb4d7b`

Montagem B · SHA-256 do aplicativo `7758f71c3f93a6fd5417df2f13a5facbaec57a6ff45c629dc7b63e4ff825bffd`

Os cinco percursos somam 278 verificações, com repetições entre cenários. A interface permaneceu igual nessas execuções. O empacotamento mudou durante o trabalho paralelo. Uma rodada preliminar com três processos de navegador falhou ao observar o estado de espera 429. A repetição passou com a mesma asserção de espera, preservação do rascunho e retomada. A causa do resultado intermitente não foi isolada.

Esses resultados valem para os caminhos e as combinações de cores observados. As verificações não cobrem cada elemento nem simulam um leitor de tela, ampliação pelo sistema, navegação humana ou todos os dispositivos. Não constituem certificação de acessibilidade. A avaliação com operadores continua no item 19.3.
