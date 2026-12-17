# Hermes por especialista na central de missões

**Proposta · WOLF 0.10.0 · 12/12/2026**

A [central](../../apps/desktop/janela.py) recebe um canal opcional do lançador do laboratório. A [fila](../../packages/orchestration/fila.py) informa se esse canal está disponível. O banco guarda as escolhas da equipe e as evidências de execução. Abrir um projeto salvo não instala dependências nem autoriza a execução do Hermes.

## Como configurar uma rodada

1. Use `Abrir laboratorio.cmd` no pacote separado do laboratório. O título da janela deve indicar **Laboratório Hermes**. Trabalhe somente com os relatórios sintéticos do ensaio. Consulte as condições de preparo da [ponte do laboratório](ponte-hermes.md).
2. Em **Equipes → Nova equipe**, escolha a execução principal e a alternativa de cada especialista. **No aplicativo** e **Processo separado** usam as regras do WOLF. **ACP simulado** usa o servidor de teste do WOLF. **Hermes ACP** usa o servidor Hermes Agent com o modelo simulado `custom:synthetic`. A interface não aceita comandos de inicialização, chaves, endereços ou nomes livres de modelo.
3. Confira as regras, os prazos e o [saldo de tentativas](painel-times.md). A alternativa deve diferir da execução principal. Guarde uma cópia antes de publicar. **Uma equipe com Hermes, mesmo só como alternativa, exige o WOLF 0.10 ou posterior a partir da publicação.** O [painel de equipes](../../apps/desktop/painel_times.py) pede confirmação com recusa por padrão.
4. Compare dois relatórios aprovados e escolha **Analisar em equipe**. Selecione a equipe e uma **base histórica** aprovada do mesmo tipo. Confira a ordem dos três relatórios antes de iniciar. Sem uma base, a [mesa](../../apps/desktop/mesa.py) desabilita a criação e orienta a aprovar o terceiro relatório.
5. Use **Um passo** ou **Processar** e confira **Tentativas**. A [identidade da execução](../../packages/core/execucao.py) separa o executor `hermes-acp`, a revisão `750c82d8c6ea29fe0d431cd71d4baef86692eb64` e o modelo simulado. A triagem, quando configurada, aparece em linha própria com o método local. A aprovação continua a cargo da supervisão.

Em equipes sem Hermes, publicar a triagem exige pelo menos a versão 0.8. Uma primeira marca de conferência em uma revisão antiga já pronta exige pelo menos a 0.9. Fazer uma nova reserva de equipe no WOLF 0.10 exige a 0.10 nas próximas aberturas. Consulte os [formatos de índice e a migração](ensaio-hermes-nativo.md).

## Reabrir sem o canal

O canal acompanha apenas a raiz, a organização e o projeto iniciais. A troca de organização ou projeto o desativa. Voltar ao escopo inicial na mesma raiz o recupera. Restaurar uma cópia em outra pasta descarta o canal na sessão, mesmo quando o nome do projeto é o mesmo.

| Situação no kit padrão | Ação disponível para a conta autorizada |
| --- | --- |
| Equipe salva com Hermes | Consultar os perfis. Para publicar outra versão aqui, substituir todas as escolhas Hermes. |
| Nova rodada com a equipe Hermes | Reabrir no laboratório com canal e base histórica. |
| Rodada mista com a próxima etapa local | Usar **Um passo**. A mesa limita o avanço para evitar uma parada parcial em **Processar**. |
| Próxima etapa no Hermes | A mesa desabilita os dois botões de avanço. A [análise](../../packages/agents/analise.py) recusa a tentativa antes da reserva. |
| Reserva incerta ou pareceres já recebidos | Resolver a reserva, consolidar os pareceres disponíveis quando ambos estiverem prontos, conferir ou aprovar conforme o estado da rodada. |

## Verificação reproduzível

Em uma cópia descartável no Windows com Python 3.12.10, diretórios de perfil temporários, sem credenciais, execute na raiz da cópia os seguintes comandos.

```powershell
python -E -s -B -S -m unittest tests.test_mesa tests.test_painel_times tests.test_painel_consultas tests.test_painel_conferencia
python -I -B -S ensaios/verificar_times.py
python -I -B -S ensaios/verificar_consultas.py
python -I -B -S ensaios/verificar_janela.py
```

Passaram os 34 testes de controle e os três roteiros com Tk oculto. O [ensaio de equipes](../../ensaios/verificar_times.py) usou os catálogos sintéticos [base](../../fixtures/catalogo-base.csv), [exemplo](../../fixtures/catalogo-exemplo.csv) e [revisão](../../fixtures/catalogo-revisao.csv). A primeira recusa preservou o catálogo vazio. A criação ficou bloqueada até a escolha da base. Ao reabrir o mesmo banco sem canal, Integridade avançou no aplicativo e Variação aguardou o laboratório. Outra abertura com o canal preservou a primeira tentativa inteira. Houve **uma chamada em memória** para Variação com uma consulta histórica. A aba de tentativas exibiu o modelo simulado e a triagem Vizinhos com k igual a 3. A restauração em outra raiz e a aprovação mantiveram o contador em uma chamada.

O ensaio também verificou a troca de organização e projeto. Os roteiros de [consultas](../../ensaios/verificar_consultas.py) e da [janela principal](../../ensaios/verificar_janela.py) verificaram a compatibilidade com o fluxo sem Hermes. O transporte do teste de interface foi uma função em memória. A inicialização do servidor e a interrupção de contêineres pertencem aos [ensaios independentes do Hermes](ensaio-hermes-nativo.md). O teste de interface não mede inferência paga, qualidade de um modelo externo ou aparência em diferentes monitores.
