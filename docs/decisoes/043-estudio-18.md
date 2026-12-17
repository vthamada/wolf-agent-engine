# 043 · Operação por projeto no WOLF Estúdio 18

16/12/2026 · Proposta em homologação · Base `ec2b09e` · [Guia](../guia-estudio.md#empresa-no-estúdio-18) · [Roadmap](../roadmap.md) · [Edição anterior](042-estudio-17.md)

## Alcance da liberação

Em **Empresa → Homologação**, preparar uma avaliação empresarial suspende os novos despachos protegidos do projeto. A [política de operação](../../packages/enterprise/implantacao.py) registra a exigência no índice antes do evento no diário. Se o evento falhar ou o diário voltar a uma decisão antiga, o envio fica bloqueado. Preserve os dois arquivos juntos. Use projeto separado para treinamento. Um projeto que aderiu à avaliação empresarial não pode retornar ao treino. Projetos sem essa adesão mantêm as regras de conta e aprovação existentes.

A decisão de aceitar e a seleção dos operadores são ações separadas. Em [Operação](../../apps/studio/web/operacao.js), apenas o supervisor designado pode liberar a etapa aceita, uma vez. O limite é o percentual da etapa sobre os operadores ativos, arredondado para baixo. Com dois operadores, 50% permite selecionar um. Com um operador, 50% não permite selecionar ninguém. Mudanças no cadastro, incidente ou nova etapa exigem reavaliação. O controle se aplica por organização e projeto.

O [livro](../../packages/providers/contas.py) verifica a permissão na reserva e no despacho. A [última conferência](../../packages/orchestration/despacho.py) ocorre antes do envio. Suspender impede novos envios. Uma chamada já entregue ao cliente pode terminar. Concilie os recibos antes de tentar novamente. Os controles não desligam agendas ou clientes independentes. O alerta na tela é local e depende de atualização. Não ativamos serviço, plantão, notificação externa ou tráfego de produção.

## Critérios em acompanhamento

| Item | Evidência nesta edição | Falta para encerrar |
| --- | --- | --- |
| 17.3 | [Nove cortes reais do processo](../pesquisa/recuperacao18.md) com relógio e inicialização simulados. Oito entregas, uma falha explícita, saldo 14. A última retomada não chamou a fonte. | Reiniciar o Windows no prazo de uma preparação nova e conferir o mesmo marco protegido. A preparação antiga expirou. |
| 18.1 | [Contas](../pesquisa/contas18.md) vinculadas por agente. Dois diagnósticos por provedor confirmaram modalidade e identidade consistente em cada cliente. Codex informou nove modelos e uma janela de uso. Claude Code disponibilizou três opções locais sem percentual de franquia. | Confirmar elegibilidade e autorização empresarial de uso pelo titular e validar o vínculo na organização. Antigravity permanece fora do despacho protegido. |
| 18.2 | Até 32 observações protegidas por projeto. Percentuais ficam ocultos após cinco minutos ou indício de novo uso. Limites locais compartilhados pelo livro. | Confrontar extratos e disputar o mesmo limite em estações distintas. |
| 18.4 | Comparação abaixo e [contratos simulados](../../tests/test_contratos_ia.py). | Prova comercial depende de autorização e teto próprios. A opção atual é usar assinaturas. |
| 19.3 | [Percurso do operador](../pesquisa/diario18.md) retoma cinco etapas após novo login e registra tempo, erros e dificuldades. | Observar o percurso realizado por uma pessoa. |
| 20.4 | A [restauração](../pesquisa/recuperacao18.md) verifica histórico, acessos, nota e recibo antes de publicar o destino. Rejeitou a mesma estação. | Medir restauração em outra estação Windows autorizada, ainda indisponível. |
| 21.4 | Prévia da avaliação vinculada ao relatório do piloto. A [Olist](040-estudio-15.md) continua como referência. Custo ausente e zero produzem confirmações distintas. | Conferência humana, métricas de erro e tempo, custo e decisão do responsável. |
| 22.3 | [Testes](../../tests/test_implantacao.py) de bloqueio, mudança de equipe e incidentes, com metas locais. | Definir plantão e validar alertas, disponibilidade, carga, perdas e tempo de recuperação no ambiente operacional. |
| 22.4 | Etapas sintéticas de 50% e 100%. O aceite sozinho não permite despachar. | Treinamento real, suporte, autorização, acompanhamento e aceite operacional por etapa. |
| E21 | A triagem sintética rejeitou treino com uma única classe. A candidata com diversidade e ganho foi encaminhada à revisão sem ativação. | Referência humana autorizada com classes suficientes, ganho confirmado e avaliação independente. |

A [sonda](../../packages/providers/assinaturas.py) e o [adaptador do Claude Code](../../packages/providers/claude.py) usaram os clientes oficiais sem enviar solicitações de inferência. A comparação de identidade ocorreu em memória. O diagnóstico não comprova autorização da empresa, titularidade jurídica ou consumo faturado. Nenhum saldo, conversa ou credencial integra o pacote.

## Regressão da Issue 1 e comparação de executores

Repetimos os seis critérios com a [mesma entrada](../../fixtures/estudo-001.json), [controlador](../../ensaios/hermes_001/comparar.py) e [ambiente da edição 16](../pesquisa/hermes16.md). Docker Linux 29.8.1, Python 3.14.10, SQLite 3.46.1, Hermes 1.0.2 em `750c82d`, 76 wheels verificadas, execução isolada sem rede, provedor simulado. A instalação editável Windows 0.7.0 recebeu só inspeção estática do mapeamento corrigido, executor e adaptação de memória.

| Medida | Executor mínimo A | Hermes com reserva BR |
| --- | --- | --- |
| Três repetições com falha transitória | 11 leituras por execução, sem releitura de confirmado | 11 leituras por execução, sem releitura de confirmado |
| Mediana da soma dos tempos de cada execução e maior pico | 2.098 ms e 26.444 KiB | 42.553 ms e 205.776 KiB |
| Reenvio após conclusão | Nenhuma leitura | Nenhuma leitura |
| Corte antes e depois do commit | 11 e 10 leituras totais | 11 e 10 leituras totais |
| Corte antes de persistir o 429, segundos simulados das tentativas | 0, 4 e 7 | 0, 7 e 10 |
| Perda da tentativa final | 0, 3 e 6, parcial | 0, 3 e 6, parcial |

O conector recusou operações indevidas em ambos. Após o commit a retomada começou em i06. Antes do commit, i05 ainda não estava confirmado. A reserva protege o limite mesmo com perda do último resultado. Os tempos variam com carga e inicialização e não incluem inferência comercial. Mantemos a [decisão 001](001-executor.md) como proposta e A como padrão.

Na [soma via ferramenta](../../ensaios/hermes_001/soma.py), Hermes concluiu 3/3 com uma chamada da ferramenta e dois turnos simulados por caso, em 5.153,39, 74,29 e 78,24 ms respectivamente. O cálculo direto acertou 3/3 em 4,7 a 6,3 µs. O [Ollama local](../pesquisa/executor15.md) 0.40.22 com `qwen3:4b-instruct` excedeu o prazo na primeira execução. Na repetição, houve 0/3 acertos livres e 0/3 com formato inteiro, 200 tokens de entrada e 18 de saída no total. Os seis resultados eram inteiros incorretos. Não atribuir o desempenho de uma ferramenta com provedor simulado a um modelo. Usar cálculo determinístico para somas. Não há custo monetário aferido.

## Reprodução

Windows, Python 3.12.10, Node 25.9.0, Edge com perfil temporário e PowerShell 7.7. Clientes simulados nas suítes. Para o Hermes, siga o preparo da edição 16. A prova local exige [origem e licença do modelo](../pesquisa/contas15.md#modelo-local) e cópia isolada.

```powershell
python -E -s -B -S -m unittest tests.test_wolf_engine tests.test_continuidade tests.test_protecao_missao
python -E -s -B -S -m unittest tests.test_implantacao tests.test_contratos_ia
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes A BR
python -I -B -S ensaios/hermes_001/comparar.py --archive $arquivo --modes A BR --loss-only
python -I -B -S ensaios/hermes_001/soma.py $arquivo
python -I -B -S ensaios/prova_executor15.py --modelos $pasta --executavel $exe --sha256 $soma
python -I -B -S ensaios/validar_estudio.py --empresa
python -I -B -S ensaios/validar_candidato.py $zipOriginal
./ensaios/distribuir_homologacao.ps1 -Destino $pastaNova
./ensaios/validar_assinatura.ps1 -Pasta $pastaNova
```

Passaram os 25 testes do primeiro grupo e os 13 do segundo. As cinco migrações de ida e volta com originais 13 a 17 preservaram tentativa, nota, conversa e fila sintéticas. A pasta empresarial permanece separada. O [inventário](../../ensaios/liberar_estudio.py) identifica a revisão testada e o pacote. A chave efêmera serve para homologação local e deve ser conferida por canal independente antes da distribuição.
