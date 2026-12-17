# Despacho de assinaturas por agente

14/12/2026 · base `4e09d36` com alterações locais · [Roadmap](../roadmap.md) · [Contas](contas15.md) · [Despacho](../../packages/orchestration/despacho.py) · [Livro](../../packages/providers/consumo.py) · [Testes](../../tests/test_despacho.py)

## Escopo e uso

O comando `despacho` conecta o vínculo de uma conta à execução de um turno público. Requer projeto protegido, sessão de operador titular, supervisor independente, referência da conta, vínculo ativo com versão conhecida e limite global configurado conforme [contas e limites](contas15.md). Use o cliente oficial autenticado e confira que créditos extras estão desativados. O WOLF exige confirmação humana desse ponto. A sonda de identidade sozinha não comprova essa configuração.

O [Codex](../../packages/providers/assinaturas.py) e o [Claude Code](../../packages/providers/claude.py) aceitam a modalidade assinatura. O comando recusa API paga, executor, modelo local e Antigravity. A modalidade fica fixada no vínculo. A resposta não dispara outra operação, mesmo que o cliente devolva uma indicação de delegação.

Exemplo de arquivo de envio com identificadores sintéticos, sem texto ou credenciais. Consulte a versão em `contas executar` com a ação `estado`. Enviar pode consumir a assinatura.

```json
{"acao":"enviar","grupo":"grupo","agente":"lia","missao":"m1","chave":"passo-1","versao":2,"dispositivo":"pc","dados":"publicos","complexidade":2,"qualidade":75,"teto":10000}
```

```powershell
python -E -s -B -S -m packages.orchestration.despacho .\projetos empresa alpha leo envio.json
python -E -s -B -S -m packages.orchestration.despacho .\projetos empresa alpha leo consulta.json --mostrar
```

O terminal solicita a senha, apresenta a rota e pede o texto sem eco e a confirmação por turno. Só use textos públicos. O operador responde pela classificação do texto. Não há classificação automática. A opção `--mostrar` permite exibir o texto no terminal interativo. Evite terminais gravados. Por padrão sai somente o recibo resumido.

Para consultar sem nova sonda ou inferência, use o mesmo escopo, chave e versão em `consulta.json`.

```json
{"acao":"consultar","grupo":"grupo","agente":"lia","missao":"m1","chave":"passo-1","versao":2}
```

## Decisões e recuperação

- Antes do envio, o livro confere política, titular, modelo, modalidade e orçamentos na reserva e novamente no despacho. A sessão e as revisões de titular e supervisor são verificadas no índice do projeto. A auditoria contém ação e identificador derivado. O livro retém identificadores técnicos. Não use dados pessoais nos identificadores.
- Uma reserva ainda válida pode ser retomada com o mesmo pedido autorizado. Alterações de texto, dispositivo, versão ou parâmetros com a mesma chave são recusadas. A mudança de estado para `enviada` é persistida antes de chamar o cliente. Não ocorre reenvio automático. Após 300 segundos sem confirmação, na próxima transação, uma reserva vence como `cancelada` e um envio passa a `incerta`. Erro do cliente pode antecipar esse estado. Não crie outra chave para contornar a incerteza. Confira o provedor antes de conciliar.
- A confirmação grava contagem de tokens e resposta protegida pela DPAPI na mesma transação. O acesso requer o perfil Windows, o vínculo e a sessão válidos. O texto pode ser recuperado por até 24 horas e expira na próxima operação do livro. A expiração não libera o recibo para reenvio. Se houver revogação durante a chamada, a medição permanece e a leitura é recusada.
- `teto` é a reserva em tokens para admissão. Uma resposta pode ultrapassar a estimativa. O total medido substitui a reserva. Não se infere custo zero, franquia externa restante ou cobrança a partir dos tokens. A coordenação exige um livro central único. Identificadores de dispositivo são declarados pelo controlador. Instalações desconectadas ou cópias do livro não compartilham saldo.

Os clientes também consultam o titular imediatamente antes de enviar texto e o controlador reabre o projeto para validar permissões, revisão, rota e recibo. Uma troca nessa etapa impede o envio e mantém a reserva comprometida para conferência. Existe uma janela entre essa verificação e o processo oficial de inferência. Os clientes não oferecem uma transação atômica entre esses passos.

## Conciliar no projeto protegido

Com um extrato verificado, o auditor usa `python -I -B -S WOLF-Estudio.pyz contas executar projetos empresa alpha rui conciliacao.json`. O exemplo sintético registra 43 milionésimos de dólar e 16 tokens. Informe o SHA-256 da referência única do lançamento, sem o extrato bruto. Sem custo comprovado mantenha o recibo pendente. Use `null` se a medição de tokens for desconhecida.

```json
{"acao":"conciliar","grupo":"grupo","agente":"lia","missao":"m1","chave":"passo-1","versao":2,"conta":"ref-0123456789abcdef","provedor":"codex","referencia":"dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd","micros":43,"tokens":16,"confirmar":true}
```

A conciliação exige a revisão do envio original e um recibo confirmado ou incerto. Aceita repetir o registro idêntico, rejeita modificar o valor e não reativa contas revogadas. O livro genérico recusa conciliar, revogar ou finalizar diretamente uma operação vinculada. O registro financeiro não gera uma resposta perdida.

## Verificação e limites

```powershell
python -E -s -B -S -m unittest tests.test_despacho tests.test_contas tests.test_consumo tests.test_custodia
```

No Windows com Python 3.12.10, passaram os 20 testes de contas, consumo e custódia. A primeira disputa no mesmo projeto foi interrompida pela trava exclusiva do projeto antes de alcançar o livro. Corrigimos o ensaio para usar dois projetos da mesma organização e rodamos novamente `python -E -s -B -S -m unittest -v tests.test_despacho`. Passaram os oito testes em 54,388 s. Só um dos dois turnos concorrentes alcançou um cliente. A troca de titular bloqueou o envio após a reserva. A consulta após confirmação retornou a mesma resposta sem sonda. A perda da resposta antes do commit deixou a tentativa incerta sem novo envio.

Depois dessa primeira bateria, acrescentamos a sonda final de transporte, a conferência por auditor e a repetição dos mesmos identificadores em duas organizações. Os cenários usam projetos temporários, credenciais aleatórias e clientes simulados com criação de subprocessos proibida. As interrupções são injetadas por exceção e nova sessão no mesmo livro. As provas físicas e a disputa entre dois computadores em rede permanecem pendentes.

O comando opera separadamente do Estúdio. A existência do comando não demonstra que todos os caminhos de chamada passam pelo livro. Continuam pendentes a homologação externa com conta empresarial, a verificação entre estações, a conciliação com extratos e a validação dos demais conectores. Não houve consumo real de assinatura neste ensaio.
