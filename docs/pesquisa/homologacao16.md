# Homologação por organização e projeto

[Roadmap](../roadmap.md) · [Controle local](../../packages/enterprise/homologacao.py) · [Testes sintéticos](../../tests/test_homologacao16.py)

Base de estudo `4e09d36`. A edição 16 registra o percurso do operador (19.3), a comparação manual (21.4), o ensaio opcional (E21), as metas de serviço e as decisões por etapa (22.3 e 22.4). Só o supervisor registra a decisão. Nenhum comando implanta, interrompe processos ou altera uma regra ativa. O estado `implantado` é sempre falso. O percentual é o alcance declarado do piloto, sem seleção ou habilitação de usuários.

Desde a [revisão 048](../aceite-048.md), o modo empresarial exige os cinco registros de percurso pelo operador. A conclusão agregada no roteiro abaixo vale apenas para treinamento.

## Antes de começar

Use um [projeto protegido](../decisoes/039-homologacao.md#uso-empresarial-protegido) com quatro pessoas. O gestor estabelece escopo e metas, o operador executa o percurso, o auditor confere as evidências e assume o plantão, e o supervisor responde pelo aceite. Para a Nova Estrela, a decisão e a conferência pessoal pertencem ao responsável indicado. O auditor importa a avaliação dele. Preserve o saldo digital da Olist como referência e o teto de 100 variantes. O comando trabalha apenas com arquivos já autorizados, sem chamar canais ou modelos.

Execute com a candidata verificada, fora do repositório, sempre em terminal interativo. O último argumento obrigatório é um arquivo JSON de até 8 KiB com **um único pedido**. A senha é solicitada sem eco. Troque os identificadores fictícios conforme o cadastro.

```powershell
python -I -B -S WOLF-Estudio.pyz homologacao .\projetos empresa alpha gestor pedido.json
```

Comece por `{"acao":"estado"}`. Para rever uma etapa use `{"acao":"estado","evento":3}`. Cada alteração precisa da versão corrente. Se houver interrupção ou concorrência, consulte o estado antes de repetir. A versão de um evento histórico serve apenas como consulta. O diário SQLite fica na raiz protegida, ao lado dos projetos, separado por resumo da organização e do projeto. A cópia de uma missão não transporta esse histórico. Preserve o diário com controle de acesso e retenção próprios. Acesso direto de escrita à pasta permite adulterações.

## Roteiro de treinamento

Os valores abaixo exemplificam um exercício. Obtenha a revisão Git da candidata e o SHA-256 do HTML original por via independente. Confira ambos antes de substituir os marcadores. Um ponto-base corresponde a 0,01%. Defina a disponibilidade mínima, o prazo máximo de recuperação, a perda tolerada em segundos, a cobertura mínima conclusiva e a duração máxima do percurso. Registre escala, canal de alerta e escalonamento na evidência privada de suporte.

```json
{
  "acao":"preparar", "versao":0, "modo":"treino",
  "operador":"operador", "auditor":"auditor", "supervisor":"supervisor",
  "revisao":"<40 caracteres hexadecimais minúsculos>",
  "relatorio":"<64 caracteres hexadecimais minúsculos>",
  "percentual":10, "avaliar_regra":false,
  "metas":{"disponibilidade_bp":9950,"rto_s":60,"rpo_s":0,"cobertura_bp":10000,"tempo_s":90}
}
```

1. O operador envia `{"acao":"iniciar","versao":1}` e faz o [percurso de treinamento](../decisoes/040-estudio-15.md#roteiro-de-treinamento-e-interrupção). Identifica responsável e fonte, verifica a tentativa após HTTP 429, retoma a missão e indica a decisão. O observador registra os erros e a dificuldade em cada etapa.
2. Assim que decidir, o operador envia `{"acao":"concluir","versao":2,"erros":1,"dificuldades":["tentativa"]}`. Os códigos válidos são `responsavel`, `fonte`, `tentativa`, `decisao` e `retomada`. O tempo entre os dois pedidos inclui pausas. Erros e dificuldades impedem o aceite naquela rodada.
3. O auditor envia `{"acao":"conferir","versao":3,"custo_micros_usd":null}` acrescentando `--relatorio leitura.html --avaliacao avaliacao-wolf.json`. Custo desconhecido bloqueia o aceite. Informe o valor medido em milionésimos de dólar por missão, inclusive zero se comprovado. O [verificador](../../integrations/olist/conferir_avaliacao.py) recalcula acertos, omissões, falsos positivos, inconclusivos e pendentes e lê os segundos da revisão manual. A mesma referência e instante não podem ser reutilizados, mesmo após mudar notas. O instante é declarado no arquivo, sem atestado externo de autoria ou de frescor.
4. O auditor envia `{"acao":"auditar","versao":4,"janela_s":1000,"indisponivel_s":5,"recuperacao_s":56,"perda_s":0}` com `--provas .\evidencias`. Informe janela observada e indisponibilidade acumulada, maior tempo de recuperação e perda máxima em segundos. Inclua arquivos locais não vazios de até 1 MiB cada, chamados `treinamento.txt`, `carga.txt`, `rede.txt`, `disco.txt`, `restauracao.txt`, `parada.txt` e `suporte.txt`. Devem descrever teste, resultado, data e referência da medição sem dados pessoais ou credenciais. O sistema calcula somas SHA-256. A validade das provas e a correspondência com os valores declarados dependem da revisão do auditor.
5. Confira `pendencias`. No exemplo, o supervisor envia `{"acao":"decidir","versao":5,"decisao":"corrigir","confirmar":true}`. Pode também escolher `interromper`. Só pode `aceitar` sem pendências, com equipe vigente, metas atendidas e decisão manual favorável. Uma divergência manual sem previsão também impede aceitar.

O treino nunca registra aceite empresarial. Use `empresarial` somente para um novo ciclo com responsáveis e evidências reais. A primeira etapa vai de 1 a 99%. Para ampliar, o gestor deve manter modo e revisão, elevar o percentual e repetir todas as verificações com nova avaliação. Suspenda antes de trocar de equipe ou versão. Registre no dossiê as pendências conhecidas, inclusive as que o controle automático não detecta.

**E21.** Somente com autorização específica, use `avaliar_regra:true`. Após terminar a conferência, o [ensaio isolado](../../integrations/olist/triagem_olist.py) recebe pares conclusivos de classificações e reserva um terço aproximado para teste. Exige ambas as classes, mais acertos e nenhuma omissão adicional para recomendar revisão. Uma recomendação não promove a regra. O piloto pode avaliar o procedimento atual mesmo sem ganho da candidata.

## Incidente e suspensão

Qualquer participante autenticado pode registrar `{"acao":"incidente","versao":6,"motivo":"rede"}`. O supervisor pode usar `suspender` com o mesmo formato. Motivos disponíveis são `rede`, `disco`, `indisponibilidade`, `acesso`, `divergencia`, `custo` e `outro`. O alerta local bloqueia novas decisões. Acione o plantão pelo canal acordado e siga o [procedimento de parada](continuidade15.md). Não há envio automático.

O auditor encerra o incidente com `{"acao":"resolver","versao":7,"perda_s":0}` e `--provas .\evidencias`, incluindo `recuperacao.txt`. O diário confronta o tempo entre registro e resolução e a perda informada com as metas. A suspensão continua até nova preparação. Mudanças de credenciais invalidam o fluxo de aceite em andamento.

## Evidência e limites

No Windows com Python 3.12.10, os quatro testes passaram em 32,303 s com `python -E -s -B -S -m unittest -v tests.test_homologacao16`. O comando `python -I -B -S estudio.py homologacao --help` reconheceu o fluxo. Os cenários sintéticos cobrem duas etapas, CLI com senha simulada, soma da evidência, isolamento entre organizações, credenciais suspensas, revisão repetida, sigilo, correções, metas perdidas e incidente.

Faltam observar pessoas reais, validar custos e tempos, obter referência suficiente para E21 e confirmar suporte, metas e implantação no ambiente empresarial.
