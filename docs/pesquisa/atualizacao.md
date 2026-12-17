# Atualização lateral do Estúdio 14

**14/12/2026 · [Roadmap 22.2 e E22](../roadmap.md#versão-22) · [Instalador](../../apps/desktop/atualizacao.py) · [Seis provas locais](../../tests/test_atualizacao.py)**

## Preparar

Use Windows com Python 3.12 e o mesmo perfil autorizado a ler os dados protegidos. Escolha pastas locais graváveis sem sincronização. Reserve espaço para a instalação antiga, a cópia de segurança e a candidata. Verifique a origem do aplicativo usado para instalar e obtenha por canal confiável independente o SHA-256 do ZIP desejado. O instalador confere a soma e o inventário antes de abrir o destino. Integridade por soma não substitui uma assinatura do distribuidor.

Para instalar pela primeira vez, no checkout verificado, substitua os nomes de exemplo e a variável pela soma esperada. A pasta de destino deve ser nova.

```powershell
python -I -B -S apps/desktop/atualizacao.py instalar pacote.zip piloto --sha256 $soma
```

## Atualizar por etapas

1. Comece por uma estação autorizada e uma cópia do projeto. Feche a interface e aguarde o término dos auxiliares. Se houver serviço configurado, use os comandos abaixo dentro da instalação 14 de origem. A pasta do catálogo é a raiz dos dados. Confira o painel e aguarde o fim do processo antes de copiar.

```powershell
python -I -B -S WOLF-Estudio.pyz servico --pasta .\dados-estudio-14 parar
python -I -B -S WOLF-Estudio.pyz servico --pasta .\dados-estudio-14 painel
```

2. Bloqueie o uso concorrente por outras ferramentas. Volte ao diretório de distribuição confiável. Use o aplicativo 14 para preparar uma candidata. A origem precisa conter a distribuição extraída completa. O programa não seleciona a candidata como instalação ativa.

```powershell
python -I -B -S WOLF-Estudio.pyz --atualizacao atualizar pacote.zip candidata --sha256 $soma --origem ativa --backup copia
```

3. Guarde a soma da cópia emitida pelo comando em local separado. O procedimento cria a cópia antes da migração. Verifica o inventário antes e depois, recusa arquivos de transação em aberto e valida SQLite e o catálogo na candidata. Recusa tentativas de assinatura pendentes e trabalhador com dono. Desliga o trabalhador configurado na cópia candidata. O programa antigo continua na pasta original. O programa 14 mantém marca de versão e uma trava por sessão da interface. A versão 13 identificada pelo SHA-256 da [decisão 038](../decisoes/038-evolution.md) usa `dados-estudio` e não respeita essa trava. A 14 usa exclusivamente `dados-estudio-14` e recusa abrir ao lado da base antiga. A compatibilidade é validada pelo aplicativo, não por outros clientes diretos de SQLite.
4. Abra a candidata, confira memória, histórico, recebimentos em aberto e totais de uso antes de despachar. Valide o cenário de referência e registre o aceite do responsável. Só então promova a pasta para uso e repita em outro grupo autorizado. Não trabalhe simultaneamente nas duas instalações.

## Reverter

Em falha no preparo, mantenha a origem e não abra a candidata incompleta. Para recuperar uma cópia previamente conferida, encerre todas as aplicações e use outra pasta nova.

```powershell
python -I -B -S WOLF-Estudio.pyz --atualizacao restaurar copia retorno --sha256 $somaDaCopia
```

A restauração recupera programa e diretório no instante da cópia. Se a candidata recebeu novos pedidos, preserve-a e concilie todos os efeitos posteriores antes de escolher a base ativa. O instalador não mescla históricos divergentes. Não há reversão automática de efeitos em outros sistemas. A cópia mantém a proteção original de cada arquivo, incluindo dados em claro. Restrinja o acesso à pasta.

## Evidências e limites

Windows, Python 3.12.10, perfil local, dados fictícios, cliente externo bloqueado. Na raiz do checkout execute `python -E -s -B -S -m unittest tests.test_atualizacao`. Passaram seis testes em 26,088 segundos. A candidata preservou nota protegida e uma tentativa confirmada. Após corromper a candidata, uma terceira pasta restaurou a cópia byte a byte e permitiu reler a nota e o recibo. A origem manteve o inventário dos dados. Os testes rejeitaram soma divergente, entrada extra no ZIP, formato futuro, sessão aberta, sobreposição de pastas e diário pendente. Uma falha antes da promoção bloqueou a candidata.

O caso 13 simulou a disposição antiga das pastas e substituiu o hash esperado apenas no teste. Não executou um binário 13 ou uma instalação real. O teste da promoção foi local, sem distribuição a várias organizações. A recuperação em outro perfil, a assinatura da distribuição e alterações após o instante da cópia continuam fora desta prova.
