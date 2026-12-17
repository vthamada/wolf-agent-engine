# Triagem local na mesa de revisão

**Proposta · 12/12/2026 · WOLF 0.8.0**

## Quando usar

A triagem sugere por onde começar a revisão de uma lista de achados. O responsável pela decisão continua conferindo a lista completa. Uma prioridade normal não garante que um item esteja correto.

O [painel de equipes](../../apps/desktop/painel_times.py) permite escolhas independentes para Integridade e Variação. A configuração é opcional e começa desativada. Os métodos são locais, usam dados sintéticos e dispensam contas de IA ou rede.

| Opção | Significado |
| --- | --- |
| Desativada | Preserva o perfil sem classificador. |
| Regra de impacto | Destaca uma falha atual, a perda de um valor conhecido, a passagem para zero, a troca de sinal ou uma queda de pelo menos 70%. |
| Bayes · Padrão ou Cauteloso | Aplica Bayes ingênuo aos atributos do achado. O modo cauteloso exige evidência maior para sugerir prioridade alta. |
| Vizinhos · k=3 ou k=5 | Compara o achado com exemplos sintéticos e pondera empates entre os vizinhos mais próximos. |

Os [métodos de triagem](../../extensions/local/triagem.py) atuam depois das regras de análise. A escolha de ACP simulado, processo separado ou execução no aplicativo define onde o especialista prepara o parecer. O WOLF realiza a classificação local sobre os achados desse parecer. Mudar o executor de uma tentativa não troca o método de triagem da rodada.

## Publicar e revisar

1. [Guarde uma cópia do projeto](../recuperacao.md). No painel **Equipes**, escolha **Nova equipe** ou **Editar**. Defina a execução, a regra e a alternativa de cada especialista. Na faixa **Triagem local**, selecione um método para cada etapa que deseja classificar.
2. Ao publicar com triagem, a central pede confirmação com **Não** selecionado. Recusar preserva a versão vigente. Confirmar a publicação exige o WOLF 0.8 ou posterior para reabrir o projeto. Mesmo sem triagem, a primeira reserva criada pela 0.8 também exige o novo formato. Uma rodada em andamento continua usando a versão original da equipe.
3. Inicie uma revisão com a equipe publicada. A [mesa](../../apps/desktop/mesa.py) mostra a configuração por especialista. Após o processamento, **Achados** conserva a ordem original. A aba **Triagem** aparece quando ao menos um método está ativo e usa a [mesma ordenação do terminal](../../packages/orchestration/prioridades.py). As prioridades altas aparecem primeiro. Os demais itens, inclusive os manuais, conservam sua ordem relativa.
4. Confira a contagem de prioridades altas entre os itens classificados e o total sem triagem. A inclusão de um achado pelo supervisor aparece como **Sem triagem**. Um especialista sem método ativo também pode apresentar achados nessa situação. Nenhuma dessas ausências equivale à classificação **Normal**.
5. Em **Tentativas**, selecione a linha para conferir o executor, o método local, o recibo e as contagens. A regra de impacto é uma política explícita. O modelo do servidor Hermes nos ensaios de laboratório é uma informação separada. **Revisões → Consumo** agrupa os resultados das tentativas.

Se o classificador falhar ou o prazo restante da etapa acabar, o painel informa a etapa afetada e mantém o parecer. A aba Triagem exibe os achados sem classificação confirmada. A pessoa responsável precisa conferir esses itens. Uma falha durante a produção do próprio parecer continua sujeita às [regras de recuperação da execução](../decisoes/010-execucao.md#como-tratar-uma-interrupção).

## Verificação

Em uma cópia temporária no Windows, passaram 25 testes de [mesa](../../tests/test_mesa.py), [equipes](../../tests/test_painel_times.py) e [consultas](../../tests/test_painel_consultas.py), sem interface gráfica. Os roteiros complementares de Tk verificam a [publicação e a escolha dos modelos](../../ensaios/verificar_times.py) e a [retomada de uma revisão com base](../../ensaios/verificar_consultas.py). O último também confere a inclusão de um achado manual e simula uma perda de prazo da triagem.

Os dois roteiros passaram no Windows com Tk em janela oculta. Também passaram as verificações de acessos e da janela principal. Em uma cópia da demonstração empacotada, a consulta pendente terminou com cinco achados e uma tentativa disponível. O projeto de treino inicial permaneceu intacto. A [decisão 011](../decisoes/011-triagem.md) identifica a distribuição e as demais provas.

Use uma cópia descartável com Python 3.12 e Tk. O último comando exige uma pasta de treino nova, fora do repositório.

```powershell
python -E -s -B -S -m unittest -v tests.test_mesa tests.test_painel_times tests.test_painel_consultas
python -I -B -S ensaios/verificar_times.py
python -I -B -S ensaios/verificar_consultas.py
$pasta = Join-Path ([IO.Path]::GetTempPath()) ("wolf-treino-" + [guid]::NewGuid().ToString("N"))
python -I -B -S ensaios/preparar_demonstracao.py $pasta --verificar-janela
```
