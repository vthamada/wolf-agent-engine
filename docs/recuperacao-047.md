# Recuperação conjunta da organização · entrega 20.4

Revisão de partida `0f8ee6a`. A [avaliação crítica](avaliacao-critica-estudio-18.md) mostrou que uma raiz criada pela interface ultrapassava o formato de projeto único ao cadastrar o segundo projeto. A [custódia](../packages/security/custodia.py) preserva a API anterior e introduz o formato separado `.wolforg`. Ele exige a marca de instalação da Central, administração, lista completa de projetos protegidos, uma sessão de gestor em cada projeto e um livro de consumo já inicializado. A cópia individual `.wolf15` continua exclusiva de um projeto.

## Operação assistida

1. Pare os serviços e os despachos. Confira as chamadas pendentes. A exportação rejeita reservas e envios em curso, projetos omitidos, arquivos desconhecidos na raiz e escopos divergentes. Um resultado incerto continua incerto. Nunca faça outro envio para descobrir se o anterior terminou.
2. Use uma pasta de saída local protegida, fora da raiz original. No terminal interativo do Windows, substitua os identificadores e caminhos dos exemplos. Inclua cada projeto além da administração exatamente uma vez. Cada gestor digita sua própria senha na entrada oculta. Para recuperar, indique nomes novos para os gestores. Use senhas distintas e guarde a senha da cópia em canal separado do arquivo.
3. Registre o SHA-256 devolvido, contagem de projetos e bases, hora de corte, validade e responsável. A validade padrão é sete dias, com intervalo de um a 90 dias. O vencimento impede a restauração via WOLF e não apaga o arquivo.
4. Restaure em uma pasta inexistente, em volume local. Confira o digest por canal confiável. Não sobreponha a origem. Compare totais, recibos, trilha e estado do diário em cada projeto. Registre tempo e perda em relação ao corte. Mantenha a origem parada durante a verificação e escolha uma única raiz para a retomada.
5. Antes de qualquer execução, refaça os vínculos e a avaliação, confira os limites e reconcilie efeitos incertos com os provedores. Para abandonar o exercício, descarte a área de restauração conforme a política de retenção e volte à origem somente após verificar que não houve escrita externa.

```powershell
python -I -B -S estudio.py custodia .\origem org administracao gestor exportar-org .\copia.wolforg --incluir azul gestorazul --incluir verde gestorverde --dias 7
python -I -B -S estudio.py custodia .\destino org administracao novo restaurar-org .\copia.wolforg --incluir azul novoazul --incluir verde novoverde --sha256 $digest
```

Para excluir somente a cópia confirmada, use `excluir-org` na raiz autorizada com os mesmos projetos, `--sha256 $digest` e `--confirmar`. Também exige confirmação de integridade e senha. No programa empacotado, substitua `estudio.py` pelo arquivo `WOLF-Estudio.pyz` e use o Python da mesma versão.

## Propriedades verificáveis e limites

A operação retém as travas de projeto e de escrita dos bancos, revalida o inventário e cifra o conjunto em memória. O envelope usa o mecanismo autenticado de [cifra](../packages/security/cifra.py). O arquivo reúne índices, filas e artefatos suportados de cada projeto, diários, liberações, governança local e um livro compartilhado. O diário precisa concordar com o marco do índice e cada seleção vinculada à instalação deve ter o recibo correspondente. A restauração verifica a fila de cada projeto em área temporária antes de publicar a pasta inteira.

O destino recebe uma nova conta de gestão por projeto. Credenciais antigas, autorizações de consumo, cache de resultados do livro e segredos dos conectores ficam desativados ou de fora. O histórico de uma liberação permanece consultável. Uma avaliação em andamento ou aceita passa a suspensa e os incidentes abertos continuam pendentes. Permanecem fora da cópia os ensaios de continuidade vinculados à máquina, arquivos externos de evidência, conexões pessoais e conversas do Desktop individual. A raiz deve ser de uso exclusivo da Central, sem servidores ou bancos de outras aplicações. A implementação limita a organização a 64 projetos incluindo administração, 256 bases e envelope de até 64 MiB em claro.

## Regressão

Execute `python -B -S -m unittest -v tests.test_custodia tests.test_custodia_org` no Windows. A regressão isolada usa perfis temporários, sem dados comerciais nem chamadas de IA. Cobre administração e dois projetos, seis bases, livro único, dois lançamentos preservados, permissões descartadas, nova avaliação, escopo incompleto, sessão ausente, destino ocupado, resumo divergente, reserva, envio, incerteza e retenção do recibo de liberação após suspensão. Os [testes de projeto único](../tests/test_custodia.py) mantêm a referência anterior. Consulte também os [testes organizacionais](../tests/test_custodia_org.py).

A restauração em outro computador autorizado, a comparação com as metas reais da empresa e o aceite operacional permanecem em aberto no [roadmap](roadmap.md). Este ensaio não autoriza substituição de uma raiz de produção.
