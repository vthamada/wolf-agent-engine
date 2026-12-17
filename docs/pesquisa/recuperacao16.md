# Recuperação após reinício e em outra estação

**14/12/2026 · Base 4e09d36 · Windows · Python 3.12.10**

[Roadmap](../roadmap.md) · [Continuidade](continuidade15.md) · [Custódia](custodia15.md) · [Implementação](../../packages/memory/recuperacao.py) · [Testes](../../tests/test_recuperacao16.py)

As etapas abaixo usam somente um projeto sintético. O aplicativo não reinicia o sistema, instala serviços, transmite arquivos ou chama provedores. Use uma instalação conferida do mesmo pacote nas duas estações autorizadas. Escolha diretórios locais privados, fora do repositório e da sincronização em nuvem, com relógios corretos. As variáveis que indicam pastas novas devem conter caminhos absolutos ainda inexistentes, com pasta pai já criada.

## 17.3 · Reinício na mesma estação

```powershell
python -I -B -S WOLF-Estudio.pyz recuperacao preparar $pastaNova
```

Um trabalhador descartável grava uma resposta na fonte SQLite independente e termina com código 74 antes de confirmá-la na fila. O processo pai exige um único recibo e sela o marco no perfil Windows. Guarde a saída JSON em local privado. Em janela aprovada pelo responsável, após reiniciar o Windows, reabra o mesmo perfil. Aguarde pelo menos 61 segundos desde o corte e conclua a operação em até 24 horas. Os prazos da saída são segundos Unix.

```powershell
python -I -B -S WOLF-Estudio.pyz recuperacao retomar $pastaNova
```

O comando exige o mesmo registro de instalação, abertura do marco pelo perfil e tempo de atividade do Windows inferior ao intervalo desde o corte, com dois segundos de margem. Verifica a rejeição do evento repetido, a permanência do recibo original e a recuperação por consulta. O resultado esperado é `aprovacao` com nove chamadas distintas, oito entregas, saldo 14 e alerta local. A segunda leitura apresenta `releitura=true` e preserva as chamadas. A comprovação independente do reinício cabe ao operador. Alterações de relógio invalidam a evidência.

## 20.4 · Restauração em uma segunda estação

Na origem, escolha uma senha temporária exclusiva de 15 a 256 caracteres, com até 256 bytes em UTF-8. Informe-a no terminal quando solicitada.

```powershell
python -I -B -S WOLF-Estudio.pyz recuperacao exportar $raizNova
```

O exercício cria uma tarefa, uma nota, um segredo fictício e um recibo de soma zero. Após a cópia protegida, suspende o operador e verifica que a sessão já aberta perdeu a permissão de criar tarefas. Leve apenas a subpasta `transferencia` com `amostra.wolf15` e `prova.bin` à segunda estação por meio autorizado. A pasta `origem` contém estado local em claro. Confira o SHA-256 da prova com o responsável por canal independente. Transmita a senha separadamente. Não registre a senha ou os arquivos no repositório.

No destino, em outro perfil de proteção, use o caminho da pasta recebida e a soma emitida na origem. Complete em até 24 horas.

```powershell
python -I -B -S WOLF-Estudio.pyz recuperacao restaurar $transferencia $destinoNovo --sha256 $soma
```

O comando confere o manifesto cifrado e a cópia. Exige marca de instalação diferente, recusa do desafio DPAPI da origem e sucesso de um novo desafio local. O manifesto guarda um resumo de MachineGuid com sal aleatório dentro da cifra. A verificação distingue instalações e contextos de proteção. Clonagem, reinstalação ou perfis móveis podem afetar o resultado. O responsável deve confirmar o uso de duas estações físicas distintas.

O exercício exige que a tarefa, a nota e o recibo subsistam, que o acesso antigo falhe, que o segredo esteja inativo e que uma nova soma sem autorização seja recusada. O novo gestor usa senha aleatória descartada ao concluir. Descarte as pastas de treino conforme a política do ambiente após a revisão. Para recuperar um projeto de uso efetivo, siga o procedimento de [custódia](custodia15.md).

## 22.3 · Medição e decisão

A meta proposta para o exercício é perda zero dos registros confirmados verificados e até 300 segundos de execução técnica. Compare `confirmacoes_perdidas`, `tempo_tecnico_ms` e `dentro_da_meta_tecnica` na primeira conclusão. O intervalo total `segundos_desde_marco` inclui espera e transporte desde o marco da prova. O tempo técnico começa ao entrar na retomada ou restauração, após a entrada da senha. Registre à parte a indisponibilidade real. A meta técnica não estabelece o prazo empresarial de recuperação.

Em falha ou meta excedida, o operador preserva a evidência, suspende o avanço e aciona o responsável pelo projeto. O auditor confere versão do pacote, autorização das estações, registro de reinício, horários, alertas e saídas resumidas. Não use uma releitura rápida para substituir uma primeira medição lenta. O responsável empresarial decide disponibilidade esperada, prazos operacionais e aceite.

## Evidência local

```powershell
python -E -s -B -S -m unittest -v tests.test_recuperacao16
```

Os quatro testes passaram em 18,602 s. O PYZ montado pelo empacotador do Estúdio executou o preparo e recusou a retomada imediata. Foram usados interrupção real de subprocesso, SQLite, DPAPI e CNG. A suíte simulou a passagem do tempo e a separação de instalações e perfis para exercitar os caminhos de sucesso. A mesma instalação, o mesmo contexto DPAPI mesmo com marca diferente e a soma inválida foram recusados. Uma medição simulada acima de 300 segundos sinalizou a violação da meta.

A prova empresarial dos itens 17.3, 20.4 e 22.3 continua pendente de reinício observado, segunda estação autorizada, disponibilidade e resposta a incidentes validadas pelo operador.
