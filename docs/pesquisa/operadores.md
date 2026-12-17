# Acessos locais por projeto

Ensaio do WOLF 0.4 com contas e projetos sintéticos. A [tela de acessos](../../apps/desktop/operadores.py) exibe as ações do papel atual. A [fila](../../packages/orchestration/fila.py) e o [controle local](../../packages/security/acesso.py) verificam as permissões a cada operação.

## Uso na janela

1. Confira a organização e o projeto em **Acessos**. A opção **Ativar proteção** cadastra o gestor inicial e exige confirmação. **A ativação é irreversível no aplicativo.** Guarde a senha do gestor. Bancos e cópias anteriores permanecem em claro. O gestor precisa de Windows com CNG para criar [novas cópias cifradas](cifra.md). Restrinja o acesso à pasta.
2. A ativação inicia a sessão do gestor. Em **Criar acesso**, cadastre um operador para executar as missões e um supervisor distinto para decidir sobre elas. O gestor também pode criar um auditor. Use identificadores sintéticos de até 32 caracteres, com letras de a a z, números e hífen. Comece com uma letra ou número.
3. O gestor pode selecionar outra conta e usar **Suspender**, **Reativar** ou **Redefinir senha**. Toda senha nova deve ser digitada duas vezes, com pelo menos 15 caracteres e até 256 bytes em UTF-8. Os espaços fazem parte da senha.
4. Gestor e auditor podem abrir **Trilha do projeto**. A tela mostra até 100 eventos recentes, com horário local, usuário, ação, alvo e resultado. **Atualizar** consulta de novo o mesmo projeto.
5. Use **Encerrar sessão** para trocar de conta. **Fechar** apenas dispensa o diálogo. **Trocar minha senha** encerra a sessão após salvar. A sessão dura até 15 minutos. O controle local bloqueia por 60 segundos após cinco falhas na conta.

## Verificação em 12/12/2026

Em cópia descartável, sem credenciais, no Windows com Python 3.12.10 e SQLite 3.49.1, os seis [testes de controle](../../tests/test_operadores.py) passaram. Cobrem permissões, limites em UTF-8, confirmação, expiração, administração das contas, erro de entrada sem saída no terminal e seleção dos campos da trilha. Para repetir na raiz da cópia, sem exigir Tk, execute `python -E -s -B -S -m unittest -v tests.test_operadores`.

O [roteiro da janela](../../ensaios/verificar_acessos.py) passou com Tk oculto, pastas temporárias e diálogos de confirmação simulados. Para repetir na mesma cópia, execute `python -I -B -S ensaios/verificar_acessos.py`. O roteiro conferiu três etapas.

1. Ativação da proteção, criação de operador, consulta da trilha, encerramento da sessão e cancelamento da entrada.
2. Criação e restauração de arquivo cifrado pelo gestor com senha própria da cópia. Após a restauração, a tela exigiu nova entrada e a missão reapareceu para o operador. Essa etapa usou Windows CNG e o roteiro informa se precisar omiti-la por indisponibilidade.
3. O operador só encontrou troca da própria senha, encerramento e fechamento em **Acessos**. Ao avançar o relógio até o vencimento e chamar `Janela._vigiar()`, a [janela](../../apps/desktop/janela.py) fechou o diálogo, limpou a identidade, a missão e os totais e desabilitou os controles.

A verificação exercitou os controles sem aferir a apresentação visual nem o intervalo real do temporizador.
