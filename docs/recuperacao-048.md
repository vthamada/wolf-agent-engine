# Restauração assistida da organização · revisão 048

16/12/2026 · Base `9b846dc` · [Roadmap](roadmap.md) 20.4, 22.3 e 22.4 · [Implementação](../packages/security/custodia.py) · [Regressões](../tests/test_custodia_org.py)

## Prova sem publicação

Siga o [procedimento de exportação](recuperacao-047.md) na origem parada e obtenha o SHA-256 por canal confiável. Na estação autorizada, escolha uma pasta local inexistente em volume protegido. Forneça um nome de gestor novo para cada projeto, incluindo a administração. Execute em terminal interativo. A senha da cópia fica na entrada oculta. O ensaio cria senhas aleatórias temporárias para os gestores, restaura os bancos sob uma pasta temporária vizinha, autentica cada gestor, verifica o conjunto e descarta a área temporária.

```powershell
python -I -B -S estudio.py custodia .\destino org administracao novo restaurar-org .\copia.wolforg --incluir azul novoazul --incluir verde novoverde --sha256 $digest --ensaio
```

Para a prova em outra instalação Windows, acrescente `--outra-estacao`. A origem grava dentro do envelope cifrado uma impressão do identificador de instalação com sal aleatório e um desafio DPAPI. O [verificador](../packages/memory/recuperacao.py) exige impressão diferente, recusa local do desafio da origem e funcionamento da proteção no destino. Cópias anteriores sem esse desafio continuam recuperáveis pelo fluxo normal. O modo de prova entre estações exige uma exportação nova. O indicador técnico não comprova que o equipamento físico e o operador são os autorizados. Registre essa conferência separadamente.

Para publicar a recuperação na pasta nova após autorização, retire `--ensaio`, preserve `--outra-estacao` se exigido e use segredos novos. A publicação mantém as autorizações de consumo removidas e preserva a suspensão dos despachos sujeitos a aceite. Os gestores devem reconciliar efeitos incertos antes de qualquer nova execução. Uma falha abrupta do sistema pode deixar uma área temporária, por isso mantenha o volume protegido e restrito e nunca promova manualmente uma pasta parcial.

## O que conferir no recibo

O controle compara as linhas de recibos e limites, os registros de fila e o histórico de auditoria com a cópia autenticada. O diário admite os novos eventos de suspensão e preserva integralmente as liberações históricas. O controle confirma uma única conta ativa por projeto, recusa políticas e vínculos residuais e reconfere a validade da cópia imediatamente antes de publicar a raiz.

- `publicada` fica falsa no ensaio. `estacao_distinta_verificada` só fica verdadeira se a verificação extra for solicitada e concluída.
- `recibos` inclui todos os estados. `incertas` mostra o subconjunto que exige conciliação. `limites`, `missoes`, `eventos_auditoria` e `liberacoes_historicas` são contagens verificadas.
- `tempo_tecnico_ms` mede o processamento após a coleta de senhas. `segundos_desde_corte` mede a idade da cópia na conferência final. Meça separadamente a indisponibilidade total e as gravações posteriores ao corte para avaliar as metas de recuperação e de perda.

## Evidência

Em Windows x64 e Python 3.12.10, rode `python -B -S -m unittest -v tests.test_custodia_org` em perfil descartável. A suíte exercita o Windows local com criptografia real, bancos temporários e falhas injetadas. A falta de espaço é simulada por escrita parcial seguida de `ENOSPC`. A prova não esgota o disco da estação.

A prova sem publicação e a recusa da estação de origem passaram. A recuperação entre duas instalações ainda depende de uma segunda estação autorizada. A liberação operacional, as metas acordadas e o aceite da organização continuam pendentes.
