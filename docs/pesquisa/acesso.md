# Contas locais por projeto

O [controle de acesso](../../packages/security/acesso.py) é opcional na [fila local](../../packages/orchestration/fila.py). A versão 1 mantém o projeto aberto. A ativação cria o primeiro gestor e muda o índice para a versão 2. O aplicativo exige uma sessão nas operações protegidas, inclusive depois de reabrir a pasta. Não há comando para voltar à versão 1.

Use um identificador de 1 a 32 caracteres, iniciado por letra minúscula ASCII ou número. Os demais caracteres também podem incluir hífen. Após a ativação, crie contas distintas para execução e supervisão. Mantenha um segundo gestor se precisar de recuperação local. A perda das senhas de todos os gestores impede recuperar a administração pelo aplicativo.

| Papel | Ler | Operar | Decidir | Exportar | Administrar e copiar | Auditar |
|---|---|---|---|---|---|---|
| Gestor | Sim | — | — | — | Sim | Sim |
| Operador | Sim | Sim | — | Sim | — | — |
| Supervisor | Sim | — | Sim | Sim | — | — |
| Auditor | Sim | — | — | — | — | Sim |

Cada conta tem um papel fixo. O gestor cria, suspende e reativa contas e redefine senhas. O último gestor ativo não pode ser suspenso. Todos podem trocar a própria senha. A autorização para copiar permanece sujeita às restrições do [mecanismo de cópia](../../packages/memory/copia.py).

## Decisões da prova local

- A senha exige ao menos 15 caracteres e ocupa até 256 bytes em UTF-8. Espaços e acentos são preservados. A [orientação de autenticação da OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) fundamenta o mínimo para acesso sem segundo fator e a mensagem genérica em caso de falha.
- Cada definição de senha gera 16 bytes aleatórios de sal. O índice guarda o sal e o verificador PBKDF2-HMAC-SHA256 de 32 bytes. A escolha de 600 mil iterações segue o parâmetro para PBKDF2 da [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html#pbkdf2). Usamos [hashlib.pbkdf2_hmac](https://docs.python.org/3.12/library/hashlib.html#hashlib.pbkdf2_hmac) com OpenSSL e [secrets.compare_digest](https://docs.python.org/3.12/library/secrets.html#secrets.compare_digest). O custo precisa de medição no equipamento de destino.
- Cinco erros consecutivos na mesma conta iniciam uma espera de 60 segundos. Durante a espera, novas tentativas são recusadas sem prorrogar o prazo. As demais contas mantêm acesso. A tentativa para conta inválida ou suspensa também executa uma derivação. A tela informa a mesma falha. A [OWASP recomenda contabilizar erros por conta](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#login-throttling). Os números são escolhas locais.
- A sessão expira no instante de emissão mais 900 segundos, mesmo com uso contínuo. O prazo é uma escolha local baseada no conceito de [validade absoluta](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#absolute-timeout). Um registro em memória associa o objeto emitido ao processo, arquivo, organização, projeto, conta e revisão. Recriar o objeto com os mesmos campos não permite entrar. Suspender, reativar ou trocar a senha invalida sessões anteriores na próxima verificação, inclusive em outro processo.

## Transação e limites

A fila serializa as operações, mantém o relógio do projeto e controla a transação. Para ativação, login e alteração de contas, ela inicia `BEGIN IMMEDIATE`. O módulo não confirma transações. Em falha de login, o chamador precisa confirmar a contagem e o registro de auditoria antes de propagar `PermissionError`. A conferência de uma cópia apenas lê a estrutura e verifica as contas e a presença de gestor ativo.

A proteção vale para operações da aplicação. Quem controla a pasta, o processo ou o relógio do sistema está fora dessa garantia. Restrinja as permissões dos arquivos pelo sistema operacional. O índice contém os verificadores de senha e a trilha local. Também proteja as cópias e os relatórios exportados. Uma restauração pode recuperar as contas e senhas válidas na data da cópia. A prova não inclui segundo fator, criptografia do índice, autoridade externa de identidade ou auditoria imutável.

## Evidências

Em Windows, Python 3.12.10 e SQLite 3.49.1, os [dez testes](../../tests/test_acesso.py) passaram em cópia temporária com ambiente mínimo, senhas geradas durante a execução e dados sintéticos. O comando a partir da raiz da cópia é `python -E -s -B -S -m unittest -v tests.test_acesso`.

Nove testes cobrem reversão da ativação, derivação e sal, matriz de permissões, espera persistente após reabrir o banco, expiração, encerramento, objeto de sessão recriado, cópia do índice, alteração de escopo, último gestor, suspensão seguida de reativação, troca de senha por outro processo Python e rejeição de um índice inconsistente.

O décimo reproduz uma disputa entre duas linhas de execução na mesma instância da fila. Após o primeiro item confirmado, uma entrada concorrente recebia `WorkerBusy`, mas encerrava a sessão ativa e fazia a ação de cancelar aparecer ao operador. A chamada seguinte ainda exigia autenticação. Com a correção, tanto a entrada quanto a saída concorrentes recebem `WorkerBusy`. A sessão e a identificação do operador na trilha permanecem intactas. A visão mostra apenas avançar e pausar. A validação das telas é separada.
