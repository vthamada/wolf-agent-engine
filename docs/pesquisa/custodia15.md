# Custódia do projeto empresarial

**14/12/2026 · Base 94a411d · Windows e Python 3.12.10** · [Roadmap 20](../roadmap.md#versão-20) · [Implementação](../../packages/security/custodia.py) · [Testes](../../tests/test_custodia.py)

## Operação por referência

A unidade de confiança é uma raiz empresarial exclusiva de uma organização e de um projeto, com permissões do sistema operacional restritas ao serviço e ao administrador. O [controle de usuários](../../packages/security/acesso.py) deve estar ativo. O gestor associa uma referência a uma identidade operacional habilitada. Use um usuário operador distinto para cada agente que precise de credencial própria. O mesmo nome em outra organização ou projeto não compartilha a referência.

O [vínculo DPAPI](../../packages/security/protecao_local.py) inclui projeto, identidade, referência, revisão e vencimento. A primeira gravação exige revisão esperada zero. A rotação troca o material e aumenta a revisão. A revogação elimina o valor e preserva a revisão. Após o vencimento, o acesso é negado e a próxima operação confirmada limpa o material vencido. A transação impede uso simultâneo e troca por revisão antiga. A suspensão da conta bloqueia o acesso. Revogar também no fornecedor continua obrigatório. A rotação local não invalida uma cópia já entregue ao serviço remoto.

Para usar o cofre na versão empacotada, o gestor abre um terminal interativo na pasta do aplicativo. Os exemplos abaixo são independentes de contas de IA. Use exclusivamente padrões de teste na validação. A primeira operação pressupõe um projeto protegido com gestor e operador cadastrados.

```powershell
python -I -B -S WOLF-Estudio.pyz custodia .\projetos empresa alpha gestor estado lia fonte
python -I -B -S WOLF-Estudio.pyz custodia .\projetos empresa alpha gestor rotacionar lia fonte 0 --dias 7
python -I -B -S WOLF-Estudio.pyz custodia .\projetos empresa alpha gestor rotacionar lia fonte 1 --dias 7
python -I -B -S WOLF-Estudio.pyz custodia .\projetos empresa alpha gestor revogar lia fonte 2
```

A CLI não exibe material em claro nem aceita segredos em argumentos. O controlador confiável pode executar `Cofre(fila).usar(referencia, revisao, adaptador)` com sessão de operador. A função chama o adaptador escolhido pelo controlador, descarta seu retorno e limpa o buffer mutável. Nunca aceite funções ou destinos de um agente. Um adaptador autorizado tem acesso ao valor durante a operação. Python pode conservar cópias temporárias em memória. Os registros do projeto indicam acesso e resultado, sem o segredo. Cada integração precisa validar escopo e tratar resultados incertos em livro próprio. Os clientes de assinatura continuam responsáveis pelas respectivas sessões oficiais.

## Exportação e restauração

Interrompa trabalhadores e gravações, inclusive os controladores de consumo. Concilie envios pendentes. Mantenha origem, arquivo e destino em diretórios locais protegidos. Guarde a senha exclusiva e a soma recebida pelo gestor em canais independentes. Informe em `$soma` a soma SHA-256 do arquivo gerado na origem confiável.

```powershell
python -I -B -S WOLF-Estudio.pyz custodia .\projetos empresa alpha gestor exportar .\reserva.wolf15 --dias 7
python -I -B -S WOLF-Estudio.pyz custodia .\recuperado empresa alpha novo-gestor restaurar .\reserva.wolf15 --sha256 $soma
python -I -B -S WOLF-Estudio.pyz empresa .\recuperado empresa alpha novo-gestor auditoria
```

O exportador usa a exclusividade da [fila](../../packages/orchestration/fila.py), recusa turnos ativos e mantém transações SQLite nos bancos da partição. Sobre as cópias em memória valida o [catálogo](../../packages/memory/copia.py), executa verificações de integridade, troca dados DPAPI para transporte e protege o conjunto pelo [envelope autenticado do WOLF](../../packages/security/cifra.py). A cópia temporária em disco recebe o envelope cifrado. Há limite de 256 bancos, 48 MiB antes da codificação e 64 MiB no conteúdo a cifrar. Raízes mistas, nomes desconhecidos no projeto, outros projetos no livro e reservas ou envios em andamento impedem a operação.

| Componente | Comportamento no destino |
| --- | --- |
| Índice e fila | Preserva missões, históricos, recibos e auditoria. Contas anteriores ficam inativas, com verificadores substituídos. Um gestor com nome novo e senha nova é o único usuário habilitado. |
| Conhecimento e equipe | Transfere fatos ainda válidos e missões sem ocupantes. Protege novamente no usuário Windows de destino antes da publicação. O índice de busca é regenerado no acesso. |
| Conversas do catálogo | Somente formato 6 vinculado ao mesmo escopo protegido e sem turnos pendentes. A instalação individual do Estúdio segue o [procedimento próprio](atualizacao.md). |
| Consumo | Preserva os recibos, inclusive incertezas, e os limites. Remove caches, vínculos e políticas de despacho. Requer autorização nova para operar. |
| Skills e Evolution | Preserva a biblioteca e o histórico do projeto. Zera os tetos de autonomia. Revise versões e permissões antes de voltar à operação. |
| Segredos e governança simulada | Exclui o cofre de conectores e o banco de simulações. Reprovisione referências e repita aprovações. Não exporta a sessão Windows ou autenticações de terceiros. |

Restaure sempre em pasta inexistente. Compare os identificadores de recibos e o estado das missões com a última evidência externa disponível. Uma fotografia antiga não incorpora efeitos posteriores. Bloqueie execução se não puder reconciliá-los. Cadastre novamente as credenciais e autorizações necessárias somente após a conferência. Não deixe as duas instalações processarem a mesma fila.

## Retenção e descarte

O prazo de restauração é de sete dias por padrão e pode variar de um a noventa dias. É uma política de aplicação baseada no relógio local. Ela não destrói automaticamente o arquivo ou impede tecnicamente que uma pessoa com acesso ao envelope e à senha o decifre fora do programa. O gestor deve manter uma relação privada das cópias autorizadas, registrar vencimentos e eliminar arquivos identificados após verificar a nova cópia. A ação abaixo remove apenas uma cópia autenticada da própria partição após conferência da soma. É irreversível para o arquivo selecionado e não garante eliminação física em mídias ou outras cópias.

```powershell
python -I -B -S WOLF-Estudio.pyz custodia .\projetos empresa alpha gestor excluir .\reserva.wolf15 --sha256 $soma --confirmar
```

## Evidência e limites

`python -E -s -B -S -m unittest -v tests.test_custodia` passou em seis testes em 19,976 s. A prova sintética usou DPAPI e Windows CNG reais no mesmo perfil. Exercitou primeira gravação, rotação, expiração e revogação, suspensão, cópia indevida, retenção, alteração de arquivo, exclusão com confirmação, outro escopo e recuperação em nova pasta. O destino reabriu a missão de equipe e a anotação de conversa protegida, manteve uma tarefa e o mesmo recibo de consumo de uma soma zero. A credencial anterior do gestor e a do operador foram recusadas. Uma nova soma sem autorização também foi recusada. Nenhum modelo, fonte comercial ou serviço externo foi acionado.

Para validar em outro computador autorizado, instale a mesma revisão, confira a assinatura de distribuição, transporte o arquivo cifrado e a soma por canais independentes e restaure com gestor novo. Verifique a leitura da conversa e da missão no perfil de destino e a recusa pelo perfil anterior sobre os arquivos restaurados. Compare todos os recibos, tente um acesso suspenso, confirme a ausência de vínculos ativos e só então decida se troca a instalação. Esse ensaio físico permanece pendente. O cofre não cobre cópias históricas externas ou acesso direto aos bancos pelo administrador do sistema.
