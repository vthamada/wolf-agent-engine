# Equipes de revisão por projeto

O [painel de equipes](../../apps/desktop/painel_times.py) do WOLF 0.5.0 fica em **Equipes**. Selecione uma linha para consultar a versão vigente, os dois perfis e o limite de tentativas. Qualquer conta ativa pode consultar. Em projeto protegido, só o gestor publica. Em projeto aberto, a publicação dispensa conta.

## Publicar e revisar

1. Escolha **Nova equipe** e dê um nome de até 32 caracteres (a–z, 0–9 e hífen), começando por letra ou número. Escolha a execução principal, a regra, uma alternativa opcional e o prazo de cada especialista.
2. Selecione **Salvar equipe**. **A primeira publicação torna o catálogo obrigatório para novas rodadas e o índice passa a exigir a central 0.5 ou mais recente.** A janela pede confirmação e preserva o acesso às rodadas anteriores.
3. Para alterar uma equipe, selecione-a e use **Editar** e **Salvar nova versão**. Se outra pessoa publicou alterações, cancele a edição e confira a versão vigente. **Nova equipe** mantém o cadastro anterior e começa outra sequência na versão 1.
4. Na [mesa de revisão](../../apps/desktop/mesa.py), escolha uma equipe publicada para analisar dois relatórios aprovados. A versão fica fixa durante a rodada. Após **Processar**, confira a aba **Tentativas** antes da decisão humana.

## Critérios e custos

Os [especialistas](../../extensions/local/analistas.py) aplicam regras locais. Em **Integridade**, Cobertura destaca saídas, falhas e ausências. Cadastro também sinaliza identificadores novos com valor. Em **Variação**, Limiar sinaliza movimentos de pelo menos 50% e Robusto compara a mudança com o padrão do lote. Ambos verificam transições de zero e mudanças de sinal em pares de valores conhecidos.

Escolha **No aplicativo**, **Processo separado** ou **ACP simulado**. O último usa um [agente local de teste](../../packages/providers/acp.py) via entrada e saída padrão. O cadastro não executa especialistas. Durante a revisão, cada tentativa reservada consome uma unidade local. O prazo é de 1 a 60 segundos por tentativa. A alternativa precisa usar outra execução e conserva a regra. Nenhuma opção usa API externa.

| Teto da rodada | Saldo para repetir após reservar uma tentativa por especialista |
| --- | --- |
| 2 | Nenhuma repetição. |
| 3 | Uma repetição entre as duas etapas. |
| 4 | Até uma repetição por etapa. |

O [controle da rodada](../../packages/agents/roteamento.py) preserva saldo para o próximo especialista. A troca automática depende de prazo excedido, alternativa configurada e saldo. Resposta rejeitada bloqueia a rodada. Uma reserva sem recibo exige supervisão e continua contando no custo.

## Verificação em 12/12/2026

Em cópia temporária no Windows, com Python 3.12.10, SQLite 3.49.1 e contas sintéticas, os seis [testes sem Tk](../../tests/test_painel_times.py) passaram. Eles verificam escolhas, limites, permissões, projeto, criação e atualização concorrente. O [roteiro com Tk oculto](../../ensaios/verificar_times.py) também passou. Para repetir na raiz da cópia, sem credenciais, execute os dois comandos.

```powershell
python -E -s -B -S -m unittest -v tests.test_painel_times
python -I -B -S ensaios/verificar_times.py
```

O roteiro recusou a primeira confirmação sem criar o catálogo, publicou duas equipes, rejeitou uma edição desatualizada e conferiu a consulta do auditor. O operador escolheu a versão 3 da equipe para comparar o [catálogo inicial](../../fixtures/catalogo-exemplo.csv) e o [catálogo revisado](../../fixtures/catalogo-revisao.csv). O gestor publicou a versão 4 antes do processamento. A aba mostrou duas tentativas confirmadas da versão 3, uma por ACP simulado com Cadastro e outra no aplicativo com Limiar. A rodada aguardou revisão humana com dois pareceres, zero novas leituras e zero chamadas externas.

Em **Revisões → Consumo**, o teste também conferiu os registros de execução de cada especialista. A aparência em diferentes telas, a interoperabilidade com agentes externos e o custo de provedores reais ficaram fora do ensaio.
