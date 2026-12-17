# Equipes de análise por projeto

O [catálogo local](../../packages/agents/times.py) guarda versões da configuração de dois especialistas. A [fila](../../packages/orchestration/fila.py) verifica a sessão e controla a transação do índice SQLite. Em projetos protegidos, a publicação cabe ao gestor. O operador escolhe uma equipe para a rodada e o supervisor decide sobre o resultado.

## O que uma versão fixa

| Etapa | Modelos permitidos | Provedores permitidos |
|---|---|---|
| Integridade | `cobertura` ou `cadastro` | `local`, `processo` ou `acp` |
| Variação | `limiar` ou `robusto` | `local`, `processo` ou `acp` |

Cada etapa define um provedor, um dos [modelos locais](../../extensions/local/analistas.py), um prazo de 1 a 60 segundos e uma alternativa opcional. A alternativa precisa ser outro provedor e conserva o modelo. A configuração recusa campos extras, inclusive endereços, comandos e credenciais. O [perfil ACP desta prova](../../packages/providers/acp.py) usa um processo local com os analistas incluídos no pacote.

O teto de 2 a 4 tentativas vale para toda a rodada. O [controle da execução](../../packages/agents/roteamento.py) contabiliza reservas e preserva saldo para a próxima etapa. Uma nova publicação passa a valer para as próximas rodadas. A rodada em andamento mantém a versão escolhida, inclusive após reabrir a fila.

## Publicação e restauração

`salvar` recebe a versão que o editor abriu. Use zero para criar uma equipe e a versão vigente para publicar a próxima. Duas edições diferentes sobre a mesma versão produzem uma publicação e uma recusa. Se o mesmo autor repetir a base imediatamente anterior com perfis e teto idênticos, a resposta preserva a publicação e o instante originais.

`listar` mostra a versão vigente de cada nome. `obter` consulta uma versão específica. Cada registro expõe somente `nome`, `versao`, `perfis`, `teto`, `instante` e `usuario`. O usuário fica nulo no projeto aberto. `validar` confere a estrutura sem alterar a entrada.

A tabela opcional `perfis_equipe` surge na primeira publicação. A fila muda a versão do índice na mesma transação. O catálogo não executa commits. Cada resumo SHA-256 inclui a organização, o projeto, a versão serializada e o resumo da publicação anterior daquela equipe. A [verificação de cópia](../../packages/memory/copia.py) chama `conferir` para validar a estrutura, a ordem dos registros, os instantes e os resumos de todas as versões.

Essa cadeia detecta alterações acidentais, lacunas intermediárias e cópia de uma linha entre projetos. Uma pessoa com controle dos arquivos pode recalcular resumos ou restaurar um estado anterior. A cadeia isolada também pode perder a última versão sem detectar o corte se nenhuma outra referência exigir aquela versão. Proteja a pasta e mantenha cópias confiáveis.

## Evidências e reprodução

Em Windows com Python 3.12.10 e SQLite 3.49.1, os [nove testes do catálogo](../../tests/test_times.py) passaram em uma cópia descartável. O teste de concorrência sincronizou dois editores em conexões SQLite distintas. Só uma das edições foi publicada. Os demais testes cobriram reversão da criação, reenvio, consulta histórica, tipos e limites, todos os pares de provedores e modelos, troca de projeto e alteração de versões antigas numa cópia.

A [prova de migração](../../ensaios/migracao_times.py) requer o arquivo `WOLF.pyzw` da distribuição 0.4.0 com SHA-256 `80e776340820428f490eb4714ae3bd4ef541d01a21e98ba8385c22664c372ea3`. Na raiz de uma cópia descartável do código, indique o arquivo anterior no segundo comando.

```powershell
python -E -s -B -S -m unittest -v tests.test_times
python -I -B -S ensaios/migracao_times.py .\WOLF-0.4.0.pyzw
```

O roteiro monta o aplicativo novo e informa seu SHA-256. Os dois pacotes usam a mesma pasta temporária e contas sintéticas de gestor, operador e supervisor. A versão 0.4.0 aprova os dois relatórios de exemplo e deixa a integridade confirmada na primeira rodada. Após publicar a equipe na 0.5.0, o aplicativo antigo recusou a abertura do índice. A rodada antiga executou apenas a variação.

Na segunda rodada, a integridade usou ACP local e a variação usou o provedor `processo`. O saldo caiu de 3 para 2 e depois para 1. A versão 2 foi publicada entre as etapas. Ao reabrir, a rodada continuou na versão 1. O sistema recusou iniciar outra rodada com a configuração obsoleta.

As duas rodadas terminaram com os mesmos quatro achados. Os estados dos 20 itens confirmados permaneceram iguais. O ensaio interceptou o conector e o importador e verificou zero chamadas adicionais. A verificação de integridade do SQLite passou. As senhas foram geradas em memória e não apareceram em claro nos arquivos SQLite examinados. O ensaio usa a API da fila dentro dos pacotes e não exercita a interface gráfica ou provedores externos.
