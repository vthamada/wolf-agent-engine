# Decisão 005 · Revisão de mudanças por especialistas locais

**Estado — proposta** · 12/12/2026 · WOLF 0.3.1 · [Issue #1](../estudo-001.md) · [Decisão anterior](004-central-local.md)

## O que mudou

Na [equipe simulada](../pesquisa/equipe.md) o coordenador já separava as referências com falha e ausência antes de pedir as respostas. O ensaio comprovou as transferências, mas não encontrou problemas adicionais. A [mesa de revisão](../pesquisa/mesa.md) usa dois relatórios aprovados para responder a perguntas novas. Quais itens desapareceram, quais ficaram sem valor e quais mudanças numéricas precisam de investigação?

Manter o executor A para a consulta. Tornar a revisão opcional, com dois especialistas de regras e estatística. Fixar os perfis por rodada, verificar as entregas e aguardar aprovação humana. Uma única chamada do operador pode executar os dois pareceres e a consolidação em sequência. Cada etapa concluída pode ser retomada de forma independente. A [lista de revisões](../../apps/desktop/mesa.py) mostra as pendentes primeiro e permite recuperar uma exportação antiga.

- O [coordenador](../../packages/agents/analise.py) vincula a rodada ao par ordenado de relatórios no mesmo projeto. Guarda somente referências internas e motivos nos pareceres. Cada decisão depende da revisão exibida. Uma rodada nova mantém as anteriores.
- O [especialista de integridade](../../extensions/local/analistas.py) recebe referências e qualidades, sem os números. O especialista de variação recebe apenas os pares de números conhecidos. A opção de [processo separado](../pesquisa/processo.md) usa um diretório descartável, ambiente reduzido, protocolo limitado, prazo de execução e código local fixo.
- O [fluxo da missão](../../packages/missions/fluxo.py) confere os resultados consolidados contra a entrada e as tentativas gravadas. Uma alteração posterior não herda a aprovação anterior. O resumo não autentica o operador e não impede uma pessoa com acesso de escrita de substituir todo o estado.
- O supervisor pode abrir **Outras mudanças** e incluir uma diferença no relatório sem apagar achados automáticos. Pode desfazer a inclusão enquanto a revisão estiver válida. A seleção altera o pedido que deve ser aprovado. A [exportação](../../packages/core/arquivos.py) registra a etapa `supervisor` nas inclusões humanas. O histórico da rodada não contém os IDs originais dos itens.
- A análise usa regras explícitas, sem LLM ou sistemas externos. Uma queda antes de salvar o resultado pode repetir o cálculo local. Para uma operação faturável ou com efeito externo, a ausência do recibo exigiria tratamento próprio. O [ensaio de reconciliação](../pesquisa/reconciliacao.md) continua separado.

## O que os testes de qualidade permitem concluir

A [avaliação inicial](../pesquisa/analistas.md) usou 81 referências e 33 eventos marcados. A triagem de um lote encontrou 9, o padrão cobertura e robusto encontrou 25 e a combinação cadastro e robusto encontrou 28. Comparar uma versão com duas introduz uma vantagem de informação. Por isso fizemos uma segunda série com as mesmas duas versões em todos os tratamentos.

O [segundo verificador](../../ensaios/avaliar_revisoes.py) gerou quatro grupos de 200 IDs em memória. Por grupo, 160 movimentos seguem um padrão usual e 40 eventos foram inseridos pelo verificador. Os rótulos não são enviados aos especialistas. A referência completa é o conjunto de todas as mudanças. As outras duas alternativas aplicam cadastro e, respectivamente, limiar fixo ou análise robusta. Os números de cada célula indicam **acertos / alertas indevidos / omissões**.

| Grupo | Todas as mudanças | Cadastro e limiar | Cadastro e robusto |
| --- | ---: | ---: | ---: |
| Estável | 40 / 144 / 0 | 28 / 0 / 12 | 40 / 0 / 0 |
| Movimento coletivo | 40 / 160 / 0 | 28 / 160 / 12 | 38 / 0 / 2 |
| Disperso | 40 / 159 / 0 | 28 / 0 / 12 | 20 / 0 / 20 |
| Dois padrões misturados | 40 / 147 / 0 | 28 / 80 / 12 | 20 / 0 / 20 |
| **Total** | **160 / 610 / 0** | **112 / 240 / 48** | **118 / 0 / 42** |

A comparação completa mostrou 770 mudanças. A seleção robusta destacou 118 delas e deixou 652 para inspeção na aba complementar, incluindo 42 eventos do gabarito. O verificador confirmou a igualdade entre a aba complementar e a diferença de conjuntos em todos os tratamentos com especialistas. A execução do cálculo robusto em outro processo produziu os mesmos achados do cálculo direto. Os perfis de execução diferem em custo e capacidade de interromper um processo.

**Decisão de operação.** Exibir tanto os alertas quanto as mudanças restantes. Quando o custo de perder um evento for alto, conferir a comparação inteira. Não usar a ausência de alerta para aprovar automaticamente um item. A análise robusta teve mais omissões que o limiar nos grupos disperso e misto. Em alguns casos um movimento inserido tem o mesmo valor de uma variação habitual. Esses dados sintéticos não permitem inferir a intenção comercial, a qualidade de um modelo de IA ou uma vantagem geral da arquitetura multiagente.

## Reprodução e evidência

Use uma cópia local descartável sem credenciais e Python 3.12. O verificador dos especialistas usa SQLite em memória. O teste gráfico usa o Tk. A suíte e os cortes usam a imagem local de Python 3.12.12 indicada em [validar.py](../../ensaios/validar.py), sem rede, com 1 CPU, 128 MiB e usuário sem privilégios.

```powershell
python -I -B -S ensaios/avaliar_revisoes.py
python -I -B -S ensaios/verificar_janela.py
python -I -B -S ensaios/validar.py --comparar
python -I -B -S ensaios/cortes_missao.py
python -I -B -S ensaios/cortes_central.py
python -I -B -S ensaios/cortes_analise.py
```

A suíte de 145 testes passou em 80,542 s no contêiner com SQLite 3.46.1. As 18 rodadas da comparação da missão original mantiveram 11 leituras e duas intervenções por execução. Os [testes da revisão](../../tests/test_analise.py) cobriram prazo, mudança do pedido, inclusão manual, interrupções antes e depois do commit de inclusão, adulteração de resultados, acesso entre projetos e recuperação sem repetir o cálculo.

Na versão 0.3.1, repetimos os [dez cortes de missão](../../ensaios/cortes_missao.py) e os [seis cortes da central](../../ensaios/cortes_central.py). A contagem de leituras permaneceu em 11 no corte antes do commit de valor e 10 após o commit. No caso do 429 permanente na central, houve 12 consultas no total e três tentativas do item. A interrupção antes do recibo da revisão simulada deixou o estado incerto nas duas rotas, conforme previsto.

Nos [oito cortes da nova análise](../pesquisa/cortes-analise.md), cada cenário voltou no mesmo volume após SIGKILL, com outro contêiner. Nenhum parecer confirmado foi recalculado. Só os cálculos interrompidos antes do próprio commit precisaram ser refeitos. A retomada nunca aprovou em nome do supervisor. A prova usa decisões programadas pelo verificador.

No Windows com Python 3.12.10, SQLite 3.49.1 e Tk 8.6, a [verificação gráfica](../../ensaios/verificar_janela.py) carregou os módulos do pacote final. Incluiu reabrir a primeira etapa, incluir e retirar uma mudança, aprovar e exportar, cancelar a rodada seguinte, reexportar a anterior, comparar os arquivos e restaurar a cópia. O roteiro acionou botões reais com seleção de arquivos e confirmações simuladas.

O [teste de migração](../../ensaios/migracao_local.py) exige o arquivo `WOLF.pyzw` da distribuição 0.2.0 identificada no script. Execute `python -I -B -S ensaios/migracao_local.py ANTERIOR.pyzw` com esse arquivo. Ele criou uma missão aprovada e outra autorizada na versão anterior. Tanto a abertura direta quanto a restauração da cópia pela 0.3.1 preservaram a decisão e o pedido anterior. O teste removeu os CSV de entrada antes de retomar, completou as dez leituras do segundo lote e produziu os quatro achados esperados. A prova não cobre retorno à versão antiga após criar revisões.

A distribuição requer Python e Tk instalados. O [empacotador](../../scripts/empacotar.py) gerou dois ZIPs idênticos, conferidos por conteúdo e SHA-256. O pacote não possui assinatura de editor.

| Artefato no Windows | SHA-256 |
| --- | --- |
| WOLF-0.3.1.zip | `b53734638ce5d88b723ca67c23e5213277d00172ca3d0ccba8f4fda7fa4563cc` |
| WOLF.pyzw | `c342a9db99f419e7da08b3ef797716928daf5a29b227867d6b7868992ff15c96` |

## O que permanece aberto

O sistema operacional controla o acesso à pasta. O processo temporário mantém as permissões do usuário e executa somente o código fornecido com o WOLF. Não instalar plugins de origem externa nesse contexto. A revisão ainda precisa de avaliação em dados homologados, autenticação de operadores, proteção das cópias e autorização específica para cada modelo, provedor e serviço. Esta série não executou o OpenBot e não repetiu medições do Hermes. A [decisão 001](001-executor.md) preserva a comparação anterior e os seis critérios originais.
