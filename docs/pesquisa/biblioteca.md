# Biblioteca de competências declarativas

**14/12/2026 · Versão 15 do [roadmap](../roadmap.md#versão-15)** · [Código](../../packages/memory/biblioteca.py) · [Regressão](../../tests/test_biblioteca.py) · [Estudo de memória e promoção](prova-004.md)

## Decisão

Permitir que um agente proponha uma nova regra sem habilitar acesso a código, arquivos, rede ou credenciais. A biblioteca executa duas operações puras sobre inteiros e valores ausentes. O conteúdo variável é um manifesto JSON. O código das operações é parte da versão distribuída do WOLF. Acrescentar uma operação requer revisão do código.

Uma competência pode circular entre projetos sem transportar a aprovação, as entradas processadas ou o histórico de origem. O [WOLF Evolution](evolution.md) continua independente. A autorização automática de uma regra naquele ciclo não autoriza a publicação na biblioteca.

## Contrato portátil · 15.1

O formato `wolf-skill-1` é interno. Este exemplo descreve a análise de margem.

```json
{
  "formato": "wolf-skill-1",
  "nome": "margem",
  "descricao": "Revisar margem abaixo do mínimo percentual.",
  "entradas": ["receita_centavos", "custo_centavos"],
  "saidas": ["qualidade", "revisar"],
  "versao": 1,
  "autor": "gerador",
  "licenca": "LicenseRef-WOLF-Interna",
  "dependencias": [],
  "permissoes": [],
  "limite": 20
}
```

O identificador de licença restringe o intercâmbio aos modelos internos do projeto. Não documenta direitos sobre material de terceiros. O leitor recusa campos extras, dependências, texto executável, alteração do contrato de entradas e saídas, licenças desconhecidas e permissões fora da lista. Não há importação de pacotes de terceiros ou de código arbitrário. A única permissão opcional é `mostrar-indicador`, que adiciona `indicador` às saídas.

## Fluxo por projeto · 15.2 e 15.3

O controlador chama `executar(pasta, pedido, escopo=(organizacao, projeto), supervisor=False, ator="agente")`. A pasta, o escopo, a identidade técnica e a autoridade são parâmetros confiáveis do controlador. A biblioteca recusa esses campos no corpo do pedido. O controlador deve autenticar e autorizar a identidade antes da chamada. A sessão local do Estúdio representa um operador de um projeto, sem oferecer autenticação corporativa.

O pedido `{"acao":"estado"}` devolve `versao`, `itens` e os últimos 20 eventos. A versão do catálogo é um contador de concorrência específico do escopo. Cada ação abaixo, exceto exportar, recebe `acao`, `nome` e `versao` do catálogo recém-consultado. A versão da competência é outro número, independente do contador. A interface pode consultar `acoes` para o papel corrente.

| Ação | Parâmetros adicionais e efeito |
| --- | --- |
| `propor` | Usa modelo interno, `limite` de 1 a 100 ou `exemplos`. Cada exemplo contém `entrada` e o booleano `revisar`. Com 2 a 100 exemplos das duas classes, compara os 100 limiares pelo menor número de erros e usa a proximidade com a referência como desempate. Grava apenas a regra. |
| `editar` | Gera nova candidata com outro `limite`, preservando as permissões da competência ativa. |
| `exportar` | Usa apenas `acao`, `nome` e `numero` da competência. Devolve o manifesto validado, sem recibos. |
| `importar` | Recebe `manifesto` como objeto. A versão deve superar todas as locais daquele nome, inclusive rejeitadas. A importação começa como proposta. |
| `testar` | Verifica cinco casos em memória com dados isolados da operação. Exercita limites, ausências e os dois sentidos de diferença ou receita zero. Não altera a versão ativa. |
| `aprovar` | Exige supervisor humano diferente do autor declarado e teste registrado do conteúdo exato. Quando houver privilégios solicitados, exige `permissoes` iguais às do manifesto. |
| `instalar` | O supervisor ativa a versão aprovada. A anterior permanece disponível para reversão. |
| `rejeitar` | O supervisor encerra a proposta sem modificar a versão ativa. |
| `executar` | Usa a competência ativa no escopo. Aceita `entrada` ou demonstra com uma amostra interna. Devolve a decisão e a qualidade em `saida`. |
| `desativar` | O supervisor interrompe o uso. Sem versão ativa, pedidos de execução falham. |
| `reverter` | O supervisor restaura a versão imediatamente anterior aprovada. Para uma versão com permissão, precisa reafirmar `permissoes`. |

Há um arquivo SQLite por escopo. Uma transação imediata verifica a versão, atualiza o estado e confirma o evento. O resumo SHA-256 vincula o manifesto ao escopo, ao teste e à aprovação. Uma versão aprovada só passa a governar execuções após a instalação. Uma revisão concorrente com o mesmo contador é recusada. Cada evento registra ação, nome, versão da competência, resumo, autor técnico e instante. O banco não recebe as entradas do cálculo nem os exemplos de treinamento. O resumo detecta divergência acidental, sem provar autenticidade contra administradores do banco. O teste de uma competência é uma avaliação de funções puras em memória. Não depende de isolamento de código arbitrário.

## Catálogo por domínio · 15.4

| Domínio | Situação e contrato |
| --- | --- |
| Margem | Disponível. Sinaliza quando a diferença entre receita e custo dividido pela receita fica abaixo do limite percentual. A comparação é inteira, antes do arredondamento de apresentação. Receita zero resulta em qualidade indefinida. O custo precisa representar todas as parcelas pertinentes ao objetivo da análise. |
| Catálogo | Disponível. Sinaliza diferença absoluta entre mestre e canal a partir do limite inteiro. Zero é conhecido. Valor ausente em qualquer lado impede uma conclusão. |
| Conciliação e DRE | Opcional. Projetar conciliação por competência, CMV, repasses e estornos, com evidências para cada lançamento. |
| Campanhas e desempenho | Opcional. Projetar avaliação por janela de atribuição, custo e resultado sem habilitar mudanças de orçamento. |
| Integrações e testes | Opcional. Projetar contratos de leitura, compatibilidade de esquema e repetição com dados controlados, preservando o executor da Issue #1. |

Ambas as competências disponíveis tratam números inteiros não negativos até 10¹², ou `null` para ausência. Não há consulta à origem. O chamador mantém separadas as falhas de obtenção e deve interromper o cálculo em caso de falha. Os limites iniciais de 20% e cinco unidades são exemplos, sem validade comercial presumida.

## Reprodução

Windows, Python 3.12.10, base `a766f13` com a biblioteca acrescentada. Na raiz da cópia de trabalho, executar em um perfil de teste.

```powershell
python -E -s -B -S -m unittest -v tests.test_biblioteca
```

Passaram nove testes em 3,257 segundos. A mesma competência executou nos projetos Alpha e Beta, com uma aprovação local em cada um. Desativar em Beta preservou Alpha. A organização seguinte não viu o histórico de Alpha. O teste de promoção recusou instalar uma versão com acesso ao indicador sem consentimento. Após aprovação, a nova regra alterou o parecer sobre a mesma amostra. A reversão restaurou o parecer original e retirou o indicador. Na direção contrária, a reversão para uma versão privilegiada exigiu nova confirmação. Duas aprovações concorrentes geraram uma decisão. Uma alteração indevida no manifesto impediu a execução.

O aprendizado da revisão de catálogo recebeu exemplos com diferenças sete e oito e encontrou o corte oito. Os casos de fronteira validam comportamento do mecanismo, sem estimar qualidade comercial em bases inéditas. Os nove testes usam diretórios temporários, identidades técnicas e dados sintéticos, sem chamadas a modelos, conectores ou contas de produção. A execução de ponta a ponta com operadores empresariais ainda depende da homologação por domínio.
