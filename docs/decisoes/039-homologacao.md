# Decisão 039 · Estúdio 14 e homologação empresarial

**Proposta de 14/12/2026** · [Roadmap](../roadmap.md) · [Guia](../guia-estudio.md) · [Decisão 001](001-executor.md)

## O que está disponível

A revisão inicial `f08289a` preserva o executor A como referência. O [AGENTS.md](../../AGENTS.md) separa desenvolvimento, testes com clientes substituídos, homologação autorizada e produção. O Estúdio 14 é uma candidata de uso supervisionado em Windows. As máquinas de estado empresariais e os conectores avançados também têm APIs Python. O painel local continua com um único operador. Ele não autentica pessoas de várias empresas.

| Entrega | Como usar e o que foi demonstrado |
| --- | --- |
| P.2 | Os 437 arquivos iniciais coincidiram com a distribuição de fontes do 13. Base `a766f13` registrada em quatro lotes a partir de `c7f533f`. Os commits posteriores separam autorização, memória, skills, equipes, serviço, consumo, ferramentas, pesquisa e integração. |
| 13.2 | [Missão MCP](../../integrations/mcp/missao_mcp.py) em organização de laboratório com pasta por espaço do Estúdio, projetos Alpha e Beta, IDs de agentes cadastrados e operação `read_item`. Permissão inicial negada. O perfil precisa conservar leitura e autorização local no despacho. O [teste](../../tests/test_missao_mcp.py) revogou a leitura após o planejamento e confirmou zero envios. Novos recibos identificam o agente. Trocar perfil conserva o progresso e cancela a autorização temporária. A coleta é determinística. |
| 13.6 | Mesmo lote e espera lógica, três repetições. Simples em 830, 947 e 884 ms. Equipe em 999, 1.092 e 1.661 ms. Ambos acertaram os dez itens, zero erros, 11 consultas e zero tokens. O simples teve zero intervenções. A equipe teve liberação e aprovação simuladas. A mediana inclui essas etapas adicionais e a reabertura da decisão. Não mede esforço humano. |
| 13.7 e 13.8 | [Ferramentas](../pesquisa/ferramentas.md) de página, API, SQLite, arquivo, documento, XLSX e cálculo. O [executor de WebAssembly](../../packages/evolution/modulo.py) acrescenta código compilado autorizado por hash, organização, projeto e agente. Ver limites abaixo. |
| 14.1–14.4 | [Conhecimento](../pesquisa/conhecimento.md). Conversas privadas, notas, documentos, procedimentos e episódios protegidos. Busca lexical e expansão de conceitos por vocabulário controlado. Resumos extrativos, índice reconstruível e projeção limitada por bytes. A prova com 241 linhas recuperou uma evidência antiga. Não há modelo vetorial ou envio automático a provedores. |
| 15.1–15.4 | [Skills](../pesquisa/biblioteca.md). Criação, teste, aprovação, instalação, uso, desativação e reversão na interface. Edição, aprendizado por exemplos e intercâmbio pelo controlador. Importações aceitam somente o formato declarativo previsto e permissões conferidas. |
| 16.1–16.4 | [Equipes](../pesquisa/equipes.md) com dependências, canais direcionados, redistribuição, duas correções, auditor, decisão e idempotência de eventos. Na prova pela API, ambos os modos chegaram a 14 livros. Com coordenação comum, um especialista usou cinco turnos e a equipe seis após falha programada. Este teste difere da fila fixa do Estúdio 13. |
| 17.1, 17.2 e E17 | [Trabalhador optativo](../pesquisa/servico.md) com processo separado, horário com deslocamento de fuso, recorrência, controle de disparos perdidos e eventos repetidos, interrupção e avaliação do Evolution. A fila local usa clientes fictícios. Inicialização automática vinculada ao Estúdio mediante autorização. Nenhuma instalação no boot ou assinatura em segundo plano. |
| 18.3, 18.5 e E18 | [Consumo](../pesquisa/consumo.md) por API. Roteamento por qualidade, custo e capacidade, retenção da tentativa incerta, conciliação com linha de extrato fornecida, bloqueio de troca de modalidade e reutilização de cálculo. Valores sintéticos. A integração automática aos saldos e extratos de assinaturas permanece aberta. |
| 20.1 e E20 | [Controlador empresarial](../../packages/enterprise/empresa.py) com credenciais locais, sessões revogáveis e papéis por organização e projeto. O [teste](../../tests/test_empresa.py) cobre revogação, duas empresas, negação de autoconfiguração nos seis níveis e aprovação independente. Não existe SSO. |
| 21.2 e 21.3 | Leitura pontual autorizada pela conexão empresarial da Nova Estrela, sem alterações. Os detalhes da conferência e do aceite ficam fora do repositório. |
| 22.2 | [Instalação lateral](../pesquisa/atualizacao.md). Além dos seis testes descartáveis, o [validador](../../ensaios/validar_candidato.py) usou o ZIP 13 original, conferido pela soma da decisão 038. A migração para o 14 e o retorno ao 13 preservaram conversa, nota, fila e uma única tentativa sintética. |
| 23.1–23.4 e 24.1–24.4 | [Pesquisa supervisionada](../pesquisa/pesquisa-supervisionada.md) sobre cópias fornecidas das fichas, catálogo extensível, agenda com teto, incidente reproduzível e pareceres versionados. A revisão aprovada nos testes gera um patch em Git descartável restrito a um molde de classificação. O verificador repete a comparação e executa 12 testes do executor em cópia limpa. Os papéis da pesquisa são identificadores de teste. Não existe autorização de integração, execução de anexos ou publicação automática. |

