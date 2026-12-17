# Consumo, escolha de rota e conciliação

**14/12/2026 · Itens 18.2, 18.3, 18.5 e E18 do [roadmap](../roadmap.md#versão-18)** · [Código](../../packages/providers/consumo.py) · [Testes](../../tests/test_consumo.py)

## Fronteira do controlador

O componente `Consumo` oferece uma API Python para o controlador de uma organização. Usa SQLite local e transações imediatas. As franquias são limites cadastrados pelo responsável. O módulo não descobre saldo nos provedores nem acessa contas. O [livro de turnos da operação](operacao.md) e as conversas por assinatura ainda mantêm seus próprios registros. Os limites descritos aqui valem para pedidos que passam pelo novo controlador.

O controlador autentica a pessoa, autoriza a finalidade e fornece referências técnicas para organização, projeto, grupo, agente, missão, dispositivo e conta. Não aceite esses parâmetros de uma saída do modelo. Um identificador de conta é uma referência opaca local. Os nomes das rotas, provedores e modelos são códigos do catálogo interno. Credenciais e identificadores pessoais ficam fora do livro.

## Exemplo executável sem provedor

```python
from tempfile import TemporaryDirectory
from packages.providers.consumo import Consumo, Rota

with TemporaryDirectory() as pasta:
    livro = Consumo(pasta, "empresa", relogio=lambda: 100)
    livro.limitar("mes", 20)
    livro.limitar("dia", 1, grupo="conselho")
    escopo = ("alpha", "conselho", "lia")
    rota = Rota("wolf", "soma", "local", "local", 1, 100, "internos", 0)
    livro.autorizar(escopo, rota, validade=1000, ttl=60)
    for chave in ("primeira", "segunda"):
        assert livro.somar(escopo, "balanco", chave, dispositivo="pc",
                           fonte="lote-v1", valores=[4, -4]) == 0
    assert livro.resumo("dia", grupo="conselho")["turnos"] == 1
    assert livro.consultar(escopo, "balanco", "segunda")["estado"] == "reutilizada"
```

## Contrato de integração

1. Crie `Consumo(pasta, organizacao)` com diretório local existente. Use `limitar(periodo, turnos, tokens=..., micros=..., **filtro)` para uma regra global e quantas regras locais forem necessárias. Os períodos são `dia`, `semana` a partir de segunda-feira e `mes`, em UTC. Filtros aceitos incluem projeto, grupo, agente, missão, conta, provedor e dispositivo. A ausência de filtro aplica o limite à organização. Um mesmo identificador de agente em vários grupos permite limite conjunto. Para distinguir agentes homônimos, use identificadores técnicos distintos.
2. Registre `autorizar(escopo, principal, alternativas=(), validade=..., ttl=0)`. Cada `Rota` identifica provedor, modelo, conta, modalidade, capacidade de 1 a 5, qualidade de 0 a 100, classes de dados admitidas, custo e disponibilidade. O cadastro habilita explicitamente a escolha entre todas as rotas listadas da mesma modalidade. Os indicadores de qualidade devem vir da avaliação da tarefa. `publicos` só permite dados públicos. `internos` admite também os internos já autorizados. Não há envio de dados pelo módulo. `revogar(escopo)` invalida a política anterior.
3. Faça `reservar(escopo, missao, chave, dispositivo=..., fonte=..., digest=..., dados=..., complexidade=..., qualidade=..., teto=...)`. A chave identifica a tentativa. Fonte deve identificar uma versão imutável e o digest SHA-256 deve cobrir a operação, os parâmetros e a versão do procedimento. O teto é o máximo de tokens solicitado. O controlador deve aplicá-lo no cliente externo e informar uma estimativa que cubra esse máximo. Uma rota precisa atender à capacidade, qualidade, política de dados, disponibilidade e todos os saldos. Entre as habilitadas, o menor custo conhecido tem preferência e a qualidade desempata. Não se considera uma rota de outra modalidade.
4. Somente o sucesso de `despachar(escopo, missao, chave)` autoriza uma chamada. O despacho revalida política e saldo, grava o início e devolve a rota efetiva. Uma consulta ou reserva repetida jamais autoriza outro envio. Grave `finalizar(escopo, missao, chave, estado, tokens=...)`, com `cancelada` antes do despacho, `confirmada` após a resposta ou `incerta` quando faltar a confirmação. Após 300 segundos, uma reserva não enviada expira e uma enviada sem desfecho fica incerta na próxima operação válida. O cliente deve respeitar esse prazo.
5. Use `consultar(escopo, missao, chave)` para um recibo ou `resumo(periodo, **filtro)` para totais. O disponível no resumo é relativo ao filtro exato e ao período solicitado. A reserva aplica todos os limites simultaneamente. Os somatórios de valores medidos abrangem apenas os registros com valor. Consulte também `sem_medicao`, `sem_extrato` e `sem_preco` para identificar a cobertura.
6. Após verificar a origem do extrato, use `conciliar(escopo, missao, chave, conta=..., provedor=..., referencia=..., micros=..., tokens=...)`. A referência identifica uma linha única naquele provedor e conta. O valor confirmado pelo responsável substitui a estimativa no cálculo do saldo. Uma repetição idêntica preserva a conciliação. Referências incompatíveis, divergência de tokens ou reutilização da linha em outra tentativa são recusadas. O controlador é responsável por verificar a autenticidade do extrato.

## Unidades, falhas e reaproveitamento

Os custos usam milionésimos inteiros de dólar. Uma API exige estimativa positiva e teto financeiro global. Assinaturas e executores sem preço por chamada permanecem com estimativa desconhecida. Rotinas locais declaram zero para a chamada externa. Infraestrutura e assinaturas fixas não entram no cálculo. O compromisso financeiro é desconhecido quando faltar preço. O teto monetário restringe a parcela com preço conhecido. Os limites em turnos continuam obrigatórios. Um extrato superior à estimativa deve ser registrado integralmente, mesmo em caso de estouro. A proteção depende do teto imposto também pelo cliente.

Uma tentativa incerta bloqueia saldo mesmo após a virada do período, até a conciliação. Não há inferência de gasto externo com base em tentativas. A consolidação é por arquivo de organização e requer encaminhar todas as decisões à mesma instância lógica. A prova usa conexões concorrentes no mesmo computador. Não verifica dispositivos físicos remotos ou coordenação entre hosts.

O cache é opcional. Exige `ttl` positivo de até um dia, `reutilizar=True` e um valor inteiro derivado na confirmação. A DPAPI protege o resultado no perfil Windows. O escopo, a revisão da política, a versão da fonte e a impressão digital do pedido vinculam o resultado. Uma nova chave pode reutilizar o resultado sem novo turno. A leitura via `ler` consulta o recibo original e confere a autorização vigente e o prazo sem prolongá-lo. Uma nova versão da fonte precisa de novo pedido. A soma local restringe as entradas a números inteiros e calcula seu próprio digest.

## Evidência

Windows, Python 3.12.10, base `a766f13` com o módulo acrescentado. Na raiz do repositório, executar `python -E -s -B -S -m unittest -v tests.test_consumo`. Passaram oito testes em 1,457 segundo. Foram usados horários controlados, diretórios temporários e valores sintéticos, sem autenticação externa.

- Duas equipes disputaram o último turno por conexões independentes. Uma reserva foi aceita. O segundo despacho do mesmo recibo foi recusado.
- O teste rejeitou rotas mais baratas sem capacidade, qualidade, permissão ou disponibilidade suficientes. A alternativa autorizada de 20 unidades consumiu a sua franquia. O pedido seguinte usou a de 30. Restaram cinco das 55 unidades previstas e o terceiro pedido foi recusado.
- O recibo de uma chamada interrompida continuou incerto no mês seguinte. O teste recusou outra tentativa e uma linha de outra conta. Após conciliar, o histórico conservou o valor 12 e liberou o saldo do mês novo.
- A soma zero foi recuperada sem outra execução. Alterar dados, fonte, projeto ou revisão de política impediu o reaproveitamento. A expiração também exigiu novo cálculo.

Faltam a conexão aos controladores de clientes reais, a coleta autorizada de extratos e a prova entre equipamentos físicos. Os testes não validam preços, franquias externas ou qualidade comercial de modelos.
