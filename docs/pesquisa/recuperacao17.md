# Recuperação pelo Estúdio

14/12/2026 · Base local `d6ea8c4` · [Roadmap](../roadmap.md) · [Controles visuais](../../apps/studio/web/recuperacao.js) · [Adaptador local](../../apps/studio/recuperacao_ui.py) · [Exercício original](recuperacao16.md)

## O que o exercício demonstra

Na área empresarial, entre em um projeto protegido e abra **Recuperação**. Gestores podem preparar e verificar as provas. Os demais participantes autenticados consultam a situação e os resultados resumidos. A interface trabalha com tarefas sintéticas, sem acessar o estoque, provedores ou conversas reais. A restauração testa uma cópia descartável, sem substituir o projeto em uso.

O [servidor](../../apps/studio/empresa_ui.py) fornece a identidade registrada na sessão. A [fila](../../packages/orchestration/fila.py) verifica o papel, mantém a exclusividade do projeto e audita a ação. O adaptador exige a versão exibida antes de agir. O navegador não fornece nomes de pastas, caminhos de destino ou identidade de operador. Em caso de perda da resposta, use **Atualizar** para consultar o estado persistido antes de decidir como prosseguir.

## 17.3 · Reinício

1. O gestor escolhe **Preparar reinício**. Um trabalhador grava o primeiro resultado em uma fonte SQLite de treino e termina antes de confirmar a etapa na fila.
2. Confira a mensagem de uma resposta preservada e os horários. O WOLF mantém o Windows ligado. Em janela autorizada, reinicie a estação e entre com o mesmo perfil Windows no mesmo projeto. A prova aguarda pelo menos 61 segundos desde o corte e vence em até 24 horas.
3. Clique em **Verificar retomada**. O [controlador](../../packages/memory/recuperacao.py) verifica o marco protegido, a instalação e o tempo de atividade. Ao concluir, confirme nove chamadas distintas, oito entregas, saldo 14, nenhuma confirmação perdida e o alerta de aprovação. Use a primeira medição para avaliar o tempo técnico. Uma nova consulta da situação recupera os números registrados.

A prova da interface é separada das pastas preparadas pela linha de comando. Um exercício iniciado no terminal precisa ser retomado pelo [procedimento original](recuperacao16.md). O tempo de atividade auxilia a verificação. O operador deve validar o reinício e a integridade dos relógios.

## 20.4 · Outra estação

Na origem, informe uma senha temporária exclusiva com pelo menos 15 caracteres e no máximo 256 bytes em UTF-8. Confirme a senha e escolha **Criar arquivo cifrado**. O gestor pode repetir **Baixar arquivo de teste** enquanto ele for válido sem criar outra amostra.

Transporte o arquivo `.wolf17` por meio autorizado. Envie a senha separadamente e confira o SHA-256 por canal independente. No destino autorizado, entre como gestor em uma instalação do mesmo pacote, com os mesmos identificadores de organização e projeto e outro contexto de proteção do Windows. Antes do vencimento, selecione o arquivo e informe o SHA-256 e a senha. Use **Verificar restauração**. A prova exige instalação e proteção distintas, tarefa, histórico e recibo preservados, conta antiga recusada, segredo inativo e bloqueio de chamada sem autorização.

O adaptador empacota os dois arquivos cifrados do exercício do terminal em um envelope autenticado pelo [módulo CNG](../../packages/security/cifra.py). O escopo do projeto e o identificador de formato são conferidos após a abertura do envelope. O limite é de 6 MiB antes de codificar em base64. A prova no destino usa diretório temporário local. O diário impede uma nova restauração da mesma soma após a confirmação. O envelope armazenado na origem deixa de estar disponível no vencimento e é removido da tabela na próxima consulta de estado confirmada. Cópias baixadas permanecem sob responsabilidade do gestor. Os registros de exercício e as pastas sintéticas de reinício permanecem junto aos dados protegidos da instalação, em diretório separado do projeto. Preserve essas evidências segundo a política local.

## Verificação

```powershell
node --check apps/studio/web/recuperacao.js
python -E -s -B -S -m unittest -v tests.test_recuperacao_ui
```

Em Windows com Python 3.12.10, passaram os três [testes dirigidos](../../tests/test_recuperacao_ui.py) em 34,651 s. O corte de processo, os arquivos de treino, SQLite, DPAPI e CNG foram reais. Os testes simularam o novo ciclo do Windows, a passagem do tempo e a separação das instalações e dos perfis para os casos positivos. Foram recusados, entre outros, o usuário suspenso, uma versão antiga, dados fora do escopo, uma senha errada, o mesmo computador e o reuso de uma restauração confirmada. A sintaxe foi verificada com Node.js 25.9.0.

No Edge sem janela, com perfil temporário e projeto sintético via HTTP local, o módulo montado diretamente na página preparou o corte, mostrou uma resposta preservada, recusou a retomada antes de reiniciar e limpou os campos de senha. O arquivo baixado teve o mesmo SHA-256 apresentado. Ao selecionar esse arquivo na mesma estação, a restauração foi recusada e a senha foi limpa. Este ensaio com o módulo montado diretamente não percorreu a navegação do menu.

Continuam pendentes o reinício observado, a segunda estação autorizada e a medição empresarial da disponibilidade, recuperação e perda. O exercício não estabelece aceite do piloto ou habilitação de um serviço.