### Uso empresarial protegido

A CLI usa uma raiz local separada da interface individual. Utilize uma pasta nova e protegida pelo sistema operacional. O exemplo cria um projeto e solicita senhas pelo terminal. Não forneça credenciais em parâmetros ou documentos. Execute os comandos apenas no ambiente escolhido para o projeto.

```powershell
python -I -B -S WOLF-Estudio.pyz empresa .\projetos empresa alpha gestor iniciar
python -I -B -S WOLF-Estudio.pyz empresa .\projetos empresa alpha gestor cadastrar lia operador
python -I -B -S WOLF-Estudio.pyz empresa .\projetos empresa alpha gestor cadastrar nina operador
python -I -B -S WOLF-Estudio.pyz empresa .\projetos empresa alpha gestor cadastrar atlas auditor
python -I -B -S WOLF-Estudio.pyz empresa .\projetos empresa alpha gestor cadastrar iris supervisor
python -I -B -S WOLF-Estudio.pyz empresa .\projetos empresa alpha gestor auditoria
```

Para enviar uma ação use `empresa .\projetos empresa alpha lia executar biblioteca pedido.json`. Um primeiro pedido válido é `{"acao":"estado"}`. O gestor solicita a missão com o objeto de [plano](../../tests/test_equipes.py) e os campos `acao=criar`, `missao`, `evento` e `aprovador`. O índice registra o solicitante e a equipe vincula o supervisor designado ao papel de decisão. O controlador confere as atribuições das contas ativas. Ações posteriores exigem o ator habilitado e o evento da etapa. O operador propõe, o auditor testa e o supervisor aprova. O Evolution protegido sempre exige revisão de ativação. O controlador é a fronteira de confiança. Não exponha as classes internas diretamente como endpoints nem conceda acesso direto aos bancos.

### Limites da execução isolada

O [teste de módulos](../../tests/test_modulo.py) executou uma função que retornou 42 para a entrada 41. Recusou importação, memória excessiva, laço sem término, outro projeto e revogação antes de enviar o código. O controlador fixa o executável Node e o hash autorizado. O único argumento é um inteiro e a única exportação é `calcular`. Sem WASI, arquivos ou interfaces de rede para o módulo. O ambiente herdado limita-se à raiz do Windows. Há diretório temporário, um processo por tarefa, 64 KiB de código, 4 MiB por memória WebAssembly, cota de 256 MiB no processo, um segundo de CPU e dois de espera após a criação. A prova não certifica o runtime contra vulnerabilidades nem libera scripts ou shell arbitrários.

## Conferência da Nova Estrela

A autorização recebida cobre saldos atuais da Olist e do Mercado Livre, até cem variantes, com a conta empresarial conectada. O controlador de homologação usou a conexão Nova Estrela MCP da sessão. O executável distribuído não recebe as credenciais dessa conexão. A seleção foi por até cem anúncios ativos. O [comparador de estoque](../../integrations/olist/conferencia_estoque.py) utiliza apenas SKU, variante, quantidades disponíveis, horários e motivo técnico de indisponibilidade. Identificadores de transporte serviram somente à consulta. Sem envio a modelos, gravações comerciais ou uso de assinaturas de IA.

