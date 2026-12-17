# Decisão 038 · WOLF Evolution no Estúdio 13

**Estado — proposta** · 14/12/2026 · [Roadmap](../roadmap.md) · [Como experimentar](../guia-estudio.md#experimentar-o-wolf-evolution) · [Decisão 001](001-executor.md)

## Decisão e alcance

Introduzir melhoria supervisionada por escopo e começar com uma competência de classificação. A prioridade de revisão pode ser corrigida e comparada em exemplos independentes. Uma diferença errada na classificação não modifica a quantidade de um produto. Manter o executor A para leitura retomável. Isolar o laboratório das conversas e dos clientes por assinatura. A [fronteira local](../../packages/evolution/laboratorio.py) aceita pedidos fechados de uma sessão do Estúdio. Ela fixa o papel de supervisor para o operador local. Falta autenticar pessoas distintas para o uso empresarial.

Um pedido de ferramenta, uma recomendação de equipe e uma autorização para mudar procedimento são decisões distintas. Uma recomendação nunca altera permissões, orçamento, parâmetros da Issue #1 ou roteamento de conversas. O demonstrador não treina modelos dos provedores. A pesquisa offline e o ensaio de engenharia rodam separadamente do aplicativo.

## Evidências por entrega

| Itens | Resultado observado | Alcance |
| --- | --- | --- |
| P.1 e P.3 | Comparação do inventário local com o pacote de fontes do piloto 12, revisão dos arquivos adicionais, empacotamento por lista permitida, reconstrução limpa, verificação dos três arquivos e restauração de cópia protegida | Mesmo perfil Windows. Falta uma revisão Git que contenha o conjunto completo. |
| 13.1, 13.3 a 13.5 | [Missão MCP](../pesquisa/missao-mcp-13.md) com três papéis fixos, contrato v1, dois projetos e bloqueio de escrita. Alpha confirmou dez itens em 11 consultas. A espera sobreviveu à reabertura. A decisão não gerou nova leitura. | Antes do commit pode ocorrer nova leitura. Um item já confirmado não foi relido. O custo humano da comparação 13.6 ainda precisa ser medido. |
| 13.9 e 21.1 | [Extensão de estoque](../../extensions/local/estoque.py) e [simulador](../../extensions/local/ajuste.py). Alpha usa saldo integral em seis variantes, três comparáveis, duas ausências e uma falha. Beta reserva duas unidades por variante e usa limiar próprio. | O saldo da cópia e o recibo são gravados na mesma transação. Sem escrita nos cadastros de entrada e sem credenciais da Nova Estrela. |
| 14 e E14 | [Conhecimento](../../packages/memory/conhecimento.py) filtra por escopo antes de decifrar, exige fonte e oferece validade, correção por revisão e exclusão. Recuperou um fato além de quatro trocas. | A busca expande um vocabulário pequeno. Sem documentos empresariais, embeddings ou envio aos provedores. |
| 15, E15 e E19 | [WOLF Evolution](../pesquisa/evolution.md) passou de 6 para 10 acertos em 10 casos de validação, com dez comparações por versão. Uma mudança de critério provocou reversão. | Uma regra local. O conjunto é pequeno e fixo. A medição não estima precisão em dados novos de produção. |
| 16 a 18, E13 e E16 | [Operação](../pesquisa/operacao.md) e [comparação sob demanda](../../tests/test_laboratorio.py) da última missão aprovada por modo no mesmo grupo. Em ambos, saldo 14. Foram oito turnos individuais e nove em equipe. | A falha da equipe foi programada. Nível 1 permite consultar indicadores por participante. A partir de 2, a sugestão não altera perfis. O painel calcula os indicadores pelos recibos, sem duplicar o histórico. |
| 19 e 20 | [Interface](../../apps/studio/web/laboratorio.js) em duas larguras, origem recusada, negação por padrão, revisões antigas, isolamento de escopo e conservação da tentativa incerta | Testes automatizados. Sem estudo com operadores ou separação de funções entre usuários reais. |
| 22 a 24 | [Reconstrução](../../ensaios/validar_distribuicao.py) e [pesquisa de 16 referências](../pesquisa/evolution-engenharia.md). Uma mudança documental gerou um parecer. A configuração isolada melhorou de 6 para 9 acertos em 9 casos. | Experimento distinto da validação do painel. Sem atualização remota, execução de código gerado, distribuição assinada ou serviço permanente. |

## Comportamento em falhas

- **Evolução.** O nível inicial é zero. O menor teto prevalece. A versão candidata não governa decisões antes da aprovação. A única promoção automática permitida é de 18 para 10, previamente habilitada a partir do nível 4, com ganho e sem regressão ou omissão. O nível 5 acrescenta diagnóstico. A supervisão aciona o monitoramento. Correções expiram em lote após 30 dias. Exclusão ou expiração apaga as cópias dos exemplos no histórico do ciclo, volta à regra inicial e mantém datas e papéis. Não apaga backups anteriores.
- **Simulador.** A aprovação vale 300 segundos e está vinculada à operação, projeto, lote, SKU, variante, saldo de origem, destino e revisão. A interface só envia o identificador emitido pelo controlador. O teste recusou troca de projeto, campo adicional, revogação, expiração, segundo envio e saldo adulterado. Os hashes verificam consistência local. Não são assinaturas contra acesso administrativo.
- **Retomada.** Nas dez interrupções sintéticas, não houve chamada repetida. No teste do auxiliar, a queda e a espera terminaram com quatro chamadas acumuladas. A retomada chegou a seis e a leitura permaneceu em seis. Uma perda sem recibo continua exigindo conciliação. Não se deduz faturamento de um provedor a partir desses resultados.
- **Atualização.** O [aplicativo 12](037-auxiliar-de-turno.md) foi conferido por SHA-256. Em um diretório temporário, uma conversa protegida com cliente substituído consumiu uma tentativa simulada. A versão 13 abriu uma cópia e adicionou uma nota e uma missão. Após corromper a cópia de trabalho, uma restauração em outro diretório recuperou a nota, a missão, a conversa e a mesma tentativa. Nenhum cliente foi chamado na leitura ou na restauração. O formato do histórico protegido permaneceu compatível. A prova não mede perda de dados entre cópias ou recuperação em outra máquina.

## Reprodução e identificação

O inventário da entrega tem 437 arquivos, dos quais 414 constavam no pacote de fontes anterior. A verificação comparou nomes e conteúdo, procurou caminhos privados e formatos de segredo e excluiu diretórios ignorados, bancos e estado da aplicação. O ambiente de teste usou Windows 10.0.26300, Node 25.9.0 e Edge. O Node é necessário apenas nos testes da interface.

Windows, Python 3.12.10, biblioteca padrão, DPAPI do perfil local. Base Git `c7f533f` acrescida dos arquivos locais, incluindo itens ainda sem rastreamento. A base Git isoladamente não reproduz o pacote. O [empacotador](../../scripts/empacotar_estudio.py) seleciona os módulos e recursos e não inclui contas, sessões ou bancos. Use a raiz da cópia de fontes e diretórios descartáveis. A prova de interface precisa de Node e Edge ou Chrome, com perfil temporário e clientes substituídos. O último comando exige o aplicativo 12 identificado na decisão 037. Sem esse argumento, só a reconstrução é conferida.

```powershell
python -E -s -B -S -m unittest tests.test_laboratorio tests.test_evolution tests.test_operacao tests.test_evolution_pesquisa tests.test_missao_mcp tests.test_estudio tests.test_memoria_livre tests.test_conector_mcp tests.test_wolf_engine tests.test_acesso tests.test_governanca tests.test_politicas tests.test_protecao_missao tests.test_cotas tests.test_cofre
python -I -B -S ensaios/validar_estudio.py --evolution
python -I -B -S ensaios/validar_estudio.py --misto
python -I -B -S ensaios/validar_retomada.py
python -I -B -S ensaios/validar_auxiliar.py
python -I -B -S ensaios/validar_distribuicao.py --anterior .\piloto-12\WOLF-Estudio.pyz
```

Passaram 138 testes em 138,298 segundos, 22 verificações do laboratório no Edge e 40 do grupo misto simulado. As provas de retomada e distribuição acima foram executadas separadamente. O pacote reconstruído a partir da seleção limpa foi idêntico ao original. Os dois arquivos têm os seguintes identificadores SHA-256.

- Aplicativo `e55278b73fcf9a896db728c93971c930fb59f4fe49ae29ab3a10812def4e4958`
- ZIP `528442a9e69894b70c644c171d9553fcdf311ff8121c233889271fcb632f837f`

Não foram repetidos Docker, Hermes ou chamadas reais de assinatura. Nenhum novo serviço, automação recorrente, integração empresarial ou implantação foi criado. As [lacunas por etapa](../roadmap.md#progresso-e-lacunas) continuam abertas até haver evidência específica.
