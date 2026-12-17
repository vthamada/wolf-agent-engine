# Decisão 046 · WOLF Desktop e conexões por agente

Proposta de 16/12/2026 sobre a revisão local `674b30d`. Escopo individual Windows x64. A decisão 001 e os seis critérios da Issue #1 permanecem inalterados.

## Experiência e isolamento

O [instalador por usuário](../instalacao-desktop.md) abre o Estúdio com `--desktop` em perfil próprio. Não cria missões nem agentes de demonstração. O servidor aceita apenas gestão do catálogo de agentes e grupos, conversas e controles da sessão. Empresa e Laboratório ficam indisponíveis nessa edição. A edição anterior continua separada. O núcleo de missões empresariais não herda as chaves do Desktop. Um grupo reúne agentes de uma pessoa. Não há colaboração simultânea entre contas humanas de várias estações.

O [guia de provedores](../modelos-http.md) descreve três clientes de assinatura, três servidores locais e quatro tipos de API. A pessoa escolhe um modelo preferido por agente e confirma o modelo e participantes por conversa. A autorização de API paga é adicional, inclusive na retomada. A configuração fica protegida pela conta do Windows, fora dos pacotes e dos backups de projeto. A revisão da conexão faz parte do pedido cifrado. Editar o endereço ou a chave invalida a autorização anterior. O transporte não troca para outro cliente após falha.

## Recibos e custo

O catálogo v6 migra para v7 na primeira reserva HTTP dentro da transação SQLite, preservando os provedores anteriores. O auxiliar confirma a identidade do recibo, consulta a autorização cifrada e reserva a chamada de API sob trava de escrita. O identificador deriva do projeto, rodada, etapa, turno, canal, agente e modelo. Se o processo cair após debitar a cota e antes de marcar o início, o mesmo recibo reutiliza a reserva. Uma vez registrado o início, uma chamada incerta exige conciliação e não há reenvio automático. Não se pode inferir a fatura externa pelo número de recibos.

Não ampliamos o limite original de 1.000 turnos acumulados do catálogo. Cada conexão de API exige um limite de chamadas e de tokens de saída. O usuário ainda deve conferir custos de entrada, cache e raciocínio no provedor. Não há teto monetário verificado entre dispositivos. Dados pessoais ou empresariais não devem ser destinados aos serviços externos sem autorização para esse uso.

## Evidências

Windows x64, Python 3.12.10 no desenvolvimento e Python 3.14.11 incorporado à distribuição. Uma pergunta técnica pública por prova no Qwen3 4B Instruct disponível no Ollama, sem importar dados comerciais. Reabrimos o catálogo e pedimos a retomada do recibo concluído. A verificação exigiu conteúdo não vazio, igualdade da resposta recuperada, uma única tentativa registrada e nenhuma pendência.

| Servidor real | Tokens de entrada / saída | Tentativas após reabertura |
| --- | ---: | ---: |
| Ollama 0.40.22 | 267 / 176 | 1 |
| [llama.cpp b13378](https://github.com/ggml-org/llama.cpp/releases/tag/b13378) CPU | 264 / 71 | 1 |
| [LM Studio llmster](https://lmstudio.ai/docs/developer/core/headless) 0.1.5-1 CPU | 256 / 69 | 1 |

O teste adicional no ZIP final pelo Python embarcado usou o Ollama e registrou 261 tokens de entrada e 41 de saída, uma tentativa e recuperação confirmada.

As perguntas e os identificadores de servidor diferiram. Essas medidas não comparam custo ou qualidade. Usamos o mesmo GGUF, conferido pelo hash do manifesto local. O llama.cpp precisou de mais tempo para carregar. No LM Studio, uma disputa na inicialização e a ausência da pasta temporária impediram a primeira carga. Após a correção no perfil descartável, o ensaio completou. A rotina de diagnóstico falhou na leitura de um caminho de log após a saída do daemon. A verificação separada confirmou o encerramento dos dois servidores temporários. Nenhum desses runtimes ou modelos acompanha o ZIP.

Para reproduzir com um servidor já ativo, rode `python -I -B -S ensaios/homologar_locais.py ollama qwen3:4b-instruct` e informe uma pergunta pública. Troque o provedor por `llamacpp` ou `lmstudio` e use o ID exposto pelo servidor. Os argumentos opcionais `--url` e `--pacote` permitem escolher a porta de loopback e testar o arquivo pyz. O teste apaga seu perfil temporário ao terminar.

Na interface, Edge em perfil limpo validou catálogo real, cadastro de três agentes, grupo, configuração de coordenação e tela estreita. O envio real foi exercitado pelo controlador e pelo processo auxiliar. Não se testou uma rodada completa combinando API paga e assinatura. Os três catálogos oficiais de API devolveram recusa sem credenciais. As [provas anteriores de assinaturas](045-entrega-protegida.md) têm escopo próprio.

Regressão local independente da homologação com modelos reais em `python -B -S -m unittest tests.test_estudio tests.test_mesa_ui tests.test_livre tests.test_memoria_livre tests.test_coordenacao tests.test_misto tests.test_grupos_ui tests.test_custodia tests.test_wolf_engine` com 91 testes aprovados. `python -B -S -m unittest tests.test_desktop` cobriu cinco testes adicionais de início vazio, isolamento de rotas, proteção de credenciais, disputa de cota e consentimento. Usamos um segredo efêmero descartado, sem chamadas de API.

O ZIP com SHA-256 `6c0762928984f203a5d2ee7cef53f5296106d06e37fe94237b049b9ca8cd16a0` passou nas verificações de integridade e no ciclo de instalação, atualização, reversão e remoção em perfil temporário. Não inclui contas, históricos ou arquivos da estação. A disponibilidade para distribuição ampla depende de assinatura de distribuição, segunda estação, validação operacional e dos itens ainda abertos no [roadmap](../roadmap.md). Não houve publicação nem aceite empresarial.
