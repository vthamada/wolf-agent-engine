# Decisão 040 · Estúdio 15

**Proposta de 14/12/2026** · [Roadmap](../roadmap.md) · [Guia](../guia-estudio.md) · [Edição anterior](039-homologacao.md)

## O que muda

Na base `94a411d`, o aplicativo individual e o projeto empresarial autenticado têm finalidades distintas. A edição 15 preserva essa separação. O [executor A](001-executor.md) continua como referência da Issue #1. As agendas e operações de escrita deste piloto usam fontes sintéticas. O acesso às contas para diagnóstico não autoriza envio de missões empresariais.

| Itens | Resultado e alcance |
| --- | --- |
| 17.3 e 17.4 | [Saúde, alertas e recuperação](../pesquisa/continuidade15.md). Dois processos disputaram o mesmo trabalho. Uma queda após o commit na fonte e uma interrupção de socket não repetiram a chamada confirmada. A fonte da prova é controlada. Falta o reinício físico. |
| 18.1 e 18.2 | [Contas e limites](../pesquisa/contas15.md). O projeto protegido vincula uma rota por agente e exige revisão. O livro agrega dia, semana e mês. Identificadores de dois dispositivos concorreram no mesmo computador. Verificação empresarial e limites das assinaturas continuam separados das conversas livres. |
| 18.4 | [Prova pareada](../pesquisa/executor15.md). Qwen3 local entregou seis inteiros incorretos nos dois formatos. O cálculo direto acertou três de três. Manter o cálculo determinístico. A instalação editável do Hermes está sem fonte e o Docker indisponível. Sem chamada de API paga. |
| 19.1 e 19.3 | [Interface e acessibilidade](../pesquisa/acessibilidade15.md). Navegação por teclado, foco, dois temas, 320 e 390 px, recuperação em modal e controle de reenvio no Edge. Falta observar operadores reais. |
| 20.2 e 20.4 | [Custódia](../pesquisa/custodia15.md) com rotação, revogação, validade e cópia protegida. Restauração em pasta nova no mesmo perfil, sem reativar operadores ou segredos. Falta uma segunda estação. |
| 20.3, 21.5 e 22.4 | [Controlador](../../packages/security/governanca.py) de homologação integrado à [CLI empresarial](../../packages/enterprise/empresa.py). Operação, supervisão e auditoria separadas sob a trava do projeto. Simulação de três tipos de escrita e respectivas reversões. Não há adaptador de gravação em canais reais. |
| 21.4 e E21 | [Ensaio isolado](../../integrations/olist/triagem_olist.py) feito após a conferência. A direção da empresa escolheu o disponível digital da Olist como referência. Sem ganho da candidata. Não houve promoção. |
| 22.1 | [Distribuição de homologação](../../ensaios/distribuir_homologacao.ps1) com inventário, somas e assinatura destacada. Uma chave temporária por compilação. Não representa um certificado de produção. |
| 22.3 | [Provas de carga e disco cheio](039-homologacao.md#recuperação-e-promoção) repetidas na suíte juntamente com a falha de comunicação local e a recuperação. A operação empresarial ainda precisa definir metas e responsáveis de plantão. |

## Conferência da Nova Estrela

A conta empresarial conectada foi consultada em 14/12/2026, no horário de Brasília. Seleção de cem anúncios ativos do Mercado Livre, em cinco páginas de vinte, com vínculo individual por SKU exato da variante. A grade informada pelo canal e a identificação individual precisam estar presentes. SKU repetido, resposta ausente e falha nunca viram zero. O saldo digital disponível da Olist é o padrão indicado pelo responsável. Não foram consultados preços ou custos para tomar a decisão. Os conectores podem devolver mais campos e a projeção descarta esses campos. Os identificadores de transporte são temporários.

Os horários e saldos por linha e os resultados da comparação ficam no relatório privado, fora dos fontes. Na primeira passagem houve trinta falhas de leitura. A repetição sequencial somente das pendências recuperou as trinta respostas. O arquivo cobre uma amostra, com leituras não simultâneas. O vínculo de uma variante não foi comprovado por uma segunda grade independente. A ausência na busca exata não prova ausência de cadastro. Não houve alteração comercial, envio a modelos ou decisão de liberar a operação. Custo e duração da conferência humana permanecem desconhecidos.

O comparador verificou cada resultado conclusivo contra a diferença dos dois saldos. A avaliação adicional usa o relatório anterior íntegro e os vínculos únicos presentes nas duas leituras. Após a ligação determinística, o avaliador recebe somente pares de classificações. A referência simples repete o estado anterior. A candidata aprende a classe mais frequente para cada estado anterior, mantendo a referência em caso de empate. Cada terceiro par, a começar pelo primeiro, fica fora do treino. Com apenas uma classe observada e nenhum ganho, a recomendação é não promover. O ensaio não estima a sensibilidade a divergências. O aceite pessoal permanece separado do cálculo. Não há gravação no banco de aprendizagem nem alteração de autonomia.

## Roteiro de treinamento e interrupção

1. Extraia a candidata em uma nova pasta local. Confira o pacote antes de abri-lo. Faça uma missão simulada, identifique a fonte e provoque a espera HTTP 429. Feche, reabra e confira as etapas já confirmadas. Registre duração, erros e dificuldades fora do repositório, sem mensagens de agentes ou segredos.
2. Crie um projeto de teste conforme o [guia de papéis](039-homologacao.md#uso-empresarial-protegido), com um gestor, um operador, um auditor e um supervisor. Escolha uma organização de teste por vez. A liberação abaixo afeta apenas a cópia sintética daquele projeto. O piloto começa desativado.
3. Em um terminal interativo, use o comando abaixo com a identidade autenticada em cada etapa. A senha é solicitada sem eco. Cada pedido é um objeto JSON separado. Nunca forneça credenciais no JSON.

```powershell
python -I -B -S WOLF-Estudio.pyz empresa .\projetos empresa alpha gestor executar piloto pedido.json
```

| Papel | Pedido ou ação |
| --- | --- |
| Qualquer participante autenticado | `{"acao":"estado"}` recupera versão e propostas da cópia. |
| Gestor | `{"acao":"preparar","versao":0,"confirmar":true}` após selecionar o escopo. |
| Auditor | `{"acao":"validar","versao":1,"confirmar":true}` após a conferência do exercício. |
| Supervisor | `{"acao":"liberar","versao":2,"confirmar":true}` habilita somente simulação. |
| Operador | `{"acao":"propor","codigo":"lote-a","campo":"estoque","novo":0}` mostra o efeito previsto. Os demais campos admissíveis são `preco_centavos` e `publicado`. Cada um exige proposta própria. |
| Supervisor | Envia `aprovar` ou `recusar`. A aprovação vale cinco minutos. |
| Operador original | Envia `aplicar` antes do vencimento. O valor anterior e a revisão precisam coincidir. A alteração na cópia e o recibo são atômicos. |
| Auditor | Envia `conferir` para validar o efeito persistido. |
| Operador | `{"acao":"reverter","codigo":"volta-a","origem":"lote-a"}` propõe restauração. Repita aprovação, aplicação e conferência para a nova proposta. |
| Supervisor | `{"acao":"suspender","versao":3,"confirmar":true}` cancela propostas abertas. Use a versão atual do piloto. Conferir um efeito aplicado antes da parada continua permitido. |

Para aprovar, aplicar, recusar e conferir, envie o campo `acao` e exatamente os seis campos de vinculação retornados em `propostas`. Exemplo de uma primeira aprovação em estado inicial.

```json
{"acao":"aprovar","codigo":"lote-a","campo":"estoque","anterior":12,"novo":0,"revisao":0,"versao":3}
```

Na perda de conexão, consulte `estado` antes de prosseguir. A simulação representa uma única entidade fictícia por projeto. Não reenvie efeito incerto. [Os testes](../../tests/test_piloto15.py) verificam divergência de valores, chamada direta sem autorização, revogação, expiração, suspensão, recibo, reversão e outra organização. Não há autorização para escrever na Olist ou no Mercado Livre. Suspender este exercício não encerra agendas ou conversas independentes. Para interromper o trabalhador use o [procedimento da fila](../pesquisa/continuidade15.md). A equipe de operação guarda o recibo, o auditor reconcilia e o supervisor autoriza eventual retomada.

## Distribuição e evidências

Requisitos da [edição 14](039-homologacao.md#validação-e-distribuição) com PowerShell 7.2 ou posterior para assinatura e verificação. O arquivo de fontes inclui os testes e o roteiro. Nenhum modelo, sessão de provedor ou relatório empresarial é distribuído. Execute a partir dos fontes limpos.

```powershell
python -I -B -S ensaios/validar_candidato.py $zip13
python -I -B -S ensaios/validar_candidato.py $zip14
./ensaios/distribuir_homologacao.ps1 -Destino $novaPasta
```

A chave pública acompanha o pacote local. Para conferir a identidade desta compilação, obtenha a impressão da chave e a revisão por meio independente. Compare antes de usar o verificador de uma cópia confiável.

```powershell
$chave = Join-Path $novaPasta 'homologacao-publica.spki'
if ((Get-FileHash -LiteralPath $chave).Hash -ne $impressaoEsperada) { throw 'Chave divergente.' }
$pub = [Convert]::ToBase64String([IO.File]::ReadAllBytes($chave))
./ensaios/assinatura.ps1 -Pasta $novaPasta -Versao 15 -Revisao $revisaoEsperada -ChavePublica $pub
```

A assinatura é do inventário. O ZIP sozinho não oferece identificação do distribuidor. Para produção é necessária uma identidade institucional e sua cadeia de confiança. Evidências da compilação final ficam ao lado da candidata para evitar alterar a revisão assinada.
