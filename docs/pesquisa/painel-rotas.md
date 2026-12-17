# Escolher a alternativa antes da primeira reserva

**WOLF 0.18.0 · 12/12/2026 · Dados sintéticos**

A supervisão pode escolher o provedor alternativo de um especialista antes da primeira reserva da etapa. A escolha vale para a rodada atual e é **irreversível**. Ela mantém a versão da equipe, a regra, a triagem e o prazo publicados. A escolha não executa o especialista nem consome saldo. Guarde uma cópia do projeto antes do primeiro redirecionamento. A partir dele, o projeto exige WOLF 0.18 ou posterior.

## Como usar

1. Em **Equipes**, confira se a [versão publicada](painel-times.md) tem uma alternativa para o especialista desejado. Publicar outra versão não altera uma rodada em andamento.
2. Em **Revisões → Abrir rodada**, confira o especialista atual. O painel mostra a origem e o destino da troca e a regra preservada. No projeto protegido, somente o supervisor vê **Usar alternativa**. Uma alternativa Hermes ACP exige a base histórica e o canal do laboratório habilitado.
3. Confira a rodada, a equipe, o executor previsto, a regra, o prazo e o saldo na confirmação. A opção padrão é recusar. Ao confirmar, a rodada continua pronta para execução. O cartão e o **Histórico** registram a decisão da supervisão. O histórico também indica a conta, se houver.
4. Para escolher separadamente a rota de Variação, o operador deve usar **Um passo** em Integridade. Depois, a supervisão pode voltar à rodada, usar **Atualizar** e decidir sobre Variação. **Processar** pode avançar por várias etapas e reservar Variação antes dessa segunda escolha.
5. Em **Tentativas**, confira o executor usado e o recibo. A execução de cada especialista consome uma tentativa. Com teto de duas tentativas, ainda é possível escolher uma alternativa para cada especialista antes da primeira reserva.

A [mesa](../../apps/desktop/mesa.py) envia o pedido visto, o número da rodada e o nome do especialista. A [fila](../../packages/orchestration/fila.py) confere as permissões. A [análise](../../packages/agents/analise.py) e o [controle de rotas](../../packages/agents/roteamento.py) conferem a etapa atual e a alternativa publicada. Após uma alteração concorrente, use **Atualizar** e verifique a decisão gravada. A janela não repete a operação com um pedido novo.

O controle distingue a escolha da supervisão de uma alternativa usada após tentativa. Quando a supervisão já escolheu a alternativa, o vencimento do prazo da tentativa bloqueia a rodada. Uma reserva sem recibo continua consumindo saldo. Após a resolução explícita de uma incerteza, só pode haver nova tentativa se houver saldo e limite, mantendo a rota escolhida.

## Prova reproduzível

No Windows com Python 3.12.10, execute na raiz do repositório.

```powershell
python -B -S -m unittest tests.test_painel_rotas tests.test_mesa tests.test_painel_times tests.test_painel_rodadas tests.test_painel_cobertura tests.test_painel_conferencia tests.test_painel_consultas
python -I -B -S ensaios/verificar_times.py
python -I -B -S ensaios/verificar_rotas.py
```

Os [seis testes de rotas](../../tests/test_painel_rotas.py) e os 53 testes relacionados passaram. O [roteiro anterior de equipes](../../ensaios/verificar_times.py) também passou. O [novo roteiro](../../ensaios/verificar_rotas.py) passou novamente com a versão final do `WOLF.pyzw` de SHA-256 `11b41c63410c3f326984c6d3e97a568995a0c63dc1d72964a4d95b70818af42d`. A interface Tk foi aberta oculta em outro processo com perfil temporário.

A preparação criou três relatórios sintéticos aprovados e uma equipe com teto de duas tentativas. Um canal de teste permitiu publicar o perfil inicial com Hermes e criar a rodada. A janela abriu sem esse canal. O auditor e o operador não tinham o botão de troca. A recusa da confirmação e o vencimento da sessão durante outra confirmação preservaram o pedido de origem. Ao expirar a sessão, a tela fechou e a central ficou sem dados visíveis.

| Momento | Próxima execução | Saldo | Reservas já feitas |
| --- | --- | ---: | ---: |
| Abertura | Integridade via Hermes ACP, canal desativado | 2 | 0 |
| Primeira escolha confirmada | Integridade no WOLF local, regra Cadastro | 2 | 0 |
| Após Um passo | Variação via ACP simulado | 1 | 1 |
| Segunda escolha confirmada | Variação no WOLF local, regra Limiar | 1 | 1 |
| Após Processar | Revisão humana pendente | 0 | 2 |

Outra instância da fila confirmou as escolhas antes de processar. Ao final havia dois recibos locais, as mesmas regras e dois registros de supervisão. A revisão não fez novas leituras das fontes nem chamadas externas. A prova não iniciou o Hermes real, não usou credenciais externas e não avaliou a aparência em monitores físicos. A simulação de expiração e o fechamento da janela não demonstram recuperação de uma interrupção durante o commit.

## Exercício portátil de provedores

Abra **Abrir provedores.cmd → Revisões → Abrir rodada**. Integridade já usou uma das duas tentativas. Antes de processar, confira o pedido sobre o SKU-006 em **Consultas**. Escolha **Usar alternativa** para trocar Variação de ACP simulado para execução no aplicativo, mantendo a regra Robusto. Confirme, feche e reabra a rodada. Em **Histórico**, confira a decisão da supervisão. Clique em **Processar** e reveja **Tentativas** e **Consultas**.

A fase de provedores do [verificador portátil](../../ensaios/verificar_portatil.py) passou isoladamente em uma cópia temporária dos 13 arquivos de dados produzidos pelo [gerador](../../ensaios/empacotar_portatil.py) com o aplicativo final. A recusa da confirmação manteve o pedido inicial. A confirmação preservou o primeiro recibo e o saldo. Após a reabertura, o processamento deixou cinco achados, dois recibos locais e uma resposta sobre a queda de 8 para 2 do SKU-006. Esse ensaio isolado abrange só o exercício de provedores.