O vínculo exige SKU individual exato, único na amostra, com tamanho identificado no canal. A referência é o disponível digital da Olist. Não se confirmou o tamanho por uma segunda fonte independente. Itens sem vínculo suficiente ficam inconclusivos. As leituras não são simultâneas, nem constituem auditoria de todo o catálogo. Uma consulta falhou e foi recuperada com nova leitura. A página privada exibe cobertura, horários em Brasília e diferença por variante, e permite salvar revisão manual sem publicar dados. O responsável empresarial fará a conferência e decidirá o aceite. Custo externo não medido.

## Validação e distribuição

Ambiente Windows 10.0.26300, Python 3.12.10, Node 25.9.0, Git 2.47.0.windows.1 e Edge. Python usa biblioteca padrão e DPAPI. Não foram adicionadas dependências Python ou embutidos runtimes externos. Os executáveis locais são pré-requisitos sujeitos às licenças próprias. Python usa licença PSF e avisos agregados, Node usa MIT e avisos de terceiros, Git usa GPLv2 e o Edge segue os termos da Microsoft. Não houve incorporação de OpenBot, Hermes ou de pesos de modelos. As versões dos clientes registradas na [prova anterior](../pesquisa/retomada-assinaturas.md) foram Codex 0.177.4, Claude Code 2.1.332 e Antigravity 1.5.30. Não houve revalidação das versões instaladas, condições comerciais ou cobrança nesta prova.

A suíte integrada passou em 211 testes na base `1946714`, antes da exibição dos recibos. O Edge passou em 30 verificações do Evolution, inclusive reconexão sem reenvio, na revisão inicial. A versão com recibos passou em 42 verificações de grupos mistos. Nas dez interrupções simuladas não houve repetição de chamadas. O auxiliar registrou quatro chamadas antes da retomada e seis após a consolidação, conservadas na releitura. Docker e Hermes não foram repetidos. O daemon Docker estava indisponível.

```powershell
python -I -B -S tests/test_missao_mcp.py comparar
python -I -B -S ensaios/validar_estudio.py --evolution
python -I -B -S ensaios/validar_estudio.py --misto
python -I -B -S ensaios/validar_retomada.py
python -I -B -S ensaios/validar_auxiliar.py
python -I -B -S ensaios/validar_candidato.py ..\WOLF-Estudio-13.zip
python -I -B -S ensaios/liberar_estudio.py ..\candidata-14
```

O [gerador](../../ensaios/liberar_estudio.py) requer checkout limpo. Extrai a revisão Git, roda os testes em cópia temporária e compara o ZIP gerado com o do checkout. O inventário relaciona hashes e a revisão. A assinatura do distribuidor está pendente.

- SHA-256 do aplicativo · `233a81cebb8ecf39aee6e2db5d55d536d0872f3b6cad7dea119617f23d7363a3`
- SHA-256 do ZIP · `58e22b115e24937dbc4a6309cdf74c6b934bd92f460f8594079372369d1520d4`

## Homologação complementar

Os controles da distribuição, a conferência independente e os ensaios a seguir são executados pelos fontes. O ZIP do aplicativo continua com o mesmo conteúdo. Na revisão de engenharia, os quatro testes adicionais passaram em execuções direcionadas.

### Conferência e suporte

1. O responsável abre a página privada original, escolhe **Iniciar conferência**, verifica os horários e compara cada linha com a referência manual do período. Classifica como inconclusiva quando não houver vínculo ou evidência. Um saldo que mudou depois da leitura não prova erro na leitura.
2. O responsável registra dificuldades sem dados pessoais, seleciona a decisão e usa **Salvar avaliação**. Guarde o JSON e o HTML em área privada. A decisão refere-se à amostra de leitura. Não autoriza ajustes, automação ou aprendizado.
3. O [verificador](../../integrations/olist/conferir_avaliacao.py) confere a soma externa do HTML, o lote e o número de respostas. Recalcula erros, separa itens com referência humana e sem previsão e omite observações. Não autentica a autoria do JSON. O tempo informado é decorrido no navegador. Sem evidência de cobrança, o custo continua desconhecido.

```powershell
python -I -B -S integrations/olist/conferir_avaliacao.py $relatorio $avaliacao --sha256 $somaOriginal
```

### Recuperação e promoção

