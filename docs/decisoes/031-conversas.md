# Decisão 031 · Conversas e delegação entre agentes

**Estado — proposta** · 14/12/2026 · WOLF Estúdio 06 · [Guia](../guia-estudio.md#conversar-e-delegar) · [Grupos](030-grupos.md) · [Executor](001-executor.md)

## Pergunta

Como deixar o operador escolher quem recebe um parecer, inclusive depois de reabrir o Estúdio, sem repetir a coleta do lote nem ganhar saldo ao trocar de canal?

## Proposta

Manter a rodada ordenada da decisão 030. Oferecer também um canal por agente e um por grupo no projeto piloto. Cada clique de envio autoriza uma única análise. O coordenador WOLF é uma regra local que percorre os membros na ordem salva e escolhe o primeiro apto. A coordenação não consome turno. Uma menção explícita restringe a escolha àquela pessoa do grupo. Se houver impedimento, o pedido falha sem substituição ou débito.

O [campo de pedido](../../apps/studio/web/conversas.js) reconhece analisar lote, verificar integridade e comparar valores. Resolve a menção para um identificador e envia somente os campos previstos pela [Mesa](../../apps/studio/mesa_ui.py). As frases exibidas no histórico são reconstruídas. A aplicação não grava o rascunho ou uma transcrição. Perfis configurados, pareceres estruturados e a projeção sintética ficam no SQLite local sem criptografia. Os provedores são simulados, sem chamadas externas, assinaturas, interpretação livre de instruções ou custos reais.

| Ação | Verificação no servidor | Efeito |
| --- | --- | --- |
| Pedido inicial | Canal válido, leitura, tarefa compatível, ferramenta habilitada e saldo | Coleta o lote sintético e grava a projeção na origem |
| Delegar | Parecer ativo no mesmo grupo, envio na origem, recebimento no destino, ferramenta, tarefa e saldo | Usa o parecer imediato e a projeção da raiz sem nova coleta |
| Consultar | Canal existente e acesso ao projeto piloto | Devolve até 50 recibos ativos, em ordem cronológica, sem débito |
| Trocar membros ou ordem | Regras de edição da rodada | Encerra o canal anterior e preserva gastos. Renomear mantém o canal |

A [seleção do destinatário](../../packages/agents/mensagens_grupo.py) percorre a cadeia até a raiz e rejeita ciclos. Cada cadeia admite até oito participantes distintos. Um recibo pode originar ramos para agentes diferentes. O mesmo par de origem e destino é recusado inclusive pelo índice único. Não há encaminhamento entre grupos, a partir de conversa individual ou em segundo plano.

## Persistência e limites

O [catálogo](../../packages/agents/catalogo_grupos.py) confere projeto, esquema e versão sob `BEGIN IMMEDIATE`. A primeira mensagem confirmada acrescenta a tabela de entregas e os índices ao formato 05, atualizando `user_version` de 0 para 2 na mesma transação. O consumo soma passos e entregas de cada agente, inclusive canais encerrados. A confirmação do recibo e o avanço da versão são atômicos.

Dois envios com a mesma versão não confirmam duas análises. Se a conexão cair, recarregue e confira o recibo. Repetir um pedido inicial com a nova versão inicia outra coleta e custa outro turno. Uma interrupção antes de confirmar o primeiro recibo pode exigir nova coleta. A regra não dá garantia de execução única para serviços externos. A exibição limitada a 50 recibos não elimina os registros anteriores.

## Evidências de 14/12/2026

Windows, Python 3.12.10, Node.js 25.9.0 e Edge 159.0.4402.55. Somente dados sintéticos, diretórios e perfis temporários. O aplicativo testado teve SHA-256 `c70f729d557ad8aadd1d8e48ae78c60a72d037aa378901aa0c9b397e0c344843`.

- Passaram 101 testes em Python, incluindo 12 do executor e 10 [específicos de conversas](../../tests/test_conversas_ui.py). Cobriram falha antes do commit, concorrência, revogação de permissões, recusa de texto livre, isolamento, ramificações, duplicidade, saldo e limite de exibição.
- Em uma prova adicional com o pacote 05, criamos um grupo sintético e concluímos o primeiro passo. Na cópia aberta pelo 06, enviamos um pedido no grupo e retomamos a segunda etapa da sequência. O recibo inicial manteve o instante original, a retomada dispensou nova coleta e os consumos finais foram dois e um.
- O [ensaio no Edge](../../ensaios/estudio.cjs) passou nas 92 verificações do fluxo completo, incluindo 28 de layout. Com catálogo vazio, passaram 22 verificações, seis de layout. Os percursos têm cobertura em comum. Atlas recebeu a primeira análise, Iris respondeu à comparação e Orion recebeu a última delegação. Abrir a conversa direta com Atlas não exibiu recibos do grupo. Após o pedido individual, os gastos do exemplo foram dois, um e um.

Para reproduzir em uma cópia descartável do código sem dados de uso, execute na raiz com ambiente isolado e sem credenciais.

```powershell
python -E -s -B -S -m unittest tests.test_conversas_ui tests.test_grupos_ui tests.test_estudio tests.test_mesa_ui tests.test_wolf_engine tests.test_dupla_ia tests.test_ia tests.test_painel_ia tests.test_contratos_ia tests.test_assinaturas
python -I -B -S ensaios/validar_estudio.py
python -I -B -S ensaios/validar_estudio.py --conversas
```

O [validador](../../ensaios/validar_estudio.py) empacota a aplicação, confere os hashes internos e abre o navegador com um perfil temporário. Para reproduzir a transição do 05, use uma cópia do catálogo conforme o guia. O teste automatizado de migração também força uma exceção após inserir a entrega e verifica a reversão do esquema e dos gastos. Não repetimos a comparação em contêineres da Issue #1 nesta revisão.
