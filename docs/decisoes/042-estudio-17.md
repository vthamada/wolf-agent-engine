# 042 · Controles empresariais no WOLF Estúdio 17

15/12/2026 · Proposta em homologação local · Base `d6ea8c4` · [Guia de uso](../guia-estudio.md#empresa-no-estúdio-17) · [Roadmap](../roadmap.md) · [Edição anterior](041-estudio-16.md)

## Decisão e alcance

Em **Empresa**, a [interface](../../apps/studio/web/empresa.js) trabalha sobre a [sessão do projeto](../../apps/studio/empresa_ui.py). O gestor pode abrir uma organização em uma raiz nova, criar projetos, administrar usuários e estabelecer limites de consumo. Cada projeto tem sua própria equipe. As ações disponíveis acompanham o papel e o servidor confere a permissão novamente a cada operação. A sessão dura até 15 minutos. Sair, mudar de área para o piloto individual ou trocar a senha encerra o acesso.

O [servidor local](../../estudio.py) confere origem, chave da janela, sessão de projeto, tamanho e formato antes do despacho. O diretório é escolhido na inicialização. Uma resposta tardia após saída não volta à tela. Se uma operação já iniciou, consulte o recibo antes de decidir como proceder. O WOLF não consegue cancelar retroativamente uma chamada externa.

**20.3 verificado nos caminhos protegidos do WOLF.** Os testes cobrem o núcleo, o terminal, os conectores disponibilizados para a missão e a nova área Empresa. As janelas pessoais, clientes avulsos, processos com acesso direto ao sistema de arquivos e identidades de outras estações ficam fora da garantia. Uma pasta partilhada por pessoas com permissão para substituir o banco local não oferece isolamento empresarial. A implantação permanece pendente.

| Fronteira | Evidência verificável |
| --- | --- |
| API local e terminal | [Pedidos HTTP](../../tests/test_empresa_ui.py) com origem inválida, sessão trocada, papel forjado, senha alterada, saída durante resposta e suspensão. [Governança](../../tests/test_governanca.py) cobre chamadas diretas e credenciais no terminal. |
| Ferramentas e domínio | [Núcleo e conector](../../tests/test_protecao_missao.py) recusam mudança de pedido, acesso entre projetos e gravação direta. [Ferramentas](../../tests/test_ferramentas.py) exercitam escopo e revogação. |
| Provedor e consumo | [Despacho](../../tests/test_despacho.py) separa organizações com os mesmos identificadores. [Contas](../../tests/test_contas_ui.py) verifica papéis, limites e recibo sem reenvio. [Custódia](../../tests/test_custodia.py) cobre restauração local e revogação. |
| Alterações de risco | [Aprovações](../../apps/studio/web/aprovacoes.js) usa a [mesma política do terminal](../../packages/security/governanca.py). O [ensaio por campo](../../tests/test_piloto15.py) verifica autorização, validade e reversão de estoque, preço e publicação na cópia sintética. A tentativa direta de autoaprovação falha. Suspender e reativar o aprovador não recupera uma autorização anterior. |

O operador solicita, o supervisor aprova o conteúdo e a revisão exatos, o autor aplica em até cinco minutos e o auditor confere. A reversão passa por outra aprovação. A auditoria identifica operações e desfechos. Mensagens e credenciais não pertencem à trilha. Os recibos e as provas de homologação ficam na área protegida. Não há escrita nos canais comerciais.

## Evidências que ainda faltam

| Item | Avanço desta edição | Condição para concluir |
| --- | --- | --- |
| 17.3 | [Recuperação](../pesquisa/recuperacao17.md) prepara um corte após persistir a primeira resposta e antes de confirmar a fila. | Reiniciar de fato o Windows e conferir o mesmo exercício no prazo. Reiniciar o processo não comprova reinício da máquina. |
| 18.1 | [Contas](../pesquisa/contas17.md) vincula Codex e Claude Code por agente com consentimento e aprovação. | Confirmar autorização, titular e plano empresarial. O Antigravity permanece fora do despacho protegido enquanto faltar comprovação de identidade e modalidade. |
| 18.2 | Limites por período e recorte, reserva, consulta de recibos e conciliação. Quando a sonda do Codex informa uso, uma janela com pelo menos 90% bloqueia o envio. Dado ausente permanece desconhecido. | Confrontar medições com extratos e demonstrar disputa pelo mesmo livro em estações físicas distintas. |
| 18.4 | Mantidos os resultados de [Hermes e Docker](../pesquisa/hermes16.md) e [Ollama](../pesquisa/executor15.md). | A comparação de APIs comerciais depende de autorização e orçamento próprios. O responsável escolheu assinaturas. |
| 19.3 | [Diário](../pesquisa/diario17.md) registra tempo, erros, dificuldades e decisões por papel. | Observar uma pessoa realizando a tarefa e registrar os resultados. |
| 20.4 | A interface prepara e verifica transferência protegida do exercício. A mesma estação é recusada. | Restaurar em outro computador Windows autorizado e medir prazo, perdas, acessos e recibos. Não há segunda estação disponível. |
| 21.4 | O diário recebe relatório e avaliação vinculados. Vale o [saldo digital da Olist](040-estudio-15.md) como referência. | O responsável ainda não fez a conferência. Faltam métricas humanas e decisão de aceite. |
| 22.3 | Metas, anexos, incidente, tempo de recuperação e suspensão foram exercitados em treinamento. | Identificar plantão e responsáveis, validar alertas e medir carga, disponibilidade, perdas e recuperação reais. |
| 22.4 | Etapas de alcance, treinamento, suspensão e decisão versionada por organização. | Treinamento real, suporte, autorização e aceite em cada etapa. O diário não implanta nem altera tráfego. |
| E21 | O diário limita a triagem isolada a classes e resultados. | Obter conferência humana e amostra com diversidade suficiente para medir omissões e ganho. Não houve promoção. |

## Reprodução

Windows, Python 3.12.10, Node 25.9.0, Edge em perfil descartável e PowerShell 7.7. Os testes desta edição usam dados sintéticos e clientes substituídos. Os anexos operacionais não fazem parte do pacote.

```powershell
python -E -s -B -S -m unittest tests.test_empresa_ui tests.test_contas_ui tests.test_diario_ui tests.test_recuperacao_ui tests.test_assinaturas
python -E -s -B -S -m tests.test_contas_ui
python -I -B -S ensaios/validar_estudio.py --empresa
python -I -B -S ensaios/validar_candidato.py $zipOriginal
./ensaios/distribuir_homologacao.ps1 -Destino $pastaNova
./ensaios/validar_assinatura.ps1 -Pasta $pastaNova
```

Repita a migração para cada ZIP original de 13 a 16. As quatro idas e voltas preservaram tentativa, nota, conversa e fila sintéticas. A pasta empresarial fica fora dessa migração. O [roteiro do Edge](../../ensaios/estudio.cjs) exige conclusão explícita. Um encerramento do navegador antes da última etapa invalidou a primeira rodada longa. O percurso de configuração e o de aprovações usam perfis descartáveis distintos sobre o mesmo projeto. Na repetição passaram 40 verificações. O estoque da cópia passou de 12 para 9 e voltou a 12 com nova proposta, segunda aprovação e dois recibos.

A [distribuição](../../ensaios/liberar_estudio.py) testa uma cópia da revisão limpa e compara o pacote com o gerado no diretório local. O inventário acompanha a candidata e registra a revisão, somas e arquivos incluídos. A chave temporária precisa ser conferida por canal independente. Não representa a identidade institucional do distribuidor.