- [Carga](../../tests/test_consumo.py) com oito trabalhadores e cem pedidos distintos sobre o mesmo livro, vinte turnos disponíveis. Dezenove confirmações e um retorno perdido simulado após envio. O novo cliente encontrou a tentativa incerta, recusou segundo despacho e conciliou com o extrato fictício. Total final de vinte turnos. Não mede vazão em hosts distintos.
- [Falta de espaço](../../tests/test_atualizacao.py) por injeção de ENOSPC após o backup. O destino incompleto recusou a abertura. Origem e cópia mantiveram as mesmas somas. O teste não esgotou o disco do operador.
- [E22](../../tests/test_promocao.py) com duas organizações fictícias, aprovação por supervisor e avaliação por auditor em cada uma. A segunda manteve a regra original até a primeira concluir o monitoramento. A reversão na ordem inversa preservou duas notas e dois recibos por organização, inclusive os criados durante a promoção. A prova cobre a regra declarativa do Evolution, sem troca do binário ou restauração de fotografia antiga. Distribuição de software entre estações continua pendente.
- Em incidente, o operador interrompe a fila conforme o [guia do serviço](../pesquisa/servico.md), preserva origem e recibos e alerta o supervisor. O auditor reconcilia chamadas incertas com evidência independente. O supervisor somente autoriza retomada após conferir integridade, versão, autorização e orçamento. Sem confirmação, mantenha o item suspenso. Não restaure uma cópia antiga sobre eventos recentes. Em falha de atualização, descarte o uso do destino incompleto e reabra a instalação anterior depois da conferência.

### Assinatura destacada

O [verificador PowerShell](../../ensaios/assinatura.ps1) usa RSA-PSS e SHA-256 sobre os bytes do inventário. A [prova isolada](../../ensaios/validar_assinatura.ps1) com PowerShell 7.7 e chave temporária de 3072 bits verificou os seis arquivos. Recusou chave diferente, sobrescrita da assinatura, versão inesperada, inventário alterado e ZIP alterado. Não assina a candidata final com identidade de teste. A assinatura de distribuição é externa ao ZIP e não equivale a Authenticode.

```powershell
python -E -s -B -S -m unittest tests.test_promocao tests.test_empresa.ConferenciaTeste tests.test_consumo.ConsumoTest.test_carga_e_desconexao_apos_envio tests.test_atualizacao.AtualizacaoTest.test_sem_espaco_apos_backup
./ensaios/validar_assinatura.ps1 -Pasta $candidata
./ensaios/assinatura.ps1 -Pasta $candidata -Versao 14 -Revisao $revisao -ChaveDoDistribuidor $rsa
./ensaios/assinatura.ps1 -Pasta $candidata -Versao 14 -Revisao $revisao -ChavePublica $publica
```

Os dois últimos comandos são para o distribuidor e o verificador, respectivamente. Requerem o objeto RSA autorizado do cofre para assinar e a chave pública SPKI em Base64 para conferir. Obtenha a revisão Git completa e a chave pública por canal independente. Use o verificador de origem confiável e uma pasta sem escritores concorrentes. Não distribua chaves privadas.

### Eventos no histórico

O [histórico](../../packages/memory/memoria_livre.py) associa cada resposta confirmada ao número do recibo persistido. A [interface](../../apps/studio/web/livre.js) indica o andamento e exibe somente o texto salvo. Uma entrega intermediária é parcial em relação à rodada. O WOLF não transmite fragmentos de texto ainda não confirmados. O resumo de eventos omite mensagens, nomes, modelos e instruções. A conversa em si continua privada. O [teste com três clientes substituídos](../../ensaios/estudio.cjs) verificou cinco entregas parciais e uma final, além de uma pausa após quatro recibos sem conclusão indevida. As somas acima correspondem à edição com recibos.

## Pendências para liberação

| Itens | Pendência e condição para fechar |
| --- | --- |
| 17.3 e 17.4 | Reiniciar uma máquina de homologação, confirmar saúde, testar entrega de alertas e verificar recuperação de recibos por fonte. Queda de processo já foi testada. |
| 18.1, 18.2 e 18.4 | Vincular contas reais por agente com verificação de titularidade e limites entre dispositivos. Homologar separadamente APIs opcionais, Ollama e Hermes com licença e modalidade verificadas. |
| 19.1 e 19.3 | Completar navegação e acessibilidade em todos os percursos. Registrar tempo, erros e dificuldades de operadores reais. |
| 20.2–20.4 | Integrar cofre e rotação de credenciais, impor as permissões em todas as entradas, validar retenção e restauração coordenada em outro computador sem reativar acessos. |
| 21.4, 21.5 e E21 | Receber a referência manual, medir erros e custo e registrar a decisão humana. Aprendizado empresarial e qualquer escrita exigem escopos específicos. |
| 22.1, 22.3 e 22.4 | Assinar a distribuição por identidade confiável, validar rede e carga em ambiente representativo, definir responsáveis e metas, testar promoção do aplicativo entre estações e registrar aceite e suporte. |
