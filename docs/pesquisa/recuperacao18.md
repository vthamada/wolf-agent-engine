# Retomada com novas interrupções e verificação da cópia

16/12/2026 · Base `ec2b09e` · Windows, Python 3.12.10 e Node 25.9.0

[Roadmap](../roadmap.md) · [Exercício original](recuperacao16.md) · [Interface](recuperacao17.md) · [Implementação](../../packages/memory/recuperacao.py)

## 17.3 · Prazo e condições da retomada

O exercício da edição 16 foi preparado em 14/12 às 23h34. Em 16/12 às 8h06, o Windows indicava mais de 41 horas ligado. A janela de 24 horas havia terminado e o tempo de atividade era superior ao intervalo desde o corte. O marco anterior permaneceu intacto. O teste físico continua pendente.

Na [tela de recuperação](../../apps/studio/web/recuperacao.js), o gestor pode escolher entre um e sete dias **no preparo**. O padrão continua sendo um dia. O prazo fica tanto na autorização da missão quanto no marco protegido e não pode ser ampliado ao retomar. O [adaptador da interface](../../apps/studio/recuperacao_ui.py) aceita também o pedido anterior sem `dias`. As provas existentes conservam sua validade original. A autorização cobre uma única ocorrência sintética, sem instalação de serviço.

Para usar a linha de comando, abra o terminal na pasta do kit, defina `$pastaNova` como caminho absoluto de um novo diretório local privado e execute uma vez o preparo. O exemplo abaixo autoriza sete dias somente para esse exercício.

```powershell
python -I -B -S WOLF-Estudio.pyz recuperacao preparar $pastaNova --dias 7
python -I -B -S WOLF-Estudio.pyz recuperacao situacao $pastaNova
```

O diagnóstico abre o marco protegido sem acessar a fila ou a fonte. Ele indica `aguarda_prazo` nos primeiros 61 segundos, `aguarda_reinicio` enquanto não detectar uma nova inicialização, `pode_verificar` quando o tempo de atividade for compatível ou `expirada` ao fim da janela. A indicação não atesta a integridade da fila nem a ocorrência física independente. Em uma janela autorizada, o operador precisa reiniciar o Windows e conferir o perfil, o horário e a integridade dos relógios. Após voltar ao mesmo perfil, consulte a situação e execute a verificação somente quando disponível.

```powershell
python -I -B -S WOLF-Estudio.pyz recuperacao retomar $pastaNova
```

A aplicação confere os recibos pela referência do [serviço](../../packages/orchestration/servico.py), pela etapa, pelo agente e pelo resultado esperado da prova. Antes, uma segunda queda após persistir uma nova resposta deixava a verificação presa à exigência de apenas um recibo. Agora a fila pode conciliar cada novo corte enquanto a autorização estiver vigente. Aguarde 61 segundos após cada interrupção para que expire a reserva em voo. Se a fonte não confirmar uma tentativa, interrompa a conferência. O WOLF não reenvia um efeito incerto.

No contrato do adaptador local, uma consulta sem recibo devolve `None`. Um recibo válido inclui a referência exata e **ou** o campo `valor` inteiro, inclusive zero, **ou** `falha` igual a `True`. Um valor nulo isolado continua inconclusivo. Somente a fonte de treino interpreta sua linha com SQL NULL como a falha explícita do agente Caio, após conferir o cenário. A [fila](../../packages/enterprise/operacao.py) exige a revalidação do recibo e da autorização antes da redistribuição. Tentativas recuperadas sem medição, inclusive falhas, entram na contagem de uso desconhecido.

Considere o exercício bem-sucedido apenas com nove chamadas distintas, oito entregas, saldo 14 e alerta de aprovação. Os campos `chamadas_anteriores` e `novas_chamadas` separam recibos pré-existentes de respostas novas. Se a última resposta sobreviver mas faltar a confirmação da fila, são possíveis zero novas chamadas com `releitura=false`. A medição de tempo técnico cobre a invocação atual. Registre separadamente o tempo total desde a interrupção.

## 20.4 · Restauração verificada antes de publicar

O [formato de transferência](recuperacao17.md#204--outra-estação) continua válido por 24 horas. A verificação exige instalação diferente e outro contexto de proteção, mesmo com senha e resumo corretos. A [restauração do projeto](../../packages/security/custodia.py) cria a amostra sob um diretório temporário irmão do destino. O exercício verifica o código da tarefa, a nota, o recibo, a única conta ativa de destino, a revogação de acesso, o segredo ausente e a recusa de novo consumo. Antes de publicar, confere novamente o prazo. Uma falha de conferência deixa o destino final livre para nova tentativa com a cópia íntegra. Em caso de interrupção abrupta do processo, preserve a origem e verifique possíveis diretórios temporários privados antes de prosseguir. A prova via interface continua temporária.

## Reprodução

```powershell
node --check apps/studio/web/recuperacao.js
python -E -s -B -S -m unittest tests.test_recuperacao16 tests.test_recuperacao_ui tests.test_continuidade tests.test_servico tests.test_operacao tests.test_custodia
```

A verificação de sintaxe e os 47 testes passaram. A suíte levou 155,788 s. Nos [testes de retomada](../../tests/test_recuperacao16.py), o trabalhador foi encerrado em nove processos distintos após persistir cada resposta, antes de confirmar a fila. Com tempo de atividade e relógio simulados, a última retomada confirmou o nono recibo sem nova chamada. O histórico registrou oito entregas, uma falha, nove tentativas sem medição, saldo 14 e nenhuma confirmação perdida. Uma nova leitura preservou o resultado. Também houve retomada simulada após dois dias com prazo previamente autorizado de sete dias. Foram recusados o vencimento, a ausência de reinício e os recibos incompatíveis.

Nos [testes da interface](../../tests/test_recuperacao_ui.py), o servidor recusou prorrogação pelo pedido de retomada, aumento do prazo de exportação, restauração local e acesso entre projetos. Uma nota incompatível, injetada no teste de destino, impediu a publicação da amostra. Uma segunda tentativa íntegra passou com outra instalação e proteção simuladas. O ensaio validou a API da interface. Não comprova reinício físico, operação em uma segunda estação ou tempo de recuperação empresarial.
